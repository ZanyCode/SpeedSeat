using System.IO.Compression;
using System.Net;
using System.Security.Cryptography;
using Microsoft.AspNetCore.SignalR;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Moq;

[TestClass]
public class FlightSimServiceTest
{
    private string root = "";
    private HttpListener server = null!;
    private string url = "";
    private byte[] zip = Array.Empty<byte>();
    private readonly List<string?> requestedRanges = new();
    // Number of bytes after which the server drops the connection, per request.
    private readonly Queue<int> dropAfter = new();

    [TestInitialize]
    public void Init()
    {
        root = Path.Combine(Path.GetTempPath(), "speedseat-test-" + Guid.NewGuid());
        zip = MakeZip("version 1");
        var port = Random.Shared.Next(20000, 40000);
        url = $"http://localhost:{port}/sim.zip";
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
        var sut = Service(Package());
        Assert.IsFalse(sut.GetStatus().Installed);
        Assert.IsTrue(sut.GetStatus().Available);

        await sut.EnsureInstalled();

        Assert.IsTrue(sut.GetStatus().Installed);
        Assert.AreEqual("version 1", InstalledContent());
        Assert.AreEqual(0, Directory.GetFiles(root, "*.part").Length);
    }

    [TestMethod]
    public async Task DoesNotDownloadAgainWhenUpToDate()
    {
        await Service(Package()).EnsureInstalled();
        await Service(Package()).EnsureInstalled();
        Assert.AreEqual(1, requestedRanges.Count);
    }

    [TestMethod]
    public async Task ResumesAnInterruptedDownload()
    {
        dropAfter.Enqueue(1000);
        await Service(Package()).EnsureInstalled();
        Assert.AreEqual(2, requestedRanges.Count);
        StringAssert.StartsWith(requestedRanges[1], "bytes=");
        Assert.AreEqual("version 1", InstalledContent());
    }

    [TestMethod]
    public async Task ReplacesAnOlderVersionCompletely()
    {
        await Service(Package()).EnsureInstalled();
        File.WriteAllText(Path.Combine(root, "app", "stale.txt"), "old");
        zip = MakeZip("version 2");

        await Service(Package()).EnsureInstalled();

        Assert.AreEqual("version 2", InstalledContent());
        Assert.IsFalse(File.Exists(Path.Combine(root, "app", "stale.txt")));
        Assert.IsFalse(Directory.Exists(Path.Combine(root, "app.old")));
    }

    [TestMethod]
    public async Task KeepsTheInstalledVersionWhenTheUpdateIsDamaged()
    {
        await Service(Package()).EnsureInstalled();
        var wrong = Package();
        wrong.Sha256 = new string('0', 64);

        await Service(wrong).EnsureInstalled();

        Assert.AreEqual("version 1", InstalledContent());
    }

    [TestMethod]
    public async Task RejectsADamagedFirstDownload()
    {
        var wrong = Package();
        wrong.Sha256 = new string('0', 64);
        await Assert.ThrowsExceptionAsync<FlightSimException>(() => Service(wrong).EnsureInstalled());
        Assert.IsFalse(Service(wrong).GetStatus().Installed);
    }

    [TestMethod]
    public async Task RestoresTheOldVersionAfterAnInterruptedSwap()
    {
        await Service(Package()).EnsureInstalled();
        Directory.Move(Path.Combine(root, "app"), Path.Combine(root, "app.old"));

        await Service(Package()).EnsureInstalled();

        Assert.AreEqual("version 1", InstalledContent());
        Assert.AreEqual(1, requestedRanges.Count);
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
        return new FlightSimService(logger.Object, hub.Object, package, root, url);
    }

    private FlightSimPackage Package() => new()
    {
        Version = "test",
        File = "sim.zip",
        Size = zip.Length,
        UnpackedSize = 1000,
        Sha256 = Convert.ToHexString(SHA256.HashData(zip)).ToLowerInvariant()
    };

    private string InstalledContent() => File.ReadAllText(FlightSimService.FindGameExe(Path.Combine(root, "app"))!);

    private static byte[] MakeZip(string content)
    {
        using var stream = new MemoryStream();
        using (var archive = new ZipArchive(stream, ZipArchiveMode.Create, true))
        {
            using (var writer = new StreamWriter(archive.CreateEntry("SpeedSeatFlight\\Binaries\\Win64\\SpeedSeatFlight-Win64-Shipping.exe").Open()))
                writer.Write(content);
            using var filler = archive.CreateEntry("Engine/data.bin", CompressionLevel.NoCompression).Open();
            filler.Write(new byte[100_000]);
        }
        return stream.ToArray();
    }

    private async Task Serve()
    {
        while (server.IsListening)
        {
            try
            {
                var context = await server.GetContextAsync();
                var range = context.Request.Headers["Range"];
                requestedRanges.Add(range);
                var start = range == null ? 0 : int.Parse(range.Replace("bytes=", "").TrimEnd('-'));
                var length = zip.Length - start;
                context.Response.StatusCode = range == null ? 200 : 206;
                context.Response.ContentLength64 = length;
                if (dropAfter.TryDequeue(out var limit))
                {
                    await context.Response.OutputStream.WriteAsync(zip.AsMemory(start, limit));
                    await context.Response.OutputStream.FlushAsync();
                    await Task.Delay(300);
                    context.Response.Abort();
                    continue;
                }
                await context.Response.OutputStream.WriteAsync(zip.AsMemory(start, length));
                context.Response.Close();
            }
            catch (Exception)
            {
                // listener closed
            }
        }
    }
}
