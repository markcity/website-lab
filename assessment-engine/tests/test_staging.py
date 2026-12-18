"""Exercise the actual release ZIPs under a nested, disposable web root."""
import base64
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import init_staging
import package_staging
import generate_htpasswd


def test_archives(tmp_path):
    package_staging.build(tmp_path)
    with ZipFile(tmp_path / "assessment-public.zip") as public:
        assert set(public.namelist()) == {".htaccess", "index.php", "assessment.php", "campaign.php", "compatibility.php"}
        auth = public.read(".htaccess").decode()
        assert 'AuthUserFile "/var/www/assessment-private/.htpasswd"' in auth
        assert "Require valid-user" in auth and "AuthType Basic" in auth
        assert b"'/var/www/assessment-private'" in public.read("index.php")
    with ZipFile(tmp_path / "assessment-private.zip") as private:
        assert set(private.namelist()) == {
            "app/assessment.php", "app/assessment.js", "app/assessment.css",
            "app/campaign.php", "app/compatibility.php", "src/Database.php",
            "src/ScoringEngine.php", "src/Campaign.php", "staging.json",
        }
        assert json.loads(private.read("staging.json")) == {
            "environment": "staging", "database": "/var/www/assessment-private/var/staging.sqlite",
        }


def test_password_file(tmp_path, monkeypatch, capsys):
    target = tmp_path / ".htpasswd"
    password = secrets.token_hex(16)
    monkeypatch.setattr(generate_htpasswd, "OUT", target)
    monkeypatch.setattr("builtins.input", lambda _: "reviewer")
    monkeypatch.setattr(generate_htpasswd.getpass, "getpass", lambda _: password)
    generate_htpasswd.main()
    entry = target.read_bytes()
    assert entry.startswith(b"reviewer:$2y$12$") and entry.endswith(b"\n")
    assert password.encode() not in entry and password not in capsys.readouterr().out
    with pytest.raises(SystemExit, match="overwrite"):
        generate_htpasswd.main()
    assert target.read_bytes() == entry


def test_invalid_username(tmp_path, monkeypatch):
    target = tmp_path / ".htpasswd"
    monkeypatch.setattr(generate_htpasswd, "OUT", target)
    monkeypatch.setattr("builtins.input", lambda _: "invalid:name")
    with pytest.raises(SystemExit):
        generate_htpasswd.main()
    assert not target.exists()


def test_seed_is_fresh_and_exclusive(tmp_path):
    path = tmp_path / "stage.sqlite"
    init_staging.initialise(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT slug FROM campaigns").fetchall() == [("staging-demo",)]
        assert db.execute("SELECT email FROM users").fetchall() == [("staging@example.invalid",)]
        for table in ("respondents", "submissions", "answers", "consent_events", "email_queue"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT definition FROM assessment_versions").fetchone()[0] == (
            ROOT / "templates/business-resilience.v1.json").read_bytes().decode()
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        init_staging.initialise(path)
    assert before == path.read_bytes()


@pytest.fixture
def stage(tmp_path, monkeypatch, request):
    web = tmp_path / "useful.website"
    public = web / "assessment-test"
    mode = getattr(request, "param", "custom")
    private = {"custom": tmp_path / "custom-runtime", "default": tmp_path / "assessment-private",
               "unsafe": web / "unsafe-runtime"}[mode]
    database = private / "var/staging.sqlite" if mode == "default" else tmp_path / "separate-data/custom.sqlite"
    init_staging.initialise(database)
    package_staging.build(tmp_path)
    for name, dest in [("public", public), ("private", private)]:
        with ZipFile(tmp_path / f"assessment-{name}.zip") as archive:
            archive.extractall(dest)
    config = private / "staging.json"
    password = secrets.token_hex(16)
    monkeypatch.setattr(generate_htpasswd, "OUT", private / ".htpasswd")
    monkeypatch.setattr("builtins.input", lambda _: "reviewer")
    monkeypatch.setattr(generate_htpasswd.getpass, "getpass", lambda _: password)
    generate_htpasswd.main()
    assert password not in config.read_text()
    settings = json.loads(config.read_text())
    settings["database"] = str(database)
    config.write_text(json.dumps(settings))
    # Simulate the TLS flag from a web server. No such override is packaged.
    (tmp_path / "router.php").write_text(
        "<?php if (!isset($_GET['plain'])) { $_SERVER['HTTPS']='on'; }"
        "if (isset($_GET['simulateApache'])) { $_SERVER['AUTH_TYPE']='Basic';"
        "$_SERVER['REMOTE_USER']='reviewer'; } return false;"
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    proc = subprocess.Popen(["php", "-S", f"127.0.0.1:{port}", "-t", str(web), "router.php"],
                            cwd=tmp_path, stderr=subprocess.DEVNULL,
                            env={**os.environ, "ASSESSMENT_PRIVATE_DIR": "" if mode == "default" else str(private)})
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.2):
                    break
            except OSError:
                time.sleep(.04)
        yield SimpleNamespace(url=f"http://127.0.0.1:{port}/assessment-test/", password=password,
                              config=config, settings=settings, public=public, database=database)
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def fetch(stage, path="", expected=200, auth=True, data=None):
    headers = {"Content-Type": "application/json"}
    if auth:
        password = stage.password if auth is True else auth
        headers["Authorization"] = "Basic " + base64.b64encode(f"reviewer:{password}".encode()).decode()
    req = Request(stage.url + path, None if data is None else json.dumps(data).encode(), headers)
    try:
        response = urlopen(req, timeout=8)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.status == expected, (path, response.status)
        if expected == 401:
            assert response.headers["WWW-Authenticate"].startswith("Basic ")
        text = response.read().decode()
        assert str(stage.config.parent) not in text
        assert stage.password not in text
        return text


API = "campaign.php?campaign=staging-demo"


def test_access_gate(stage):
    for path in ["", "index.php", "assessment.php", API, "index.php?asset=js",
                 "index.php?asset=css", "compatibility.php"]:
        fetch(stage, path, 401, auth=False)
    fetch(stage, API, 401, auth=False, data={})
    fetch(stage, API, 401, auth="incorrect")
    fetch(stage, "?plain", 403, auth=False)
    for path in ["check.php", "scoring.php", "assessment.js", "staging.json", "staging.sqlite"]:
        fetch(stage, path, 404)
    assert not (stage.database.parent / "throttle.sqlite").exists()


def test_old_runtime_reports_version_only_after_login(stage):
    # Exercise the rejection branch in the temporary package without a second PHP runtime.
    index = stage.public / "index.php"
    index.write_text(index.read_text().replace("PHP_VERSION_ID < 80300", "70200 < 80300"))
    fetch(stage, "compatibility.php", 401, auth=False)
    assert "requires PHP 8.3" in fetch(stage, "compatibility.php", 503)
    assert "requires PHP 8.3" in fetch(stage, API, 503)
    assert not (stage.database.parent / "throttle.sqlite").exists()


def test_apache_identity_and_missing_credentials(stage):
    assert "Restricted staging" in fetch(stage, "?simulateApache", auth=False)
    req = Request(stage.url, headers={"Remote-User": "reviewer", "Auth-Type": "Basic"})
    with pytest.raises(HTTPError) as error:
        urlopen(req, timeout=5)
    assert error.value.code == 401
    (stage.config.parent / ".htpasswd").unlink()
    fetch(stage, API, 503)


def test_staging_submission(stage):
    assert "Restricted staging" in fetch(stage)
    assert 'data-campaign="staging-demo"' in fetch(stage, "assessment.php")
    assert "campaign.php?" in fetch(stage, "index.php?asset=js")
    assert "--forest" in fetch(stage, "index.php?asset=css")
    summary = fetch(stage, "compatibility.php")
    assert "FAIL" not in summary and "PASS SQLite JSON" in summary
    assert "PASS Staging schema and reversible write" in summary
    for slug in ["projektor-digital", "demo-cedar"]:
        fetch(stage, "campaign.php?campaign=" + slug, 404)
    form = json.loads(fetch(stage, API))
    assert form["organisation"] == "Fictional Staging Studio"
    payload = dict(first_name="Demo", email="demo@example.invalid", marketing=False,
                   consultant_followup=False, revision=form["revision"], key=secrets.token_hex(32),
                   answers=[dict(question_id=q["id"], option_id="ready") for q in form["questions"]])
    assert json.loads(fetch(stage, API, data=payload))["score"] == 100
    assert (stage.database.parent / "throttle.sqlite").is_file()
    with closing(sqlite3.connect(stage.database)) as db:
        assert db.execute("SELECT count(*) FROM submissions").fetchone() == (1,)
        assert db.execute("SELECT notice_version FROM consent_events").fetchall() == [("staging-v1",)] * 2
        assert not db.execute("SELECT * FROM email_queue").fetchall()
        assert not db.execute("SELECT 1 FROM sqlite_schema WHERE name='staging_write_probe'").fetchone()


def test_fail_closed(stage):
    for env in ["development", "production", "unknown"]:
        stage.config.write_text(json.dumps(dict(stage.settings, environment=env)))
        fetch(stage, API, 503)
    stage.config.write_text(json.dumps(dict(stage.settings, database=str(stage.public / "unsafe.sqlite"))))
    fetch(stage, API, 503)
    assert not (stage.public / "unsafe.sqlite").exists()
    stage.config.write_text("{}")
    fetch(stage, expected=503)
    stage.config.unlink()
    fetch(stage, "compatibility.php", 503)


def test_database_misconfiguration(stage):
    with closing(sqlite3.connect(stage.database)) as db:
        db.execute("PRAGMA application_id=0")
    fetch(stage, API, 503)
    assert "FAIL" in fetch(stage, "compatibility.php", 503)
    stage.database.unlink()
    assert "FAIL Database readable" in fetch(stage, "compatibility.php", 503)
    fetch(stage, API, 503)
    assert not stage.database.exists()


@pytest.mark.parametrize("stage", ["default"], indirect=True)
def test_default_private_directory(stage):
    assert "Restricted staging" in fetch(stage)
    assert "PASS Staging campaign" in fetch(stage, "compatibility.php")


@pytest.mark.parametrize("stage", ["unsafe"], indirect=True)
def test_reject_private_directory_inside_web_root(stage):
    fetch(stage, expected=503)
    fetch(stage, API, 503)
