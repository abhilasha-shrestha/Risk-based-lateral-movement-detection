"""Layer-2 validation (app). Layer 1 is the form widgets, layer 3 the
database CHECK / UNIQUE / FOREIGN KEY constraints in schema/05_app.sql.
Every check here is repeated in the database, so bypassing the app
still cannot store bad data."""
from __future__ import annotations
import html
import re

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,32}$")
ROLES = ("admin", "analyst", "viewer")
STATUSES = ("open", "investigating", "false_positive", "confirmed")
VERDICTS = ("false_positive", "confirmed")
NOTES_MAX = 1000
PASSWORD_MIN = 8
PASSWORD_MAX = 72          # bcrypt only uses the first 72 bytes


class ValidationError(ValueError):
    """Bad input. The message is safe to show to the user."""


def username(raw) -> str:
    u = (raw or "").strip().lower()
    if not USERNAME_RE.fullmatch(u):
        raise ValidationError("Username must be 3-32 characters: a-z, 0-9 or _.")
    return u


def password(raw) -> str:
    p = raw or ""
    if len(p) < PASSWORD_MIN:
        raise ValidationError(f"Password must be at least {PASSWORD_MIN} characters.")
    if len(p.encode("utf-8")) > PASSWORD_MAX:
        raise ValidationError(f"Password must be at most {PASSWORD_MAX} bytes.")
    if not re.search(r"[A-Za-z]", p) or not re.search(r"\d", p):
        raise ValidationError("Password must contain at least one letter and one digit.")
    return p


def role(raw) -> str:
    if raw not in ROLES:
        raise ValidationError(f"Role must be one of {', '.join(ROLES)}.")
    return raw


def status(raw) -> str:
    if raw not in STATUSES:
        raise ValidationError(f"Status must be one of {', '.join(STATUSES)}.")
    return raw


def notes(status_value: str, raw) -> str | None:
    n = (raw or "").strip()
    if len(n) > NOTES_MAX:
        raise ValidationError(f"Notes must be at most {NOTES_MAX} characters "
                              f"(got {len(n)}).")
    if status_value in VERDICTS and not n:
        raise ValidationError("Notes are required when marking an alert "
                              "false positive or confirmed.")
    return n or None


def alert_id(raw) -> int:
    """Accept only a plain positive integer: '1; DROP TABLE alert' fails here,
    and the value is a bound parameter afterwards anyway."""
    s = str(raw).strip()
    if not s.isdigit() or len(s) > 12:
        raise ValidationError("Alert ID must be a positive whole number.")
    v = int(s)
    if v <= 0:
        raise ValidationError("Alert ID must be a positive whole number.")
    return v


def alert_exists(cur, aid: int) -> int:
    cur.execute("SELECT 1 FROM alert WHERE alert_id = %s", (aid,))
    if cur.fetchone() is None:
        raise ValidationError(f"Alert #{aid} does not exist.")
    return aid


def esc(value) -> str:
    """HTML-escape anything that came from the database or a user before
    it goes into custom HTML (st.markdown with unsafe_allow_html)."""
    return html.escape("" if value is None else str(value), quote=True)
