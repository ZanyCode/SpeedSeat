# Makes a packaged flight simulator available to the release workflow: splits it into parts
# (tools/flightsim-packer), uploads the new ones to the draft release "flightsim-package"
# (invisible to users) and writes backend/flightsim_package.json. Commit that file; the next push
# to main then attaches all parts to its release. Parts of the version that the file described
# before are used again as far as possible, so normally only little is uploaded.
# Needs the .NET SDK and the GitHub CLI (gh), signed in with write access.
#
#   tools/upload-flightsim.ps1 -Game flightsim-unreal\Build\PackageOverhaul\Windows -Version 2026-12-25.1
#
# -NoUpload only makes the parts, in flightsim-unreal/Build/Release, and leaves the package file alone.
param(
    [Parameter(Mandatory)] [string] $Game,
    [Parameter(Mandatory)] [string] $Version,
    [switch] $NoUpload
)
$ErrorActionPreference = 'Stop'
$repo = 'ZanyCode/SpeedSeat'
$root = Split-Path $PSScriptRoot
$packageFile = Join-Path $root 'backend/flightsim_package.json'
$out = Join-Path $root 'flightsim-unreal/Build/Release/parts'
$temp = Join-Path $root 'flightsim-unreal/Build/Release/previous'
$newPackageFile = Join-Path $root 'flightsim-unreal/Build/Release/flightsim_package.json'
foreach ($folder in $out, $temp) {
    if (Test-Path $folder) { Remove-Item $folder -Recurse }
    New-Item $folder -ItemType Directory | Out-Null
}
$Game = (Resolve-Path $Game).Path

# The list of pieces of the previous version, from whichever release has it.
$arguments = @($Game, $Version, $out, $newPackageFile)
$previous = Get-Content $packageFile -Raw | ConvertFrom-Json
if ($previous.PSObject.Properties['index']) {
    $releases = (gh api "repos/$repo/releases?per_page=100") -join '' | ConvertFrom-Json
    if ($LASTEXITCODE) { throw 'Reading the releases failed.' }
    $name = $previous.index.file
    $release = $releases | Where-Object { $_.assets.name -contains $name } | Select-Object -First 1
    if (-not $release) { throw "No release contains $name, which backend/flightsim_package.json mentions." }
    gh release download $release.tag_name --repo $repo --pattern $name --dir $temp
    if ($LASTEXITCODE) { throw "Downloading $name failed." }
    $index = Join-Path $temp $name
    if ((Get-FileHash $index -Algorithm SHA256).Hash -ne $previous.index.sha256) { throw "$name is damaged." }
    $arguments += $packageFile, $index
}

dotnet run --project (Join-Path $PSScriptRoot 'flightsim-packer') -c Release -- $arguments
if ($LASTEXITCODE) { throw 'Splitting the flight simulator failed.' }
if ($NoUpload) { return }

$tags = gh release list --repo $repo --limit 100 --json tagName --jq '.[].tagName'
if ($LASTEXITCODE) { throw 'gh release list failed.' }
if ($tags -notcontains 'flightsim-package') {
    gh release create flightsim-package --repo $repo --draft --title 'Flight simulator package (for the release workflow, do not publish)' --notes 'Uploaded by tools/upload-flightsim.ps1.'
    if ($LASTEXITCODE) { throw 'Creating the draft release failed.' }
}
foreach ($file in Get-ChildItem $out -File) {
    Write-Output "Uploading $($file.Name) ($([math]::Round($file.Length / 1e6)) MB)"
    gh release upload flightsim-package $file.FullName --repo $repo --clobber
    if ($LASTEXITCODE) { throw 'Upload failed.' }
}
Copy-Item $newPackageFile $packageFile
Write-Output 'Done. Commit backend/flightsim_package.json.'
