"""Apply schema/05_app.sql to an EXISTING database (no `down -v` needed)
and create the first admin account if there is none.

    python dashboard/migrate.py                       # prompts for the admin password
    python dashboard/migrate.py --admin-user admin    # choose the username
"""
from __future__ import annotations
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import auth, audit                     # noqa: E402
from core import validation as V                 # noqa: E402
from core.db import ROOT, transaction            # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--admin-user", default="admin")
    args = ap.parse_args()

    with transaction() as cur:
        cur.execute((ROOT / "schema" / "05_app.sql").read_text())
        print("schema/05_app.sql applied (analyst, alert_triage, audit_log)")
        cur.execute("SELECT count(*) FROM analyst WHERE role = 'admin'")
        if cur.fetchone()[0]:
            print("an admin account already exists; nothing else to do")
            return

    uname = V.username(args.admin_user)
    while True:
        pw = getpass.getpass(f"Password for new admin '{uname}': ")
        try:
            V.password(pw)
        except V.ValidationError as e:
            print(f"  {e}")
            continue
        if getpass.getpass("Repeat password: ") != pw:
            print("  passwords do not match")
            continue
        break
    with transaction() as cur:
        cur.execute("INSERT INTO analyst (username, password_hash, role) VALUES (%s,%s,'admin')",
                    (uname, auth.hash_password(pw)))
        audit.log(cur, "migrate.py", "analyst_create", detail=f"{uname} (admin, bootstrap)")
    print(f"admin '{uname}' created. Sign in at http://localhost:8501")


if __name__ == "__main__":
    main()
