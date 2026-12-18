# Restricted staging at app.projektor.co.uk

For server provisioning and recovery, see the [VPS setup guide](vps-setup.md).

## Handover on 18 December 2026

The first restricted staging release is live on the dedicated Ubuntu 24.04.4 LTS server. [The site](https://app.projektor.co.uk/) and [compatibility checker](https://app.projektor.co.uk/compatibility.php) require the dedicated reviewer login. Use fictional details only. Email is disabled. Production remains disabled.

The initial release used the working tree on dev/assessment-engine. It has not been committed as a release. The fresh reviewer credential is encrypted for the deploying Windows account in ignored var/private/reviewer.xml. The older var/staging/.htpasswd belongs to the earlier setup. Do not upload it to this host. Preserve the active remote .htpasswd and var/ directory during code upgrades.

### Release verification

- On 18 December 2026 the project owner confirmed the deployed questionnaire worked on a physical phone.

- Rebuilt both Windows packages. All 47 tests passed. Verified SHA-256 checksums of all 13 application files and the fresh seed after transfer. Removed temporary server upload copies.
- All 12 protected compatibility checks passed. Anonymous requests to the root, API, checker and JavaScript returned 401. Authenticated requests for the development campaigns returned 404.
- A 375 px Edge session used back navigation and completed all 15 questions with fictional data. Choosing unknown for backup and ready elsewhere produced 93% overall, 67% technology and a priority backup warning.
- The database retained one synthetic submission, 15 answers and two staging-v1 decisions (follow-up yes, marketing no). Integrity passed with zero foreign key violations. No queued email or access tokens.
 The previous [useful.website procedure](STAGING-LEGACY.md) is historical. Do not change the invitation site.

| Resource | Location or setting |
| --- | --- |
| Public URL | https://app.projektor.co.uk/ |
| Public PHP entry points | /var/www/app.projektor.co.uk/public/ |
| Private runtime and staging.json | /var/www/assessment-private/ |
| Private Basic authentication file | /var/www/assessment-private/.htpasswd |
| SQLite after release | /var/www/assessment-private/var/staging.sqlite |
| Apache site files | /etc/apache2/sites-available/assessment.conf and assessment-ssl.conf |
| PHP-FPM | /etc/php/8.3/fpm/pool.d/assessment.conf, socket /run/php/assessment.sock |
| TLS renewal | certbot.timer, webroot /var/www/assessment-acme, Apache reload hook |
| Apache logs | /var/log/apache2/assessment-error.log and assessment-access.log |

## Provisioning record

The six [non-secret configuration files](deployment/vps/etc/) mirror the paths under /etc on the server. They are reference copies and are excluded from both application ZIPs. Transfer as Linux text with LF endings. Private keys and certificates stay on the server.

1. Verified the SSH host fingerprint and DNS, checked disk, memory, access history and listening services. Preserved console and existing SSH authentication. UFW denies unsolicited inbound traffic, permits outbound traffic, rate-limits TCP 22 and allows TCP 80 and 443. IPv4 and IPv6 rules are enabled. Verify a second SSH login before closing a session after any firewall change.
2. Enabled a 512 MiB root-only /swapfile on ext4 and added it to /etc/fstab. Limited the persistent system journal to 256 MiB with 1 GiB reserved free. The server has 826 MiB RAM and 8.7 GiB disk, with about 2.6 GiB available after provisioning. Monitor disk and memory before scaling. The prior login history predates this setup. All successful entries observed for the last seven days at inspection came from the current connection's IP. Password-based root SSH remains enabled to preserve the owner's access. Establish and independently test a permanent owner SSH key and recovery console before retiring password authentication. The temporary setup key expires after eight hours.
3. Refreshed Ubuntu package lists and ran unattended-upgrade using the configured security origins. Seven upgrades installed. Installed apache2, php8.3-fpm, php8.3-sqlite3 and certbot with apt-get --no-install-recommends. No distribution upgrade or reboot was performed.
4. Created the non-login system user and group assessment. Added www-data to the assessment group. Private runtime directories are root:assessment 0750. Private code, settings and .htpasswd should be root:assessment 0640. The data directory is assessment:assessment 0700. Public code should be root-owned with directories 0755 and files 0644. PHP writes only in the private data directory within this layout.
5. Disabled the default www pool by moving www.conf to www.conf.disabled. Enabled the assessment pool with three on-demand workers and a 64 MiB per-request memory limit. Validated with php-fpm8.3 -t. Enabled Apache proxy_fcgi, ssl, headers and rewrite, enabled the assessment global configuration and HTTP site and disabled 000-default. Port 80 serves ACME challenges and redirects other traffic to HTTPS.
6. Registered with Let's Encrypt without a contact email with owner approval. Issued the certificate using Certbot webroot for app.projektor.co.uk. The original certificate expires 18 March 2027. Enabled the HTTPS virtual host after issuance. Basic authentication is configured in the virtual host with AllowOverride None. Keep the renewal hook executable (0750). Run apache2ctl configtest before reloading Apache. The certbot.timer service is enabled and a renewal simulation succeeded.

## Verified before application release

- A fresh SSH connection succeeded after UFW activation and rate limiting. PHP-FPM and Apache configurations passed syntax checks.
- Public HTTP returned 302 to HTTPS. External HTTPS requests to / and /campaign.php returned 401 with a Basic challenge. HTTPS certificate verification succeeded.
- A temporary authenticated local HTTPS request through Apache and the real FPM pool verified PHP 8.3.6, SQLite 3.45.1, JSON and STRICT table creation in private storage. The public and private code directories were not writable by PHP. The probe, synthetic login and temporary database were removed. The public folder was verified empty.
- Local regression suite passed 47 tests. The deployed application journey remains untested on this server because release is pending.

## Release checklist for future installations and updates

Use synthetic details only. No live email. Confirm approval for subsequent releases. Steps involving an empty login file and a seed database apply only to an initial installation.

1. Run the local pytest command in README.md and rebuild with python tools/package_staging.py. Check the separate local staging.sqlite is unused and initialised with tools/init_staging.py. Do not overwrite an existing server database on subsequent releases.
2. Generate a fresh single reviewer login locally with python tools/generate_htpasswd.py. It will refuse to overwrite an existing file. If an earlier host's credentials exist, preserve them privately and use new credentials here. Never commit the password file or transfer it in chat.
3. Extract the ZIPs locally. Use SFTP. Upload the private archive contents first, with staging.json beside app/ and src/. On initial release only, transfer the fresh staging.sqlite to the data directory in binary mode. Assign assessment:assessment 0600 to that database. Keep runtime directories and code permissions as above.
4. Upload the four public PHP entry points at the public root. Skip .htaccess because this server enforces authentication in its virtual host. Keep access locked until files and permissions have been checked. Replace the empty .htpasswd last and restore root:assessment 0640. No /assessment-test/ prefix is needed.
5. Confirm unauthenticated requests return 401. Authenticate at https://app.projektor.co.uk/compatibility.php and require every check to pass. Test staging-demo on the homepage with fictional details and verify one saved result, correct consent decisions, no mail and HTTP 404 for development campaigns. Leave the site restricted.
6. Daily encrypted VPS backups run at 02:15 UTC. The initial encrypted copy was restored in memory on Windows. See [BACKUPS.md](BACKUPS.md) for recovery and outstanding recurring off-server storage. For rollback, close access, preserve data and credentials privately and restore the previous code set. Keep the HTTPS and ACME webroot configuration intact.

## Routine read-only checks

```sh
systemctl is-active apache2 php8.3-fpm certbot.timer
apache2ctl configtest
php-fpm8.3 -t
certbot certificates
ufw status verbose
df -h /
free -m
journalctl --disk-usage
curl -sSI https://app.projektor.co.uk/
```
