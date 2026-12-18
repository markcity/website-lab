# Restricted staging backups

On 18 December 2026 the first encrypted backup of staging.sqlite was downloaded and verified on Windows. The live database was untouched. The timer runs at 02:15 UTC daily and catches up after downtime. Only snapshots older than 14 days matching the service's filename pattern are expired, after a new encrypted file has been written. Check available disk space as data grows.

## What is protected

The [systemd service and scripts](deployment/backup/) use PHP's SQLite online backup API under the assessment account. They check the staging application ID, SQLite integrity and foreign keys. A temporary SQLite file is created in the service's private temporary directory. OpenSSL encrypts the snapshot with AES-256-GCM and wraps its key with RSA-OAEP using the public certificate. The private decryption key stays off the VPS. The root-only output directory is /var/backups/assessment. Only staging.sqlite is covered. Web credentials, TLS keys, host configuration and throttle state are outside this backup.

The daily schedule runs **on the same VPS**. There is one verified off-server copy. Recurring off-server transfers and alerting are outstanding. Choose a separate storage account and a retention policy before storing real data. Do not give backup storage the VPS root key.

## Recovery material

The enrolling Windows account holds the ignored var/private/backup/ directory. The encrypted key is key.pem, the matching public certificate is recipient.pem and passphrase.dpapi is Windows account protected. Keep an independently recoverable encrypted key and passphrase in a secure recovery vault before relying on this system. Copying the DPAPI file alone to a new computer is insufficient. Never send credentials through chat or commit them. Rotate the recipient certificate before December 2031 and retain the old recovery key for older snapshots.

## Monitor and verify

On the staging server as root, inspect the timer, last run and output files.

```bash
systemctl list-timers assessment-backup.timer
journalctl -u assessment-backup.service -n 20 --no-pager
ls -lh /var/backups/assessment/
df -h /
```

For an immediate snapshot run `systemctl start assessment-backup.service`. Use SFTP to download an encrypted .cms file into var/private/backup/ and compare its SHA-256 hash with the server copy. From Windows PowerShell in assessment-engine, use the enrolling account, Git for Windows OpenSSL 3 and Python 3.11+ with SQLite deserialisation support.

```powershell
$file = Get-ChildItem .\var\private\backup\staging-*.cms | Sort-Object Name -Descending | Select-Object -First 1
Get-FileHash $file.FullName
.\tools\verify_backup.ps1 -Snapshot $file.FullName
```

The verifier checks authenticated decryption before opening the database in memory. It verifies the staging marker, integrity and foreign keys and reports counts without printing responses. The first verified copy contained three submissions, 45 answers and six consent decisions. This was a recovery drill, not a live replacement.

For disaster recovery, restore a verified snapshot to a separate private database, test against the matching release and stop writers before a cutover. Preserve the current database and its sidecars together. Never reuse stale WAL or journal files. Confirm ownership assessment:assessment, mode 0600 and the expected schema. Revoke restored authentication tokens and sessions if those features exist. Retest access restrictions, integrity and the questionnaire before reopening.

## Provisioning on a replacement server

Use the same trusted public recipient certificate and keep its private key offline. Install the four LF-terminated files from deployment/backup/ as root.

| Source | Destination | Mode |
| --- | --- | --- |
| snapshot.php | /usr/local/lib/assessment/snapshot.php | 0644 |
| assessment-backup | /usr/local/sbin/assessment-backup | 0700 |
| assessment-backup.service and assessment-backup.timer | /etc/systemd/system/ | 0644 |
| Public recipient.pem from private storage | /etc/assessment-backup/recipient.pem | 0600 |

Create /var/backups/assessment and /etc/assessment-backup with root ownership and mode 0700. Run `systemctl daemon-reload`, run the immediate backup and verify recovery. Enable scheduling with `systemctl enable --now assessment-backup.timer`.
