# Makes a finished flight simulator zip available to the release workflow:
# checks it, uploads it to the draft release "flightsim-package" (invisible to users) and
# writes backend/flightsim_package.json. Commit that file; the next push to main then
# attaches the zip to its release. Needs the GitHub CLI (gh), signed in with write access.
#
#   tools/upload-flightsim.ps1 -Zip D:\SpeedSeatFlight-win64.zip -Version 2026-12-25
param(
    [Parameter(Mandatory)] [string] $Zip,
    [Parameter(Mandatory)] [string] $Version,
    [switch] $NoUpload
)
$ErrorActionPreference = 'Stop'
$repo = 'ZanyCode/SpeedSeat'
$name = 'SpeedSeatFlight-win64.zip'
$file = Get-Item $Zip
if ($file.Name -ne $name) { throw "The file must be called $name." }
if ($file.Length -ge 2GB) { throw 'GitHub accepts at most 2 GB per release file.' }

# Without these the game does not start on a PC without Visual C++ runtimes, or licences are missing.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead($file.FullName)
try {
    $entries = @($archive.Entries | ForEach-Object { $_.FullName.Replace('\', '/') })
    $unpacked = ($archive.Entries | Measure-Object Length -Sum).Sum
} finally { $archive.Dispose() }
$bin = 'SpeedSeatFlight/Binaries/Win64'
$required = @("$bin/SpeedSeatFlight-Win64-Shipping.exe", "$bin/msvcp140.dll", "$bin/msvcp140_1.dll",
    "$bin/vcruntime140.dll", "$bin/vcruntime140_1.dll", 'CREDITS.md', 'NOTICES.txt')
$missing = @($required | Where-Object { $entries -notcontains $_ })
if ($missing) { throw "Missing in the zip: $($missing -join ', ')" }
if ($entries -like '*.pdb') { throw 'The zip contains debug symbols (.pdb).' }

$package = [ordered]@{
    version      = $Version
    file         = $name
    size         = $file.Length
    unpackedSize = [long]$unpacked
    sha256       = (Get-FileHash $file.FullName -Algorithm SHA256).Hash.ToLower()
}
if (-not $NoUpload) {
    $drafts = gh release list --repo $repo --limit 100 --json tagName --jq '.[].tagName'
    if ($LASTEXITCODE) { throw 'gh release list failed.' }
    if ($drafts -notcontains 'flightsim-package') {
        gh release create flightsim-package --repo $repo --draft --title 'Flight simulator package (for the release workflow, do not publish)' --notes 'Uploaded by tools/upload-flightsim.ps1.'
        if ($LASTEXITCODE) { throw 'Creating the draft release failed.' }
    }
    gh release upload flightsim-package $file.FullName --repo $repo --clobber
    if ($LASTEXITCODE) { throw 'Upload failed.' }
}
$json = ($package | ConvertTo-Json) + "`n"
[IO.File]::WriteAllText((Join-Path $PSScriptRoot '..\backend\flightsim_package.json'), $json.Replace("`r`n", "`n"))
$json
