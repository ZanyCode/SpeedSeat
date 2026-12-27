# Switches on the flight simulator's assets in this clone: asks for the login of the asset server, downloads the assets and
# installs the hooks that keep new ones out of the public Git history. Once per clone; running it again repairs a clone.
# The login comes from Tobi (ZanyCode). Without one nothing here is needed, see flightsim-unreal/README.md, "Assets".
#
#   powershell -ExecutionPolicy Bypass -File tools\assets\setup.ps1
Set-Location (Join-Path $PSScriptRoot '..\..')
function Stop-Setup($text) { Write-Host "`nNOT SET UP: $text" -ForegroundColor Red; exit 1 }

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Stop-Setup 'git is not in the PATH. Install Git for Windows (https://git-scm.com) and run this again.' }
$null = cmd /c 'git lfs version 2>nul'
if ($LASTEXITCODE) { Stop-Setup 'Git LFS is missing. Install the current Git for Windows (https://git-scm.com), which contains it, and run this again.' }
$url = git config -f .lfsconfig lfs.url
if (-not $url) { Stop-Setup 'this branch has no .lfsconfig, so no assets.' }
$server = ([Uri]$url).GetLeftPart('Authority')

$lock = git rev-parse --git-path index.lock
if (Test-Path $lock) { Stop-Setup "another git command is running in this clone. If there is none, one was killed and left this file behind; delete it and run this again: $((Resolve-Path $lock).Path)" }

# hooks first: they protect the public history even if the download fails
git lfs install --local
if ($LASTEXITCODE) { Stop-Setup 'Git LFS could not install its hooks (see above).' }
$hook = git rev-parse --git-path hooks/pre-commit
if ((Test-Path $hook) -and -not (Select-String -Path $hook -Pattern 'SpeedSeat:|assets/guard\.sh' -Quiet)) {
    Stop-Setup "you have a pre-commit hook of your own ($hook). Add this line to it and run this again:  bash tools/assets/guard.sh || exit 1"
}
if (-not (Test-Path $hook) -or (Select-String -Path $hook -Pattern 'SpeedSeat:' -Quiet)) { Copy-Item 'tools\assets\pre-commit' $hook -Force }

# Asks the asset server for nothing; returns its HTTP status (401: there, but wants a login)
function Get-ServerStatus($headers) {
    try { return [int](Invoke-WebRequest "$url/objects/batch" -Method Post -Body '{"operation":"download","objects":[]}' -Headers $headers -ContentType 'application/vnd.git-lfs+json' -UseBasicParsing -TimeoutSec 30).StatusCode }
    catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        Stop-Setup "the asset server $server cannot be reached ($($_.Exception.Message)). Check the internet connection; if other sites work, tell Tobi (ZanyCode)."
    }
}
$null = Get-ServerStatus @{}

# The login, before the download: Git LFS would try a wrong one again and again without saying so
git config "credential.$server.provider" generic
$OutputEncoding = [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
Write-Host "`nLogin for $server (Windows remembers it) ..." -ForegroundColor Cyan
$login = @("url=$server" | git credential fill)
if ($LASTEXITCODE) { Stop-Setup 'no login was entered. If you have none yet, ask Tobi (ZanyCode on GitHub).' }
$name, $password = foreach ($key in 'username', 'password') { ($login -match "^$key=") -replace "^$key=", '' }
$status = Get-ServerStatus @{ Authorization = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${name}:$password")) }
if ($status -in 401, 403) {
    $login | git credential reject
    Stop-Setup "the asset server refuses the login of `"$name`". Run this again and enter the right one; if it is right, tell Tobi (ZanyCode)."
}
$login | git credential approve

$before = git config --local lfs.fetchexclude
git config lfs.fetchexclude none
Write-Host "Downloading the assets ..." -ForegroundColor Cyan
# short limits: with the usual ones a lost connection looks like a download that hangs
git -c lfs.dialtimeout=15 -c lfs.tlstimeout=15 -c lfs.activitytimeout=20 -c lfs.transfer.maxretries=3 lfs pull
if ($LASTEXITCODE) {
    if ($before -ne 'none') { git config --unset lfs.fetchexclude }      # otherwise every git pull would ask for the login
    Stop-Setup 'the assets were not downloaded completely (reason above). Run this again, it goes on where it stopped.'
}

# After an interrupted download Git lists complete assets as modified. Tell it about those whose content is unchanged
$changed = @(git -c core.quotepath=off ls-files -m -- flightsim-unreal/Content | Where-Object { Test-Path -LiteralPath $_ })
if ($changed) {
    $now = @($changed | git hash-object --stdin-paths)
    $index = @{}; git -c core.quotepath=off ls-files -s -- flightsim-unreal/Content | ForEach-Object { if ($_ -match '^\d+ (\w+) \d\t(.+)$') { $index[$Matches[2]] = $Matches[1] } }
    $same = @(for ($i = 0; $i -lt $changed.Count; $i++) { if ($now[$i] -eq $index[$changed[$i]]) { $changed[$i] } })
    if ($same) { $same | git add --pathspec-from-file=- }
}

$report = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'verify.ps1')
if ($LASTEXITCODE) { Stop-Setup ("the check afterwards still finds a problem:`n" + ($report -join "`n")) }
Write-Host "`nDone, all assets are here. From now on `"git pull`" brings new ones along and `"git push`" uploads yours." -ForegroundColor Green
