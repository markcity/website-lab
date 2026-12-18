"""HTTP tests use only temporary synthetic data and a loopback PHP server."""
import json
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

ROOT = Path(__file__).resolve().parents[1]
SLUG = "projektor-digital"


@pytest.fixture
def site(tmp_path):
    for file in ("tools/init_db.py", "tools/seed_projektor.py", "tools/subdirectory.php",
                 "database/schema.sql", "templates/business-resilience.v1.json",
                 "src/Database.php", "src/Campaign.php", "src/ScoringEngine.php",
                 "public/assessment.php", "public/assessment.js", "public/assessment.css",
                 "public/campaign.php"):
        (tmp_path / file).parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / file, tmp_path / file)
    for _ in range(2):
        subprocess.run([sys.executable, "tools/seed_projektor.py"], cwd=tmp_path, check=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}/invite/assessment/"
    proc = subprocess.Popen(["php", "-d", f"sys_temp_dir={tmp_path}", "-S", f"127.0.0.1:{port}",
                             "-t", "public", "tools/subdirectory.php"],
                            cwd=tmp_path, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.2):
                    break
            except OSError:
                time.sleep(.04)
        with closing(sqlite3.connect(tmp_path / "var/development.sqlite")) as db:
            yield base, db
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def api(site, data=None, slug=SLUG, status=200, headers=None):
    body = data if isinstance(data, bytes) or data is None else json.dumps(data).encode()
    req = Request(site[0] + "campaign.php?campaign=" + slug, body,
                  {"Content-Type": "application/json", **(headers or {})})
    try:
        response = urlopen(req, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        assert response.status == status
        assert response.headers["Cache-Control"] == "no-store"
        result = json.load(response)
        if status != 200:
            assert result == {"error": "Request unavailable"}
        return result


def payload(site, slug=SLUG):
    form = api(site, slug=slug)
    return dict(first_name="Alex", email="alex@example.invalid", consultant_followup=True,
                marketing=False, key="ab" * 32, revision=form["revision"],
                answers=[dict(question_id=q["id"], option_id={"employee": "na", "backup": "unknown"}
                              .get(q["id"], "ready")) for q in form["questions"]])


def counts(db):
    return [db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in ("respondents", "submissions", "answers", "consent_events", "email_queue")]


def test_nested_public_view(site):
    base, db = site
    assert db.execute("SELECT count(*) FROM tenants").fetchone() == (3,)
    for path in ["assessment.php?campaign=" + SLUG, "assessment.css", "assessment.js"]:
        with urlopen(base + path) as resp:
            assert resp.status == 200
    form = api(site)
    assert form["organisation"] == "Projektor Digital"
    assert len(form["questions"]) == 15
    for private in ("points", "email@", "tenant_id", "version_id", "recommendation", "Cedar"):
        assert private not in json.dumps(form)
    api(site, slug="missing", status=404)
    db.execute("UPDATE campaigns SET active=0 WHERE slug=?", (SLUG,))
    db.commit()
    api(site, status=404)


def test_persist_and_retry(site):
    _, db = site
    data = payload(site)
    with ThreadPoolExecutor(2) as pool:
        one, two = pool.map(lambda _: api(site, data), range(2))
    assert one == two and one["score"] == 93
    assert one["priority_risks"][0]["question_id"] == "backup"
    assert not {"request_digest", "email", "respondent_id", "tenant_id", "submission_id"} & one.keys()
    assert counts(db) == [1, 1, 15, 2, 0]
    assert db.execute("SELECT first_name,email FROM respondents").fetchone() == ("Alex", "alex@example.invalid")
    assert db.execute("SELECT purpose,granted,notice_version FROM consent_events ORDER BY purpose").fetchall() == [
        ("consultant_followup", 1, "development-v1"), ("marketing", 0, "development-v1")]
    assert db.execute("SELECT points FROM answers WHERE question_id='employee'").fetchone() == (None,)
    assert db.execute("SELECT points FROM answers WHERE question_id='backup'").fetchone() == (0,)
    score, result = db.execute("SELECT score,result FROM submissions").fetchone()
    saved = json.loads(result)
    saved.pop("request_digest")
    assert score == 93 and saved == one
    api(site, dict(data, email="different@example.invalid"), status=409)
    api(site, dict(data, marketing=True), status=409)
    assert counts(db) == [1, 1, 15, 2, 0]


def test_bad_input(site):
    data = payload(site)
    rows = data["answers"]
    for changes in [dict(answers=rows[:-1]), dict(answers=rows + rows[:1]),
                    dict(answers=[dict(rows[0], option_id="na")] + rows[1:]),
                    dict(answers=[dict(rows[0], question_id="extra")] + rows[1:]),
                    dict(answers=[dict(rows[0], points=99)] + rows[1:]),
                    dict(score=100), dict(first_name="<script>"), dict(email="invalid"),
                    dict(marketing=1), dict(key="short"), dict(consultant_followup=None)]:
        api(site, dict(data, **changes), status=422)
    api(site, b"{", status=422)
    api(site, b"x" * 32769, status=413)
    api(site, data, headers={"Content-Type": "text/plain"}, status=415)
    api(site, data, headers={"Sec-Fetch-Site": "cross-site"}, status=403)
    assert counts(site[1]) == [0] * 5


def test_rollback_on_last_write(site):
    db = site[1]
    db.executescript("""CREATE TRIGGER fail_consent BEFORE INSERT ON consent_events
                      WHEN NEW.purpose='marketing' BEGIN SELECT RAISE(ABORT,'test'); END;""")
    data = payload(site)
    api(site, data, status=503)
    assert counts(db) == [0] * 5
    db.executescript("DROP TRIGGER fail_consent;")
    api(site, data)
    assert counts(db) == [1, 1, 15, 2, 0]


def test_campaign_and_version_isolation(site):
    db = site[1]
    data = payload(site)
    api(site, dict(data, tenant_id=1), status=422)
    api(site, dict(data, version_id=2), status=422)
    api(site, data, slug="demo-cedar", status=409)
    api(site, data)
    old = payload(site, "demo-cedar")
    db.executescript("""
        INSERT INTO assessment_versions(template_id,version,definition,published_at)
        SELECT template_id,2,json_set(definition,'$.version',2,'$.questions[0].options[0].points',9),
               CURRENT_TIMESTAMP FROM assessment_versions WHERE version=1;
        UPDATE campaigns SET version_id=2 WHERE slug='demo-cedar';
    """)
    api(site, old, "demo-cedar", 409)
    new = payload(site, "demo-cedar")
    result = api(site, dict(new, marketing=True, consultant_followup=False), "demo-cedar")
    assert result["version"] == 2 and result["score"] == 94
    assert db.execute("""SELECT t.name,s.version_id FROM submissions s
                       JOIN tenants t ON t.id=s.tenant_id JOIN respondents r
                       ON r.id=s.respondent_id AND r.tenant_id=s.tenant_id ORDER BY s.id""").fetchall() == [
        ("Projektor Digital", 1), ("Demo Cedar", 2)]
    assert counts(db) == [2, 2, 30, 4, 0]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    db.executescript("UPDATE users SET verified_at=NULL;")
    api(site, data, status=404)


def test_throttle(site):
    for _ in range(20):
        api(site, b"{}", status=422)
    api(site, b"{}", status=429)
