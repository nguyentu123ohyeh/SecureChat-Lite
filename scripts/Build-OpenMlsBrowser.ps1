[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $WasmBindgen,
    [string] $Source = (Join-Path $PSScriptRoot '../.verification/day21/openmls-0.10-rc.3'),
    [string] $Output = (Join-Path $PSScriptRoot '../.verification/day21/openmls-device-binding'),
    [string] $Toolchain = 'stable-x86_64-pc-windows-msvc'
)

$ErrorActionPreference = 'Stop'
$sourcePath = (Resolve-Path -LiteralPath $Source).Path
$bindgenPath = (Resolve-Path -LiteralPath $WasmBindgen).Path
$outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
$cargo = Get-Command cargo -CommandType Application -ErrorAction SilentlyContinue
$cargoPath = if ($cargo) { $cargo.Source } else { Join-Path $env:USERPROFILE '.cargo/bin/cargo.exe' }
if (!(Test-Path -LiteralPath $cargoPath -PathType Leaf)) { throw 'Cargo is unavailable.' }
$revision = git -C $sourcePath rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw 'Unable to identify the OpenMLS checkout.' }
$locks = @{
    '8a8f83b4b61fc45f28facec25e914992b3465de6' = 'openmls-lock.patch'
    '564e52fa06b3af04f1dc726de912c21cace5d26d' = 'openmls-0.10-rc3-lock.patch'
}
if (!$locks.ContainsKey($revision)) { throw 'The checkout does not match a reviewed OpenMLS revision.' }
$patches = @(
    (Join-Path $PSScriptRoot 'openmls-device-binding.patch'),
    (Join-Path $PSScriptRoot $locks[$revision])
)
$versionBlock = Select-String -LiteralPath (Join-Path $sourcePath 'Cargo.lock') -Pattern '^name = "wasm-bindgen"$' -Context 0,1
if (@($versionBlock).Count -ne 1 -or $versionBlock.Context.PostContext[0] -notmatch '^version = "([^"]+)"$') {
    throw 'Unable to identify the pinned wasm-bindgen version.'
}
$version = $Matches[1]
if ((& $bindgenPath --version) -ne "wasm-bindgen $version" -or $LASTEXITCODE -ne 0) {
    throw "Use wasm-bindgen CLI $version."
}

$worktree = Join-Path ([IO.Path]::GetTempPath()) ('securechat-openmls-' + [Guid]::NewGuid().ToString('N'))
$ErrorActionPreference = 'Continue'
git -C $sourcePath worktree add --detach $worktree $revision
if ($LASTEXITCODE -ne 0) { throw 'Unable to create an isolated OpenMLS worktree.' }
$applied = $false
try {
    git -C $worktree apply @patches
    if ($LASTEXITCODE -ne 0) { throw 'Unable to apply the reviewed binding patch.' }
    $applied = $true
    $target = Join-Path $outputPath 'target'
    $manifest = Join-Path $worktree 'Cargo.toml'
    & $cargoPath "+$Toolchain" build --manifest-path $manifest --target-dir $target --locked --release --target wasm32-unknown-unknown -p openmls-wasm --no-default-features
    if ($LASTEXITCODE -ne 0) { throw 'Unable to build the OpenMLS browser binding.' }
    $wasm = Join-Path $target 'wasm32-unknown-unknown/release/openmls_wasm.wasm'
    $browser = Join-Path $outputPath 'web'
    & $bindgenPath $wasm --target web --out-dir $browser
    if ($LASTEXITCODE -ne 0) { throw 'Unable to generate browser modules.' }
    Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $browser 'openmls_wasm_bg.wasm') -ErrorAction Stop
} finally {
    if ($applied) { git -C $worktree apply --reverse @patches }
    git -C $sourcePath worktree remove $worktree
    if ($LASTEXITCODE -ne 0) { Write-Warning "Inspect the isolated worktree at $worktree." }
}
