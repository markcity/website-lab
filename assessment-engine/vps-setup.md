# Assessment Engine VPS setup

**Host** [app.projektor.co.uk](https://app.projektor.co.uk/) · **OS** Ubuntu 24.04 LTS · **Verified** 18 December 2026

The staging server has already been provisioned and the first restricted release is live. The empty web root and credential file below describe a fresh build only. For an existing server start with [verification](#7-verify-the-server). For an application release follow [STAGING.md](STAGING.md). This guide covers rebuilding the infrastructure on a fresh, dedicated VPS. Leave the older useful.website server and its invitation site unchanged.

## 1. Prepare a fresh host

Use a root shell on the dedicated VPS. Run one section at a time and stop on errors. Confirm access to the provider's recovery console and keep a second SSH session available. Before modifying an existing installation, take a provider snapshot and preserve the current configuration. The commands below assume the default SSH port 22, no other sites or PHP pools, and an ext4 root filesystem.

Point the DNS A record for app.projektor.co.uk at the intended server. Check any AAAA record also reaches it. Verify the SSH host fingerprint against the provider console before logging in. Keep private keys, passwords and certificates outside Git.

```bash
hostname
cat /etc/os-release
getent ahosts app.projektor.co.uk
sshd -T | grep '^port '
ss -lnt
df -hT /
free -m
swapon --show
ufw status verbose
```

From Windows, transfer only the [configuration tree](deployment/vps/etc/) to a private working directory on the new host. This PowerShell example assumes the staging hostname already points to the verified host and you are in assessment-engine.

```powershell
ssh root@app.projektor.co.uk "install -d -m 700 /root/assessment-setup"
scp -r .\deployment\vps\etc root@app.projektor.co.uk:/root/assessment-setup/
```

Confirm the six files are present. Keep Unix line endings, especially on the Certbot hook. The following commands run on Ubuntu. Set the variable again if you reconnect.

```bash
cfg=/root/assessment-setup/etc
find "$cfg" -type f
```

## 2. Protect SSH and install packages

If SSH uses a different port, adjust the firewall rule first. Check any provider firewall separately. On the existing server, root password access was preserved. Set up a permanent owner key and verify a second login and recovery access before changing SSH authentication.

```bash
ufw allow 22/tcp
ufw default deny incoming
ufw default allow outgoing
ufw enable
ufw status verbose
```

Confirm a new SSH connection works. Then install the runtime. Keep HTTP and HTTPS closed until their virtual hosts are ready.

```bash
apt-get update
apt-get install --no-install-recommends unattended-upgrades
unattended-upgrade
apt-get install --no-install-recommends apache2 php8.3-fpm php8.3-sqlite3 certbot
dpkg --audit
```

## 3. Configure memory and journal limits

The original VPS had 826 MiB RAM, one CPU and an 8.7 GiB root volume. On that host we added 512 MiB of swap. Skip the swap block if the new host already has swap, a swapfile or a swap entry in /etc/fstab. Check available space first.

```bash
if [ ! -e /swapfile ] && [ -z "$(swapon --show --noheadings)" ] && ! grep -Eq '^[^#]+[[:space:]]swap[[:space:]]' /etc/fstab; then
    (umask 077 && fallocate -l 512M /swapfile) &&
    mkswap /swapfile &&
    swapon /swapfile &&
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
swapon --show
```

Archive any required history before applying journal limits. The saved policy caps persistent journal use at 256 MiB and reserves 1 GiB free.

```bash
install -Dm644 "$cfg/systemd/journald.conf.d/70-assessment.conf" /etc/systemd/journald.conf.d/70-assessment.conf
systemctl restart systemd-journald
journalctl --disk-usage
```

## 4. Separate public code and writable data

Apache runs as www-data. The dedicated assessment account runs PHP. Both can read private settings. Only the PHP account and root need access to SQLite files and journals.

```bash
id assessment || useradd --system --user-group --no-create-home --home-dir /var/www/assessment-private --shell /usr/sbin/nologin assessment
usermod -aG assessment www-data
private=/var/www/assessment-private
install -d -o root -g assessment -m 0750 "$private" "$private/app" "$private/src"
install -d -o assessment -g assessment -m 0700 "$private/var"
install -d -o root -g root -m 0755 /var/www/app.projektor.co.uk/public /var/www/assessment-acme/.well-known/acme-challenge
if [ ! -e "$private/.htpasswd" ]; then
    install -o root -g assessment -m 0640 /dev/null "$private/.htpasswd"
fi
```

An empty login file deliberately leaves everyone locked out until a reviewer account is provisioned. No database or application files are needed at this stage.

## 5. Configure PHP-FPM and HTTP

The saved pool uses up to three on-demand PHP workers, a 64 MiB per-request memory limit and the socket /run/php/assessment.sock. Disable the default pool only on a fresh dedicated server.

```bash
pool=/etc/php/8.3/fpm/pool.d
install -m 0644 "$cfg/php/8.3/fpm/pool.d/assessment.conf" "$pool/assessment.conf"
if [ -f "$pool/www.conf" ] && [ ! -e "$pool/www.conf.disabled" ]; then
    mv "$pool/www.conf" "$pool/www.conf.disabled"
fi
php-fpm8.3 -t && systemctl restart php8.3-fpm
ls -l /run/php/assessment.sock
```

The HTTP virtual host serves certificate challenges and redirects other paths to HTTPS. Two different files are named assessment.conf. Keep their directory structure intact.

```bash
install -m 0644 "$cfg/apache2/conf-available/assessment.conf" /etc/apache2/conf-available/assessment.conf
install -m 0644 "$cfg/apache2/sites-available/assessment.conf" /etc/apache2/sites-available/assessment.conf
a2enmod proxy_fcgi ssl headers rewrite
a2enconf assessment
a2dissite 000-default
a2ensite assessment
apache2ctl configtest && systemctl restart apache2
ufw allow 80/tcp
curl -sSI http://app.projektor.co.uk/
```

Expect a 302 redirect to the correct HTTPS hostname. Issue the certificate before enabling the TLS site.

## 6. Enable HTTPS and renewals

Run Certbot interactively. The account owner must review the subscriber agreement. The original registration used no contact email with owner approval. Reuse an existing valid certificate where possible.

```bash
certbot certonly --webroot -w /var/www/assessment-acme -d app.projektor.co.uk --keep-until-expiring
certbot certificates
```

Check that the certificate and key paths match [assessment-ssl.conf](deployment/vps/etc/apache2/sites-available/assessment-ssl.conf). Apache enforces Basic authentication at the site root and ignores .htaccess. The virtual host limits requests to 32 KiB.

```bash
install -m 0644 "$cfg/apache2/sites-available/assessment-ssl.conf" /etc/apache2/sites-available/assessment-ssl.conf
a2ensite assessment-ssl
apache2ctl configtest && systemctl reload apache2
install -Dm750 "$cfg/letsencrypt/renewal-hooks/deploy/reload-assessment" /etc/letsencrypt/renewal-hooks/deploy/reload-assessment
systemctl enable --now certbot.timer
ufw allow 443/tcp
ufw limit 22/tcp
ufw status verbose
certbot renew --dry-run
```

Verify a new SSH session before closing the original session.

## 7. Verify the server

```bash
systemctl is-active apache2 php8.3-fpm certbot.timer
apache2ctl configtest
php-fpm8.3 -t
systemctl list-timers certbot.timer
df -h /
free -m
swapon --show
curl -sSI http://app.projektor.co.uk/
curl -sSI https://app.projektor.co.uk/
curl -sSI https://app.projektor.co.uk/campaign.php
```

| Check | Expected before application release |
| --- | --- |
| Services | All three active |
| HTTP | 302 to HTTPS |
| HTTPS root and API | 401 with Basic challenge |
| Certificate | Valid for app.projektor.co.uk, renewal simulation succeeds |
| Public directory | Empty until a release is approved |

The initial authenticated probe through Apache verified PHP 8.3.6, SQLite 3.45.1, JSON and STRICT tables. Its temporary login, script and test database were removed. A 401 proves the gate is active but does not verify the PHP runtime. After release check the protected compatibility page and synthetic assessment as described in [STAGING.md](STAGING.md).

## 8. Troubleshooting and recovery

| Symptom | First check |
| --- | --- |
| SSH unavailable | Keep the existing session open. Use the provider console to verify the SSH port, UFW and provider rules. |
| Certificate validation fails | Check A and AAAA records, port 80 and the ACME challenge path. |
| 401 after entering credentials | Check whether a reviewer was provisioned and whether Apache and PHP can read the same private .htpasswd. |
| 500 or 503 | Inspect /var/log/apache2/assessment-error.log, then run `journalctl -u php8.3-fpm -n 50`. Verify socket and file permissions. |
| Low disk space | Inspect `df -h /`, `journalctl --disk-usage` and Apache log sizes. Preserve the database and required logs. |

Restore the previous configuration from the private snapshot if a change fails. Validate Apache and PHP-FPM before reloading. Keep access restricted throughout recovery. The [nightly encrypted backup job](BACKUPS.md) has passed an in-memory Windows restore drill. Recurring off-server storage and independent key recovery remain outstanding before collecting real data.
