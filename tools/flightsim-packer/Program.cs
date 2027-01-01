using System.Text.Json;

// flightsim-packer <game folder> <version> <out folder> <package.json to write> [<previous package.json> <previous index>]
if (args.Length is not (4 or 6))
{
    Console.Error.WriteLine("flightsim-packer <game folder> <version> <out folder> <package.json to write> [<previous package.json> <previous index>]");
    return 2;
}

FlightSimPackage? previous = null;
FlightSimIndex? previousIndex = null;
if (args.Length == 6)
{
    previous = JsonSerializer.Deserialize<FlightSimPackage>(File.ReadAllText(args[4]));
    previousIndex = JsonSerializer.Deserialize<FlightSimIndex>(File.ReadAllText(args[5]));
}

try
{
    var package = FlightSimPacker.Pack(args[0], args[1], args[2], previous, previousIndex, log: Console.WriteLine);
    var json = JsonSerializer.Serialize(package, new JsonSerializerOptions { WriteIndented = true });
    File.WriteAllText(args[3], json.Replace("\r\n", "\n") + "\n");
    return 0;
}
catch (InvalidOperationException e)
{
    Console.Error.WriteLine(e.Message);
    return 1;
}
