# Only invoked for brand new, operator-owned output locations.
$folder = $args[0]
$ErrorActionPreference = 'Stop'
$mi = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = Get-Acl -LiteralPath $folder
if ($acl.GetOwner([System.Security.Principal.SecurityIdentifier]) -ne $mi) {throw 'private output owner'}
$prior = $acl.GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier])
$acl = if (Test-Path -LiteralPath $folder -PathType Container) {[System.Security.AccessControl.DirectorySecurity]::new()} else {[System.Security.AccessControl.FileSecurity]::new()}
$acl.SetAccessRuleProtection($true,$false)
foreach ($rule in $prior) {
    if ($rule.AccessControlType -eq 'Deny') {$acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($rule.IdentityReference,$rule.FileSystemRights,$rule.InheritanceFlags,$rule.PropagationFlags,'Deny'))}
}
$inherit = if (Test-Path -LiteralPath $folder -PathType Container) {'ContainerInherit,ObjectInherit'} else {'None'}
$acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($mi,'FullControl',$inherit,'None','Allow'))
$access = [System.Security.AccessControl.AccessControlSections]::Access
$target = Get-Acl -LiteralPath $folder
$target.SetSecurityDescriptorSddlForm($acl.GetSecurityDescriptorSddlForm($access),$access)
$item = Get-Item -LiteralPath $folder
if ($PSVersionTable.PSEdition -eq 'Core') {
    [System.IO.FileSystemAclExtensions]::SetAccessControl($item, $target)
} else {
    $item.SetAccessControl($target)
}
if (((Get-Acl -LiteralPath $folder).GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier]) | Where-Object {$_.AccessControlType -eq 'Allow' -and $_.IdentityReference -ne $mi})) {throw 'private output ACL'}
