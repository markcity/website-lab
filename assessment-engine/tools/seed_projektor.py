"""Opt-in fixture for the local development database only."""
from contextlib import closing
import sqlite3
from init_db import DB, main as initialise


def seed():
    initialise()
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM campaigns WHERE slug='projektor-digital'").fetchone():
            print("Projektor campaign already exists. No changes.")
            return
        version, = db.execute(
            "SELECT id FROM assessment_versions WHERE template_id='business-resilience' "
            "AND version=1 AND published_at IS NOT NULL"
        ).fetchone()
        tenant = db.execute("INSERT INTO tenants(name) VALUES ('Projektor Digital')").lastrowid
        user = db.execute(
            "INSERT INTO users(first_name,surname,email,verified_at) "
            "VALUES ('Demo','Consultant','projektor@example.invalid',CURRENT_TIMESTAMP)"
        ).lastrowid
        db.execute("INSERT INTO tenant_users VALUES (?,?,'owner')", (tenant, user))
        db.execute("INSERT INTO campaigns(tenant_id,version_id,slug,title) "
                   "VALUES (?,?,'projektor-digital','Projektor Digital test')", (tenant, version))
    print("Created Projektor Digital development campaign.")


if __name__ == "__main__":
    seed()
