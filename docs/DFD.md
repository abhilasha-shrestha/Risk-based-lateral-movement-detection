# Data Flow Diagrams — Risk-Based Lateral Movement Investigation

Notation (Yourdon–DeMarco): rectangle = external entity, circle = process,
open box = data store, dashed box = a process from another diagram.
A store drawn more than once with the same ID is the **same table**; it is
repeated only to keep arrows short.

All images are in [`docs/dfd/`](dfd/) and are regenerated with
`python docs/make_dfd_png.py` (matplotlib only).

| Diagram | File |
|---|---|
| Level 0 — context | [dfd_level0.png](dfd/dfd_level0.png) |
| Level 1 — seven processes | [dfd_level1.png](dfd/dfd_level1.png) |
| Level 2 — 1.0 Ingest & Load Events | [dfd_level2_p1_ingest.png](dfd/dfd_level2_p1_ingest.png) |
| Level 2 — 2.0 Synthesize & Enrich | [dfd_level2_p2_synthesize.png](dfd/dfd_level2_p2_synthesize.png) |
| Level 2 — 3.0 Build Baseline | [dfd_level2_p3_baseline.png](dfd/dfd_level2_p3_baseline.png) |
| Level 2 — 4.0 Score Events & Raise Alerts | [dfd_level2_p4_score.png](dfd/dfd_level2_p4_score.png) |
| Level 2 — 5.0 Reconstruct Attack Path | [dfd_level2_p5_path.png](dfd/dfd_level2_p5_path.png) |
| Level 2 — 6.0 Present Alerts & Paths | [dfd_level2_p6_present.png](dfd/dfd_level2_p6_present.png) |
| Level 2 — 7.0 Evaluate Detection | [dfd_level2_p7_evaluate.png](dfd/dfd_level2_p7_evaluate.png) |

![Level 0](dfd/dfd_level0.png)

![Level 1](dfd/dfd_level1.png)

---

## External entities

| Ref | Entity | Role |
|---|---|---|
| E1 | CERT r4.2 Archive | `logon.csv`, `LDAP/*.csv`, `answers/` |
| E2 | Lab Network | Alpine VMs shipping sshd syslog, or `demo/simulate_attack.py` |
| E3 | Security Analyst | Uses the Streamlit dashboard |
| E4 | Evaluator / Report | Receives precision, recall, alerts/day, latency |

## Data stores ↔ ER entities

| Ref | Store | ER entity | Table / object |
|---|---|---|---|
| D1 | Users | `USER` | `app_user` |
| D2 | Hosts | `HOST` | `host` |
| D3 | Login events | `LOGIN_EVENT` | `login_event` (partitioned by month) |
| D4 | Baseline | `USER_HOST_BASELINE` | `user_host_baseline` |
| D5 | Alerts | `ALERT` | `alert` |
| D6 | Alert reasons | `ALERT_REASON` | `alert_reason` |
| D7 | Path hops | `ALERT_PATH_HOP` | `alert_path_hop` |
| D8 | Ground truth | `REDTEAM_LABEL` | `redteam_label` |
| D9 | Investigation subgraph | — | Neo4j `(:Host)-[:LOGIN]->(:Host)`, scratch only |

## Relationships the arrows follow

- `app_user` performs `login_event` via `source_user_id` (who typed the password)
  and `target_user_id` (whose account was used). They differ ⇒ credential switch.
- `host` is the source and destination of `login_event` (`src_host_id`, `dst_host_id`).
- `app_user` × `host` is `user_host_baseline` (composite key), read on every score.
- `login_event` triggers `alert` (`trigger_event_id`, `causal_user_id`).
- `alert` is explained by `alert_reason` (1:N) and has a path `alert_path_hop` (1:N,
  `hop_order` is the partial key; each hop points at a `login_event`).
- `redteam_label` labels `login_event` / `app_user`; only evaluation and the dashboard read it.

---

## Level 2 decompositions

![1.0](dfd/dfd_level2_p1_ingest.png)
![2.0](dfd/dfd_level2_p2_synthesize.png)
![3.0](dfd/dfd_level2_p3_baseline.png)
![4.0](dfd/dfd_level2_p4_score.png)
![5.0](dfd/dfd_level2_p5_path.png)
![6.0](dfd/dfd_level2_p6_present.png)
![7.0](dfd/dfd_level2_p7_evaluate.png)

| Process | Sub-processes | Code |
|---|---|---|
| 1.0 | 1.1 stream logon.csv · 1.2 load answer key · 1.3 merge LDAP · 1.4 parse sshd lines · 1.5 score on arrival | `etl/load_cert.py`, `load_labels.py`, `load_ldap.py`, `ingest/listener.py` |
| 2.0 | 2.1 tag host sensitivity · 2.2 set auth_type / remote src_host · 2.3 inject benign failures · 2.4 inject 20 campaigns | `etl/synthesize.py` |
| 3.0 | 3.1 filter training window · 3.2 aggregate per (user, host) · 3.3 typical hours · 3.4 write + leakage check | `etl/build_baseline.py` |
| 4.0 | 4.1 read enriched event · 4.2 evaluate signals · 4.3 ITAdmin damping · 4.4 sum, cap 100 · 4.5 write alert + reasons | `detect/signals.py`, `detect/score.py` |
| 5.0 | 5.1 load alert + ±24 h events · 5.2 MERGE subgraph · 5.3 Cypher traversal · 5.4 score path · 5.5 write hops, drop subgraph | `graph/project.py`, `graph/reconstruct.py` |
| 6.0 | 6.1 build queue · 6.2 alert detail · 6.3 request reconstruction · 6.4 show path | `dashboard/app.py` |
| 7.0 | 7.1 select alerts per T · 7.2 match to ground truth · 7.3 compute metrics · 7.4 compile tables | `eval/metrics.py` (planned, not yet written) |

## Where the diagrams follow the code rather than the plan

These differ from `IMPLEMENTATION_PLAN.md`; the DFDs show what the repository does.

1. **Ingest is a TCP syslog listener** (`ingest/listener.py`), not a FastAPI endpoint.
2. **Live events are scored on arrival** (`score_incremental`), which is the `1.0 → 4.0` flow.
3. **Path reconstruction is analyst-triggered.** The dashboard's *Reconstruct* button
   calls `reconstruct_alert`, so `6.0 → 5.0 → 6.0` is a request/response pair. Nothing
   auto-reconstructs alerts.
4. **No replay log file.** `demo/simulate_attack.py` replays by emitting syslog lines to
   the listener, so it appears as part of E2, not as a data store.
5. **`alert.confirmed_true_positive` is unused**, so there is no confirmation flow.
6. **Process 7.0 is planned.** `eval/` does not exist yet.
7. Joins used only for display (for example role and sensitivity next to a hop) are folded
   into the flow from the store rather than drawn as extra reads.
