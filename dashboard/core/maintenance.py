"""Admin maintenance — exactly five fixed commands, no free-form SQL.

Each run re-verifies the admin's password and needs an explicit
confirmation; refusals and runs are both written to the audit log."""
from __future__ import annotations
import os
import subprocess
from datetime import datetime

from . import audit, auth
from . import validation as V
from .db import ROOT

COMMANDS = {
    "DATABASE_STATS":     "Row counts and on-disk size of every project table",
    "CREATE_BACKUP":      "Consistent pg_dump of the database into backups/",
    "ANALYZE_TABLES":     "Refresh planner statistics (ANALYZE) on the core tables",
    "VERIFY_GRAPH_EMPTY": "Confirm Neo4j holds no Host nodes at rest (on-demand proof)",
    "RUN_MIGRATIONS":     "Re-apply schema/05_app.sql (idempotent)",
}

TABLES = ("app_user", "host", "login_event", "user_host_baseline", "alert",
          "alert_reason", "alert_path_hop", "redteam_label",
          "analyst", "alert_triage", "audit_log")
PG_CONTAINER = "lmd-postgres"          # container_name in docker-compose.yml


class CommandRefused(PermissionError):
    pass


def run(cur, user: dict, command: str, password: str, confirmed: bool, driver=None):
    """Returns (summary_text, optional DataFrame-like rows)."""
    auth.require(cur, user, "admin")
    if command not in COMMANDS:
        audit.log(cur, user["username"], "maintenance_denied", detail="unknown command")
        raise V.ValidationError("Unknown command. Only the listed commands can be run.")
    if not confirmed:
        audit.log(cur, user["username"], "maintenance_denied", detail=f"{command}: not confirmed")
        raise CommandRefused("Tick the confirmation box to run this command.")
    if not auth.reverify(cur, user, password):
        audit.log(cur, user["username"], "maintenance_denied", detail=f"{command}: bad password")
        raise CommandRefused("Password check failed.")

    result = _COMMANDS_IMPL[command](cur, driver)
    audit.log(cur, user["username"], "maintenance", detail=command)
    return result


def _stats(cur, _driver):
    rows = []
    for t in TABLES:                      # fixed whitelist -> safe identifiers
        cur.execute(f"SELECT count(*), pg_size_pretty(pg_total_relation_size('{t}')) FROM {t}")
        n, size = cur.fetchone()
        rows.append({"table": t, "rows": n, "size": size})
    cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
    return f"Database size {cur.fetchone()[0]}", rows


def _backup(_cur, _driver):
    out_dir = ROOT / "backups"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"lateral_{datetime.now():%Y%m%d_%H%M%S}.dump"
    with open(out, "wb") as fh:
        # fixed argument list, no shell
        proc = subprocess.run(
            ["docker", "exec", PG_CONTAINER, "pg_dump",
             "-U", os.environ.get("PGUSER", "lmd"),
             "-d", os.environ.get("PGDATABASE", "lateral"), "-Fc"],
            stdout=fh, stderr=subprocess.PIPE, timeout=600)
    if proc.returncode != 0:
        out.unlink(missing_ok=True)
        raise RuntimeError("pg_dump failed: " + proc.stderr.decode(errors="replace")[:300])
    return f"Backup written: backups/{out.name} ({out.stat().st_size / 1e6:.1f} MB)", None


def _analyze(cur, _driver):
    for t in TABLES:
        cur.execute(f"ANALYZE {t}")
    return f"ANALYZE done on {len(TABLES)} tables", None


def _graph_empty(_cur, driver):
    with driver.session() as s:
        n = s.run("MATCH (n:Host) RETURN count(n) AS c").single()["c"]
    return (f"Neo4j Host nodes at rest: {n}" + ("  (empty, as designed)" if n == 0 else
            "  (a reconstruction may be running)")), None


def _migrate(cur, _driver):
    cur.execute((ROOT / "schema" / "05_app.sql").read_text())
    return "schema/05_app.sql applied", None


_COMMANDS_IMPL = {
    "DATABASE_STATS": _stats, "CREATE_BACKUP": _backup, "ANALYZE_TABLES": _analyze,
    "VERIFY_GRAPH_EMPTY": _graph_empty, "RUN_MIGRATIONS": _migrate,
}
