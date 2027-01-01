# Does this copy of the repository really have the flight simulator's assets, and is Git LFS active in it?
# Runs before every compile (PreBuildSteps in SpeedSeatFlight.uproject) and at every start of the Unreal editor
# (SpeedSeatFlightEditor module). Exit code 1 and an explanation if not. Changes nothing; tools\assets\setup.ps1 repairs.
# SPEEDSEAT_SKIP_ASSET_CHECK=1 switches it off, for generating the assets instead of downloading them.
if ($env:SPEEDSEAT_SKIP_ASSET_CHECK -eq '1') { exit 0 }
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$content = Join-Path $root 'flightsim-unreal\Content'
$problems = @()

# Placeholders: Git LFS leaves a text file of about 130 bytes where an asset was not downloaded
$placeholders = @(foreach ($f in [IO.Directory]::EnumerateFiles($content, '*', 'AllDirectories')) {
    if (([IO.FileInfo]$f).Length -lt 1024 -and [IO.File]::ReadAllText($f).StartsWith('version https://git-lfs')) { $f.Substring($content.Length + 1) }
})
if ($placeholders) { $problems += "$($placeholders.Count) assets are not downloaded, only their placeholders are there (Content\$($placeholders[0]), ...)." }

if ((Test-Path (Join-Path $root '.git')) -and (Get-Command git -ErrorAction SilentlyContinue)) {
    Push-Location $root
    $null = cmd /c 'git lfs version 2>nul'
    if ($LASTEXITCODE) {
        $problems += 'Git LFS is not installed. It is part of Git for Windows (https://git-scm.com).'
    } else {
        if (-not (git config filter.lfs.process)) { $problems += 'Git LFS is not active: new assets would go into the public Git history.' }
        if ((git config lfs.fetchexclude) -ne 'none') { $problems += 'The download of assets is not switched on: the next "git pull" would bring placeholders.' }
        foreach ($h in @('pre-push', 'git lfs', 'a push would not upload new assets'), @('pre-commit', 'assets/guard\.sh', 'nothing keeps new assets out of the public Git history')) {
            $file = git rev-parse --git-path "hooks/$($h[0])"
            if (-not (Test-Path $file) -or -not (Select-String -Path $file -Pattern $h[1] -Quiet)) { $problems += "The Git hook $($h[0]) is missing: $($h[2])." }
        }
        # Missing files: deleted on purpose is fine (Git LFS still has the asset), never downloaded is not
        $missing = @(git -c core.quotepath=off ls-files -d -- flightsim-unreal/Content)
        if ($missing) {
            $store = Join-Path (git rev-parse --git-common-dir) 'lfs\objects'
            $lost = @(foreach ($l in (git -c core.quotepath=off lfs ls-files --long)) {
                if ($l -match '^([0-9a-f]{64}) . (.+)$' -and $missing -contains $Matches[2]) {
                    $id = $Matches[1]
                    if (-not (Test-Path (Join-Path $store "$($id.Substring(0,2))\$($id.Substring(2,2))\$id"))) { $Matches[2] }
                }
            })
            if ($lost) { $problems += "$($lost.Count) assets are missing and were never downloaded ($($lost[0]), ...)." }
        }
    }
    Pop-Location
} elseif ($placeholders) {
    $problems += 'This folder is not a Git clone, or git is not in the PATH. Assets can only be downloaded in a clone.'
}
if (-not $problems) { exit 0 }

Write-Output 'SpeedSeat Flight: the assets of this copy are not complete or Git LFS is not set up.'
Write-Output ''
$problems | ForEach-Object { Write-Output "- $_" }
Write-Output ''
Write-Output 'Run this once in the folder of the repository, it repairs all of it:'
Write-Output '    powershell -ExecutionPolicy Bypass -File tools\assets\setup.ps1'
Write-Output ''
Write-Output 'It needs a login for the asset server, from Tobi (ZanyCode on GitHub). To only play, no login is needed: start'
Write-Output 'speedseat.exe from https://github.com/ZanyCode/SpeedSeat/releases and press Start Flight Simulator. More: flightsim-unreal\README.md, "Assets".'
exit 1
