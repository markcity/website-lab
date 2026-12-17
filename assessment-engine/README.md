# Assessment Engine

The Resilient Future Project | markcity/website-lab | dev/assessment-engine

Stage 1 is implemented locally and awaiting review. This is a read-only development catalogue. There is no registration, submission API, live scoring, email or deployment. Work inside assessment-engine and keep main unchanged.

## Start or resume on Windows

From PowerShell in the assessment-engine directory, run the following.

```powershell
git branch --show-current
php public/check.php
python tools/init_db.py
php -S 127.0.0.1:8000 -t public
```

Open [the homepage](http://127.0.0.1:8000/) and expect SQLite connected, Business Resilience Check, version 1 and 15 questions. [Server compatibility](http://127.0.0.1:8000/check.php) checks the serving PHP runtime independently of the database file. Stop with Ctrl+C. If the port is busy, change 8000 in both command and URL. Always serve only public/ and bind to loopback. Keep the checker local because it displays versions.

Use PHP 8.3+ with PDO and pdo_sqlite, Python 3.10+ with sqlite3, and SQLite 3.37+ with JSON functions in both runtimes. No Composer packages or database credentials are required. Use php --ini and php -m to diagnose missing extensions, then restart PHP. Check Python with the following command.

```powershell
python -c "import sqlite3; print(sqlite3.sqlite_version, sqlite3.connect(':memory:').execute('SELECT json_valid(1)').fetchone())"
```

## Decisions and data

PHP/PDO and SQLite replace the earlier FastAPI/MySQL proposal. Python manages development data and tests. The frontend remains HTML, CSS and vanilla JS. See [architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md) and [working rules](AGENTS.md).

- [Schema](database/schema.sql) revision 1 retains the tenant, campaign, submission, consent, token, outbox and audit model. Composite keys guard tenant relationships. SQLite STRICT tables and checks constrain values. Private endpoints still need verified membership checks and access tests.
- [Initialiser](tools/init_db.py) creates var/development.sqlite in one transaction with Demo Cedar and Demo Willow, one synthetic verified owner and campaign each. Both use the exact [version 1 JSON](templates/business-resilience.v1.json). No responses or email jobs are seeded.
- Repeating initialisation checks the published definition and leaves existing data alone. It does not repair fixtures or migrate schemas. If a disposable database needs rebuilding, stop all connections, preserve the entire var directory under an unused name inside ignored backups/, then rerun the initialiser. Investigate mismatches before rebuilding. Never edit a published version. Add a new version and an explicit import or migration.
- [Database connection](src/Database.php) opens the file read-only using PHP 8.3 PDO constants or their newer equivalents. [Homepage](public/index.php) lists global published versions only. HTTP 503 indicates a missing or incompatible database or driver. Run the checker and initialiser again to diagnose.
- Keep private material in ignored private/ and generated files in var/. Git excludes common database files, sidecars, dumps, credentials, local configuration and test artefacts. Inspect git status before staging. Never commit tokens, secrets or real personal data.

## Automated checks

The local virtual environment is already prepared. On a fresh checkout run the first two commands once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.2.0
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use temporary copies and cover exact JSON import, repeat runs, mismatch refusal, published update/delete/replace protection, cross-tenant references, read-only PDO, catalogue output, missing database and runtime checks.

Stage 1 review on 17 December 2026 used Windows, PHP 8.6.1 NTS with SQLite 3.54.1 and Python 3.14.2. Seven tests passed. Both HTTP pages returned 200 locally. PHP 8.3 compatibility remains unverified on that runtime. Confirm production PHP, extensions, persistent private storage, locking, backups and hosting limits before any deployment.

## Continue with Stage 2 after review

Open [the standalone prototype](prototype/index.html) directly with fictional details. It uses an embedded snapshot, browser scoring and no persistence. Both prototype and questionnaire remain unchanged.

Implement PHP definition validation and server scoring against the published JSON. Test exact question and option sets, duplicate rejection, 0 and 100, unknown as zero, permitted N/A exclusions, no applicable answers, half-up rounding, category scores, bands, critical flags and version isolation. Never accept client scores. Continue with the mobile journey and later authentication and email stages in ROADMAP.md. No pushes, deployment or live email without approval.
