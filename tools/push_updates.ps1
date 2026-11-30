param([switch]$BuildOnly)

$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$expectedRemote = 'https://github.com/mail2mdmustafakhan-tech/car-service-invoicing-portable.git'
Set-Location -LiteralPath $repository
$gitExe = (Get-Command git.exe -ErrorAction Stop).Source

function Invoke-ArcGit {
    & $gitExe @args
    if ($LASTEXITCODE -ne 0) { throw "git $($args[0]) failed with exit code $LASTEXITCODE." }
}

$top = Invoke-ArcGit rev-parse --show-toplevel
if ([IO.Path]::GetFullPath($top) -ne [IO.Path]::GetFullPath($repository)) {
    throw 'Run this script from the portable source checkout.'
}
$remote = @(Invoke-ArcGit remote get-url --push --all origin)
if ($remote.Count -ne 1 -or $remote[0] -ne $expectedRemote) {
    throw "Expected GitHub push remote $expectedRemote"
}
if ((Invoke-ArcGit branch --show-current) -ne 'main') {
    throw 'Switch to main before running Push Updates.'
}

$dev = Join-Path $repository 'build\dev-venv'
$devPython = Join-Path $dev 'Scripts\python.exe'
function Get-ArcHash([string]$relativePath) {
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [IO.File]::ReadAllBytes((Join-Path $repository $relativePath))
        return [BitConverter]::ToString($algorithm.ComputeHash($bytes)).Replace('-', '')
    } finally {
        $algorithm.Dispose()
    }
}

$lockHash = (Get-ArcHash 'requirements-portable.txt') + (Get-ArcHash 'requirements-build.txt')
$lockMarker = Join-Path $dev '.arc-requirements'
if (!(Test-Path -LiteralPath $devPython -PathType Leaf)) {
    $launcher = Get-Command py.exe -ErrorAction Stop
    & $launcher.Source -3.12 -m venv $dev
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.12 development environment.' }
}
if (!(Test-Path -LiteralPath $lockMarker -PathType Leaf) -or
    (Get-Content -LiteralPath $lockMarker -Raw) -ne $lockHash) {
    & $devPython -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the pinned build packages.' }
    & $devPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'The build environment has conflicting packages.' }
    [IO.File]::WriteAllText($lockMarker, $lockHash)
}

Remove-Item Env:CARSERVICE_DB -ErrorAction SilentlyContinue
$env:CARSERVICE_NO_AUTOBACKUP = '1'
& $devPython -X utf8 -B -m pytest tests app
if ($LASTEXITCODE -ne 0) { throw 'Tests failed. Review the output before pushing.' }
& $devPython -X utf8 -B tools\build_portable.py
if ($LASTEXITCODE -ne 0) { throw 'The portable build failed.' }
if ($BuildOnly) { exit 0 }

$sourceItems = @('.gitignore','LICENSE','README.md','pyproject.toml','requirements-portable.txt',
                'requirements-build.txt','seed_demo.py','Push Updates.cmd','app','tests','branding','portable','tools')
Invoke-ArcGit add -A -- @sourceItems
$staged = @(Invoke-ArcGit -c core.quotePath=false diff --cached --name-only --diff-filter=ACMR)
$rejected = $staged | Where-Object {
    $_ -notmatch '^(?:app/|tests/|branding/|portable/|tools/|\.gitignore$|LICENSE$|README\.md$|pyproject\.toml$|requirements-(portable|build)\.txt$|seed_demo\.py$|Push Updates\.cmd$)' -or
    $_ -match '(?:^|/)(?:data|backups|ARC-ngrok)(?:/|$)|(?:^|/)\.env(?:\.|$)|(^|/)ngrok\.ya?ml$|\.(?:db(?:-\w+)?|sqlite3?(?:-\w+)?|zip|pem|key|exe|dll)$'
}
if ($rejected) { throw "Unexpected files are staged. Review them in Git before pushing: $($rejected -join ', ')" }
Invoke-ArcGit -c core.quotePath=false diff --cached --name-status
if ((Read-Host 'Review the staged files above. Type PUSH to continue') -cne 'PUSH') {
    Write-Host 'Stopped before committing or pushing. Staged files remain available for review.'
    exit 0
}
& $gitExe diff --cached --quiet
switch ($LASTEXITCODE) {
    0 { Write-Host 'No new source changes to commit.' }
    1 {
        $message = Read-Host 'Commit message'
        if ([string]::IsNullOrWhiteSpace($message)) { throw 'Enter a commit message.' }
        Invoke-ArcGit commit -m $message
    }
    default { throw 'Could not check staged changes.' }
}
Invoke-ArcGit push -u origin main
Write-Host 'Finished. The tested Windows ZIP is in dist.'
