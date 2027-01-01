using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;

// Makes the files of a flight simulator version (see FlightSimParts.cs) out of the folder that
// Unreal packaged. Used by tools/flightsim-packer and the tests, not by the running backend.
public static class FlightSimPacker
{
    private const string Bin = "SpeedSeatFlight/Binaries/Win64";
    // Without these the game does not start on a PC without Visual C++ runtimes, or licences are missing.
    private static readonly string[] Required =
    {
        $"{Bin}/SpeedSeatFlight-Win64-Shipping.exe", $"{Bin}/msvcp140.dll", $"{Bin}/msvcp140_1.dll",
        $"{Bin}/vcruntime140.dll", $"{Bin}/vcruntime140_1.dll", "CREDITS.md", "NOTICES.txt"
    };

    public const long DefaultPartSize = 500_000_000; // GitHub accepts at most 2 GB per release file

    // Writes the index and the new parts into outDir. Pieces that the previous version already has
    // stay in its parts; only parts of which less than half is still used are replaced.
    public static FlightSimPackage Pack(string gameDir, string version, string outDir,
        FlightSimPackage? previous = null, FlightSimIndex? previousIndex = null,
        long partSize = DefaultPartSize, Action<string>? log = null)
    {
        var files = GameFiles(gameDir);
        var missing = Required.Except(files).ToList();
        if (missing.Count > 0)
            throw new InvalidOperationException($"Missing in {gameDir}: {string.Join(", ", missing)}");

        var index = new FlightSimIndex();
        var pieceIds = new Dictionary<string, int>();
        var sources = new List<(string File, long Offset)>();
        foreach (var file in files)
        {
            var entry = new FlightSimIndexFile { Path = file };
            var path = Path.Combine(gameDir, file);
            using var stream = File.OpenRead(path);
            foreach (var (offset, data) in FlightSimPieces.Split(stream))
            {
                var hash = FlightSimPieces.Hash(data.Span);
                if (!pieceIds.TryGetValue(hash, out var id))
                {
                    pieceIds[hash] = id = index.Pieces.Count;
                    index.Pieces.Add(new FlightSimPiece { Sha256 = hash, Size = data.Length, Part = -1 });
                    sources.Add((path, offset));
                }
                entry.Pieces.Add(id);
            }
            index.Files.Add(entry);
        }

        var package = new FlightSimPackage
        {
            Version = version,
            UnpackedSize = index.Files.Sum(f => f.Pieces.Sum(p => (long)index.Pieces[p].Size))
        };
        ReusePreviousParts(package, index, pieceIds, previous, previousIndex);
        var reused = package.Parts.Count;

        Directory.CreateDirectory(outDir);
        WriteNewParts(package, index, sources, outDir, partSize);

        package.Size = index.Pieces.Sum(p => (long)p.Stored);
        var json = JsonSerializer.SerializeToUtf8Bytes(index);
        package.Index = Describe("index", ".json", json.Length, FlightSimPieces.Hash(json));
        File.WriteAllBytes(Path.Combine(outDir, package.Index.File), json);

        log?.Invoke($"{files.Count} files, {index.Pieces.Count} pieces, {package.UnpackedSize / 1_000_000} MB; first installation downloads {package.Size / 1_000_000} MB");
        log?.Invoke($"{reused} parts stay, {package.Parts.Count - reused} new parts with {package.Parts.Skip(reused).Sum(p => p.Size) / 1_000_000} MB");
        return package;
    }

    // Everything Unreal packaged, without debug symbols and what a run of the game left behind.
    private static List<string> GameFiles(string gameDir) =>
        Directory.GetFiles(gameDir, "*", SearchOption.AllDirectories)
            .Select(f => Path.GetRelativePath(gameDir, f).Replace('\\', '/'))
            .Where(f => !f.EndsWith(".pdb", StringComparison.OrdinalIgnoreCase)
                && !Path.GetFileName(f).StartsWith("Manifest_")
                && !f.StartsWith("SpeedSeatFlight/Saved/"))
            .OrderBy(f => f, StringComparer.Ordinal)
            .ToList();

    private static void ReusePreviousParts(FlightSimPackage package, FlightSimIndex index, Dictionary<string, int> pieceIds,
        FlightSimPackage? previous, FlightSimIndex? previousIndex)
    {
        if (previous == null || previousIndex == null)
            return;
        foreach (var part in previousIndex.Pieces.Where(p => pieceIds.ContainsKey(p.Sha256)).GroupBy(p => p.Part).OrderBy(g => g.Key))
        {
            var description = previous.Parts.Single(p => p.File == previousIndex.Parts[part.Key]);
            if (part.Sum(p => (long)p.Stored) * 2 < description.Size)
                continue;
            foreach (var old in part)
            {
                var piece = index.Pieces[pieceIds[old.Sha256]];
                (piece.Part, piece.Offset, piece.Stored) = (index.Parts.Count, old.Offset, old.Stored);
            }
            index.Parts.Add(description.File);
            package.Parts.Add(description);
        }
    }

    private static void WriteNewParts(FlightSimPackage package, FlightSimIndex index, List<(string File, long Offset)> sources, string outDir, long partSize)
    {
        var temp = Path.Combine(outDir, "new.part");
        FileStream? output = null;

        void Finish()
        {
            if (output == null)
                return;
            output.Position = 0;
            using var sha = SHA256.Create();
            var hash = Convert.ToHexString(sha.ComputeHash(output)).ToLowerInvariant();
            var part = Describe("part", ".bin", output.Length, hash);
            output.Dispose();
            output = null;
            File.Move(temp, Path.Combine(outDir, part.File), overwrite: true);
            package.Parts.Add(part);
            index.Parts.Add(part.File);
        }

        var news = Enumerable.Range(0, index.Pieces.Count).Where(i => index.Pieces[i].Part < 0);
        foreach (var batch in news.Chunk(64))
        {
            var stored = batch.AsParallel().AsOrdered().Select(i => Compress(Read(sources[i], index.Pieces[i].Size))).ToList();
            foreach (var (i, data) in batch.Zip(stored))
            {
                if (output != null && output.Length + data.Length > partSize)
                    Finish();
                output ??= new FileStream(temp, FileMode.Create, FileAccess.ReadWrite);
                var piece = index.Pieces[i];
                (piece.Part, piece.Offset, piece.Stored) = (index.Parts.Count, output.Length, data.Length);
                output.Write(data);
            }
        }
        Finish();
    }

    // The name contains the hash, so parts of all versions can lie in the same release.
    private static FlightSimPackageFile Describe(string kind, string extension, long size, string sha256) =>
        new() { File = $"SpeedSeatFlight-{kind}-{sha256[..12]}{extension}", Size = size, Sha256 = sha256 };

    private static byte[] Read((string File, long Offset) source, int size)
    {
        using var stream = File.OpenRead(source.File);
        stream.Position = source.Offset;
        return new BinaryReader(stream).ReadBytes(size);
    }

    // Most of the game is already compressed by Unreal; those pieces stay as they are.
    private static byte[] Compress(byte[] data)
    {
        var buffer = new byte[data.Length];
        return BrotliEncoder.TryCompress(data, buffer, out var written, quality: 9, window: 22) && written < data.Length * 0.97
            ? buffer[..written]
            : data;
    }
}
