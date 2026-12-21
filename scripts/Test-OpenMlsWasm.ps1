[CmdletBinding()]
param(
    [string] $Source = (Join-Path $PSScriptRoot '../.verification/day20/openmls'),
    [string] $Toolchain = 'stable-x86_64-pc-windows-msvc'
)

$ErrorActionPreference = 'Stop'
$cargo = Get-Command cargo -CommandType Application -ErrorAction SilentlyContinue
if (!$cargo) {
    $installed = Join-Path $env:USERPROFILE '.cargo/bin/cargo.exe'
    if (!(Test-Path -LiteralPath $installed -PathType Leaf)) {
        throw 'Install official Rustup and the wasm32-unknown-unknown target first.'
    }
    $cargoPath = $installed
} else {
    $cargoPath = $cargo.Source
}

$sourcePath = (Resolve-Path -LiteralPath $Source -ErrorAction Stop).Path
$expectedRevision = '3a3e35de3feeca8f6605143c464d5452ae584d43'
$revision = git -C $sourcePath rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $revision -ne $expectedRevision) {
    throw 'The OpenMLS checkout does not match the reviewed release.'
}
$changes = git -C $sourcePath status --porcelain
if ($LASTEXITCODE -ne 0 -or $changes) {
    throw 'The OpenMLS checkout must be clean before building.'
}

Push-Location -LiteralPath $sourcePath
try {
    & $cargoPath "+$Toolchain" test --locked -p openmls
    if ($LASTEXITCODE -ne 0) { throw 'OpenMLS native tests failed.' }
    & $cargoPath "+$Toolchain" build --locked --release --target wasm32-unknown-unknown -p openmls-wasm --no-default-features
    if ($LASTEXITCODE -ne 0) { throw 'OpenMLS Wasm build failed.' }
    Get-FileHash -Algorithm SHA256 -LiteralPath 'target/wasm32-unknown-unknown/release/openmls_wasm.wasm'
} finally {
    Pop-Location
}
