# Normalization analysis — Risk-Based Lateral Movement Investigation

Scope: the 8 relations in `PP3.pdf` (SCHEMA page), cross-checked against the deployed
DDL in `schema/01_tables.sql`.

**Headline result**

The verdict depends on one choice, and it is worth making it explicitly:

| Reading | What counts as a key | Verdict |
|---|---|---|
| **A — semantic keys.** Credit any uniqueness that is true in practice, however it is enforced. | `event_id` (unique by construction); `alert.trigger_event_id` (unique by application logic) | The 8 tables **as drawn in PP3.pdf** are all in **BCNF**. Only `app_user` and `redteam_label` need decomposing. |
| **B — enforceable keys.** A uniqueness invariant that lives only in application code is not a key. | only what the schema declares | **4 violations**: `login_event` breaks **2NF**; `app_user`, `redteam_label` and `alert` break **3NF**. |

Reading B is the stricter one and the one used for the decomposition diagram
(`docs/er/normalization.png`), because it is the only reading the database itself can
defend: under Reading A, two of the "keys" are promises that nothing stops a stray
`INSERT` from breaking. Both readings agree on `app_user` and `redteam_label`, which are
genuine violations under any reading at all.

The diagram in `PP3.pdf` is a reduced view of the real tables — `app_user` has 6 extra
LDAP columns in the DDL, `login_event` has 3, and `redteam_label` has 2 — so two of the
violations live in columns the diagram does not draw.

> **Diagrams.** Two, both generated from this analysis:
> - `docs/er/normalization_sheet.png` (`make_normalization_sheet.py`) — the full
>   sheet: FD diagrams for all 8 relations, the 1NF/2NF/3NF/BCNF check matrix, the 1NF
>   split, and the four 2NF/3NF decompositions drawn in the Elmasri & Navathe
>   Figure 10.10 style. Attributes there are deliberately reordered (key, then direct
>   dependents, then the transitive chain) so that every FD spans a contiguous run and
>   no two FD lines cross.
> - `docs/er/normalization.png` (`make_normalization_png.py`) — the four decompositions
>   on their own, before/after, with the reasoning beside each.

---

## 1. Method

Normalization is a statement about functional dependencies (FDs) that hold in **every**
valid state, not about one snapshot. So each candidate FD below was checked two ways:

1. **Code** — does the loader/scorer actually force the dependency?
2. **Data** — does it hold over the source files?

Docker was down, so the data checks run against the source CSVs that populate the tables,
not a live `psql`. That is the same population, pre-load.

Evidence base:

- `archive/r4.2/LDAP/*.csv` — 18 monthly snapshots, 2009-12 .. 2011-05, **16,743 rows**, **1,000 distinct users**
- `archive/r4.2/logon.csv` — **854,859 rows** (470,591 `Logon`, 384,268 `Logoff`), **854,859 distinct CERT ids, 0 duplicates**
- `archive/answers/r4.2-{1,2,3}` via `etl/load_labels.py`
- `etl/synthesize.py`, `detect/score.py`, `detect/signals.py`, `ingest/listener.py`

A dependency that holds in today's data but that the application is free to break was
recorded as **not an FD** — §5 lists those, because three of them look like textbook
violations and are not.

---

## 2. First Normal Form

**All 8 relations are in 1NF.** Every attribute is atomic; there are no arrays, no
repeating groups, no composite or list-valued columns.

Two columns deserve a note:

- **`app_user.roles`** — plural name, single value. Verified: of the 1,000 role values,
  **0 contain `,` `;` `|` or `/`**, and `user_id → role` holds with 0 violations across
  all 17 snapshots. CERT LDAP gives each user exactly one role. 1NF is safe *today*. If
  a user ever holds two roles, the column must not become `"ITAdmin,Auditor"` — that is
  the classic 1NF break. It would need `USER_ROLE(user_id, role)`, and
  `detect/score.py` would have to change (`rolehost` and the `ADMIN_ROLE` damping both
  compare `u.roles` with `=`).
- **`alert_reason.detail`** — a generated sentence (`'host ' || host || ' not in baseline for ' || uid`).
  Atomic as a single text value, so 1NF holds. See §6 on why it is stored at all.

---

## 3. Second Normal Form

2NF is only at risk where the key is composite. Three relations qualify.

### 3.1 `user_host_baseline` — PK `(user_id, host_id)` — in 2NF

`first_login_ts`, `last_login_ts`, `login_count`, `typical_hour_start`,
`typical_hour_end` are all statistics *of the pair*. None depends on `user_id` alone or
`host_id` alone. Full functional dependency on the whole key. ✔

### 3.2 `alert_path_hop` — PK `(alert_id, hop_order)` — in 2NF

The sole non-prime attribute `event_id` depends on both: `alert_id` alone gives the whole
path, `hop_order` alone is meaningless across alerts. ✔

### 3.3 `login_event` — PK `(event_id, ts)` — **looks like a 2NF violation, is not**

This is the one worth arguing carefully, because it fails a naive reading.

Naive reading: `event_id → source_user_id, target_user_id, src_host_id, dst_host_id,
auth_type, success, logon_type, …` — every non-prime attribute is determined by
`event_id`, which is a *proper subset* of the declared PK. That is the textbook shape of
a partial dependency, so 2NF appears violated.

Why it is not: **normalization is defined over candidate keys, not over the declared
primary key.** `event_id` is `BIGINT GENERATED ALWAYS AS IDENTITY`. For a partitioned
table the identity sequence is owned by the parent and every row routed through the
parent draws from that one sequence, so `event_id` is unique across all 19 partitions on
its own. Therefore:

- `{event_id}` is a candidate key.
- `{event_id, ts}` is a **superkey, not a candidate key** — it is not minimal.
- Since `{event_id, ts}` is not a candidate key, `ts` is **not a prime attribute**.
- The only candidate key is the single attribute `{event_id}`, and a single-attribute key
  admits no partial dependency by definition.

So `login_event` is in 2NF, 3NF and BCNF. The composite PK is a *physical* artifact:
PostgreSQL requires the partition key in the primary key of a partitioned table, and
`ts` is the range partition key (`schema/02_partitions.sql`). Declaring a superkey as PK
creates no redundancy, because `event_id → ts` means `ts` is already determined — no row
can carry a second, disagreeing `ts` for the same `event_id`.

**But it has a real downstream cost, and the schema already documents it.** Because
PostgreSQL will not build a unique index on `event_id` alone for a partitioned table,
`{event_id}` is a candidate key that the DBMS *cannot enforce* and *cannot be referenced*.
That is exactly why `alert_path_hop.event_id` and `redteam_label.event_id` are plain
`BIGINT` with no FK — the `FK*` note in the diagram. The normalization is sound; the
integrity enforcement is what the partitioning costs you. Keep the application-side
check, and keep it indexed.

> If `event_id` were only unique *per partition*, `{event_id, ts}` would be the candidate
> key and this **would** be a genuine 2NF violation. It is not, and that distinction is
> the whole argument.

#### Decomposing it anyway — the enforceable-key reading

The argument above credits `event_id` as a candidate key because the identity sequence
makes it unique. That is true, but **nothing in the schema says so.** There is no
`UNIQUE (event_id)` and there cannot be one, so as far as the DBMS is concerned the only
key is `(event_id, ts)`. Under Reading B of the headline table, `ts` is prime and every
descriptive attribute is partially dependent on `event_id` — a **2NF violation** — and
the fix is to split the two apart:

```sql
CREATE TABLE login_event_time (
    event_id BIGINT    NOT NULL REFERENCES login_event(event_id),
    ts       TIMESTAMP NOT NULL,
    PRIMARY KEY (event_id, ts)
) PARTITION BY RANGE (ts);

CREATE TABLE login_event (                      -- the detail relation, unpartitioned
    event_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_user_id VARCHAR(64) REFERENCES app_user(user_id),
    target_user_id VARCHAR(64) REFERENCES app_user(user_id),
    src_host_id    VARCHAR(64) REFERENCES host(host_id),
    dst_host_id    VARCHAR(64) REFERENCES host(host_id),
    auth_type      VARCHAR(50),
    success        BOOLEAN DEFAULT TRUE,
    logon_type     VARCHAR(20) DEFAULT 'interactive'
                   CHECK (logon_type IN ('interactive','remote','service')),
    source_event_ref TEXT,
    is_synthetic   BOOLEAN DEFAULT FALSE
);
```

*Lossless:* the shared attribute `event_id` is the key of the detail relation, so the
natural join rebuilds the original exactly (Heath's theorem). *Dependency-preserving:*
both FDs survive as key constraints.

**The reason to actually do this is not the normal form — it is the foreign keys.** Once
`event_id` is a single-column PK on an ordinary unpartitioned relation, it can be
*referenced*. `alert_path_hop.event_id`, `redteam_label.event_id` and
`alert.trigger_event_id` all become real enforced FKs, and the `FK*` compromise
documented in the ER diagram and in `01_tables.sql` goes away. That is a genuine
integrity gain, not a bookkeeping exercise.

**The cost is real too, and it lands squarely on Phase 4.** The detail relation is no
longer partitioned, so partition pruning no longer happens for free: every time-ranged
query must join `login_event_time` first. Measure this before committing to it — the
optimization/scalability study is built on `login_event` being partitioned on `ts`, and
`detect/score.py` filters on `e.ts >= CUTOFF` in its hottest CTE. Normalization and that
study pull in opposite directions here, and that tension is worth stating in the report
rather than hiding.

---

## 4. Third Normal Form and BCNF

Recall the conditions, for every non-trivial FD `X → A`:

- **3NF**: `X` is a superkey **or** `A` is prime.
- **BCNF**: `X` is a superkey. (No escape clause.)

### 4.1 Relations that pass

| Relation | Candidate keys | Why BCNF holds |
|---|---|---|
| `host` | `host_id`; `hostname_hash` | No non-key attribute determines another — see §5.1, which kills the one apparent exception. |
| `user_host_baseline` | `(user_id, host_id)` | Five independent statistics of the pair; none determines another. |
| `login_event` | `event_id` (§3.3) | Single-attribute key; no FD among the descriptive columns survives §5.2. |
| `alert` | `alert_id`; `trigger_event_id` † | See §4.2 — passes **only** once `trigger_event_id` is declared unique. |
| `alert_reason` | `reason_id`; `(alert_id, signal)` | `signal → points` **fails** — see §5.3. |
| `alert_path_hop` | `(alert_id, hop_order)` | One non-prime attribute, key-determined. |
| `redteam_label` | `label_id`; `event_id` (where resolved) | …but `source → scenario` **holds**, which breaks it — see §4.4. |

† Not currently declared. See below.

No non-trivial multivalued dependencies were found: in every relation each non-key
attribute is a single-valued function of the key, so 4NF and 5NF hold wherever BCNF does.

### 4.2 `alert` — BCNF, but on an unenforced constraint (fix: add a `UNIQUE`)

`detect/score.py` writes the alert like this:

```sql
INSERT INTO alert (detected_ts, causal_user_id, rule_triggered, score, trigger_event_id)
SELECT ts, uid, top_signal, score, event_id FROM scored
```

`ts` and `uid` come straight off the triggering event (`uid` is `login_event.target_user_id`).
So these FDs are real:

```
trigger_event_id → detected_ts
trigger_event_id → causal_user_id
```

If `trigger_event_id` were an ordinary non-key column, that would be a textbook
**transitive dependency** — `alert_id → trigger_event_id → causal_user_id` — and a 3NF
violation. It is not, because the scorer guarantees **at most one alert per event**:

- batch path: `scored` groups by `event_id`, then `TRUNCATE`s first;
- live path: `WHERE NOT EXISTS (SELECT 1 FROM alert a WHERE a.trigger_event_id = s.event_id)`.

So `trigger_event_id` is a candidate key, the determinant is a superkey, and `alert` is in
BCNF.

**The problem is that the schema does not say so.** The guarantee lives in two Python
queries, and the live path's `NOT EXISTS` is not race-safe: two concurrent
`score_incremental` calls on the same event can both pass the check and both insert.
The moment a duplicate exists, `detected_ts` and `causal_user_id` are redundant copies
that can disagree — the exact update anomaly BCNF exists to prevent.

```sql
ALTER TABLE alert ADD CONSTRAINT uq_alert_trigger_event UNIQUE (trigger_event_id);
```

That one line turns an assumption into a candidate key and makes the BCNF claim true by
construction. No decomposition required.

#### Under the enforceable-key reading this is a 3NF violation

The paragraph above credits `trigger_event_id` as a candidate key on the strength of two
Python queries. Under Reading B it is not a key at all — it is just another attribute —
and then

```
alert_id → trigger_event_id → detected_ts, causal_user_id
```

is a textbook **transitive dependency**, so 3NF is violated. The decomposition is the
obvious one, and the relation it would create *already exists*: it is `login_event`.
`detected_ts` is that event's `ts` and `causal_user_id` is its `target_user_id`, so the
fix is to stop storing the copies and read them through the FK:

```sql
ALTER TABLE alert
    ADD CONSTRAINT uq_alert_trigger_event UNIQUE (trigger_event_id),
    DROP COLUMN detected_ts,
    DROP COLUMN causal_user_id;

CREATE VIEW v_alert AS                 -- restores the original shape for the dashboard
SELECT a.alert_id, e.ts AS detected_ts, e.target_user_id AS causal_user_id,
       a.rule_triggered, a.score, a.trigger_event_id, a.confirmed_true_positive
FROM alert a JOIN login_event e ON e.event_id = a.trigger_event_id;
```

Both readings converge on the same first line: **declare the `UNIQUE`.** Under Reading A
it makes an existing candidate key enforceable; under Reading B it is what creates the
key. Either way it closes the race in the live path. Dropping the two copies is the extra
step Reading B asks for.

*Separate naming point:* `detected_ts` stores the **event's** timestamp, not the time
detection ran. If it held the real detection time, the FD above would not exist at all —
the dependency is an accident of the column being misnamed. Consider `event_ts`, or add a
real `detected_at DEFAULT now()`.

### 4.3 `app_user` — **genuine 3NF and BCNF violation** (org hierarchy)

The deployed table carries six LDAP columns the diagram omits:

```
app_user(user_id, username_hash, roles, origin, first_seen,
         email_hash, business_unit, functional_unit, department,
         team, supervisor, terminated_date)
```

Measured over the LDAP snapshots, blanks excluded:

| FD | Rows tested | Distinct determinants | Violations | Verdict |
|---|---|---|---|---|
| `team → department` | 14,549 | 38 | **0** | **holds** |
| `department → functional_unit` | 16,491 | 22 | **0** | **holds** |
| `functional_unit → business_unit` | 16,707 | 6 | **0** | **holds** |
| `supervisor → department` | 16,491 | 66 | 6 | fails |
| `supervisor → team` | 14,549 | 45 | 7 | fails |
| `role → department` | — | 42 | 12 | fails |

The first three hold with zero counterexamples across all 17 monthly snapshots, not just
the one that gets stored — that time-invariance is what makes them FDs rather than a
coincidence. And they are semantically true: a team *belongs to* exactly one department,
a department to one functional unit. That is an org chart.

So:

```
user_id → team → department → functional_unit → business_unit
```

`team` is not a superkey of `app_user` (38 teams, 1,000 users). `department` is not
prime. **Transitive dependency ⇒ 3NF violated, and therefore BCNF violated.**

The anomalies are the usual three:

- **Update** — if team `3 - Software` moves department, every user on it must be updated
  together or the table contradicts itself. Nothing in the schema forces that.
- **Insertion** — you cannot record that a new team exists under a department until at
  least one user is assigned to it.
- **Deletion** — remove the last member of a team and the fact that the team belonged to
  that department is gone.

`supervisor` is **not** part of this: the FD fails (6–7 real counterexamples). The reason
is a modelling flaw, not a dependency — `supervisor` stores an employee *name*
(`'Delilah Iliana Wilkinson'`), not a `user_id`. It should be
`supervisor_id VARCHAR(64) REFERENCES app_user(user_id)`. Leave it on `app_user` either
way; a supervisor is an attribute of the person.

#### Decomposition

**Option A — direct 3NF/BCNF synthesis (what the textbook asks for).**

```sql
CREATE TABLE functional_unit (
    functional_unit VARCHAR(100) PRIMARY KEY,
    business_unit   VARCHAR(100) NOT NULL
);

CREATE TABLE department (
    department      VARCHAR(100) PRIMARY KEY,
    functional_unit VARCHAR(100) NOT NULL REFERENCES functional_unit(functional_unit)
);

CREATE TABLE team (
    team       VARCHAR(100) PRIMARY KEY,
    department VARCHAR(100) NOT NULL REFERENCES department(department)
);

-- app_user keeps only the deepest level, as a foreign key
ALTER TABLE app_user
    DROP COLUMN business_unit,
    DROP COLUMN functional_unit,
    DROP COLUMN department,
    ADD CONSTRAINT fk_user_team FOREIGN KEY (team) REFERENCES team(team);
```

*Lossless:* each split is on a determinant that becomes the PK of the new relation and
stays as a FK in the old one, so the common attribute is a key of one side — Heath's
theorem gives `APP_USER ⋈ TEAM ⋈ DEPARTMENT ⋈ FUNCTIONAL_UNIT` = the original, exactly.
*Dependency-preserving:* `team → department` lands in `TEAM`, `department →
functional_unit` in `DEPARTMENT`, `functional_unit → business_unit` in
`FUNCTIONAL_UNIT`; every original FD is enforced by a key constraint somewhere. Each
result has a single-attribute key, so all four are in BCNF.

**The catch, which the data makes concrete.** 127 of 1,000 users have a **blank team but
a real department**, and 14 have a blank department but a real functional unit. With
Option A their `team` FK is NULL — and their department becomes unreachable. The
decomposition is lossless in relational theory, which assumes total relations; it loses
rows in practice because NULL is not a value you can join on. This is the standard place
where normalization theory and SQL part company, and it has to be handled, not waved
through.

**Option B — single recursive hierarchy (recommended).**

```sql
CREATE TABLE org_unit (
    org_unit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    level       VARCHAR(20)  NOT NULL
                CHECK (level IN ('business_unit','functional_unit','department','team')),
    parent_id   BIGINT REFERENCES org_unit(org_unit_id),
    UNIQUE (level, name)
);

ALTER TABLE app_user
    ADD COLUMN org_unit_id BIGINT REFERENCES org_unit(org_unit_id),
    DROP COLUMN business_unit,
    DROP COLUMN functional_unit,
    DROP COLUMN department,
    DROP COLUMN team;
```

Each user points at the **deepest unit they actually have** — team if present, else
department, else functional unit. Nothing is lost for the 127, and the full chain is
recovered by walking `parent_id`:

```sql
CREATE RECURSIVE VIEW v_user_org (user_id, level, name) AS
    WITH RECURSIVE up AS (
        SELECT u.user_id, o.org_unit_id, o.level, o.name, o.parent_id
        FROM app_user u JOIN org_unit o ON o.org_unit_id = u.org_unit_id
      UNION ALL
        SELECT up.user_id, p.org_unit_id, p.level, p.name, p.parent_id
        FROM up JOIN org_unit p ON p.org_unit_id = up.parent_id)
    SELECT user_id, level, name FROM up;
```

`org_unit` is in BCNF: `org_unit_id → name, level, parent_id` and `(level, name) →
org_unit_id` — both determinants are candidate keys. It also stops the hierarchy's depth
being hard-coded into column names, so a fifth level costs rows, not a migration.

**Cost of either option: zero queries break.** `business_unit`, `functional_unit`,
`department`, `team`, `supervisor` and `email_hash` are **write-only** — loaded by
`etl/load_ldap.py` and read by nothing. `detect/score.py`, `schema/04_views.sql` and
`dashboard/app.py` only ever read `app_user.roles`. There is no reason not to do this.

> One honest caveat: `app_user` is 1,000 rows, rewritten wholesale by a batch ETL that
> re-derives every value from the LDAP snapshots. The update anomaly cannot actually fire
> under the current pipeline, because nobody ever issues an `UPDATE app_user SET
> department = …`. The decomposition is correct and cheap, but its value here is
> structural (and for the assignment), not a bug being fixed. That is a different claim
> from the ones in §4.4 and §4.5, and it is worth not overstating.

### 4.4 `redteam_label` — **genuine 3NF and BCNF violation** (`source → scenario`)

From `etl/load_labels.py`:

```python
scen = folder.split("-")[-1]          # '1' / '2' / '3'
src  = f"cert-scenario-{scen}"
```

and from `etl/synthesize.py`, every injected label is `("synthetic", "LM", …)`. So the
column pair is drawn from exactly four combinations:

| `source` | `scenario` |
|---|---|
| `cert-scenario-1` | `1` |
| `cert-scenario-2` | `2` |
| `cert-scenario-3` | `3` |
| `synthetic` | `LM` |

`source → scenario` holds — in fact `scenario` is literally a substring of `source` for
three of the four. `source` is not a superkey (thousands of labels share one source) and
`scenario` is not prime. **3NF violated, BCNF violated.** This one is unambiguous: it is
the same fact stored twice on every label row, and the two copies can drift.

#### Decomposition

```sql
CREATE TABLE label_source (
    source   VARCHAR(100) PRIMARY KEY,
    scenario VARCHAR(20)  NOT NULL
);

INSERT INTO label_source (source, scenario) VALUES
    ('cert-scenario-1','1'),
    ('cert-scenario-2','2'),
    ('cert-scenario-3','3'),
    ('synthetic','LM');

ALTER TABLE redteam_label
    DROP COLUMN scenario,
    ADD CONSTRAINT fk_label_source FOREIGN KEY (source) REFERENCES label_source(source);
```

Lossless (`source` is the PK of the new relation and a FK in the old), dependency-
preserving (`source → scenario` becomes a key constraint in `LABEL_SOURCE`), and both
results are in BCNF. The new relation holds exactly four rows — one per label source.

**Blast radius: one line.** `scenario` is read only by `v_labeled_events` in
`schema/04_views.sql`; `detect/score.py` filters on `source`, never `scenario`. Change
the view to join `label_source`.

### 4.5 Constant columns — **degenerate BCNF violation**

Two columns hold one value in every row:

| Column | Distinct values | Why |
|---|---|---|
| `app_user.business_unit` | **1** (`'1'`, all 1,000 users) | CERT r4.2 is a single-BU company. |
| `login_event.activity` | **1** (`'Logon'`) | `etl/load_cert.py` skips all 384,268 `Logoff` rows; `synthesize.py` and `ingest/listener.py` hard-code `'Logon'`. |

Formally this is the FD `∅ → A`: the empty set determines the attribute. The empty set is
not a superkey, so this is a BCNF violation in the degenerate case — and the practical
reading is the same thing normalization is about: the value is stored 470,591 times and
carries zero information.

```sql
ALTER TABLE app_user     DROP COLUMN business_unit;   -- or keep under Option B as the root org_unit
ALTER TABLE login_event  DROP COLUMN activity;
```

`activity` is the more interesting of the two. Either drop it, or make it earn its place
by loading the `Logoff` rows — session duration is a genuine lateral-movement signal and
the data is already sitting in `logon.csv`. Dropping it is a schema fix; loading Logoffs
is a feature. Do not leave it as a constant.

---

## 5. Apparent violations that are **not** violations

Each of these looks like a clean 3NF/BCNF break in the current data. None is a real FD,
and decomposing on any of them would be wrong.

### 5.1 `host`: `sensitivity → host_type`

In a CERT-only database only three pairs occur, because `etl/synthesize.py` sets both
columns in the same statements:

| `sensitivity` | `host_type` |
|---|---|
| `high` | `fileserver` |
| `medium` | `workstation` |
| `low` | `workstation` |

So `sensitivity → host_type` holds with zero counterexamples, `sensitivity` is not a
superkey, and `host_type` is not prime — apparently a BCNF violation.

**It is an accident of the generator, not a dependency.** `lab/lab_topology.json`
contains `jump-01 / server / medium`, and `ingest/listener.py` inserts `host_type` and
`sensitivity` as independent fields from that file. Load the lab hosts and `medium` maps
to both `workstation` and `server` — the FD is dead. Semantically it was never true
either: a domain controller and a file server are both plausibly `high`.

Normalization is about FDs that hold in **every** valid state. This one fails in a state
the application can reach today, so `host` is in BCNF and must not be decomposed.

What is worth fixing is the opposite thing: in CERT data `host_type` carries almost no
information beyond `sensitivity`, because `synthesize.py` collapses two decisions into
one. Give `synthesize.py` an independent `host_type` assignment (`server`, `dc` are
already in the column comment and never used) — or drop `host_type` and admit that
`sensitivity` is the only axis the scorer uses.

### 5.2 `login_event`: `auth_type → logon_type`

Current data yields `ntlm → interactive`, `kerberos → interactive`, `ssh → remote`,
with no exceptions across the CERT enrichment, the synthetic failures, the 20 injected
campaigns and the lab listener. Apparently `auth_type → logon_type` with a non-superkey
determinant: a BCNF violation.

Again, an artifact. `synthesize.py` picks `auth_type` from the destination host type,
then unconditionally overwrites *both* columns to `('ssh','remote')` for the ~15% it
makes remote. The coupling is one `UPDATE`, not a rule about authentication. In reality
Kerberos is used remotely all the time and SSH to a local console is interactive. The
protocol does not determine the logon type.

Leave `login_event` alone. The thing to fix is the generator: it is producing a
correlation the scorer could learn from, and that correlation is not in the real world.

### 5.3 `alert_reason`: `signal → points`

`detect/signals.py` is a fixed weight table — `new_host: 25`, `terminated_user: 30`, and
so on. That looks like `signal → points`, which would make `alert_reason` violate BCNF.

**It genuinely fails**, and for a specific reason: `damp()` in `detect/score.py` halves
two signals when the user is an `ITAdmin` and the destination is not `high` sensitivity.

```
new_host       → 25 or 12
rapid_movement → 20 or 10
the other nine → one constant each
```

So `points` is a function of `(signal, user role, destination sensitivity)`, and the last
two are attributes of the alert's event. Relative to `alert_reason`'s key, `points`
depends on `(alert_id, signal)` and nothing smaller. **BCNF holds.** Keeping `points`
per row is correct, not redundant — it records the *as-applied* value, which is what makes
an alert auditable after the weights change.

Still worth doing, as configuration rather than normalization: the 11 base weights are a
lookup table that currently lives in a Python dict and is copied into every reason row.
Retuning a weight in Week 4 silently makes every historical `alert.score` incomparable to
new ones, with nothing in the database recording which weights produced which score.

```sql
CREATE TABLE signal_catalog (
    signal      VARCHAR(100) PRIMARY KEY,
    base_points INTEGER NOT NULL,
    description TEXT,
    weight_set  VARCHAR(20) NOT NULL DEFAULT 'v1'
);
```

Keep `alert_reason.points` as the applied value; add the catalog as the declared source
of the base weight. That makes the determinant explicit and versions the tuning.

### 5.4 Derived and duplicated values across relations

These are real redundancy, but **not** 3NF/BCNF violations — normal forms constrain FDs
*within* a relation, and each of these spans two:

| Value | Derived from | Note |
|---|---|---|
| `alert.score` | `LEAST(100, sum(alert_reason.points))` | The cap makes it non-trivial, and it is indexed for dashboard ordering. Keep. |
| `alert.rule_triggered` | `argmax(points)` over the alert's reasons | Keep; cheap and read on every dashboard row. |
| `user_host_baseline.*` | aggregates over `login_event` before the cutoff | Deliberate materialization. Recomputing per scored event would be unusable. Keep. |
| `redteam_label.ts`, `.user_id` | the resolved `login_event` row | Arrives from the answer key *before* resolution, so it is source data, not a copy — and it is the key you resolve *by*. Keep. |
| `host.hostname_hash` | `md5(host_id)` — literally | **Drop this one.** |

The first four are controlled redundancy with a real justification. `host.hostname_hash`
is not: `etl/load_cert.py` writes `md5(host_id)` with `host_id` as the input, and
`ingest/listener.py` does the same. It is a hash of the primary key, stored next to the
primary key, pseudonymising nothing. (`app_user.username_hash` is different — it hashes
the employee *name*, which is not otherwise stored, so it carries real information and is
an alternate key.)

`score.py`'s docstring states the invariant "an alert's score is exactly the sum of its
reason rows". Nothing enforces it. Since `alert_reason` cascades on delete but `alert.score`
does not recompute, delete a reason row and the invariant breaks silently. Either add a
trigger, or expose the truth as a view and treat the stored column as a cache:

```sql
CREATE VIEW v_alert_score_check AS
SELECT a.alert_id, a.score AS stored,
       LEAST(100, sum(r.points))::real AS recomputed
FROM alert a JOIN alert_reason r USING (alert_id)
GROUP BY a.alert_id, a.score
HAVING a.score IS DISTINCT FROM LEAST(100, sum(r.points))::real;
```

---

## 6. Summary of actions

**Decompose — violations under any reading:**

1. `app_user` — split the org hierarchy out. Option B (`org_unit`) preferred; it handles
   the 127 users with no team, which Option A loses. §4.3
2. `redteam_label` — extract `label_source(source, scenario)`. §4.4

**Decompose — violations under the enforceable-key reading (Reading B):**

3. `login_event` — **2NF**. Split into `login_event_time(event_id, ts)` and an
   unpartitioned `login_event(event_id, …)`. Buys real FKs on `event_id`; costs partition
   pruning. Measure against Phase 4 before committing. §3.3
4. `alert` — **3NF**. Declare `UNIQUE (trigger_event_id)`, drop `detected_ts` and
   `causal_user_id`, restore the shape with a view. §4.2

**Drop (degenerate BCNF / zero-information):**

5. `app_user.business_unit` — one distinct value across 1,000 rows. §4.5
6. `login_event.activity` — one distinct value across 470,591 rows; or load the Logoff
   rows and make it mean something. §4.5
7. `host.hostname_hash` — `md5()` of the primary key. §5.4

**Add constraints (make implicit candidate keys real):**

```sql
ALTER TABLE alert    ADD CONSTRAINT uq_alert_trigger_event UNIQUE (trigger_event_id);
ALTER TABLE app_user ADD CONSTRAINT uq_user_username_hash  UNIQUE (username_hash);
ALTER TABLE app_user ADD CONSTRAINT uq_user_email_hash     UNIQUE (email_hash);
```

`username_hash` and `email_hash` were each verified to determine `user_id` with 0
violations over 1,000 users; both are NULL for `CERT-logon-only` stub rows, which
PostgreSQL's `UNIQUE` permits.

**Not normalization, but found on the way:**

8. `app_user.supervisor` holds a name, not a `user_id` — make it a self-referencing FK. §4.3
9. `alert.detected_ts` holds the event's timestamp, not the detection time. §4.2
10. `synthesize.py` couples `host_type` to `sensitivity` and `auth_type` to `logon_type`,
    manufacturing correlations the real world does not have. §5.1, §5.2
11. The 11 scoring weights belong in a `signal_catalog` table, versioned. §5.3
12. Nothing enforces `alert.score = LEAST(100, sum(alert_reason.points))`. §5.4

**Leave alone, under either reading:** `user_host_baseline` (full dependency on the whole
pair — `build_baseline.py` groups by `target_user_id, dst_host_id`), `alert_path_hop`,
`alert_reason`, `host`, and the three pseudo-dependencies in §5, which hold only because
`synthesize.py` sets each pair in a single statement.
