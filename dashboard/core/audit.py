"""Append-only audit trail (audit_log; UPDATE/DELETE/TRUNCATE blocked by trigger)."""
from __future__ import annotations


def log(cur, username: str, action: str, alert_id: int | None = None,
        detail: str | None = None) -> None:
    cur.execute(
        "INSERT INTO audit_log (username, action, alert_id, detail) VALUES (%s,%s,%s,%s)",
        ((username or "?")[:64], action, alert_id, (detail or None) and detail[:500]),
    )
