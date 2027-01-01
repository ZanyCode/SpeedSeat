using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json.Serialization;

// The flight simulator is published as several part files, because GitHub accepts at most 2 GB per
// file and because an update must not download everything again.
//
// Every game file is cut into pieces of about 1 MB. The cuts depend on the content, not on the
// position, so that data which merely moved (Unreal puts nearly everything into one big file)
// gives the same pieces again. A piece is identified by its SHA-256. The part files are
// these pieces one after the other, and the index says which pieces make up which game file and
// where each one lies. Part files never change: an update adds new ones with the new pieces and
// keeps using the old ones for the rest (FlightSimPacker).

// Which simulator belongs to this backend version (flightsim_package.json, embedded at build time).
// The release workflow attaches the index and all parts to every release.
public class FlightSimPackage
{
    [JsonPropertyName("version")] public string Version { get; set; } = "";
    // What a first installation downloads.
    [JsonPropertyName("size")] public long Size { get; set; }
    [JsonPropertyName("unpackedSize")] public long UnpackedSize { get; set; }
    [JsonPropertyName("index")] public FlightSimPackageFile? Index { get; set; }
    [JsonPropertyName("parts")] public List<FlightSimPackageFile> Parts { get; set; } = new();
}

public class FlightSimPackageFile
{
    [JsonPropertyName("file")] public string File { get; set; } = "";
    [JsonPropertyName("size")] public long Size { get; set; }
    [JsonPropertyName("sha256")] public string Sha256 { get; set; } = "";
}

public class FlightSimIndex
{
    [JsonPropertyName("parts")] public List<string> Parts { get; set; } = new();
    [JsonPropertyName("pieces")] public List<FlightSimPiece> Pieces { get; set; } = new();
    [JsonPropertyName("files")] public List<FlightSimIndexFile> Files { get; set; } = new();
}

public class FlightSimIndexFile
{
    [JsonPropertyName("path")] public string Path { get; set; } = "";
    // Positions in FlightSimIndex.Pieces.
    [JsonPropertyName("pieces")] public List<int> Pieces { get; set; } = new();
}

public class FlightSimPiece
{
    [JsonPropertyName("sha256")] public string Sha256 { get; set; } = "";
    [JsonPropertyName("size")] public int Size { get; set; }
    // Position in FlightSimIndex.Parts, and where in that part the piece lies.
    [JsonPropertyName("part")] public int Part { get; set; }
    [JsonPropertyName("offset")] public long Offset { get; set; }
    // Smaller than Size: compressed with Brotli.
    [JsonPropertyName("stored")] public int Stored { get; set; }

    // Returns the content of the piece, or null if the data is not this piece.
    public byte[]? Unpack(byte[] stored)
    {
        var data = stored;
        if (Stored < Size)
        {
            data = new byte[Size];
            if (!BrotliDecoder.TryDecompress(stored, data, out var written) || written != Size)
                return null;
        }
        return FlightSimPieces.Hash(data) == Sha256 ? data : null;
    }
}

public static class FlightSimPieces
{
    // Changing any of these moves all cuts: every player downloads the whole game once more.
    private const int MinSize = 256 * 1024;
    private const int MaxSize = 4 * 1024 * 1024;
    private const int AverageBits = 20;
    private const ulong CutMask = ((1UL << AverageBits) - 1) << (64 - AverageBits);
    private static readonly ulong[] Gear = MakeGear();

    public static string Hash(ReadOnlySpan<byte> data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();

    // Cuts a file into pieces. The memory is only valid until the next piece is requested.
    public static IEnumerable<(long Offset, ReadOnlyMemory<byte> Data)> Split(Stream stream)
    {
        var buffer = new byte[4 * MaxSize];
        int start = 0, end = 0;
        long offset = 0;
        while (true)
        {
            if (end - start < MaxSize)
            {
                Buffer.BlockCopy(buffer, start, buffer, 0, end - start);
                (start, end) = (0, end - start);
                int read;
                while (end < buffer.Length && (read = stream.Read(buffer, end, buffer.Length - end)) > 0)
                    end += read;
                if (end == 0)
                    yield break;
            }

            var length = NextCut(buffer.AsSpan(start, Math.Min(MaxSize, end - start)));
            yield return (offset, buffer.AsMemory(start, length));
            start += length;
            offset += length;
        }
    }

    // A cut is made where a hash of the last 64 bytes has a certain value.
    private static int NextCut(ReadOnlySpan<byte> data)
    {
        var hash = 0UL;
        for (var i = MinSize - 64; i < data.Length; i++)
        {
            hash = (hash << 1) + Gear[data[i]];
            if (i >= MinSize && (hash & CutMask) == 0)
                return i + 1;
        }
        return data.Length;
    }

    // 256 fixed random numbers (SplitMix64).
    private static ulong[] MakeGear()
    {
        var gear = new ulong[256];
        var state = 1UL;
        for (var i = 0; i < gear.Length; i++)
        {
            state += 0x9e3779b97f4a7c15;
            var z = state;
            z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9;
            z = (z ^ (z >> 27)) * 0x94d049bb133111eb;
            gear[i] = z ^ (z >> 31);
        }
        return gear;
    }
}
