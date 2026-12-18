# Verify a downloaded staging backup in memory with the enrolling Windows account.
param([Parameter(Mandatory=$true)][string]$Snapshot)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$keys = Join-Path $root 'var\private\backup'
$openssl = 'C:\Program Files\Git\usr\bin\openssl.exe'
if (!(Test-Path -LiteralPath $openssl)) {
    $openssl = (Get-Command openssl.exe).Source
}
$secure = Get-Content -LiteralPath "$keys\passphrase.dpapi" | ConvertTo-SecureString
[PSCredential]::new('backup', $secure).GetNetworkCredential().Password |
    python "$PSScriptRoot\verify_backup.py" $openssl (Resolve-Path -LiteralPath $Snapshot).Path "$keys\key.pem"
if ($LASTEXITCODE -ne 0) { throw 'Backup verification failed' }
