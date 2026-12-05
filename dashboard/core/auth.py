"""Authentication and role-based access control.

- Passwords: salted bcrypt (cost 12). Only the hash is stored.
- Lockout: MAX_ATTEMPTS consecutive failures lock the account until an
  admin unlocks it. A locked account is refused even with the right password.
- Enumeration: a wrong password and an unknown username give the same
  message, and an unknown username still costs one bcrypt check.
- Sessions: idle longer than IDLE_TIMEOUT -> signed out.
- RBAC: every action calls require(); the UI hiding a button is not the check.
"""
from __future__ import annotations
from datetime import datetime, timedelta

import bcrypt

from . import audit
from . import validation as V

MAX_ATTEMPTS = 5
IDLE_TIMEOUT = timedelta(minutes=15)
BCRYPT_COST = 12

GENERIC_FAIL = "Invalid username or password."
LOCKED_MSG = "This account is locked after too many failed attempts. Ask an admin to unlock it."

PERMISSIONS = {
    "viewer":  {"view"},
    "analyst": {"view", "reconstruct", "triage", "download"},
    "admin":   {"view", "reconstruct", "triage", "download", "admin"},
}

# compared against when the username does not exist (equal timing)
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password-0", bcrypt.gensalt(BCRYPT_COST))


class AccessDenied(PermissionError):
    pass


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(BCRYPT_COST)).decode("ascii")


def check_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw((pw or "").encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


def login(cur, username_raw: str, password_raw: str):
    """Returns (user_dict | None, message)."""
    uname = (username_raw or "").strip().lower()[:64]
    try:
        V.username(uname)
    except V.ValidationError:
        check_password(password_raw, _DUMMY_HASH.decode())
        audit.log(cur, uname or "?", "login_fail", detail="malformed username")
        return None, GENERIC_FAIL

    cur.execute("""SELECT analyst_id, username, password_hash, role, failed_attempts, locked
                   FROM analyst WHERE username = %s FOR UPDATE""", (uname,))
    row = cur.fetchone()
    if row is None:
        check_password(password_raw, _DUMMY_HASH.decode())
        audit.log(cur, uname, "login_fail", detail="unknown user")
        return None, GENERIC_FAIL

    aid, name, pw_hash, role, fails, locked = row
    if locked:
        audit.log(cur, name, "login_locked", detail="attempt on locked account")
        return None, LOCKED_MSG

    if not check_password(password_raw, pw_hash):
        fails += 1
        lock = fails >= MAX_ATTEMPTS
        cur.execute("UPDATE analyst SET failed_attempts=%s, locked=%s WHERE analyst_id=%s",
                    (fails, lock, aid))
        audit.log(cur, name, "login_locked" if lock else "login_fail",
                  detail=f"failed attempt {fails}/{MAX_ATTEMPTS}")
        return None, (LOCKED_MSG if lock else GENERIC_FAIL)

    cur.execute("UPDATE analyst SET failed_attempts=0, last_login=now() WHERE analyst_id=%s",
                (aid,))
    audit.log(cur, name, "login_ok")
    return {"analyst_id": aid, "username": name, "role": role}, "ok"


def refresh(cur, user: dict) -> dict | None:
    """Re-read the account on every page run: a locked or deleted account,
    or a changed role, takes effect immediately."""
    cur.execute("SELECT username, role, locked FROM analyst WHERE analyst_id=%s",
                (user["analyst_id"],))
    row = cur.fetchone()
    if row is None or row[2]:
        return None
    return {"analyst_id": user["analyst_id"], "username": row[0], "role": row[1]}


def is_expired(last_seen: datetime | None, now: datetime | None = None) -> bool:
    if last_seen is None:
        return True
    return (now or datetime.now()) - last_seen > IDLE_TIMEOUT


def can(user: dict | None, perm: str) -> bool:
    return bool(user) and perm in PERMISSIONS.get(user.get("role"), set())


def require(cur, user: dict | None, perm: str, alert_id: int | None = None) -> None:
    """Server-side permission check; logs and raises on refusal."""
    if not can(user, perm):
        audit.log(cur, (user or {}).get("username", "anonymous"), "access_denied",
                  alert_id, detail=f"needs '{perm}'")
        raise AccessDenied(f"Your role does not allow '{perm}'.")


# ------------------------------------------------------------ account admin
def create_analyst(cur, actor: dict, username_raw, password_raw, role_raw) -> int:
    require(cur, actor, "admin")
    uname = V.username(username_raw)
    pw = V.password(password_raw)
    r = V.role(role_raw)
    cur.execute("SELECT 1 FROM analyst WHERE username=%s", (uname,))
    if cur.fetchone():
        raise V.ValidationError(f"Username '{uname}' is already taken.")
    cur.execute("""INSERT INTO analyst (username, password_hash, role)
                   VALUES (%s,%s,%s) RETURNING analyst_id""", (uname, hash_password(pw), r))
    new_id = cur.fetchone()[0]
    audit.log(cur, actor["username"], "analyst_create", detail=f"{uname} ({r})")
    return new_id


def set_locked(cur, actor: dict, analyst_id: int, locked: bool) -> None:
    require(cur, actor, "admin")
    if not locked:
        cur.execute("UPDATE analyst SET locked=FALSE, failed_attempts=0 "
                    "WHERE analyst_id=%s RETURNING username", (analyst_id,))
    else:
        if analyst_id == actor["analyst_id"]:
            raise V.ValidationError("You cannot lock your own account.")
        cur.execute("UPDATE analyst SET locked=TRUE WHERE analyst_id=%s RETURNING username",
                    (analyst_id,))
    row = cur.fetchone()
    if row is None:
        raise V.ValidationError("No such analyst.")
    audit.log(cur, actor["username"], "analyst_lock" if locked else "analyst_unlock",
              detail=row[0])


def reverify(cur, actor: dict, password_raw: str) -> bool:
    """Re-check the signed-in admin's password (for maintenance commands)."""
    cur.execute("SELECT password_hash FROM analyst WHERE analyst_id=%s",
                (actor["analyst_id"],))
    row = cur.fetchone()
    return bool(row) and check_password(password_raw, row[0])
