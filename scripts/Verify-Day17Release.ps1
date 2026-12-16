[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $Day15Dist,
    [Parameter(Mandatory)]
    [string] $Day16Dist
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$day15 = (Resolve-Path -LiteralPath $Day15Dist).Path
$day16 = (Resolve-Path -LiteralPath $Day16Dist).Path
$python = Join-Path $repo '.venv/Scripts/python.exe'

function Invoke-Checked {
    param([string] $Program, [string[]] $Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program returned exit code $LASTEXITCODE." }
}

Push-Location $repo
$previousRevision = $env:VITE_RELEASE_ID
try {
    $revision = (git rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $revision -notmatch '^[0-9a-f]{40}$') { throw 'Cannot resolve the source revision.' }
    $uncommitted = git status --porcelain -- apps scripts deploy
    if ($LASTEXITCODE -ne 0 -or $uncommitted) { throw 'Commit changes in apps, scripts and deploy before packaging.' }
    $work = Join-Path $repo ".verification/day17/release-$($revision.Substring(0, 12))-$([guid]::NewGuid().ToString('N').Substring(0, 8))"
    $projection = Join-Path $work 'source'
    $dist = Join-Path $projection 'apps/web/dist'
    New-Item -ItemType Directory -Path $projection | Out-Null

    Push-Location (Join-Path $repo 'apps/api')
    try {
        Invoke-Checked $python @('-m', 'pytest', '-q', '--basetemp', (Join-Path $work 'pytest'))
    }
    finally { Pop-Location }
    Invoke-Checked 'git' @('archive', '--format=zip', "--output=$work/source.zip", $revision)
    Expand-Archive -LiteralPath "$work/source.zip" -DestinationPath $projection
    $env:VITE_RELEASE_ID = $revision
    Invoke-Checked 'npm.cmd' @('--prefix', 'apps/web', 'run', 'build', '--', '--outDir', $dist, '--emptyOutDir')

    foreach ($channel in @('chrome', 'msedge')) {
        Invoke-Checked $python @('scripts/run_day13_e2e.py', '--day17', '--browser', $channel, '--dist', $dist)
    }
    foreach ($oldDist in @($day15, $day16)) {
        Invoke-Checked $python @('scripts/run_day13_e2e.py', '--upgrade-from', $oldDist, '--dist', $dist)
    }
    Invoke-Checked $python @("$projection/scripts/package_day11.py", $dist, "$work/securechat-day17.zip")
    "Release verified locally: $work/securechat-day17.zip"
}
finally {
    $env:VITE_RELEASE_ID = $previousRevision
    Pop-Location
}
