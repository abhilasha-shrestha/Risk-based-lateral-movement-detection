# Alerts: what triggers them, how they are processed, how to watch them

This guide covers three things:

1. Which test cases raise an alert.
2. How the backend turns a login into an alert.
3. Where each piece of information is stored, and how to watch the database update while events arrive.

All commands run from **WSL**, in the project folder, with the venv active:

```bash
cd /mnt/c/Users/abhil/Desktop/DBMS && source .venv/bin/activate
docker compose up -d          # Postgres (lmd-postgres) + Neo4j (lmd-neo4j)
```

---

## 1. How a score is built

An event's score is the sum of the points of every signal that fires, capped at 100.
An **alert is created when the score reaches 50** (`THRESHOLD` in `detect/signals.py`).

| Signal | Points | Fires when |
|---|---|---|
| `new_host` | 25 | the (user, host) pair is not in `user_host_baseline` |
| `new_host_for_role` | 10 | the host is new to the user **and** no one with that role used it before 2010-03-01 |
| `unusual_time` | 15 | the hour is outside the user's usual hours in the baseline |
| `after_hours` | 10 | the hour (IST) is 22:00 or later, or before 06:00 |
| `rapid_movement` | 20 | the user logged on to 3 or more distinct hosts within 15 min (this logon included) |
| `failed_then_success` | 25 | 3 or more failed logons for the same user and host in the 15 min before this success |
| `sensitive_destination` | 20 | the destination host has `sensitivity = 'high'` |
| `credential_switch` | 15 | the acting user is not the account that was used |
| `privilege_escalation` | 20 | an `ITAdmin` account was used by another user |
| `dormant_account` | 10 | the user's previous successful logon was more than 30 days earlier |
| `terminated_user` | 30 | the logon happened after the user's termination date |

For `ITAdmin` users, `new_host` and `rapid_movement` count half, unless the destination is a high-sensitivity host.

After an alert is reconstructed, `graph/reconstruct.py` adds a **path bonus**:
+10 for every hop beyond the second, +15 if the path ends on a sensitive host, and +15 if it contains a credential switch. The score is still capped at 100.

### What this means for the lab users

The lab users (`alice`, `bob`, `root`, and any unknown user the listener creates) have role `LabUser`. They never appear in the baseline, which was built from CERT data for Jan–Feb 2010. As a result:

- **Every successful lab login starts at 35 points** (`new_host` 25 + `new_host_for_role` 10). That is below the threshold, so a single normal login never alerts.
- These signals **cannot fire** for lab logins: `unusual_time` (lab users have no baseline hours), `credential_switch` and `privilege_escalation` (the listener sets source user = target user), and `terminated_user` (lab users have no termination date).
- Any **one** extra signal worth 15 or more is enough to raise an alert: `failed_then_success`, `sensitive_destination` or `rapid_movement`. `after_hours` and `dormant_account` are worth 10 each, so you need **both** of them.
- Failed logons are stored but **not scored**. Only successful logons are scored.

---

## 2. Test cases: live lab (listener + simulator or real SSH)

Lab hosts are listed in `lab/lab_topology.json`. Sensitivities: `foothold`, `ws-01` and `ws-02` are low, `jump-01` is medium, and `fileserver-01` is **high**.

### 2a. The scripted attack: `python demo/simulate_attack.py --speed 1`

Assume the run happens during the day, nothing ran in the hour before it, and the user's last login was less than 30 days ago.

| # | Step | Signals fired | Score | Alert? |
|---|---|---|---|---|
| 1 | alice logs on to ws-01 from foothold | new_host, new_host_for_role | 35 | no |
| 2 | 4 failed logons for bob on ws-01 | none (failures are not scored) | – | no |
| 3 | bob logs on to ws-01 successfully | new_host, new_host_for_role, **failed_then_success** | **60** | **YES** |
| 4 | bob moves ws-01 → jump-01 | new_host, new_host_for_role (2 hosts in 15 min, not enough for rapid_movement) | 35 | no |
| 5 | bob moves jump-01 → fileserver-01 | new_host, new_host_for_role, **sensitive_destination**, **rapid_movement** (3 hosts) | **75** | **YES** |
| 6 | Reconstruct the step-5 alert | path foothold → ws-01 → jump-01 → fileserver-01: 3 hops (+10) ending on a sensitive host (+15) | **100** | updated |

### 2b. Other cases that raise an alert (type them by hand on the lab or WSL)

| # | Test case | How to do it | Signals | Score | Alert? |
|---|---|---|---|---|---|
| A1 | **Brute force then success** on any host | `ssh bob@ws-02`: wrong password 3+ times, then the correct one | base + failed_then_success | 60 | **YES** |
| A2 | **Direct login to the sensitive host** | `ssh alice@fileserver-01` (correct password, first try) | base + sensitive_destination | 55 | **YES** |
| A3 | **Rapid movement**: 3 different hosts within 15 min | `alice`: ws-01, then ws-02, then jump-01 | base + rapid_movement on the 3rd host | 55 | **YES** (on the 3rd login) |
| A4 | **Brute force on the sensitive host** | wrong password 3+ times, then the correct one, on fileserver-01 | base + failed_then_success + sensitive_destination | 80 | **YES** |
| A5 | **Full chain** (the same as 2a by hand) | follow `attack/demo_runbook.md` | see 2a | 60 / 75 → 100 | **YES** (2 alerts) |
| A6 | **After-hours login on a dormant account** | log in between 22:00 and 06:00 as a user whose last successful login was 30+ days ago | base + after_hours + dormant_account | 55 | **YES** |
| A7 | **Re-running the simulator within 15 min** | run `simulate_attack.py` twice in a row | every bob login now sees 3+ hosts in the window (rapid_movement) | ws-01: 80, jump-01: 55, fileserver-01: 75 | **YES** (3 alerts in the 2nd run) |
| A8 | **Unknown user** brute force | `ssh mallory@ws-01`: wrong 3+ times, then right (if the account exists on the VM) | the listener creates `mallory` as LabUser; same as A1 | 60 | **YES** |

### 2c. Cases that do **not** raise an alert (for contrast)

| # | Test case | Score | Why not |
|---|---|---|---|
| N1 | Normal login (`ssh alice@ws-01`, correct password) | 35 | only the two "new host" signals fire |
| N2 | 2 wrong passwords, then the correct one | 35 | failed_then_success needs 3 or more failures |
| N3 | Normal login after hours (22:00–06:00) | 45 | after_hours (+10) alone is not enough |
| N4 | Two hosts within 15 min (ws-01 → jump-01) | 35 | rapid_movement needs 3 hosts |
| N5 | Only failed logins, never a success | – | failures are stored but never scored |
| N6 | Malformed syslog line, non-sshd line, `logger` test line | – | the listener drops it; no row is written (test 29) |

> These numbers depend on the clock. If you run a "no" case between 22:00 and 06:00, add 10 points.

---

## 3. Test cases: batch data (CERT + synthetic)

`python detect/score.py` scores every successful logon after 2010-03-01 in one pass. That produces about **977 alerts**. They come from three groups:

| Group | What generates it | Typical signals |
|---|---|---|
| **Synthetic campaigns** (20 campaigns, 4–6 hops each, `redteam_label.source='synthetic'`) | `etl/synthesize.py`: 4 failed logons then entry, a credential switch from hop 2 on, the last hop on a high-sensitivity host, started after hours | entry hop: failed_then_success + new_host + after_hours. Later hops: credential_switch + new_host (+ rapid_movement from the 3rd victim hop, + sensitive_destination on the last hop, + privilege_escalation if the victim is ITAdmin) |
| **CERT scenario-3 insiders** (`source='cert-scenario-3'`) | real CERT behaviour: logins after termination, at unusual hours, on new hosts | terminated_user, unusual_time, after_hours, new_host, dormant_account |
| **Normal CERT users** (false positives) | real users touching new hosts at odd hours | new_host + unusual_time + after_hours, and similar |

To see which signal combinations actually produced the alerts:

```sql
-- alerts per signal combination
SELECT combo, count(*) FROM (
  SELECT alert_id, string_agg(signal, ' + ' ORDER BY points DESC) AS combo
  FROM alert_reason GROUP BY alert_id) x
GROUP BY combo ORDER BY 2 DESC LIMIT 20;
```

> `tests/run_tests.py` (30 cases) does **not** leave alerts behind. Every case runs in a transaction that is rolled back. Case 27 checks that every alert's reasons add up to its score, and case 28 checks the reconstructed path of the simulator's alert.

---

## 4. How the backend processes an alert

```
 lab VM sshd ──rsyslog TCP──▶ ingest/listener.py :5514
 (or demo/simulate_attack.py)        │
                                     │ 1. parse   (SYSLOG_RE + SSH_RE: Accepted/Failed, user, from-ip)
                                     │ 2. store   INSERT login_event  (+ host / app_user if new)  → COMMIT
                                     │ 3. score   (successful logons only) detect/score.py::score_incremental
                                     │            ├─ build tmp_pts: one row per fired signal (SQL over
                                     │            │  login_event, v_login_enriched, user_host_baseline)
                                     │            └─ if sum ≥ 50 → INSERT alert + one alert_reason per signal
                                     │                                             → COMMIT
                                     ▼
                         prints  "*** ALERT #N score S user U -> HOST ***"
                                     │
 dashboard (Investigate → "Build attack graph")  or  python graph/reconstruct.py N
                                     │ 4. project  ±24 h of logons around the alert → Neo4j (:Host)-[:MOVE]->
                                     │ 5. traverse longest time-ordered path ending at the alert's host
                                     │ 6. store    DELETE + INSERT alert_path_hop (one row per hop)
                                     │ 7. bonus    UPDATE alert SET score = LEAST(100, score + bonus)
                                     │ 8. clean    DETACH DELETE the subgraph (Neo4j back to 0 nodes)
                                     ▼
 analyst triage (dashboard)  → INSERT alert_triage   and every action → INSERT audit_log
```

Step by step:

1. **Parse.** The listener accepts both RFC3164 and RFC3339 syslog lines. It keeps only lines tagged `sshd` / `sshd-session` that contain `Accepted|Failed password|publickey for <user> from <ip>`. Everything else is dropped.
2. **Store.** The destination host is the syslog hostname. The source host is the `from <ip>` address, mapped to a host through `lab_topology.json`. If a host or user is unknown, it is created first. The event is written with `auth_type='ssh'`, `logon_type='remote'`, `source_event_ref='LAB-<random>'` and `is_synthetic=FALSE`.
3. **Score.** The scorer uses the same SQL as the batch scorer, filtered to this one `event_id`. The `NOT EXISTS` guard prevents two alerts for the same event. `alert.rule_triggered` holds the signal with the most points, and `alert.trigger_event_id` links the alert back to its login.
4. **Reconstruct.** This happens on demand, not on arrival. Neo4j only holds data while a path is being built, so it shows 0 nodes at rest.

---

## 5. Where the information is stored

Everything is stored in **PostgreSQL**, database `lateral`, container `lmd-postgres`. Neo4j only holds temporary data.

| Table | Written by | One row per | Key columns |
|---|---|---|---|
| `login_event` | listener, loaders, synthesize.py | logon (success **or** failure) | event_id, ts, target_user_id, src_host_id, dst_host_id, success, source_event_ref (`LAB-…` for lab events) |
| `host` | listener (lab hosts), load_cert.py | machine | host_id, sensitivity, host_type, origin (`lab` / CERT), ip_address |
| `app_user` | listener (lab users), load_ldap.py | user | user_id, roles (`LabUser` for lab users), origin |
| `alert` | score.py (batch + live) | alert | alert_id, detected_ts, causal_user_id, score, rule_triggered, trigger_event_id |
| `alert_reason` | score.py | signal that fired | alert_id, signal, points, detail |
| `alert_path_hop` | reconstruct.py | hop of the attack path | alert_id, hop_order, event_id |
| `alert_triage` | dashboard | triage decision | alert_id, analyst_id, status, notes |
| `audit_log` | dashboard | user action (append-only) | ts, username, action, alert_id |
| `v_login_enriched` (view) | – | logon with computed flags | is_new_host, is_credential_switch, is_after_termination, dst_sensitivity |

---

## 6. Watching the database update live

### Terminal layout

| Terminal | Command |
|---|---|
| 1 | `python ingest/listener.py` (use `-v` to echo every raw line it receives) |
| 2 | `docker exec -it lmd-postgres psql -U lmd -d lateral`, then the `\watch` queries below |
| 3 | `python demo/simulate_attack.py --speed 1`, or SSH by hand |
| 4 (optional) | `streamlit run dashboard/app.py`, then open http://localhost:8501 (Live monitor / Alert queue) |

### Queries to run in psql (terminal 2)

`\watch 2` re-runs the previous query every 2 seconds. Press **Ctrl+C** to stop it.

**Lab logons as they arrive:**
```sql
SELECT event_id, ts::time(0) AS time, target_user_id AS usr,
       src_host_id AS src, dst_host_id AS dst, success
FROM login_event
WHERE source_event_ref LIKE 'LAB-%'
ORDER BY event_id DESC LIMIT 15 \watch 2
```

**New alerts with their reasons:**
```sql
SELECT a.alert_id, a.detected_ts::time(0) AS time, a.causal_user_id AS usr,
       e.dst_host_id AS host, a.score,
       string_agg(r.signal || '(' || r.points || ')', ', ' ORDER BY r.points DESC) AS reasons
FROM alert a
JOIN login_event e  ON e.event_id = a.trigger_event_id
JOIN alert_reason r ON r.alert_id = a.alert_id
WHERE e.source_event_ref LIKE 'LAB-%'
GROUP BY a.alert_id, e.dst_host_id
ORDER BY a.alert_id DESC LIMIT 10 \watch 2
```

**Live counters:**
```sql
SELECT (SELECT count(*) FROM login_event WHERE source_event_ref LIKE 'LAB-%')                AS lab_events,
       (SELECT count(*) FROM login_event WHERE source_event_ref LIKE 'LAB-%' AND NOT success) AS lab_failures,
       (SELECT count(*) FROM alert)          AS alerts,
       (SELECT max(alert_id) FROM alert)     AS last_alert,
       (SELECT count(*) FROM alert_path_hop) AS path_hops \watch 2
```

**The reconstructed path of one alert** (replace 971 with your alert id):
```sql
SELECT h.hop_order, e.src_host_id || ' -> ' || e.dst_host_id AS hop,
       e.target_user_id AS usr, e.ts::time(0) AS time
FROM alert_path_hop h JOIN login_event e ON e.event_id = h.event_id
WHERE h.alert_id = 971 ORDER BY h.hop_order;
```

**Triage and audit trail:**
```sql
SELECT * FROM alert_triage ORDER BY triage_id DESC LIMIT 10;
SELECT ts::time(0), username, action, alert_id, detail FROM audit_log ORDER BY audit_id DESC LIMIT 15 \watch 2
```

### Without opening psql (one-liners)

```bash
# latest 5 alerts, refreshed every 2 s (Ctrl+C to stop)
watch -n 2 'docker exec lmd-postgres psql -U lmd -d lateral -c \
  "SELECT alert_id, causal_user_id, score, rule_triggered, detected_ts FROM alert ORDER BY alert_id DESC LIMIT 5;"'

# reasons for one alert
docker exec -it lmd-postgres psql -U lmd -d lateral -c \
  "SELECT signal, points, detail FROM alert_reason WHERE alert_id = 971;"

# reconstruct an alert from the command line (writes alert_path_hop, adds the bonus)
python graph/reconstruct.py 971
```

### Neo4j

The graph is **empty at rest** by design. `reconstruct.py` and the dashboard's **Build attack graph** create an alert's subgraph, read the path from it, and delete it within a second or two. If you run `MATCH (n:Host)-[r:MOVE]->(m) RETURN n, r, m`, the browser shows *"No changes, no records"*. To look at a graph, follow section 7.

---

## 7. Viewing an alert's graph in the Neo4j browser

This keeps an alert's subgraph in Neo4j so you can look at it. It uses the existing `graph/project.py` function and does not change any backend file.

**1. Pick an alert** (WSL, venv active):

```bash
docker exec -it lmd-postgres psql -U lmd -d lateral -c \
  "SELECT alert_id, causal_user_id, score FROM alert ORDER BY alert_id DESC LIMIT 5;"
```

**2. Build its subgraph without deleting it** (replace `971` with your alert id):

```bash
cd /mnt/c/Users/abhil/Desktop/DBMS
python -c "
import sys; sys.path[:0]=['etl','graph']
from common import connect; from neo import get_driver; import project as P
with connect() as c, c.cursor() as cur, get_driver() as d, d.session() as s:
    print(P.project(cur, s, 971))"
```

It prints `(destination_host, number_of_edges)`, for example `('fileserver-01', 6)`. If the number of edges is 0, the alert had no movement between hosts, so pick a different alert.

**3. Look at it** at http://localhost:7474 (user `neo4j`, password from `.env`):

```cypher
// the whole graph
MATCH (n:Host)-[r:MOVE]->(m) RETURN n, r, m

// one alert only
MATCH p=(n:Host {aid:971})-[:MOVE*]->(m) RETURN p

// the moves as a table, in time order
MATCH (a:Host)-[r:MOVE]->(b:Host)
RETURN a.host_id AS from, b.host_id AS to, r.ts, r.acct, r.sensitive, r.switch
ORDER BY r.ts
```

Click an edge to see its properties: `ts`, `event_id`, `acct`, `sensitive`, `new_host`, `switch`.

**4. Clean up** so Neo4j is back to 0 nodes, as the design expects. Do this before running `tests/run_tests.py`.

```cypher
MATCH (n:Host) DETACH DELETE n
```

### Why are there 6 MOVE edges (for example, alert 971)?

When `project.py` builds an alert's graph, it takes **every successful logon the attacker made in the 24 hours before the alert**, not only the logons from the current attack. It adds a `MOVE` edge wherever the attacker's host changed. Host nodes are merged by name, so the same host is never drawn twice. Edges are **not** merged: each logon gets its own edge.

One simulator run gives bob 3 moves. Alert 971 was raised on 31 Oct at 19:53. The simulator had also run the previous evening (30 Oct, 20:12), which is less than 24 hours earlier, so both runs are inside the window:

| Run | Moves |
|---|---|
| 30 Oct 20:12 (previous run, within 24 h) | foothold → ws-01, ws-01 → jump-01, jump-01 → fileserver-01 |
| 31 Oct 19:53 (the run that raised alert 971) | foothold → ws-01, ws-01 → jump-01, jump-01 → fileserver-01 |

That gives **4 hosts and 6 edges**: every arrow is drawn twice, once per run. Alert 995 (6 Dec 07:27) is the same case, because the simulator also ran at 21:36 the evening before. Alerts 969 and 993 have no other run within 24 hours, so they show only 3 edges.

Reconstruction still returns a single path of **3 hops**: `foothold → ws-01 → jump-01 → fileserver-01`. The Cypher query picks the longest time-ordered chain that ends at the alert's host. When two chains are equally long, it prefers the one that ends at the alert's own logon, then the most recent and most compact run. So the extra edges from the earlier run appear in the browser but never in the stored path (`alert_path_hop`).

To check the count for any alert straight from Postgres (it should match the number from step 2):

```sql
SELECT count(*) AS moves_in_window
FROM alert a
JOIN login_event t ON t.event_id = a.trigger_event_id
JOIN login_event e ON e.source_user_id = t.source_user_id AND e.success
                  AND e.ts >  t.ts - interval '24 hours' AND e.ts <= t.ts
                  AND e.src_host_id <> e.dst_host_id
WHERE a.alert_id = 971;
```

(This counts logons that have an explicit source host, which is every lab logon. For CERT interactive logons, `project.py` also adds an edge when consecutive logons are on different hosts.)

---

## 8. Resetting the lab data (optional)

Repeated simulator runs keep adding lab events and alerts. To clear **only** the lab data and keep CERT and synthetic data:

```sql
BEGIN;
DELETE FROM alert a USING login_event e
 WHERE e.event_id = a.trigger_event_id AND e.source_event_ref LIKE 'LAB-%';   -- cascades to reasons, hops, triage
DELETE FROM login_event WHERE source_event_ref LIKE 'LAB-%';
COMMIT;
```

> `alert_triage` rows are deleted with their alert (ON DELETE CASCADE). `audit_log` is append-only, so its rows stay. After the reset, the scores in section 2a apply again, because `rapid_movement` and `failed_then_success` only count events that are still in the table.
