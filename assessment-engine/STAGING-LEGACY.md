> Historical reference only. This earlier PHP 7 host is no longer the staging target. See [current instructions](STAGING.md).

# Apache staging at useful.website/assessment-test/

Manual review and upload only. Use fictional details. Email delivery and production are disabled. This is a shared reviewer login, separate from future consultant accounts. Everything is built on Windows. The VPS needs Apache and PHP, with no Python, Composer or command-line ZIP tools required.

## 1. Confirm the VPS layout and access

The assumed document root is `/var/www/useful.website/`. Confirm it in the Apache site configuration before upload. Do not edit anything under `/var/www/useful.website/invite/` or the domain's root .htaccess. Use a dedicated empty assessment-test directory.

```text
/var/www/
  useful.website/
    invite/                       existing website, unchanged
    assessment-test/              public ZIP contents
      .htaccess
      index.php
      assessment.php
      campaign.php
      compatibility.php
  assessment-private/             private ZIP contents plus two separate files
    staging.json                  packaged, contains paths only
    app/                          questionnaire, assets, API and compatibility probe
    src/                          PHP runtime classes
    .htpasswd                     generated separately on Windows
    var/
      staging.sqlite              initial upload only
      throttle.sqlite             created by PHP
```

- [ ] Confirm the private path is outside every web root and Apache alias. If the FTP account is confined to useful.website, ask the administrator to provision private upload access or transfer the private files. Never place them under the public directory.
- [ ] Use an encrypted FTP connection (explicit FTPS with certificate verification) in binary transfer mode. If the account offers only unencrypted FTP, arrange a secure transfer channel before sending account credentials, password files or databases. Show hidden files in both FTP panes.
- [ ] Confirm PHP 8.3+, PDO SQLite, SQLite 3.37+ with JSON, local persistent storage with locking and PHP open_basedir access to /var/www/assessment-private/. Disable PHP error display, caching and directory listings. Exclude the staging path from site-wide rewrites and service workers. Other scripts on useful.website share this origin and must be trusted.
- [ ] Enforce HTTPS at the Apache virtual host before a Basic authentication challenge. Plain HTTP must redirect to HTTPS or be denied without asking for a password. PHP checks HTTPS=on or 1. Configure host-level login throttling or an IP allowlist. Keep credentials and request bodies out of logs.

## 2. Prepare on Windows

In PowerShell inside assessment-engine, use the following commands. The database and ZIPs have already been prepared. Skip the first command if the unused staging file exists.

```powershell
python tools/init_staging.py
python tools/package_staging.py
python tools/generate_htpasswd.py
```

The initialiser refuses to overwrite var/staging/staging.sqlite. The fresh file contains only the published v1 template, Fictional Staging Studio, one synthetic verified owner and staging-demo. Do not use development.sqlite or a database with previous submissions.

The packager creates var/packages/assessment-public.zip and var/packages/assessment-private.zip. Rebuilding replaces only those ZIPs. The private ZIP includes staging.json with environment staging and database /var/www/assessment-private/var/staging.sqlite. The staging entry point defaults to /var/www/assessment-private/. Leave ASSESSMENT_PRIVATE_DIR unset on this host. Local PHP development uses its own configuration.

The password utility uses local PHP to generate a single [Apache bcrypt entry](https://httpd.apache.org/docs/2.4/misc/password_encryptions.html). Enter a dedicated username and a unique password twice in an interactive terminal. Use 20 to 64 printable ASCII characters without spaces from a password manager. The password is passed to PHP via standard input. Only the hash and username are saved to ignored var/staging/.htpasswd. No password is included in the ZIPs. The utility will not overwrite an existing file. To rotate, preserve the old file privately, generate a new file and replace the remote .htpasswd. Use this utility to maintain the single-user format and cost expected by PHP.

Run the tests locally with a fresh temporary directory.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp="var/suite-$([guid]::NewGuid())"
```

## 3. Configure Apache Basic Authentication and upload by FTP

The public ZIP includes this directory-specific .htaccess for Apache 2.4.

```apache
AuthType Basic
AuthName "Restricted assessment staging"
AuthBasicProvider file
AuthUserFile "/var/www/assessment-private/.htpasswd"
Require valid-user
```

Have the VPS administrator confirm that mod_auth_basic, mod_authn_file, mod_authz_core and mod_authz_user are available and the [Apache authentication directives](https://httpd.apache.org/docs/2.4/howto/auth.html) are allowed. If needed, the administrator can use the following in the HTTPS virtual host. This block is server configuration and must never go into .htaccess.

```apache
<Directory "/var/www/useful.website/assessment-test">
    AllowOverride AuthConfig
    Options -Indexes
    DirectoryIndex index.php
</Directory>
```

If overrides are disabled by policy, the administrator can instead place the five authentication directives directly in that Directory block with AllowOverride None. Have them validate and reload Apache after server configuration changes. Apache should supply REMOTE_USER and AUTH_TYPE=Basic to PHP. The PHP gate also supports direct verification against the same file when the Basic header is forwarded. No HTTP identity header is trusted.

1. Extract both ZIPs **locally** into separate empty folders. Never upload ZIPs to the website. The paths in this table are absolute server paths. An FTP client may display a shorter path if its account is restricted.
2. Create the private directory and var/ subdirectory first. Upload in this order.

| Local source | Remote destination |
| --- | --- |
| Extracted private ZIP contents (app/, src/, staging.json) | /var/www/assessment-private/ |
| var/staging/.htpasswd | /var/www/assessment-private/.htpasswd |
| var/staging/staging.sqlite, first installation only | /var/www/assessment-private/var/staging.sqlite |
| Extracted public .htaccess, before the PHP files | /var/www/useful.website/assessment-test/.htaccess |
| Four extracted public PHP files | /var/www/useful.website/assessment-test/ |

3. Give Apache read access to .htpasswd and PHP read access to .htpasswd, staging.json and the runtime. PHP needs write access only to the private var/ directory and database for journalling and rate limiting. With a dedicated shared group, typical starting modes are 0750 for private code directories, 0640 for private files, 0770 for var/ and 0660 for staging.sqlite. Verify ownership and traversal rights with the administrator. Never use 0777.
4. Before uploading the four PHP files, verify Apache protection independently of PHP. Put an empty temporary auth-probe.txt in assessment-test/. Request https://useful.website/assessment-test/auth-probe.txt in a private browser window. Expect a credentials prompt, HTTP 401 on cancellation and 200 after valid login. Remove the probe. If anonymous access succeeds, stop and fix the Apache configuration. A PHP prompt alone cannot confirm that Apache processed .htaccess.
5. Upload only the four public PHP files to finish. Confirm hidden .htaccess and .htpasswd are present in their respective directories. Do not upload the source public/ folder, tools, tests, development diagnostics or the local var/ tree.

## 4. Verify on the host

If Apache logs a php7 parse error in the previous public index.php, replace just that file with the rebuilt public entry point. After authentication, an unsupported web runtime should return HTTP 503 with the PHP version before application code loads. Ask the administrator to assign PHP 8.3+ with PDO SQLite to /var/www/useful.website/assessment-test/ alone. Leave /invite/ and the global handler unchanged. Verify the web runtime using compatibility.php even if the shell reports PHP 8.

- [ ] In a fresh private browser session open https://useful.website/assessment-test/ and cancel the credentials prompt. Expect HTTP 401. Test the API, checker and both assets without credentials too. In PowerShell these commands display status codes without sending secrets.

```powershell
$base = "https://useful.website/assessment-test/"
foreach ($path in @("", "assessment.php", "campaign.php?campaign=staging-demo", "compatibility.php", "index.php?asset=js", "index.php?asset=css")) {
    curl.exe -sS -o NUL -w "%{http_code} $path\n" "$base$path"
}
curl.exe -sS -X POST -o NUL -w "%{http_code}\n" "${base}campaign.php?campaign=staging-demo"
```

- [ ] If any unauthenticated request serves content, disable the directory immediately. Plain HTTP must redirect to HTTPS at the host or return 403 without a credentials challenge. Do not enter credentials on HTTP.
- [ ] Sign in at [the compatibility checker](https://useful.website/assessment-test/compatibility.php). Expect HTTP 200 and all PASS lines. It checks the runtime, private files, staging database marker, schema, campaign, SQLite JSON and a rolled-back table creation. It does not display credentials, paths or respondents. A repeated 401 suggests wrong credentials or missing Apache authentication variables. A 500 can indicate disallowed overrides or an unreadable password file. A 403 suggests HTTPS detection. A 503 suggests invalid private paths, settings, database or permissions. Use private server logs and the checker to diagnose. Keep protection enabled.
- [ ] Open [the staging assessment](https://useful.website/assessment-test/). Verify the restricted staging footer and Fictional Staging Studio. Select the first option for every answer, use Alex and alex@example.invalid and leave both permissions unchecked. Expect 100%, a saved test result and no email. Confirm the page works on a phone.
- [ ] While signed in, request campaign.php?campaign=projektor-digital and campaign.php?campaign=demo-cedar under the prefix. Both must return 404. Confirm that staging.json, databases, ZIPs and development pages are absent from the web root. Close the private browser session to clear cached Basic credentials.

## 5. Updates and rollback

Keep a private backup of the previous code and settings. Stop writes before any database backup and use a consistent SQLite backup. For code updates upload the extracted code and verify staging.json still points to the correct location. Preserve .htpasswd and the remote var/ directory. Avoid FTP synchronisation with deletion enabled. Never overwrite the remote database as part of a code update. To roll back, disable access, restore the matching previous code and configuration and repeat the checks. Disable the URL when review ends, rotate credentials and clear fictional records according to the agreed test retention period. Production remains disabled.
