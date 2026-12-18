import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import init_staging


def snapshot(source):
    return subprocess.run(
        ["php", "-d", f"sys_temp_dir={source.parent}", str(ROOT / "deployment/backup/snapshot.php"),
         str(source)], capture_output=True,
    )


def test_snapshot_includes_committed_wal_data_only(tmp_path):
    source = tmp_path / "test.sqlite"
    init_staging.initialise(source)
    with closing(sqlite3.connect(source)) as live:
        live.execute("PRAGMA journal_mode=WAL")
        live.execute("UPDATE tenants SET name='Synthetic committed'")
        live.commit()
        live.execute("UPDATE tenants SET name='Pending change'")
        result = snapshot(source)
        assert result.returncode == 0, result.stderr
        live.rollback()
    copy = tmp_path / "copy.sqlite"
    copy.write_bytes(result.stdout)
    with closing(sqlite3.connect(copy)) as restored:
        assert restored.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
        assert restored.execute("SELECT name FROM tenants").fetchall() == [("Synthetic committed",)]


def test_snapshot_rejects_unmarked_database(tmp_path):
    source = tmp_path / "other.sqlite"
    with closing(sqlite3.connect(source)) as db:
        db.execute("CREATE TABLE other (id INTEGER)")
    result = snapshot(source)
    assert result.returncode != 0
    assert not result.stdout
