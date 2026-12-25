using System.Diagnostics;
using System.Globalization;
using System.IO.Compression;
using System.Net;
using System.Net.Http.Headers;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.SignalR;

// Describes the flight simulator zip that belongs to this backend version (flightsim_package.json,
// embedded at build time). The release workflow attaches exactly this file to every release.
public class FlightSimPackage
{
    [JsonPropertyName("version")] public string Version { get; set; } = "";
    [JsonPropertyName("file")] public string File { get; set; } = "";
    [JsonPropertyName("size")] public long Size { get; set; }
    [JsonPropertyName("unpackedSize")] public long UnpackedSize { get; set; }
    [JsonPropertyName("sha256")] public string Sha256 { get; set; } = "";
}

public class FlightSimStatus
{
    // idle, downloading, installing, starting, running, failed
    public string State { get; set; } = "idle";
    public string Message { get; set; } = "";
    public int? Percent { get; set; }
    // False when this build knows no simulator package and none is installed.
    public bool Available { get; set; }
    public bool Installed { get; set; }
    public long DownloadSize { get; set; }
}

// "Start Flight Simulator": starts SpeedSeat Flight and installs it first if necessary.
//
// The simulator is a ready-to-run zip attached to the same GitHub release as this exe. It is
// installed per user (no admin rights) into %LOCALAPPDATA%\Programs\SpeedSeatFlight. The
// player's settings live elsewhere (%LOCALAPPDATA%\SpeedSeatFlight\Saved) and are never touched.
// An interrupted download is resumed; a new version is unpacked completely before it replaces
// the old one, so there is always either the old or the new version, never half of one.
public class FlightSimService
{
    private const string ReleaseBaseUrl = "https://github.com/ZanyCode/SpeedSeat/releases";
    private const string GameExe = "SpeedSeatFlight-Win64-Shipping.exe";
    private const int MaxDownloadAttemptsWithoutProgress = 5;
    // Exits with an error this soon after the start are taken as "DirectX 12 does not work here".
    private static readonly TimeSpan StartupCrashWindow = TimeSpan.FromSeconds(60);

    private readonly IFrontendLogger logger;
    private readonly IHubContext<InfoHub> hub;
    private readonly FlightSimPackage? package;
    private readonly string root;
    private readonly string packageUrl;
    private readonly SemaphoreSlim busy = new(1, 1);
    private readonly object statusLock = new();

    private string state = "idle";
    private string message = "";
    private int? percent;

    public FlightSimService(IFrontendLogger logger, IHubContext<InfoHub> hub)
        : this(logger, hub, LoadEmbeddedPackage(), DefaultRoot(), null)
    {
    }

    // For tests: own package description, install folder and download address.
    internal FlightSimService(IFrontendLogger logger, IHubContext<InfoHub> hub, FlightSimPackage? package, string root, string? packageUrl)
    {
        this.logger = logger;
        this.hub = hub;
        this.package = package;
        this.root = root;
        this.packageUrl = packageUrl
            ?? Environment.GetEnvironmentVariable("SPEEDSEAT_FLIGHTSIM_URL")
            ?? DefaultPackageUrl(package);
    }

    private string AppDir => Path.Combine(root, "app");
    private string OldDir => Path.Combine(root, "app.old");
    private string NewDir => Path.Combine(root, "app.new");
    private string MarkerFile => Path.Combine(root, "installed.json");
    private string DirectX11Marker => Path.Combine(root, "use-dx11");
    private string PartFile => Path.Combine(root, $"{package!.Sha256}.part");

    public FlightSimStatus GetStatus()
    {
        lock (statusLock)
        {
            var installed = FindGameExe(AppDir) != null;
            return new FlightSimStatus
            {
                State = state,
                Message = message,
                Percent = percent,
                Available = package != null || installed,
                Installed = installed,
                DownloadSize = package?.Size ?? 0
            };
        }
    }

    // Starts the simulator in the background; progress is pushed via "flightSimState". A second
    // press while a download or start is running changes nothing.
    public void Launch()
    {
        _ = Task.Run(LaunchAsync);
    }

    internal async Task LaunchAsync()
    {
        if (!await busy.WaitAsync(0))
            return;
        try
        {
            if (IsRunning())
            {
                await PushState("running", "The flight simulator is already running.");
                return;
            }

            await EnsureInstalled();
            await StartGame();
        }
        catch (Exception e)
        {
            await PushState("failed", e is FlightSimException ? e.Message : $"The flight simulator could not be started: {e.Message}");
        }
        finally
        {
            busy.Release();
        }
    }

    // Installs or updates the simulator if necessary.
    internal async Task EnsureInstalled()
    {
        RecoverInterruptedSwap();
        var installed = FindGameExe(AppDir) != null;

        if (package == null)
        {
            if (installed)
                return;
            throw new FlightSimException("This build of SpeedSeat does not include a flight simulator. Install the latest release.");
        }

        if (installed && InstalledSha256() == package.Sha256)
            return;

        try
        {
            Directory.CreateDirectory(root);
            CheckFreeSpace();
            await Download();
            await Install();
        }
        catch (Exception e) when (installed && FindGameExe(AppDir) != null)
        {
            // No internet, disk full, ...: the version that is already there still works.
            logger.Log($"Flight simulator: update failed, starting the installed version instead: {e.Message}");
        }
    }

    private void CheckFreeSpace()
    {
        var alreadyDownloaded = File.Exists(PartFile) ? new FileInfo(PartFile).Length : 0;
        var needed = package!.Size - alreadyDownloaded + package.UnpackedSize + 200_000_000;
        var free = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(root))!).AvailableFreeSpace;
        if (free < needed)
            throw new FlightSimException($"Not enough disk space for the flight simulator: {Gigabytes(needed)} GB needed, {Gigabytes(free)} GB free.");
    }

    private async Task Download()
    {
        // Leftovers of other versions are of no use any more.
        foreach (var file in Directory.GetFiles(root, "*.part").Where(f => f != PartFile))
            File.Delete(file);

        await PushState("downloading", "Downloading the flight simulator...", 0);

        using var http = new HttpClient();
        http.Timeout = TimeSpan.FromSeconds(60); // until the headers arrive; the body has its own timeout below
        http.DefaultRequestHeaders.UserAgent.ParseAdd("SpeedSeat-FlightSim");

        var failures = 0;
        while (true)
        {
            var before = File.Exists(PartFile) ? new FileInfo(PartFile).Length : 0;
            if (before == package!.Size)
                break;
            if (before > package.Size)
            {
                File.Delete(PartFile);
                before = 0;
            }

            try
            {
                await DownloadRest(http, before);
                failures = 0;
            }
            catch (Exception e) when (e is HttpRequestException or IOException or OperationCanceledException)
            {
                if (IsDiskFull(e))
                    throw new FlightSimException("The disk is full. Free some space and press the button again, the download continues where it stopped.");

                var after = File.Exists(PartFile) ? new FileInfo(PartFile).Length : 0;
                failures = after > before ? 0 : failures + 1;
                logger.Log($"Flight simulator: download interrupted at {after / 1_000_000} MB: {e.Message}");
                if (e is HttpRequestException { StatusCode: HttpStatusCode.NotFound } || failures >= MaxDownloadAttemptsWithoutProgress)
                    throw new FlightSimException("Downloading the flight simulator failed. Check the internet connection and press the button again, the download continues where it stopped.");
                await Task.Delay(TimeSpan.FromSeconds(2));
            }
        }

        await PushState("installing", "Checking the download...");
        string hash;
        await using (var file = File.OpenRead(PartFile))
        using (var sha = SHA256.Create())
            hash = Convert.ToHexString(await sha.ComputeHashAsync(file)).ToLowerInvariant();

        if (hash != package.Sha256.ToLowerInvariant())
        {
            File.Delete(PartFile);
            throw new FlightSimException("The downloaded flight simulator is damaged. Please press the button again.");
        }
    }

    private async Task DownloadRest(HttpClient http, long offset)
    {
        using var request = new HttpRequestMessage(HttpMethod.Get, packageUrl);
        if (offset > 0)
            request.Headers.Range = new RangeHeaderValue(offset, null);

        using var response = await http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead);
        response.EnsureSuccessStatusCode();
        // A server that ignores the range sends the whole file again.
        var append = offset > 0 && response.StatusCode == HttpStatusCode.PartialContent;
        var done = append ? offset : 0;

        await using var src = await response.Content.ReadAsStreamAsync();
        await using var dst = new FileStream(PartFile, append ? FileMode.Append : FileMode.Create, FileAccess.Write);
        var buffer = new byte[1 << 20];
        while (true)
        {
            using var stalled = new CancellationTokenSource(TimeSpan.FromSeconds(30));
            var read = await src.ReadAsync(buffer, stalled.Token);
            if (read == 0)
                break;
            await dst.WriteAsync(buffer.AsMemory(0, read));
            done += read;
            await PushProgress("downloading", $"Downloading the flight simulator ({done / 1_000_000} of {package!.Size / 1_000_000} MB)", done, package.Size);
        }

        if (done < package!.Size)
            throw new IOException("The connection was closed early.");
    }

    private async Task Install()
    {
        await PushState("installing", "Installing the flight simulator...", 0);
        DeleteDirectory(NewDir);
        Directory.CreateDirectory(NewDir);

        var target = Path.GetFullPath(NewDir) + Path.DirectorySeparatorChar;
        using (var zip = ZipFile.OpenRead(PartFile))
        {
            var total = zip.Entries.Sum(e => e.Length);
            long done = 0;
            foreach (var entry in zip.Entries)
            {
                // Some Windows tools write backslashes into zips.
                var name = entry.FullName.Replace('\\', '/');
                var path = Path.GetFullPath(Path.Combine(target, name));
                if (!path.StartsWith(target, StringComparison.OrdinalIgnoreCase))
                    throw new FlightSimException("The flight simulator package contains an invalid path.");
                if (name.EndsWith('/'))
                {
                    Directory.CreateDirectory(path);
                    continue;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                entry.ExtractToFile(path, overwrite: true);
                done += entry.Length;
                await PushProgress("installing", "Installing the flight simulator...", done, total);
            }
        }

        if (FindGameExe(NewDir) == null)
            throw new FlightSimException("The flight simulator package is incomplete.");

        DeleteDirectory(OldDir);
        if (Directory.Exists(AppDir))
            Directory.Move(AppDir, OldDir);
        File.Delete(MarkerFile);
        Directory.Move(NewDir, AppDir);
        File.WriteAllText(MarkerFile, JsonSerializer.Serialize(package));

        // From here on the new version is in place; leftovers are only cosmetic.
        try
        {
            File.Delete(PartFile);
            DeleteDirectory(OldDir);
            File.Delete(DirectX11Marker);
        }
        catch (Exception e)
        {
            logger.Log($"Flight simulator: could not clean up after the installation: {e.Message}");
        }
        logger.Log($"Flight simulator {package!.Version} installed in {AppDir}.");
    }

    // The PC was switched off between the two renames in Install: bring the old version back.
    private void RecoverInterruptedSwap()
    {
        if (!Directory.Exists(AppDir) && Directory.Exists(OldDir))
            Directory.Move(OldDir, AppDir);
    }

    private async Task StartGame()
    {
        await PushState("starting", "Starting the flight simulator...");
        var exe = FindGameExe(AppDir) ?? throw new FlightSimException("The flight simulator is not installed correctly.");

        var useDirectX11 = File.Exists(DirectX11Marker);
        if (!useDirectX11)
        {
            var gpu = GraphicsCapabilities.Detect();
            useDirectX11 = !gpu.RecommendsDirectX12;
            logger.Log($"Flight simulator: {gpu} -> DirectX {(useDirectX11 ? 11 : 12)}");
        }

        var startedAt = DateTime.UtcNow;
        var process = StartProcess(exe, useDirectX11);
        await PushState("running", "The flight simulator is running.");
        _ = Task.Run(() => WatchGame(process, exe, useDirectX11, startedAt));
    }

    private async Task WatchGame(Process process, string exe, bool useDirectX11, DateTime startedAt)
    {
        try
        {
            await process.WaitForExitAsync();
            // -1 is a deliberate Process.Kill / Stop-Process, not a crash.
            var crashedAtStart = process.ExitCode is not (0 or -1) && DateTime.UtcNow - startedAt < StartupCrashWindow;
            if (crashedAtStart && !useDirectX11)
            {
                logger.Log($"Flight simulator: DirectX 12 start failed (exit code {process.ExitCode}), trying DirectX 11.");
                File.WriteAllText(DirectX11Marker, "DirectX 12 failed on this PC. Delete this file to try it again.");
                await PushState("starting", "Starting the flight simulator in compatibility mode...");
                startedAt = DateTime.UtcNow;
                var retry = StartProcess(exe, true);
                await PushState("running", "The flight simulator is running.");
                await WatchGame(retry, exe, true, startedAt);
                return;
            }

            if (crashedAtStart)
                await PushState("failed", $"The flight simulator closed right after the start (exit code {process.ExitCode}). Updating the graphics driver may help.");
            else
                await PushState("idle", "");
        }
        catch (Exception e)
        {
            await PushState("failed", $"The flight simulator could not be started: {e.Message}");
        }
        finally
        {
            process.Dispose();
        }
    }

    private static Process StartProcess(string exe, bool useDirectX11)
    {
        // The game exe is started directly and not through the SpeedSeatFlight.exe next to it: that
        // one only checks for system-wide runtimes, which the package brings along itself.
        var arguments = useDirectX11 ? "-dx11" : "";
        var extra = Environment.GetEnvironmentVariable("SPEEDSEAT_FLIGHTSIM_ARGS");
        if (!string.IsNullOrWhiteSpace(extra))
            arguments = $"{arguments} {extra}".Trim();
        return Process.Start(new ProcessStartInfo(exe, arguments)
        {
            UseShellExecute = false,
            WorkingDirectory = Path.GetDirectoryName(exe)!
        }) ?? throw new FlightSimException("Windows did not start the flight simulator.");
    }

    private bool IsRunning()
    {
        var appDir = Path.GetFullPath(AppDir) + Path.DirectorySeparatorChar;
        foreach (var process in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(GameExe)))
        {
            using (process)
            {
                try
                {
                    // Other copies (development builds) are none of our business.
                    if (process.MainModule?.FileName?.StartsWith(appDir, StringComparison.OrdinalIgnoreCase) == true)
                        return true;
                }
                catch
                {
                    // already gone, or not accessible
                }
            }
        }
        return false;
    }

    private string? InstalledSha256()
    {
        try
        {
            return JsonSerializer.Deserialize<FlightSimPackage>(File.ReadAllText(MarkerFile))?.Sha256;
        }
        catch
        {
            return null;
        }
    }

    internal static string? FindGameExe(string dir)
    {
        // Normally directly below dir, one level deeper if the zip has a top folder of its own.
        if (!Directory.Exists(dir))
            return null;
        return new[] { dir }.Concat(Directory.GetDirectories(dir))
            .Select(d => Path.Combine(d, "SpeedSeatFlight", "Binaries", "Win64", GameExe))
            .FirstOrDefault(File.Exists);
    }

    private static void DeleteDirectory(string dir)
    {
        if (Directory.Exists(dir))
            Directory.Delete(dir, recursive: true);
    }

    private static bool IsDiskFull(Exception e) =>
        e is IOException && (e.HResult & 0xFFFF) is 112 or 39; // ERROR_DISK_FULL, ERROR_HANDLE_DISK_FULL

    private static string Gigabytes(long bytes) => (bytes / 1e9).ToString("0.0", CultureInfo.InvariantCulture);

    private static string DefaultRoot() =>
        Environment.GetEnvironmentVariable("SPEEDSEAT_FLIGHTSIM_DIR")
        ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "SpeedSeatFlight");

    // Releases download from their own release, so exe and simulator always match. Development
    // builds have no release and take the latest one.
    private static string DefaultPackageUrl(FlightSimPackage? package)
    {
        var version = Assembly.GetExecutingAssembly().GetName().Version;
        var file = package?.File ?? "";
        return version == null || version <= new Version(0, 0, 0, 1)
            ? $"{ReleaseBaseUrl}/latest/download/{file}"
            : $"{ReleaseBaseUrl}/download/{version}/{file}";
    }

    private static FlightSimPackage? LoadEmbeddedPackage()
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("speedseat.flightsim_package.json");
        return stream == null ? null : JsonSerializer.Deserialize<FlightSimPackage>(stream);
    }

    private async Task PushProgress(string newState, string newMessage, long done, long total)
    {
        var newPercent = total > 0 ? (int)(done * 100 / total) : 100;
        if (newPercent == percent && newState == state)
            return;
        lock (statusLock)
            (state, message, percent) = (newState, newMessage, newPercent);
        await hub.Clients.All.SendAsync("flightSimState", GetStatus());
    }

    private async Task PushState(string newState, string newMessage, int? newPercent = null)
    {
        lock (statusLock)
            (state, message, percent) = (newState, newMessage, newPercent);
        if (newMessage != "")
            logger.Log($"Flight simulator: {newMessage}");
        await hub.Clients.All.SendAsync("flightSimState", GetStatus());
    }
}

// An error whose message is meant for the user as it is.
public class FlightSimException : Exception
{
    public FlightSimException(string message) : base(message) { }
}
