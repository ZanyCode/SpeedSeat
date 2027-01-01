using System.Net;
using System.Text.Json;
using Microsoft.AspNetCore.SignalR;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Moq;

[TestClass]
public class FlightSimServiceTest
{
    private string root = "";
    private HttpListener server = null!;
    private string url = "";
    private string Game => Path.Combine(root, "game");
    private string Published => Path.Combine(root, "published");
    private string App => Path.Combine(root, "install", "app");
    private FlightSimPackage package = null!;
    private byte[] data = Array.Empty<byte>();
    private readonly List<string> requests = new();
    private long sentBytes;
    // The server sends wrong data or ignores the range header.
    private bool damaged, ignoreRange;
    // Number of bytes after which the server drops the connection, per request.
    private readonly Queue<int> dropAfter = new();

    [TestInitialize]
    public void Init()
    {
        root = Path.Combine(Path.GetTempPath(), "speedseat-test-" + Guid.NewGuid());
        data = new byte[20_000_000];
        new Random(1).NextBytes(data);
        package = Publish("version 1", data);
        var port = Random.Shared.Next(20000, 40000);
        url = $"http://localhost:{port}/";
        server = new HttpListener();
        server.Prefixes.Add($"http://localhost:{port}/");
        server.Start();
        _ = Task.Run(Serve);
    }

    [TestCleanup]
    public void Cleanup()
    {
        server.Close();
        if (Directory.Exists(root))
            Directory.Delete(root, true);
    }

    [TestMethod]
    public async Task InstallsTheSimulator()
    {
        var sut = Service(package);
        Assert.IsFalse(sut.GetStatus().Installed);
        Assert.IsTrue(sut.GetStatus().Available);

        await sut.EnsureInstalled();

        Assert.IsTrue(sut.GetStatus().Installed);
        AssertInstalled("version 1", data);
        Assert.AreEqual(0, Directory.GetFiles(Path.Combine(root, "install"), "*.part").Length);
    }

    [TestMethod]
    public async Task InstallsFromSeveralParts()
    {
        package = Publish("version 1", data, partSize: 6_000_000);
        Assert.IsTrue(package.Parts.Count > 2);
        await Service(package).EnsureInstalled();
        AssertInstalled("version 1", data);
    }

    [TestMethod]
    public async Task DoesNotDownloadAgainWhenUpToDate()
    {
        await Service(package).EnsureInstalled();
        var count = requests.Count;
        await Service(package).EnsureInstalled();
        Assert.AreEqual(count, requests.Count);
    }

    [TestMethod]
    public async Task ResumesAnInterruptedDownload()
    {
        dropAfter.Enqueue(int.MaxValue); // index
        dropAfter.Enqueue(10_000_000);
        await Service(package).EnsureInstalled();
        Assert.AreEqual(3, requests.Count);
        Assert.IsTrue(sentBytes < 26_000_000, $"{sentBytes} bytes sent");
        AssertInstalled("version 1", data);
    }

    [TestMethod]
    public async Task ContinuesTheDownloadAfterARestart()
    {
        dropAfter.Enqueue(int.MaxValue); // index
        dropAfter.Enqueue(10_000_000);
        for (var i = 0; i < 5; i++)
            dropAfter.Enqueue(0);
        await Assert.ThrowsExceptionAsync<FlightSimException>(() => Service(package).EnsureInstalled());
        // The PC was switched off in the middle of writing a piece.
        await using (var part = File.Open(Directory.GetFiles(Path.Combine(root, "install"), "*.part").Single(), FileMode.Append))
            part.Write(new byte[5_000_000]);
        sentBytes = 0;

        await Service(package).EnsureInstalled();

        Assert.IsTrue(sentBytes < 16_000_000, $"{sentBytes} bytes sent");
        AssertInstalled("version 1", data);
    }

    [TestMethod]
    public async Task AnUpdateDownloadsOnlyWhatChanged()
    {
        await Service(package).EnsureInstalled();
        File.WriteAllText(Path.Combine(App, "stale.txt"), "old");
        // Something is inserted near the start, so everything after it moves.
        var changed = data[..3_000_000].Concat(new byte[12345]).Concat(data[3_000_000..]).ToArray();
        var first = package;
        package = Publish("version 2", changed, first);
        Assert.AreEqual(first.Parts.Single().Sha256, package.Parts[0].Sha256);
        Assert.IsTrue(package.Parts.Skip(1).Sum(p => p.Size) < 9_000_000);
        sentBytes = 0;

        await Service(package).EnsureInstalled();

        Assert.IsTrue(sentBytes < 9_000_000, $"{sentBytes} bytes sent");
        AssertInstalled("version 2", changed);
        Assert.IsFalse(File.Exists(Path.Combine(App, "stale.txt")));
        Assert.IsFalse(Directory.Exists(App + ".old"));
    }

    [TestMethod]
    public async Task AFirstInstallationOfAnUpdatedVersionSkipsOutdatedPieces()
    {
        var changed = (byte[])data.Clone();
        Array.Clear(changed, 5_000_000, 4_000_000);
        package = Publish("version 2", changed, package);
        Assert.AreEqual(2, package.Parts.Count);

        await Service(package).EnsureInstalled();

        AssertInstalled("version 2", changed);
        Assert.IsTrue(sentBytes < 17_000_000, $"{sentBytes} bytes sent");
    }

    [TestMethod]
    public void PartsThatAreMostlyOutdatedAreReplaced()
    {
        var changed = (byte[])data.Clone();
        Array.Clear(changed, 3_000_000, 15_000_000);
        var second = Publish("version 2", changed, package);
        Assert.AreNotEqual(package.Parts.Single().File, second.Parts.Single().File);
    }

    [TestMethod]
    public async Task UpdatesAVersionThatWasInstalledFromAZip()
    {
        await Service(package).EnsureInstalled();
        File.WriteAllText(Path.Combine(root, "install", "installed.json"), "{\"version\":\"old\",\"sha256\":\"1234\"}");
        sentBytes = 0;

        await Service(package).EnsureInstalled();

        Assert.AreEqual(package.Index!.Size, sentBytes);
        AssertInstalled("version 1", data);
    }

    [TestMethod]
    public async Task WorksWithAServerThatIgnoresRanges()
    {
        ignoreRange = true;
        package = Publish("version 1", data, partSize: 6_000_000);
        await Service(package).EnsureInstalled();
        AssertInstalled("version 1", data);
    }

    [TestMethod]
    public async Task KeepsTheInstalledVersionWhenTheUpdateIsDamaged()
    {
        await Service(package).EnsureInstalled();
        package = Publish("version 2", data.Reverse().ToArray());
        damaged = true;

        await Service(package).EnsureInstalled();

        AssertInstalled("version 1", data);
    }

    [TestMethod]
    public async Task RejectsADamagedFirstDownload()
    {
        damaged = true;
        await Assert.ThrowsExceptionAsync<FlightSimException>(() => Service(package).EnsureInstalled());
        Assert.IsFalse(Service(package).GetStatus().Installed);
    }

    [TestMethod]
    public async Task RestoresTheOldVersionAfterAnInterruptedSwap()
    {
        await Service(package).EnsureInstalled();
        var count = requests.Count;
        Directory.Move(App, App + ".old");

        await Service(package).EnsureInstalled();

        AssertInstalled("version 1", data);
        Assert.AreEqual(count, requests.Count);
    }

    [TestMethod]
    public void ButtonIsHiddenWithoutPackage()
    {
        Assert.IsFalse(Service(null).GetStatus().Available);
    }

    [TestMethod]
    [DataRow(8_000L, 0x66u, true, true)]   // RTX 3050
    [DataRow(8_000L, 0x66u, false, true)]  // GTX 1070
    [DataRow(4_000L, 0x66u, false, false)] // GTX 965M
    [DataRow(500L, 0x67u, true, false)]    // integrated graphics
    [DataRow(8_000L, 0x65u, false, false)] // outdated driver
    public void ChoosesTheRenderer(long megabytes, uint shaderModel, bool meshShaders, bool directX12)
    {
        var gpu = new GraphicsCapabilities { VideoMemory = megabytes * 1_000_000, ShaderModel = shaderModel, MeshShaders = meshShaders };
        Assert.AreEqual(directX12, gpu.RecommendsDirectX12);
    }

    [TestMethod]
    public void DetectsTheGraphicsCard()
    {
        Console.WriteLine(GraphicsCapabilities.Detect());
    }

    private FlightSimService Service(FlightSimPackage? package)
    {
        var logger = new Mock<IFrontendLogger>();
        logger.Setup(x => x.Log(It.IsAny<string>())).Callback<string>(Console.WriteLine);
        var clients = new Mock<IHubClients>();
        clients.SetupGet(x => x.All).Returns(new Mock<IClientProxy>().Object);
        var hub = new Mock<IHubContext<InfoHub>>();
        hub.SetupGet(x => x.Clients).Returns(clients.Object);
        return new FlightSimService(logger.Object, hub.Object, package, Path.Combine(root, "install"), url) { RetryDelay = TimeSpan.FromMilliseconds(10) };
    }

    private void AssertInstalled(string exe, byte[] content)
    {
        Assert.AreEqual(exe, File.ReadAllText(FlightSimService.FindGameExe(App)!));
        Assert.IsTrue(content.AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(App, "SpeedSeatFlight", "Content", "game.ucas"))));
        Assert.AreEqual(0, new FileInfo(Path.Combine(App, "empty.txt")).Length);
        Assert.IsFalse(File.Exists(Path.Combine(App, "game.pdb")));
    }

    private FlightSimPackage Publish(string exe, byte[] content, FlightSimPackage? previous = null, long partSize = FlightSimPacker.DefaultPartSize)
    {
        var bin = Path.Combine(Game, "SpeedSeatFlight", "Binaries", "Win64");
        Directory.CreateDirectory(bin);
        Directory.CreateDirectory(Path.Combine(Game, "SpeedSeatFlight", "Content"));
        File.WriteAllText(Path.Combine(bin, "SpeedSeatFlight-Win64-Shipping.exe"), exe);
        foreach (var file in new[] { "msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll" })
            File.WriteAllText(Path.Combine(bin, file), file);
        foreach (var file in new[] { "CREDITS.md", "NOTICES.txt", "game.pdb" })
            File.WriteAllText(Path.Combine(Game, file), file);
        File.WriteAllText(Path.Combine(Game, "empty.txt"), "");
        File.WriteAllBytes(Path.Combine(Game, "SpeedSeatFlight", "Content", "game.ucas"), content);

        var previousIndex = previous == null ? null
            : JsonSerializer.Deserialize<FlightSimIndex>(File.ReadAllText(Path.Combine(Published, previous.Index!.File)));
        return FlightSimPacker.Pack(Game, exe, Published, previous, previousIndex, partSize);
    }

    private async Task Serve()
    {
        while (server.IsListening)
        {
            try
            {
                var context = await server.GetContextAsync();
                var content = File.ReadAllBytes(Path.Combine(Published, context.Request.Url!.AbsolutePath.TrimStart('/')));
                if (damaged && context.Request.Url.AbsolutePath.EndsWith(".bin"))
                    Array.Clear(content);
                var range = ignoreRange ? null : context.Request.Headers["Range"];
                requests.Add(context.Request.Url.AbsolutePath);
                var limits = range?.Replace("bytes=", "").Split('-').Select(int.Parse).ToArray() ?? new[] { 0, content.Length - 1 };
                var length = limits[1] + 1 - limits[0];
                context.Response.StatusCode = range == null ? 200 : 206;
                context.Response.ContentLength64 = length;
                if (dropAfter.TryDequeue(out var limit) && limit < length)
                {
                    await context.Response.OutputStream.WriteAsync(content.AsMemory(limits[0], limit));
                    await context.Response.OutputStream.FlushAsync();
                    sentBytes += limit;
                    await Task.Delay(300);
                    context.Response.Abort();
                    continue;
                }
                sentBytes += length;
                await context.Response.OutputStream.WriteAsync(content.AsMemory(limits[0], length));
                context.Response.Close();
            }
            catch (Exception)
            {
                // listener closed, or the client has enough
            }
        }
    }
}
