# Phase 5 — dashboard, security and validation

The detection backend (`etl/`, `detect/`, `graph/`, `ingest/`, `demo/`) is
unchanged. Phase 5 replaces the dashboard and adds three tables.

## One-time setup (WSL, in the venv)

```bash
cd /mnt/c/Users/abhil/Desktop/DBMS && source .venv/bin/activate
pip install -r requirements.txt          # adds bcrypt + fpdf2
python dashboard/migrate.py              # adds analyst / alert_triage / audit_log,
                                         # then asks for the first admin's password
```

`migrate.py` works on the existing database (no `docker compose down -v`).
On a fresh volume `schema/05_app.sql` also runs automatically.

## Run

```bash
streamlit run dashboard/app.py           # from the repo root -> http://localhost:8501
```

Sign in as the admin, then create analyst / viewer accounts on the **Admin** page.

| Page | What it does |
|---|---|
| Alert queue | Every alert with score, top signal, path, triage status. **Investigate** and **⬇ PDF** per row. Live mode = newest first, auto-refresh. |
| Investigate | Score ring, signal breakdown, **animated attack graph** (built in Neo4j on demand, replayed step by step, path highlighted), triage form, ⬇ report. |
| Live monitor | Lab network map from the listener's data; hosts pulse on new logons, red links raised alerts; event feed. |
| Admin | Add / lock / unlock analysts, audit log, 5 fixed maintenance commands. |

Demo flow: start `ingest/listener.py`, open **Live monitor**, run
`python demo/simulate_attack.py --speed 1`, watch the hosts light up, click
**Investigate alert #…**, press **Build attack graph**.

> Re-running a reconstruction adds the path bonus again (backend behaviour), so
> an alert that already has a stored path is **replayed**: the subgraph is still
> projected into Neo4j and read back for the animation, but the scoring step is skipped.

## Security measures

| Concern | Measure |
|---|---|
| Password theft | Salted bcrypt (cost 12), only hashes stored; lockout after 5 failures; same message for wrong password and unknown user |
| Session left open | Server-side session; 15 min idle timeout; a locked/removed account is signed out on its next click |
| Unauthorised actions | Roles viewer / analyst / admin, checked server-side in every action (`auth.require`) |
| SQL / Cypher injection | Parameterized queries only; no free-text SQL anywhere |
| XSS / CSRF | User and DB text HTML-escaped; graph JSON escapes `<`; Streamlit XSRF protection on, cross-origin refused |
| Information leaks | `showErrorDetails = false`; generic error messages, detail only in server logs |
| Admin misuse | 5 whitelisted commands, each needs password re-entry + confirmation |
| Accountability | Append-only `audit_log` (trigger blocks UPDATE / DELETE / TRUNCATE) |

## Validation layers

| Layer | Where | Checks |
|---|---|---|
| 1. Form | Streamlit widgets | required fields, max lengths, dropdowns for status / role, slider ranges |
| 2. App | `dashboard/core/validation.py` | username pattern, password strength, notes required for a verdict, ≤ 1000 chars, alert exists, numeric ids |
| 3. Database | CHECK / UNIQUE / FK / triggers | role & status whitelists, notes length, verdict-needs-notes, unique username, FKs to alert / analyst, append-only audit |

## Tests

```bash
python tests/run_tests.py                # 30 cases; writes tests/results.md
```

Every case runs inside a transaction that is rolled back, so the loaded data
is never changed. Case 29 briefly starts `ingest/listener.py` if it is not running.

## Files

```
dashboard/app.py            entry: sign-in gate, sidebar, routing
dashboard/core/             auth, validation, audit, alerts, graph, report, maintenance, theme, component
dashboard/views/            login, queue, investigate, live, admin
dashboard/static/           kg.js (graph animation), vis-network.min.js (vendored, offline)
dashboard/migrate.py        apply 05_app.sql + bootstrap admin
schema/05_app.sql           analyst, alert_triage, audit_log (+ append-only trigger)
.streamlit/config.toml      theme + server hardening
tests/run_tests.py          security & validation suite
```
