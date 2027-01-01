using System.Diagnostics;
using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Reflection;
using System.Text.Json;
using Microsoft.AspNetCore.SignalR;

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
// The simulator is attached to the same GitHub release as this exe, in several parts that consist
// of small pieces (FlightSimParts.cs). Only pieces that the installed version does not contain are
// downloaded. It is installed per user (no admin rights) into
// %LOCALAPPDATA%\Programs\SpeedSeatFlight. The player's settings live elsewhere
// (%LOCALAPPDATA%\SpeedSeatFlight\Saved) and are never touched.
// An interrupted download is resumed; a new version is put together completely before it replaces
// the old one, so there is always either the old or the new version, never half of one.
public class FlightSimService
{
    private const string ReleaseBaseUrl = "https://github.com/ZanyCode/SpeedSeat/releases";
    private const string GameExe = "SpeedSeatFlight-Win64-Shipping.exe";
    private const int MaxDownloadAttemptsWithoutProgress = 5;
    // Unneeded data between two needed pieces is downloaded along if it is smaller than this:
    // faster than a request of its own.
    private const long MaxGap = 2_000_000;
    // Exits with an error this soon after the start are taken as "DirectX 12 does not work here".
    private static readonly TimeSpan StartupCrashWindow = TimeSpan.FromSeconds(60);

    private readonly IFrontendLogger logger;
    private readonly IHubContext<InfoHub> hub;
    private readonly FlightSimPackage? package;
    private readonly string root;
    private readonly string baseUrl;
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
    internal FlightSimService(IFrontendLogger logger, IHubContext<InfoHub> hub, FlightSimPackage? package, string root, string? baseUrl)
    {
        this.logger = logger;
        this.hub = hub;
        this.package = package;
        this.root = root;
        this.baseUrl = (baseUrl
            ?? Environment.GetEnvironmentVariable("SPEEDSEAT_FLIGHTSIM_URL")
            ?? DefaultBaseUrl()).TrimEnd('/');
    }

    internal TimeSpan RetryDelay { get; set; } = TimeSpan.FromSeconds(2);

    private string AppDir => Path.Combine(root, "app");
    private string OldDir => Path.Combine(root, "app.old");
    private string NewDir => Path.Combine(root, "app.new");
    private string MarkerFile => Path.Combine(root, "installed.json");
    private string DirectX11Marker => Path.Combine(root, "use-dx11");
    private string PartFile => Path.Combine(root, $"{package!.Index!.Sha256}.part");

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

        if (installed && InstalledSha256() == package.Index!.Sha256)
            return;

        try
        {
            Directory.CreateDirectory(root);
            // Leftovers of other versions are of no use any more.
            foreach (var file in Directory.GetFiles(root, "*.part").Where(f => f != PartFile))
                File.Delete(file);

            await PushState("downloading", "Downloading the flight simulator...", 0);
            using var http = new HttpClient();
            http.Timeout = TimeSpan.FromSeconds(60); // until the headers arrive; the body has its own timeout
            http.DefaultRequestHeaders.UserAgent.ParseAdd("SpeedSeat-FlightSim");

            var index = await DownloadIndex(http);
            var installedPieces = await FindInstalledPieces(index);
            // In this order they lie in the part file.
            var missing = index.Pieces.Where(p => !installedPieces.ContainsKey(p.Sha256)).OrderBy(p => p.Part).ThenBy(p => p.Offset).ToList();
            CheckFreeSpace(missing);
            await Download(http, index, missing);
            await Install(index, installedPieces, missing);
        }
        catch (Exception e) when (installed && FindGameExe(AppDir) != null)
        {
            // No internet, disk full, ...: the version that is already there still works.
            logger.Log($"Flight simulator: update failed, starting the installed version instead: {e.Message}");
        }
    }

    private void CheckFreeSpace(List<FlightSimPiece> missing)
    {
        var alreadyDownloaded = File.Exists(PartFile) ? new FileInfo(PartFile).Length : 0;
        var needed = Math.Max(0, missing.Sum(p => (long)p.Stored) - alreadyDownloaded) + package!.UnpackedSize + 200_000_000;
        var free = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(root))!).AvailableFreeSpace;
        if (free < needed)
            throw new FlightSimException($"Not enough disk space for the flight simulator: {Gigabytes(needed)} GB needed, {Gigabytes(free)} GB free.");
    }

    private async Task<FlightSimIndex> DownloadIndex(HttpClient http)
    {
        byte[]? json = null;
        await Retry(async () =>
        {
            var data = await http.GetByteArrayAsync($"{baseUrl}/{package!.Index!.File}");
            if (FlightSimPieces.Hash(data) != package.Index.Sha256)
                throw new IOException("The list of files is damaged.");
            json = data;
        }, () => 0);
        return JsonSerializer.Deserialize<FlightSimIndex>(json!)!;
    }

    // Cuts the installed version into pieces again and returns where those lie that the new version
    // needs. This works with every installed version and never trusts a file that was changed.
    private async Task<Dictionary<string, (string File, long Offset)>> FindInstalledPieces(FlightSimIndex index)
    {
        var found = new Dictionary<string, (string, long)>();
        if (!Directory.Exists(AppDir))
            return found;

        var needed = index.Pieces.Select(p => p.Sha256).ToHashSet();
        var files = new DirectoryInfo(AppDir).GetFiles("*", SearchOption.AllDirectories);
        var total = files.Sum(f => f.Length);
        long done = 0;
        foreach (var file in files)
        {
            try
            {
                using var stream = file.OpenRead();
                foreach (var (offset, data) in FlightSimPieces.Split(stream))
                {
                    var hash = FlightSimPieces.Hash(data.Span);
                    if (needed.Contains(hash))
                        found.TryAdd(hash, (file.FullName, offset));
                    done += data.Length;
                    await PushProgress("downloading", "Checking what is new in the flight simulator...", done, total);
                }
            }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException)
            {
                logger.Log($"Flight simulator: {file.Name} can't be read and is downloaded again: {e.Message}");
            }
        }
        return found;
    }

    private async Task Download(HttpClient http, FlightSimIndex index, List<FlightSimPiece> missing)
    {
        var total = missing.Sum(p => (long)p.Stored);
        await using var file = new FileStream(PartFile, FileMode.OpenOrCreate, FileAccess.ReadWrite);
        var remaining = new Queue<FlightSimPiece>(missing);
        await SkipDownloaded(file, remaining);
        logger.Log($"Flight simulator: {total / 1_000_000} MB are new, {file.Length / 1_000_000} MB of them already downloaded.");

        await Retry(async () =>
        {
            while (remaining.Count > 0)
                await DownloadRun(http, index, remaining, file, total);
        }, () => file.Length);
    }

    // Continues an interrupted download: removes the pieces from the queue that are already in the
    // file, and everything from the file after the last complete one.
    private static async Task SkipDownloaded(FileStream file, Queue<FlightSimPiece> remaining)
    {
        long good = 0;
        while (remaining.TryPeek(out var piece) && good + piece.Stored <= file.Length)
        {
            if (piece.Unpack(await ReadPiece(file, good, piece.Stored)) == null)
                break;
            good += piece.Stored;
            remaining.Dequeue();
        }
        file.SetLength(good);
        file.Position = good;
    }

    // Downloads the next pieces that lie close together in one part, with a single request.
    private async Task DownloadRun(HttpClient http, FlightSimIndex index, Queue<FlightSimPiece> remaining, FileStream file, long total)
    {
        var first = remaining.Peek();
        var count = 0;
        var end = first.Offset;
        foreach (var piece in remaining.TakeWhile(p => p.Part == first.Part && p.Offset - end <= MaxGap))
        {
            end = piece.Offset + piece.Stored;
            count++;
        }

        using var request = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/{index.Parts[first.Part]}");
        request.Headers.Range = new RangeHeaderValue(first.Offset, end - 1);
        using var response = await http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead);
        response.EnsureSuccessStatusCode();
        await using var body = await response.Content.ReadAsStreamAsync();
        // A server that ignores the range sends the whole part.
        var position = response.StatusCode == HttpStatusCode.PartialContent ? first.Offset : 0;

        for (; count > 0; count--)
        {
            var piece = remaining.Peek();
            while (position < piece.Offset)
            {
                var gap = new byte[Math.Min(piece.Offset - position, 1 << 20)];
                await ReadFully(body, gap);
                position += gap.Length;
            }

            var stored = new byte[piece.Stored];
            await ReadFully(body, stored);
            position += stored.Length;
            if (piece.Unpack(stored) == null)
                throw new IOException("A piece arrived damaged.");
            var before = file.Length;
            try
            {
                await file.WriteAsync(stored);
                await file.FlushAsync();
            }
            catch
            {
                // Only complete pieces may stay, the next attempt appends.
                file.SetLength(before);
                file.Position = before;
                throw;
            }
            remaining.Dequeue();
            await PushProgress("downloading", $"Downloading the flight simulator ({file.Length / 1_000_000} of {total / 1_000_000} MB)", file.Length, total);
        }
    }

    private static async Task ReadFully(Stream stream, byte[] buffer)
    {
        var done = 0;
        while (done < buffer.Length)
        {
            using var stalled = new CancellationTokenSource(TimeSpan.FromSeconds(30));
            var read = await stream.ReadAsync(buffer.AsMemory(done), stalled.Token);
            if (read == 0)
                throw new IOException("The connection was closed early.");
            done += read;
        }
    }

    private static async Task<byte[]> ReadPiece(FileStream file, long offset, int size)
    {
        var data = new byte[size];
        file.Position = offset;
        await ReadFully(file, data);
        return data;
    }

    // Repeats a download until it succeeds or several attempts in a row got nothing further.
    private async Task Retry(Func<Task> download, Func<long> progress)
    {
        var failures = 0;
        while (true)
        {
            var before = progress();
            try
            {
                await download();
                return;
            }
            catch (Exception e) when (e is HttpRequestException or IOException or OperationCanceledException)
            {
                if (IsDiskFull(e))
                    throw new FlightSimException("The disk is full. Free some space and press the button again, the download continues where it stopped.");

                failures = progress() > before ? 0 : failures + 1;
                logger.Log($"Flight simulator: download interrupted at {progress() / 1_000_000} MB: {e.Message}");
                if (e is HttpRequestException { StatusCode: HttpStatusCode.NotFound } || failures >= MaxDownloadAttemptsWithoutProgress)
                    throw new FlightSimException("Downloading the flight simulator failed. Check the internet connection and press the button again, the download continues where it stopped.");
                await Task.Delay(RetryDelay);
            }
        }
    }

    private async Task Install(FlightSimIndex index, Dictionary<string, (string File, long Offset)> installed, List<FlightSimPiece> missing)
    {
        await PushState("installing", "Installing the flight simulator...", 0);
        DeleteDirectory(NewDir);
        Directory.CreateDirectory(NewDir);

        var downloaded = new Dictionary<string, long>();
        long position = 0;
        foreach (var piece in missing)
        {
            downloaded[piece.Sha256] = position;
            position += piece.Stored;
        }

        var target = Path.GetFullPath(NewDir) + Path.DirectorySeparatorChar;
        long done = 0;
        await using (var part = File.OpenRead(PartFile))
        {
            foreach (var file in index.Files)
            {
                var path = Path.GetFullPath(Path.Combine(target, file.Path));
                if (!path.StartsWith(target, StringComparison.OrdinalIgnoreCase))
                    throw new FlightSimException("The flight simulator package contains an invalid path.");
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);

                await using var output = File.Create(path);
                FileStream? source = null;
                try
                {
                    foreach (var piece in file.Pieces.Select(i => index.Pieces[i]))
                    {
                        byte[]? data;
                        if (downloaded.TryGetValue(piece.Sha256, out var offset))
                        {
                            data = piece.Unpack(await ReadPiece(part, offset, piece.Stored));
                        }
                        else
                        {
                            var (sourceFile, sourceOffset) = installed[piece.Sha256];
                            if (source?.Name != sourceFile)
                            {
                                source?.Dispose();
                                source = File.OpenRead(sourceFile);
                            }
                            data = await ReadPiece(source, sourceOffset, piece.Size);
                            if (FlightSimPieces.Hash(data) != piece.Sha256)
                                data = null;
                        }

                        if (data == null)
                            throw new FlightSimException("A file of the flight simulator changed during the installation. Please press the button again.");
                        await output.WriteAsync(data);
                        done += data.Length;
                        await PushProgress("installing", "Installing the flight simulator...", done, package!.UnpackedSize);
                    }
                }
                finally
                {
                    source?.Dispose();
                }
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
            return JsonSerializer.Deserialize<FlightSimPackage>(File.ReadAllText(MarkerFile))?.Index?.Sha256;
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
    private static string DefaultBaseUrl()
    {
        var version = Assembly.GetExecutingAssembly().GetName().Version;
        return version == null || version <= new Version(0, 0, 0, 1)
            ? $"{ReleaseBaseUrl}/latest/download"
            : $"{ReleaseBaseUrl}/download/{version}";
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
