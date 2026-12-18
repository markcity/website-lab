import sqlite3
import subprocess
import sys
import contextlib
result = subprocess.run([sys.argv[1], "cms", "-decrypt", "-binary", "-inform", "DER",
                         "-in", sys.argv[2], "-inkey", sys.argv[3], "-passin", "stdin"],
                        input=sys.stdin.buffer.read(), stdout=subprocess.PIPE,
                        check=True)
with contextlib.closing(sqlite3.connect(":memory:")) as db:
    db.deserialize(result.stdout)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA query_only=ON")
    if (db.execute("PRAGMA application_id").fetchone() != (0x41535447,)
        or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
        or db.execute("PRAGMA foreign_key_check").fetchall()):
        raise SystemExit("Invalid staging backup")
    print("Verified staging backup. Schema", db.execute("PRAGMA user_version").fetchone()[0])
    for table in ("submissions", "answers", "consent_events"):
        print(table, db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
