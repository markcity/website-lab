"""Create a fresh staging fixture without reading any development database."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "var/staging/staging.sqlite"


def initialise(path=DB):
    raw = (ROOT / "templates/business-resilience.v1.json").read_bytes().decode()
    template = json.loads(raw)
    schema = (ROOT / "database/schema.sql").read_text(encoding="utf8")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Reserve exclusively, including when a previous file contains submissions.
    path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("BEGIN IMMEDIATE;\n" + schema)
        db.execute("PRAGMA application_id=0x41535447")
        db.execute("INSERT INTO assessment_templates VALUES (?,?)", (template["id"], template["title"]))
        version = db.execute(
            "INSERT INTO assessment_versions(template_id,version,definition,published_at) "
            "VALUES (?,?,?,CURRENT_TIMESTAMP)", (template["id"], template["version"], raw)
        ).lastrowid
        tenant = db.execute("INSERT INTO tenants(name) VALUES ('Fictional Staging Studio')").lastrowid
        owner = db.execute(
            "INSERT INTO users(first_name,surname,email,verified_at) "
            "VALUES ('Demo','Tester','staging@example.invalid',CURRENT_TIMESTAMP)"
        ).lastrowid
        db.execute("INSERT INTO tenant_users VALUES (?,?,'owner')", (tenant, owner))
        db.execute("INSERT INTO campaigns(tenant_id,version_id,slug,title) "
                   "VALUES (?,?,'staging-demo','Synthetic staging assessment')", (tenant, version))
        db.commit()


if __name__ == "__main__":
    try:
        initialise()
    except FileExistsError:
        raise SystemExit("Staging file already exists. Refusing to overwrite it.")
    print("Created var/staging/staging.sqlite with only staging-demo and no submissions.")
