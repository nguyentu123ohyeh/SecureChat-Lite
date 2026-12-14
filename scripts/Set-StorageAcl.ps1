[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Snapshot,
    [string[]]$Target = @('data', '.env'),
    [string]$ApplicationSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value,
    [switch]$Restore
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$sidType = [System.Security.Principal.SecurityIdentifier]
$access = [System.Security.AccessControl.AccessControlSections]::Access
$allowed = @('S-1-5-18', 'S-1-5-32-544', $sidType::new($ApplicationSid).Value) | Select-Object -Unique

function Get-WorkspacePath([string]$Path) {
    $full = [IO.Path]::GetFullPath((Join-Path $root $Path))
    if (-not $full.StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Path must stay inside the SecureChat workspace.'
    }
    $ancestor = $full
    while ($ancestor.Length -gt $root.Length) {
        if ((Test-Path -LiteralPath $ancestor) -and (Get-Item -LiteralPath $ancestor -Force).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) {
            throw 'Reparse points are outside the ACL operation.'
        }
        $ancestor = Split-Path -Parent $ancestor
    }
    return $full
}

function Get-StorageItems([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) {
        throw 'Reparse points are outside the ACL operation.'
    }
    $item
    if ($item.PSIsContainer) {
        foreach ($child in Get-ChildItem -LiteralPath $Path -Force) {
            Get-StorageItems $child.FullName
        }
    }
}

function Restore-Snapshot($Items) {
    foreach ($entry in $Items) {
        $path = Get-WorkspacePath $entry.path
        $acl = Get-Acl -LiteralPath $path
        $acl.SetSecurityDescriptorSddlForm($entry.dacl, $access)
        Set-Acl -LiteralPath $path -AclObject $acl
    }
}

function Set-PrivateDacl($Item) {
    $acl = Get-Acl -LiteralPath $Item.FullName
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($rule in $acl.GetAccessRules($true, $false, $sidType)) {
        $acl.RemoveAccessRuleSpecific($rule)
    }
    $inheritance = if ($Item.PSIsContainer) { 'ContainerInherit, ObjectInherit' } else { 'None' }
    foreach ($sid in $allowed) {
        $rights = if ($sid -eq $ApplicationSid -and $sid -notin @('S-1-5-18', 'S-1-5-32-544')) { 'Modify' } else { 'FullControl' }
        $acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new(
            $sidType::new($sid), $rights, $inheritance, 'None', 'Allow'
        ))
    }
    Set-Acl -LiteralPath $Item.FullName -AclObject $acl
}

$snapshotPath = Get-WorkspacePath $Snapshot
if ($Restore) {
    $manifestAcl = Get-Acl -LiteralPath $snapshotPath
    if ($manifestAcl.GetOwner($sidType).Value -notin $allowed -or
        @($manifestAcl.GetAccessRules($true, $true, $sidType) | Where-Object { $_.IdentityReference.Value -notin $allowed }).Count) {
        throw 'Snapshot must be owned and accessible by approved identities only.'
    }
    Restore-Snapshot (Get-Content -Raw -LiteralPath $snapshotPath | ConvertFrom-Json)
    return
}

$items = @(
    foreach ($name in $Target) {
        $targetPath = Get-WorkspacePath $name
        if (Test-Path -LiteralPath $targetPath) { Get-StorageItems $targetPath }
    }
)
if (-not $items.Count) { throw 'No storage targets found.' }

$entries = @(
    foreach ($item in $items) {
        $acl = Get-Acl -LiteralPath $item.FullName
        if ($acl.GetOwner($sidType).Value -notin $allowed) {
            throw 'Storage owner is outside the approved identities. Review the owner before continuing.'
        }
        [pscustomobject]@{
            path = $item.FullName.Substring($root.Length + 1)
            dacl = $acl.GetSecurityDescriptorSddlForm($access)
        }
    }
)
$snapshotStream = [IO.File]::Open($snapshotPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
$snapshotStream.Dispose()
Set-PrivateDacl (Get-Item -LiteralPath $snapshotPath -Force)
$snapshotStream = [IO.File]::Open($snapshotPath, [IO.FileMode]::Open, [IO.FileAccess]::Write)
try {
    $bytes = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $entries -Depth 3))
    $snapshotStream.Write($bytes, 0, $bytes.Length)
} finally {
    $snapshotStream.Dispose()
}

try {
    foreach ($item in $items) {
        Set-PrivateDacl $item
    }
} catch {
    Restore-Snapshot $entries
    throw
}

Write-Output "Protected $($items.Count) workspace storage paths."
