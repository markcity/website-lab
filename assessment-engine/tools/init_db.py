"""Create the local synthetic database. Never reset an existing file."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "var" / "development.sqlite"


def main():
    raw = (ROOT / "templates/business-resilience.v1.json").read_bytes().decode()
    template = json.loads(raw)
    DB.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        if db.execute("PRAGMA user_version").fetchone()[0] == 1:
            row = db.execute(
                "SELECT definition FROM assessment_versions WHERE template_id=? "
                "AND version=? AND published_at IS NOT NULL",
                (template["id"], template["version"]),
            ).fetchone()
            if not row or json.loads(row[0]) != template:
                raise SystemExit("Published version mismatch. Existing database unchanged.")
            print("Already initialised. No changes.")
            return
        if db.execute("SELECT 1 FROM sqlite_schema").fetchone():
            raise SystemExit("Unrecognised database. No changes.")
        schema = (ROOT / "database/schema.sql").read_text(encoding="utf8")
        db.executescript("BEGIN IMMEDIATE;\n" + schema)
        db.execute("INSERT INTO assessment_templates VALUES (?, ?)",
                   (template["id"], template["title"]))
        version = db.execute(
            "INSERT INTO assessment_versions(template_id, version, definition, published_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            (template["id"], template["version"], raw),
        ).lastrowid
        for name in ("Cedar", "Willow"):
            tenant = db.execute("INSERT INTO tenants(name) VALUES (?)", (f"Demo {name}",)).lastrowid
            user = db.execute(
                "INSERT INTO users(first_name, surname, email, verified_at) "
                "VALUES ('Demo', ?, ?, CURRENT_TIMESTAMP)", (name, f"{name.lower()}@example.invalid"),
            ).lastrowid
            db.execute("INSERT INTO tenant_users VALUES (?, ?, 'owner')", (tenant, user))
            db.execute(
                "INSERT INTO campaigns(tenant_id, version_id, slug, title) VALUES (?, ?, ?, ?)",
                (tenant, version, f"demo-{name.lower()}", f"{name} check"),
            )
        db.commit()
    print("Created var/development.sqlite with two synthetic tenants.")


if __name__ == "__main__":
    main()
