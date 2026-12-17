import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INIT = [sys.executable, "tools/init_db.py"]


def run(folder, *args, expected=0):
    result = subprocess.run(args, cwd=folder, capture_output=True, text=True)
    assert result.returncode == expected, result.stdout + result.stderr
    assert not result.stderr
    return result.stdout


@pytest.fixture
def project(tmp_path):
    for file in ("tools/init_db.py", "templates/business-resilience.v1.json",
                 "database/schema.sql", "public/index.php", "public/check.php", "src/Database.php"):
        (tmp_path / file).parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / file, tmp_path / file)
    return tmp_path


@pytest.fixture
def db(project):
    run(project, *INIT)
    connection = sqlite3.connect(project / "var/development.sqlite")
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
    finally:
        connection.close()


def test_import_and_rerun(project, db):
    assert "No changes" in run(project, *INIT)
    raw, = db.execute("SELECT definition FROM assessment_versions").fetchone()
    source = project / "templates/business-resilience.v1.json"
    assert raw == source.read_bytes().decode()
    assert len(json.loads(raw)["questions"]) == 15
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert db.execute("SELECT count(*) FROM tenant_users").fetchone() == (2,)
    source.write_text(raw.replace("Business Resilience Check", "Edited"), encoding="utf8")
    result = subprocess.run(INIT, cwd=project, capture_output=True)
    assert result.returncode and b"mismatch" in result.stderr


@pytest.mark.parametrize("sql", [
    "DELETE FROM assessment_versions",
    "UPDATE assessment_versions SET published_at=NULL",
    "INSERT OR REPLACE INTO assessment_versions SELECT * FROM assessment_versions",
])
def test_published_immutable(db, sql):
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        db.execute(sql)


def test_tenant_boundaries(db):
    db.execute("INSERT INTO respondents(tenant_id,first_name,email) VALUES(1,'Demo','a@example.invalid')")
    sql = """INSERT INTO submissions(tenant_id,campaign_id,version_id,respondent_id,idempotency_key,result)
             VALUES(?,?,1,1,'test','{}')"""
    for pair in [(1, 2), (2, 2)]:
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute(sql, pair)
    db.execute(sql, (1, 1))
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute("INSERT INTO audit_log(tenant_id,actor_id,event_type) VALUES(1,2,'test')")


def test_home(project, db):
    html = run(project, "php", "public/index.php")
    assert "SQLite connected" in html and "Business Resilience Check" in html
    assert "15 questions" in html and "Cedar" not in html and "Willow" not in html
    assert "FAIL" not in run(project, "php", "public/check.php")
    probe = """require 'src/Database.php';
        $db = Database::connect();
        echo $db->query('PRAGMA foreign_keys')->fetchColumn();
        try { $db->exec('DELETE FROM campaigns'); }
        catch (PDOException $e) { echo $e->errorInfo[1]; }"""
    assert run(project, "php", "-r", probe) == "18"  # FK enabled, SQLITE_READONLY (8)


def test_missing_database(project):
    html = run(project, "php", "public/index.php")
    assert "Database unavailable" in html and str(project) not in html
    assert not (project / "var").exists()
    if "pdo_sqlite" not in run(project, "php", "-n", "-m"):
        assert "FAIL" in run(project, "php", "-n", "public/check.php", expected=1)
