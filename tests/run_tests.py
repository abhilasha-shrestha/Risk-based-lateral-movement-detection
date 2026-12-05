"""Security and validation test suite — 30 end-to-end cases.

Runs against the REAL databases (Postgres + Neo4j up, data loaded), but
never changes them: every case runs in its own transaction that is
ROLLED BACK at the end, test accounts are named test_* and vanish with
the rollback, and the Neo4j subgraph is torn down by the reconstruction
itself. Case 29 starts ingest/listener.py briefly if it is not running.

    python tests/run_tests.py            # prints the table, writes tests/results.md
"""
from __future__ import annotations
import socket
import subprocess
import sys
import time
import tomllib
import traceback
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dashboard"))

import psycopg                                         # noqa: E402
from psycopg import errors as E                        # noqa: E402

from core import alerts, auth, audit, component, graph, maintenance as M, report  # noqa: E402
from core import validation as V                       # noqa: E402
from core.db import connect, get_driver                # noqa: E402

PW = "Passw0rd!test"
CASES = []


class Skip(Exception):
    pass


def case(area, text, expected):
    def deco(fn):
        CASES.append((area, text, expected, fn))
        return fn
    return deco


# ------------------------------------------------------------------ helpers
def mk(cur, name, role="analyst", pw=PW, locked=False, fails=0):
    cur.execute("""INSERT INTO analyst (username, password_hash, role, locked, failed_attempts)
                   VALUES (%s,%s,%s,%s,%s) RETURNING analyst_id""",
                (name, auth.hash_password(pw), role, locked, fails))
    return {"analyst_id": cur.fetchone()[0], "username": name, "role": role}


def db_error(conn, cur, sql, params, err):
    """Run sql inside a savepoint; it must fail with `err`."""
    try:
        with conn.transaction():
            cur.execute(sql, params)
    except err as e:
        return type(e).__name__
    raise AssertionError(f"expected {err.__name__}, statement succeeded")


def raises(exc, fn, *a, **kw):
    try:
        fn(*a, **kw)
    except exc as e:
        return str(e)
    raise AssertionError(f"expected {exc.__name__}, call succeeded")


def audit_count(cur, user, action):
    cur.execute("SELECT count(*) FROM audit_log WHERE username=%s AND action=%s",
                (user, action))
    return cur.fetchone()[0]


def any_alert(cur, with_hops=None, lab=False):
    q = "SELECT a.alert_id FROM alert a LEFT JOIN app_user u ON u.user_id=a.causal_user_id WHERE TRUE"
    if lab:
        q += " AND u.origin='lab'"
    if with_hops is True:
        q += " AND EXISTS (SELECT 1 FROM alert_path_hop h WHERE h.alert_id=a.alert_id)"
    q += " ORDER BY a.alert_id DESC LIMIT 1"
    cur.execute(q)
    r = cur.fetchone()
    if not r:
        raise Skip("no suitable alert in the database")
    return r[0]


def campaign_alert(cur):
    """The simulator's campaign: the live-lab alert on a high-sensitivity host
    with the longest stored path (manual SSH sessions give shorter ones)."""
    cur.execute("""SELECT a.alert_id FROM alert a
                   JOIN login_event e ON e.event_id = a.trigger_event_id
                   JOIN host h ON h.host_id = e.dst_host_id
                   JOIN app_user u ON u.user_id = a.causal_user_id
                   WHERE u.origin='lab' AND h.sensitivity='high'
                   ORDER BY (SELECT count(*) FROM alert_path_hop p
                             WHERE p.alert_id = a.alert_id) DESC, a.alert_id DESC
                   LIMIT 1""")
    r = cur.fetchone()
    if not r:
        raise Skip("no lab campaign alert: run demo/simulate_attack.py first")
    return r[0]


def build_graph(cur, user, aid, fresh=True):
    if fresh:   # make reconstruct really run (the rollback restores the stored path)
        cur.execute("DELETE FROM alert_path_hop WHERE alert_id=%s", (aid,))
    with get_driver() as d, d.session() as s:
        return graph.build_attack_graph(cur, s, user, aid)


# ================================================================== LOGIN
@case("Login", "Correct username and password",
      "Signed in, role loaded, login_ok audited")
def t01(conn, cur):
    mk(cur, "test_alice", "analyst")
    user, msg = auth.login(cur, "test_alice", PW)
    assert user and user["role"] == "analyst", msg
    assert audit_count(cur, "test_alice", "login_ok") == 1
    return f"signed in as {user['username']} ({user['role']})"


@case("Login", "Wrong password; unknown username",
      "Same generic message for both")
def t02(conn, cur):
    mk(cur, "test_bob")
    _, m1 = auth.login(cur, "test_bob", "WrongPass1")
    _, m2 = auth.login(cur, "test_nobody_here", "WrongPass1")
    assert m1 == m2 == auth.GENERIC_FAIL, (m1, m2)
    return f'both: "{m1}"'


@case("Login", "Five wrong passwords, then the right one",
      "Locked; correct password refused")
def t03(conn, cur):
    mk(cur, "test_carol")
    for _ in range(5):
        user, msg = auth.login(cur, "test_carol", "WrongPass1")
    assert msg == auth.LOCKED_MSG
    user, msg = auth.login(cur, "test_carol", PW)
    assert user is None and msg == auth.LOCKED_MSG
    cur.execute("SELECT locked, failed_attempts FROM analyst WHERE username='test_carol'")
    locked, fails = cur.fetchone()
    assert locked and fails == 5
    return "locked after 5; right password refused"


@case("Login", "Admin unlocks the account, user signs in",
      "Counter reset to 0, sign-in succeeds")
def t04(conn, cur):
    admin = mk(cur, "test_admin", "admin")
    u = mk(cur, "test_dave", locked=True, fails=5)
    auth.set_locked(cur, admin, u["analyst_id"], False)
    cur.execute("SELECT locked, failed_attempts FROM analyst WHERE username='test_dave'")
    assert cur.fetchone() == (False, 0)
    user, _ = auth.login(cur, "test_dave", PW)
    assert user, "login after unlock failed"
    assert audit_count(cur, "test_admin", "analyst_unlock") == 1
    return "unlocked, counter 0, signed in"


@case("Session", "Idle 16 min; account locked mid-session",
      "Session expired; locked account signed out at once")
def t05(conn, cur):
    now = datetime.now()
    assert auth.is_expired(now - timedelta(minutes=16), now)
    assert not auth.is_expired(now - timedelta(minutes=5), now)
    assert auth.is_expired(None, now)
    u = mk(cur, "test_erin")
    assert auth.refresh(cur, u) is not None
    cur.execute("UPDATE analyst SET locked=TRUE WHERE analyst_id=%s", (u["analyst_id"],))
    assert auth.refresh(cur, u) is None
    return "16 min idle -> expired; lock -> session ended"


@case("Passwords", "Inspect the stored password",
      "bcrypt hash ($2b$12$...), plaintext nowhere")
def t06(conn, cur):
    mk(cur, "test_frank")
    cur.execute("SELECT password_hash, a::text FROM analyst a WHERE username='test_frank'")
    h, whole = cur.fetchone()
    assert h.startswith("$2b$12$") and len(h) == 60
    assert PW not in whole
    assert auth.check_password(PW, h) and not auth.check_password("x" + PW, h)
    return f"{h[:12]}... (60 chars)"


@case("Accounts", 'Password "abc", "abcdefgh"; username "Bob Smith!"',
      "All three rejected (app layer)")
def t07(conn, cur):
    admin = mk(cur, "test_admin", "admin")
    m = [raises(V.ValidationError, auth.create_analyst, cur, admin, "test_gina", "abc", "analyst"),
         raises(V.ValidationError, auth.create_analyst, cur, admin, "test_gina", "abcdefgh", "analyst"),
         raises(V.ValidationError, auth.create_analyst, cur, admin, "Bob Smith!", PW, "analyst")]
    return "3/3 rejected"


@case("Duplicates", "Same username twice; direct SQL duplicate insert",
      "Form error / UniqueViolation")
def t08(conn, cur):
    admin = mk(cur, "test_admin", "admin")
    auth.create_analyst(cur, admin, "test_hank", PW, "viewer")
    m = raises(V.ValidationError, auth.create_analyst, cur, admin, "test_hank", PW, "viewer")
    e = db_error(conn, cur, "INSERT INTO analyst (username, password_hash) VALUES (%s,%s)",
                 ("test_hank", auth.hash_password(PW)), E.UniqueViolation)
    return f'"{m}" / {e}'


# ================================================================== ROLES
@case("Roles", "Viewer tries reconstruct, triage, download",
      "AccessDenied x3, each audited")
def t09(conn, cur):
    v = mk(cur, "test_viewer", "viewer")
    aid = any_alert(cur)
    raises(auth.AccessDenied, graph.build_attack_graph, cur, None, v, aid)
    raises(auth.AccessDenied, alerts.save_triage, cur, v, aid, "investigating", "x")
    raises(auth.AccessDenied, report.prepare, cur, v, aid)
    n = audit_count(cur, "test_viewer", "access_denied")
    assert n == 3, n
    return "3 refused, 3 access_denied rows"


@case("Roles", "Analyst runs admin actions",
      "AccessDenied")
def t10(conn, cur):
    a = mk(cur, "test_analyst", "analyst")
    raises(auth.AccessDenied, M.run, cur, a, "DATABASE_STATS", PW, True)
    raises(auth.AccessDenied, auth.create_analyst, cur, a, "test_x", PW, "admin")
    raises(auth.AccessDenied, auth.set_locked, cur, a, a["analyst_id"], False)
    assert not auth.can(a, "admin")
    return "maintenance, create, unlock all refused"


@case("Admin", "Maintenance with wrong password; without confirmation",
      "Refused x2, maintenance_denied audited")
def t11(conn, cur):
    ad = mk(cur, "test_admin", "admin")
    raises(M.CommandRefused, M.run, cur, ad, "DATABASE_STATS", "WrongPass1", True)
    raises(M.CommandRefused, M.run, cur, ad, "DATABASE_STATS", PW, False)
    n = audit_count(cur, "test_admin", "maintenance_denied")
    assert n == 2, n
    msg, rows = M.run(cur, ad, "DATABASE_STATS", PW, True)       # positive control
    assert rows and audit_count(cur, "test_admin", "maintenance") == 1
    return f"2 refused; correct run OK ({msg})"


@case("Admin", 'Command "DROP_DATABASE" (not in the list of 5)',
      "Rejected")
def t12(conn, cur):
    ad = mk(cur, "test_admin", "admin")
    m = raises(V.ValidationError, M.run, cur, ad, "DROP_DATABASE", PW, True)
    m2 = raises(V.ValidationError, M.run, cur, ad, "DATABASE_STATS; DROP TABLE alert", PW, True)
    assert len(M.COMMANDS) == 5
    return f'"{m}"'


# ================================================================== INJECTION / XSS
@case("Injection", "Username  ' OR '1'='1' --",
      "Sign-in fails")
def t13(conn, cur):
    mk(cur, "test_ivan")
    user, msg = auth.login(cur, "' OR '1'='1' --", "' OR '1'='1' --")
    assert user is None and msg == auth.GENERIC_FAIL
    cur.execute("SELECT count(*) FROM analyst WHERE username = %s", ("' OR '1'='1' --",))
    assert cur.fetchone()[0] == 0
    return "refused; bound parameter matched 0 rows"


@case("Injection", 'Alert id "1; DROP TABLE alert"',
      "Rejected as not a number; table intact")
def t14(conn, cur):
    a = mk(cur, "test_jack")
    cur.execute("SELECT count(*) FROM alert")
    before = cur.fetchone()[0]
    raises(V.ValidationError, V.alert_id, "1; DROP TABLE alert")
    raises(V.ValidationError, alerts.save_triage, cur, a, "1; DROP TABLE alert", "open", "")
    raises(V.ValidationError, report.prepare, cur, a, "1 OR 1=1")
    cur.execute("SELECT to_regclass('alert') IS NOT NULL, (SELECT count(*) FROM alert)")
    ok, after = cur.fetchone()
    assert ok and after == before
    return f"rejected; alert table still has {after} rows"


@case("XSS", "Notes containing <script>alert(1)</script>",
      "Stored as text, shown escaped")
def t15(conn, cur):
    a = mk(cur, "test_kate")
    aid = any_alert(cur)
    payload = "<script>alert(1)</script><img src=x onerror=alert(2)>"
    alerts.save_triage(cur, a, aid, "investigating", payload)
    cur.execute("SELECT notes FROM alert_triage WHERE analyst_id=%s", (a["analyst_id"],))
    stored = cur.fetchone()[0]
    assert stored == payload
    shown = V.esc(stored)
    assert "<script" not in shown and "&lt;script&gt;" in shown and "<img" not in shown
    js = component._json({"label": "</script><script>alert(3)</script>"})
    assert "</script" not in js and "<" not in js
    return "stored verbatim; rendered &lt;script&gt;; graph JSON has no '<'"


@case("Hardening", "Read .streamlit/config.toml",
      "CSRF on, cross-origin refused, error details hidden")
def t16(conn, cur):
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text())
    assert cfg["server"]["enableXsrfProtection"] is True
    assert cfg["server"]["enableCORS"] is True
    assert cfg["client"]["showErrorDetails"] is False
    assert cfg["server"]["maxUploadSize"] <= 1
    return "enableXsrfProtection, enableCORS, showErrorDetails=false"


# ================================================================== VALIDATION
@case("Validation", 'Mark "confirmed" with empty notes (app and SQL)',
      "Rejected / CheckViolation")
def t17(conn, cur):
    a = mk(cur, "test_liam")
    aid = any_alert(cur)
    m = raises(V.ValidationError, alerts.save_triage, cur, a, aid, "confirmed", "   ")
    e = db_error(conn, cur, "INSERT INTO alert_triage (alert_id, analyst_id, status, notes) "
                 "VALUES (%s,%s,'confirmed',NULL)", (aid, a["analyst_id"]), E.CheckViolation)
    return f'"{m[:40]}..." / {e}'


@case("Validation", "Notes of 1001 characters (app and SQL)",
      "Rejected / CheckViolation")
def t18(conn, cur):
    a = mk(cur, "test_mia")
    aid = any_alert(cur)
    long = "x" * 1001
    raises(V.ValidationError, alerts.save_triage, cur, a, aid, "investigating", long)
    e = db_error(conn, cur, "INSERT INTO alert_triage (alert_id, analyst_id, status, notes) "
                 "VALUES (%s,%s,'investigating',%s)", (aid, a["analyst_id"], long), E.CheckViolation)
    alerts.save_triage(cur, a, aid, "investigating", "x" * 1000)        # boundary accepted
    return f"1001 rejected / {e}; 1000 accepted"


@case("Validation", "Triage status 'closed' (app and SQL)",
      "Rejected / CheckViolation")
def t19(conn, cur):
    a = mk(cur, "test_noah")
    aid = any_alert(cur)
    raises(V.ValidationError, alerts.save_triage, cur, a, aid, "closed", "n")
    e = db_error(conn, cur, "INSERT INTO alert_triage (alert_id, analyst_id, status) "
                 "VALUES (%s,%s,'closed')", (aid, a["analyst_id"]), E.CheckViolation)
    e2 = db_error(conn, cur, "UPDATE analyst SET role='superuser' WHERE analyst_id=%s",
                  (a["analyst_id"],), E.CheckViolation)
    return f"{e} (status), {e2} (role)"


@case("Validation", "Triage / graph / download for alert 999999999",
      "Rejected / ForeignKeyViolation")
def t20(conn, cur):
    a = mk(cur, "test_olga")
    bad = 999_999_999
    raises(V.ValidationError, alerts.save_triage, cur, a, bad, "open", "")
    raises(V.ValidationError, graph.build_attack_graph, cur, None, a, bad)
    raises(V.ValidationError, report.prepare, cur, a, bad)
    e = db_error(conn, cur, "INSERT INTO alert_triage (alert_id, analyst_id, status) "
                 "VALUES (%s,%s,'open')", (bad, a["analyst_id"]), E.ForeignKeyViolation)
    return f"3 rejected / {e}"


# ================================================================== EXISTING SCHEMA
@case("Existing schema", "Host sensitivity 'critical'; logon_type 'vpn'",
      "CheckViolation x2")
def t21(conn, cur):
    e1 = db_error(conn, cur, "INSERT INTO host (host_id, sensitivity) VALUES ('test_h','critical')",
                  (), E.CheckViolation)
    cur.execute("SELECT ts FROM login_event LIMIT 1")
    ts = cur.fetchone()[0]
    e2 = db_error(conn, cur, "INSERT INTO login_event (ts, logon_type) VALUES (%s,'vpn')",
                  (ts,), E.CheckViolation)
    return f"{e1}, {e2}"


@case("Existing schema", "Same signal twice on one alert",
      "UniqueViolation")
def t22(conn, cur):
    cur.execute("INSERT INTO alert (score) VALUES (50) RETURNING alert_id")
    aid = cur.fetchone()[0]
    cur.execute("INSERT INTO alert_reason (alert_id, signal, points) VALUES (%s,'new_host',25)",
                (aid,))
    e = db_error(conn, cur, "INSERT INTO alert_reason (alert_id, signal, points) "
                 "VALUES (%s,'new_host',25)", (aid,), E.UniqueViolation)
    return e


@case("Cascade", "Delete an alert with reasons, hops and triage",
      "All child rows removed")
def t23(conn, cur):
    a = mk(cur, "test_pat")
    cur.execute("INSERT INTO alert (score) VALUES (70) RETURNING alert_id")
    aid = cur.fetchone()[0]
    cur.execute("INSERT INTO alert_reason (alert_id, signal, points) VALUES (%s,'new_host',25),"
                "(%s,'after_hours',10)", (aid, aid))
    cur.execute("INSERT INTO alert_path_hop (alert_id, hop_order, event_id) VALUES (%s,0,1),(%s,1,2)",
                (aid, aid))
    alerts.save_triage(cur, a, aid, "investigating", "")
    cur.execute("DELETE FROM alert WHERE alert_id=%s", (aid,))
    cur.execute("""SELECT (SELECT count(*) FROM alert_reason WHERE alert_id=%s),
                          (SELECT count(*) FROM alert_path_hop WHERE alert_id=%s),
                          (SELECT count(*) FROM alert_triage WHERE alert_id=%s)""",
                (aid, aid, aid))
    left = cur.fetchone()
    assert left == (0, 0, 0), left
    return "2 reasons, 2 hops, 1 triage -> 0, 0, 0"


@case("History", "Delete an analyst who has triage records",
      "ForeignKeyViolation (history kept)")
def t24(conn, cur):
    a = mk(cur, "test_quinn")
    alerts.save_triage(cur, a, any_alert(cur), "investigating", "")
    return db_error(conn, cur, "DELETE FROM analyst WHERE analyst_id=%s", (a["analyst_id"],),
                    E.ForeignKeyViolation)


# ================================================================== AUDIT
@case("Audit", "Sign-in, reconstruct, triage, download, admin command",
      "One audit row each, right analyst")
def t25(conn, cur):
    ad = mk(cur, "test_admin", "admin")
    aid = campaign_alert(cur)
    auth.login(cur, "test_admin", PW)
    build_graph(cur, ad, aid)
    alerts.save_triage(cur, ad, aid, "investigating", "")
    report.record_download(cur, ad, aid)
    M.run(cur, ad, "DATABASE_STATS", PW, True)
    got = {a: audit_count(cur, "test_admin", a)
           for a in ("login_ok", "reconstruct", "triage", "download", "maintenance")}
    assert all(v == 1 for v in got.values()), got
    return ", ".join(f"{k}=1" for k in got)


@case("Audit", "UPDATE, DELETE, TRUNCATE on audit_log",
      "Blocked by the trigger")
def t26(conn, cur):
    audit.log(cur, "test_audit", "logout")
    errs = [db_error(conn, cur, "UPDATE audit_log SET username='x' WHERE username='test_audit'",
                     (), E.InsufficientPrivilege),
            db_error(conn, cur, "DELETE FROM audit_log WHERE username='test_audit'",
                     (), E.InsufficientPrivilege),
            db_error(conn, cur, "TRUNCATE audit_log", (), E.InsufficientPrivilege)]
    return "3 blocked (InsufficientPrivilege)"


# ================================================================== BACKEND INTEGRITY
@case("Scoring", "Every alert's reasons add up to its score",
      "Unreconstructed: score = min(100, sum); reconstructed: score >= it")
def t27(conn, cur):
    cur.execute("""
        WITH s AS (
          SELECT a.alert_id, a.score,
                 LEAST(100, COALESCE((SELECT sum(points) FROM alert_reason r
                                      WHERE r.alert_id=a.alert_id),0)) AS base,
                 EXISTS (SELECT 1 FROM alert_path_hop h WHERE h.alert_id=a.alert_id) AS rec
          FROM alert a)
        SELECT count(*),
               count(*) FILTER (WHERE NOT rec AND score <> base),
               count(*) FILTER (WHERE rec AND score < base),
               count(*) FILTER (WHERE base < 50)
        FROM s""")
    n, bad_plain, bad_rec, under = cur.fetchone()
    assert n > 0 and bad_plain == 0 and bad_rec == 0 and under == 0, (n, bad_plain, bad_rec, under)
    return f"{n} alerts consistent, all >= threshold 50"


@case("Graph", "Reconstruct the simulated campaign alert",
      "Rebuilt path = stored path = foothold -> ws-01 -> jump-01 -> fileserver-01; Neo4j 0 nodes")
def t28(conn, cur):
    a = mk(cur, "test_rita")
    aid = campaign_alert(cur)
    before = alerts.chain(alerts.path(cur, aid))         # path stored by earlier runs
    g = build_graph(cur, a, aid)                         # wipe + rebuild from scratch
    stored = alerts.path(cur, aid)
    assert g["chain"] == before, (before, g["chain"])
    drawn = sorted(m["event_id"] for m in g["moves"] if m["on_path"])
    assert drawn == sorted(stored["event_id"].tolist()), (drawn, stored["event_id"].tolist())
    assert g["chain"] == ["foothold", "ws-01", "jump-01", "fileserver-01"], g["chain"]
    assert g["stats"]["left"] == 0
    with get_driver() as d, d.session() as s:
        total = s.run("MATCH (n:Host) RETURN count(n) AS c").single()["c"]
    assert total == 0, total
    return f"alert {aid}: {' -> '.join(g['chain'])}; Neo4j nodes left 0"


@case("Ingest", "Malformed syslog line, non-sshd line, non-auth sshd line",
      "All dropped, no login_event row")
def t29(conn, cur):
    port, started = 5514, None
    with socket.socket() as s:
        up = s.connect_ex(("127.0.0.1", port)) == 0
    if not up:
        started = subprocess.Popen([sys.executable, str(ROOT / "ingest" / "listener.py")],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(40):
            time.sleep(0.25)
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
        else:
            started.kill()
            raise Skip("listener could not be started")
    try:
        ts = datetime.now().strftime("%b %d %H:%M:%S")
        lines = [
            "garbage Accepted password for zz_test from 10.9.9.9 port 22 ssh2",
            f"<38>{ts} test_zz_host cron[11]: Accepted password for zz_test from 10.9.9.9 port 22 ssh2",
            f"<38>{ts} test_zz_host sshd[12]: Connection closed by 10.9.9.9 port 22",
            "\x00\x00\x00",
        ]
        with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
            s.sendall(("\n".join(lines) + "\n").encode())
        time.sleep(1.5)
        cur.execute("""SELECT (SELECT count(*) FROM login_event
                               WHERE dst_host_id='test_zz_host' OR target_user_id='zz_test'),
                              (SELECT count(*) FROM host WHERE host_id='test_zz_host')""")
        rows = cur.fetchone()
        assert rows == (0, 0), rows
    finally:
        if started:
            started.terminate()
            started.wait(5)
    return "4 lines sent, 0 events, 0 hosts" + (" (listener started for the test)" if started else "")


@case("Download", "Alert PDF report contents",
      "Score, reasons, hops and triage notes match the database")
def t30(conn, cur):
    a = mk(cur, "test_sam")
    aid = any_alert(cur, with_hops=True, lab=True)
    alerts.save_triage(cur, a, aid, "confirmed", "Verified lateral movement to file server")
    d = report.report_data(cur, aid)
    cur.execute("SELECT score FROM alert WHERE alert_id=%s", (aid,))
    assert d["score"] == int(cur.fetchone()[0])
    cur.execute("SELECT signal, points FROM alert_reason WHERE alert_id=%s ORDER BY signal", (aid,))
    assert sorted((s, p) for s, p, _ in d["reasons"]) == sorted(cur.fetchall())
    assert len(d["hops"]) == alerts.path(cur, aid).shape[0]
    pdf = report.prepare(cur, a, aid)
    assert pdf[:5] == b"%PDF-"
    for needle in [f"Alert #{aid}", f"{d['score']}/100", "Verified lateral movement",
                   *d["chain"], *[s for s, _, _ in d["reasons"]]]:
        assert needle.encode("latin-1") in pdf, f"missing in PDF: {needle}"
    return f"alert {aid}: {len(pdf) // 1024} KB, {len(d['reasons'])} reasons, {len(d['hops'])} hops"


# ================================================================== runner
GREEN, RED, YEL, DIM, RST = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"


def main():
    rows, passed, skipped = [], 0, 0
    print(f"\nRunning {len(CASES)} security & validation cases against the live databases "
          f"(each in a rolled-back transaction)\n")
    for i, (area, text, expected, fn) in enumerate(CASES, 1):
        conn = connect()
        cur = conn.cursor()
        t0 = time.perf_counter()
        try:
            observed = fn(conn, cur) or ""
            result = "Pass"
            passed += 1
        except Skip as e:
            observed, result = str(e), "Skip"
            skipped += 1
        except Exception as e:
            observed, result = f"{type(e).__name__}: {e}", "Fail"
            if "-v" in sys.argv:
                traceback.print_exc()
        finally:
            conn.rollback()
            conn.close()
        ms = int((time.perf_counter() - t0) * 1000)
        col = GREEN if result == "Pass" else YEL if result == "Skip" else RED
        print(f"{i:>2}. {area:<16} {text[:58]:<58} {col}{result}{RST} {DIM}{ms} ms{RST}")
        print(f"    {DIM}expected: {expected}{RST}")
        print(f"    {DIM}observed: {observed}{RST}")
        rows.append((i, area, text, expected, result, observed))

    total = len(CASES)
    print(f"\n{GREEN if passed == total else RED}{passed} / {total} passed{RST}"
          + (f"  ({skipped} skipped)" if skipped else ""))

    md = [f"# Security and validation tests\n",
          f"**{passed} / {total} passed**" + (f" ({skipped} skipped)" if skipped else "")
          + f" · run {datetime.now():%Y-%m-%d %H:%M} on the live PostgreSQL + Neo4j "
            "databases; every case runs in a transaction that is rolled back.\n",
          "| # | Area | Test case | Expected | Result | Observed |",
          "|---|---|---|---|---|---|"]
    for i, area, text, exp, res, obs in rows:
        cell = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
        md.append(f"| {i} | **{area}** | {cell(text)} | {cell(exp)} | **{res}** | {cell(obs)} |")
    (ROOT / "tests" / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{DIM}written tests/results.md{RST}")
    sys.exit(0 if passed + skipped == total and passed > 0 else 1)


if __name__ == "__main__":
    main()
