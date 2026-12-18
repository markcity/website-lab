# Assessment Engine

The Resilient Future Project | markcity/website-lab | dev/assessment-engine

Stage 3 was pushed. Stage 3.5 is deployed to restricted staging at [app.projektor.co.uk](https://app.projektor.co.uk/). Use fictional details only. Email delivery is inactive. Work inside assessment-engine and keep main unchanged.

## Stage 3.5 restricted staging

The project owner confirmed the live questionnaire worked on a phone on 18 December 2026.

See the [server handover and release checklist](STAGING.md) for https://app.projektor.co.uk/. The web server requires the dedicated reviewer login. All 12 compatibility checks and a 375 px mobile walkthrough passed on 18 December 2026. The public directory is /var/www/app.projektor.co.uk/public/ and the private application directory is /var/www/assessment-private/. The database path is /var/www/assessment-private/var/staging.sqlite. Development stays separate on Windows. Production remains disabled.

Use the [VPS setup guide](vps-setup.md) to rebuild, verify or troubleshoot the Ubuntu server. The [saved server configuration](deployment/vps/etc/) mirrors the deployed files. See [encrypted backups and restore checks](BACKUPS.md) and the [Stage 4 consultant journey review](STAGE4.md). The local suite passed 49 tests. On Windows use a fresh pytest directory.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp="var/suite-$([guid]::NewGuid())"
```

## Start or resume on Windows

From PowerShell in the assessment-engine directory, run the following.

```powershell
git branch --show-current
php public/check.php
python tools/seed_projektor.py
php -S 127.0.0.1:8000 -t public
```

Open [the homepage](http://127.0.0.1:8000/) and expect SQLite connected, Business Resilience Check, version 1 and 15 questions. [Server compatibility](http://127.0.0.1:8000/check.php) checks the serving PHP runtime independently of the database file. Stop with Ctrl+C. If the port is busy, change 8000 in both command and URL. Always serve only public/ and bind to loopback. Keep the checker local because it displays versions.

Use PHP 8.3+ with PDO and pdo_sqlite, Python 3.10+ with sqlite3, and SQLite 3.37+ with JSON functions in both runtimes. No Composer packages or database credentials are required. Use php --ini and php -m to diagnose missing extensions, then restart PHP. Check Python with the following command.

```powershell
python -c "import sqlite3; print(sqlite3.sqlite_version, sqlite3.connect(':memory:').execute('SELECT json_valid(1)').fetchone())"
```

## Stage 3 local walkthrough

The seed command runs the Stage 1 initialiser if needed and adds the Projektor Digital development fixture once. It preserves existing submissions. PHP needs write access to the private var directory and development database. No schema upgrade is needed.

1. Open [Projektor Digital](http://127.0.0.1:8000/assessment.php?campaign=projektor-digital) in a current browser. The test fixture works only on the loopback PHP development server. [Demo Cedar](http://127.0.0.1:8000/assessment.php?campaign=demo-cedar) and [Demo Willow](http://127.0.0.1:8000/assessment.php?campaign=demo-willow) remain separate campaigns.
2. Start the check. Select the first answer, go back and confirm the selection is retained. Choose the first answer again. On the backup question choose Don't know. Select the first option on every remaining question.
3. Use fictional details such as Alex and alex@example.invalid. Tick consultant follow-up only. Both permissions default to off and are optional. View the results. Expect 93% overall, Strong resilience, technology 67%, the other four categories 100% and a priority recommendation to test restoring critical data.
4. Finish to clear the report from the screen. Refreshing starts a new assessment with a new key. It does not erase saved data. No email is queued or sent. The results screen cannot be reopened by URL.
5. In another PowerShell window in this folder, run the following read-only inspection. Each new completed v1 assessment adds one respondent, one submission, 15 answers and two consent events. The example should show follow-up 1 and marketing 0.

```powershell
@'
import sqlite3
db = sqlite3.connect("file:var/development.sqlite?mode=ro", uri=True)
for table in ("respondents", "submissions", "answers", "consent_events", "email_queue"):
    print(table, db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
print(db.execute("SELECT purpose, granted, notice_version FROM consent_events ORDER BY id DESC LIMIT 2").fetchall())
db.close()
'@ | python -
```

### Test a subdirectory

Run this from the same folder. Stop with Ctrl+C.

```powershell
php -S 127.0.0.1:8001 -t public tools/subdirectory.php
```

Open [the nested test campaign](http://127.0.0.1:8001/invite/assessment/assessment.php?campaign=projektor-digital). The development router exposes only the assessment page, its script, stylesheet and campaign endpoint. All asset and API URLs are relative. The router is for local testing only. Use the separate protected packages for staging.

### Submission behaviour

- [Mobile interface](public/assessment.js) adapts the prototype. GET `campaign.php?campaign=<slug>` returns the public organisation name, questionnaire and revision. The verified owner's organisation is the public contact. Owner names, addresses, internal IDs and scoring rules stay private.
- POST to the same URL with JSON containing first_name, email, consultant_followup and marketing booleans for the two preferences, answers, key and revision. Each answer is a question_id and option_id pair. The server rejects extra fields including client scores and tenant or version IDs. [Campaign](src/Campaign.php) resolves the active published version again, validates the revision and calls the PHP engine.
- A 256-bit random key stays in page memory for retries. SQLite serialises writes with BEGIN IMMEDIATE. An identical retry returns recomputed results without additional writes. Changed details under the same key or a stale revision return 409. The stored result includes a private keyed request digest. Only the calculated report is returned. The versioned development notice records both decisions, including refusals. No respondent or result lookup endpoint exists.
- The JSON limit is 32 KiB. The local limiter permits 20 POST and 120 GET attempts per remote address in separate 60-second windows. It stores hashed address buckets in ignored var/throttle.sqlite and expires them on later requests. A 429 response means wait a minute. Before hosting, configure trusted proxy handling, TLS, web server body limits, retention and access controls. Review abuse protection and replace the development privacy notice before collecting real data.

## Decisions and data

PHP/PDO and SQLite replace the earlier FastAPI/MySQL proposal. Python manages development data and tests. The frontend remains HTML, CSS and vanilla JS. See [architecture](ARCHITECTURE.md), [roadmap](ROADMAP.md) and [working rules](AGENTS.md).

- [Schema](database/schema.sql) revision 1 retains the tenant, campaign, submission, consent, token, outbox and audit model. Composite keys guard tenant relationships. SQLite STRICT tables and checks constrain values. Private endpoints still need verified membership checks and access tests.
- [Initialiser](tools/init_db.py) creates var/development.sqlite in one transaction with Demo Cedar and Demo Willow, one synthetic verified owner and campaign each. Both use the exact [version 1 JSON](templates/business-resilience.v1.json). No responses or email jobs are seeded.
- Repeating initialisation checks the published definition and leaves existing data alone. It does not repair fixtures or migrate schemas. If a disposable database needs rebuilding, stop all connections, preserve the entire var directory under an unused name inside ignored backups/, then rerun the initialiser. Investigate mismatches before rebuilding. Never edit a published version. Add a new version and an explicit import or migration.
- [Database connection](src/Database.php) defaults to read-only and opens an existing file for submission writes using PHP 8.3 PDO constants or their newer equivalents. [Homepage](public/index.php) lists global published versions only. HTTP 503 indicates a missing or incompatible database or driver. Run the checker and initialiser again to diagnose.
- Keep private material in ignored private/ and generated files in var/. Git excludes common database files, sidecars, dumps, credentials, local configuration and test artefacts. Inspect git status before staging. Never commit tokens, secrets or real personal data.

## Stage 2 scoring demonstration

With the local server running, follow the homepage scoring link. The server generates all 15 answers from the selected scenario. Expand **Review synthetic answers** to inspect them.

| Scenario | Expected overall | Priority risks |
| --- | --- | --- |
| [Mixed readiness](http://127.0.0.1:8000/scoring.php) | 72% - Generally resilient (28/39) | Backup and cash |
| [All ready](http://127.0.0.1:8000/scoring.php?scenario=ready) | 100% - Strong resilience | None |
| [All unknown](http://127.0.0.1:8000/scoring.php?scenario=unknown) | 0% - Highly vulnerable | Backup, cash and MFA |

Mixed category scores are technology 56%, people 100%, finance 33%, operations 100% and preparedness 89%. Adding `&score=100` to the all-unknown URL leaves the result at 0%. Only the scenario selector is used. An unknown scenario returns HTTP 400.

### Reusing the PHP engine

From the project root, the following PHP example calculates a synthetic result in memory.

```php
require_once 'src/Database.php';
require_once 'src/ScoringEngine.php';

$engine = new ScoringEngine(Database::connect(), 'business-resilience', 1);
$answers = [];
foreach ($engine->questionIds() as $id) {
    $answers[] = ['question_id' => $id, 'option_id' => 'ready'];
}
$result = $engine->score($answers);
```

- [ScoringEngine](src/ScoringEngine.php) loads one published template ID and version from SQLite. The demo pins v1. The campaign handler derives these values on the server. Missing or draft versions throw OutOfBoundsException. Unsupported scoring rules or inconsistent definitions throw UnexpectedValueException.
- Pass a list containing exactly one pair of string IDs per question. Preserve duplicate entries until validation. InvalidArgumentException rejects duplicates, missing questions, unexpected IDs, unsupported options and extra fields. Do not pass client scores or points.
- Results include template_id, version, score, band, category_scores, priority_risks and recommendations. Each action identifies the question, selected option and recommendation from that version. Priority items appear once, separately from other actions. Remaining applicable answers below maximum are ordered by ascending points, then definition order.
- Divide earned points by applicable maximum points independently overall and per category. Round percentages half up before band lookup. Unknown earns zero and counts towards the maximum. Only employee, premises and supplier permit `na` in v1. Exclude those selections entirely. A zero denominator yields null and an overall label of Unscored. Thresholds remain provisional.

### Future database changes

Keep ordered, reviewed SQL scripts in `database/migrations/` (for example `002_add_sessions.sql`). Git allows SQL there and the baseline schema while ignoring other SQL dumps. Stage 3 has no schema changes or migration runner. Before applying future migrations, implement ordered execution and revision checks, update the PHP and Python schema guards and test upgrades from the previous revision.

## Automated checks

The local virtual environment is already prepared. On a fresh checkout run the first two commands once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest==9.2.0
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use temporary copies and cover exact JSON import, repeat runs, mismatch refusal, published update/delete/replace protection, cross-tenant references, read-only PDO, catalogue output, missing database and runtime checks.

Stage 1 review on 17 December 2026 used Windows, PHP 8.6.1 NTS with SQLite 3.54.1 and Python 3.14.2. Seven tests passed. Both HTTP pages returned 200 locally. PHP 8.3 compatibility remains unverified on that runtime. Confirm production PHP, extensions, persistent private storage, locking, backups and hosting limits before any deployment.

Stage 2 verification on PHP 8.6.1 passed 29 tests including all seven unchanged Stage 1 tests. [Scoring tests](tests/test_scoring.py) exercise PHP against temporary SQLite databases, including a synthetic second version, unpublished and malformed definitions, half-up rounding, band boundaries, N/A, flags, recommendations and invalid inputs. To run these alone use `.\.venv\Scripts\python.exe -m pytest -q tests/test_scoring.py`.

Stage 3 started from 29 passing tests and passed 35 in total on PHP 8.6.1. Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_submissions.py` for the six HTTP tests only. They start temporary loopback servers and cover nested routing, persistence, retries, conflicts, invalid requests, consent, final-write rollback, campaign isolation, published versions and throttling. A separate 375 px Edge browser walkthrough verified navigation and the 93% example under the nested URL.

## Continue with Stage 4 after review

Open [the standalone prototype](prototype/index.html) directly with fictional details. It uses an embedded snapshot, browser scoring and no persistence. Both prototype and questionnaire remain unchanged.

Next implement consultant verification, sessions, tenant provisioning and campaign sharing. Before adding private reads, verify membership for each tenant operation and test cross-tenant denial. See ROADMAP.md for subsequent stages. No pushes, deployment or live email without approval.
