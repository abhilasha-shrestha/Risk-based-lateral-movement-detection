"""Render the 2NF / 3NF decomposition sheet to docs/er/normalization.png.

One sheet, four decompositions, one rule:

    Normalize against the key the DBMS can enforce.

A uniqueness invariant that lives only in application code is not a key.
Under that rule LOGIN_EVENT breaks 2NF (partial dependency on event_id)
and USER / REDTEAM_LABEL / ALERT break 3NF (transitive dependency).

Same box format as docs/make_er_png.py so the sheet sits beside the ER
diagram. Run:  python docs/make_normalization_png.py
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrow

W, H = 25.0, 23.8
TITLE_H, HEAD_H, ROW_H = 0.40, 0.30, 0.262
FS_TITLE, FS_HEAD, FS_ROW = 10.2, 7.2, 7.05
FRACS = (0.345, 0.235, 0.42)

BAD = "#fcefee"      # relation that violates the form
GOOD = "#eef6f0"     # relation after decomposition
NOTE = "#f5f5f3"     # annotation panel
RED = "#9e2b22"

fig, ax = plt.subplots(figsize=(W, H), dpi=150)
ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
ax.set_position([0, 0, 1, 1])
fig.patch.set_facecolor("white")

boxes = {}


def th(n):
    """Height of a table with n attribute rows."""
    return TITLE_H + HEAD_H + ROW_H * n


def table(key, x, top, w, title, rows, tint="white"):
    """rows: list of (name, type, constraint, bold)"""
    h = th(len(rows))
    bot = top - h
    ax.add_patch(Rectangle((x, bot), w, h, fc=tint, ec="black", lw=1.6, zorder=3))
    ax.plot([x, x + w], [top - TITLE_H] * 2, color="black", lw=1.6, zorder=4)
    ax.text(x + w / 2, top - TITLE_H / 2, title, ha="center", va="center",
            fontsize=FS_TITLE, fontweight="bold", zorder=5)
    cx = [x, x + w * FRACS[0], x + w * (FRACS[0] + FRACS[1]), x + w]
    y = top - TITLE_H
    ax.plot([x, x + w], [y - HEAD_H] * 2, color="black", lw=1.1, zorder=4)
    for i, lbl in enumerate(("Attribute Name", "Data Type", "Key / Constraint")):
        ax.text((cx[i] + cx[i + 1]) / 2, y - HEAD_H / 2, lbl, ha="center",
                va="center", fontsize=FS_HEAD, fontweight="bold", zorder=5)
    y -= HEAD_H
    for name, typ, con, bold in rows:
        ax.plot([x, x + w], [y - ROW_H] * 2, color="black", lw=0.55, zorder=4)
        wgt = "bold" if bold else "normal"
        ax.text(cx[0] + 0.09, y - ROW_H / 2, name, ha="left", va="center",
                fontsize=FS_ROW, fontweight=wgt, zorder=5)
        ax.text((cx[1] + cx[2]) / 2, y - ROW_H / 2, typ, ha="center",
                va="center", fontsize=FS_ROW, zorder=5)
        ax.text((cx[2] + cx[3]) / 2, y - ROW_H / 2, con, ha="center",
                va="center", fontsize=FS_ROW, fontweight=wgt, zorder=5)
        y -= ROW_H
    for i in (1, 2):
        ax.plot([cx[i]] * 2, [bot, top - TITLE_H], color="black", lw=0.9, zorder=4)
    boxes[key] = dict(x=x, y=bot, w=w, h=h, top=top, right=x + w, mid=bot + h / 2)
    return boxes[key]


def band(ytop, label, sub):
    ax.plot([0.3, W - 0.3], [ytop + 0.30] * 2, color="#999", lw=0.9, zorder=2)
    ax.text(0.3, ytop, label, ha="left", va="center",
            fontsize=12.4, fontweight="bold", zorder=5)
    ax.text(0.3, ytop - 0.33, sub, ha="left", va="center",
            fontsize=8.3, style="italic", color="#444", zorder=5)


def arrow_r(x, y, label="decompose"):
    ax.add_patch(FancyArrow(x, y, 0.78, 0, width=0.085, head_width=0.30,
                            head_length=0.30, color="#333",
                            length_includes_head=True, zorder=5))
    ax.text(x + 0.39, y + 0.30, label, ha="center", va="bottom",
            fontsize=7.8, fontweight="bold", color="#333", zorder=5)


def arrow_d(x, y, label=None):
    ax.add_patch(FancyArrow(x, y, 0, -0.34, width=0.075, head_width=0.27,
                            head_length=0.22, color="#333",
                            length_includes_head=True, zorder=5))
    if label:
        ax.text(x + 0.22, y - 0.17, label, ha="left", va="center",
                fontsize=7.8, fontweight="bold", color="#333", zorder=5)


def panel(x, top, w, lines, fs=7.5, ls=1.58, tint=NOTE, pad=0.34):
    """1 data unit == 1 inch, so a line is fs*ls/72 units tall."""
    n = fs * ls / 72.0 * len(lines) + pad
    ax.add_patch(Rectangle((x, top - n), w, n, fc=tint, ec="#bbb",
                           lw=0.9, zorder=2))
    ax.text(x + 0.16, top - 0.17, "\n".join(lines), ha="left", va="top",
            fontsize=fs, linespacing=ls, zorder=5)
    return top - n


def mark(bx, i0, i1, caption):
    """Dashed red box around attribute rows i0..i1 (0-based), caption below."""
    yt = bx["top"] - TITLE_H - HEAD_H - ROW_H * i0
    yb = bx["top"] - TITLE_H - HEAD_H - ROW_H * (i1 + 1)
    ax.add_patch(Rectangle((bx["x"] + 0.03, yb), bx["w"] - 0.06, yt - yb,
                           fc="none", ec=RED, lw=1.5, ls=(0, (4, 2)), zorder=6))
    ax.text(bx["x"], bx["y"] - 0.23, caption, ha="left", va="center",
            fontsize=7.6, color=RED, fontweight="bold", zorder=6)


# ====================================================================== title
ax.text(W / 2, H - 0.42, "Normalization — 2NF and 3NF decomposition",
        ha="center", va="center", fontsize=17, fontweight="bold")
ax.text(W / 2, H - 0.85,
        "Risk-Based Lateral Movement Investigation   ·   decomposing "
        "schema/01_tables.sql   ·   every FD below verified in the loader "
        "code and in the source data",
        ha="center", va="center", fontsize=8.6, color="#444")

# ------------------------------------------------------------------ the rule
ax.add_patch(Rectangle((0.3, H - 2.62), W - 0.6, 1.52, fc="#eef2f8",
                       ec="#8fa6c4", lw=1.3, zorder=2))
ax.text(0.55, H - 1.30, "THE RULE USED THROUGHOUT", ha="left", va="center",
        fontsize=9.2, fontweight="bold", color="#24416b")
ax.text(0.55, H - 1.72,
        "Normalize against the key the DBMS can actually enforce.  A uniqueness "
        "invariant that exists only in application code is not a candidate key "
        "— the database will happily insert a row that breaks it.",
        ha="left", va="center", fontsize=9.0)
ax.text(0.55, H - 2.10,
        "Then test every non-trivial FD   X → A :        "
        "2NF — is X the WHOLE key, or only PART of it?            "
        "3NF — is X a key at all, or just another attribute?",
        ha="left", va="center", fontsize=9.0)
ax.text(0.55, H - 2.44,
        "Each violation below is one of those two questions answered “no”. "
        "Each decomposition splits on the determinant: it becomes the PK of a new "
        "relation and stays behind as an FK — which is exactly what makes the "
        "split lossless.",
        ha="left", va="center", fontsize=8.4, style="italic", color="#333")

# ================================================================== BAND 1 2NF
band(H - 3.15, "1.   SECOND NORMAL FORM  —  LOGIN_EVENT",
     "partial dependency — the non-prime attributes depend on event_id alone, "
     "but the enforceable key is (event_id, ts)")

T1 = H - 3.75
B1 = table("ev_before", 0.3, T1, 5.5, "LOGIN_EVENT   (as built)", [
    ("event_id", "BIGINT", "PK  (identity)", True),
    ("ts", "TIMESTAMP", "PK  (partition key)", True),
    ("source_user_id", "VARCHAR(64)", "FK → USER", False),
    ("target_user_id", "VARCHAR(64)", "FK → USER", False),
    ("src_host_id", "VARCHAR(64)", "FK → HOST", False),
    ("dst_host_id", "VARCHAR(64)", "FK → HOST", False),
    ("auth_type", "VARCHAR(50)", "", False),
    ("success", "BOOLEAN", "", False),
    ("logon_type", "VARCHAR(20)", "CHECK", False),
    ("source_event_ref", "TEXT", "", False),
    ("is_synthetic", "BOOLEAN", "", False),
], tint=BAD)
mark(B1, 2, 10, "↑  all nine depend on event_id ALONE — ts is not needed")

arrow_r(6.05, B1["mid"])

A1 = table("ev_time", 7.15, T1, 5.2, "LOGIN_EVENT_TIME", [
    ("event_id", "BIGINT", "PK,  FK → LOGIN_EVENT", True),
    ("ts", "TIMESTAMP", "PK  (partition key)", True),
], tint=GOOD)
table("ev_det", 7.15, A1["y"] - 0.38, 5.2, "LOGIN_EVENT   (detail)", [
    ("event_id", "BIGINT", "PK  (identity)", True),
    ("source_user_id", "VARCHAR(64)", "FK → USER", False),
    ("target_user_id", "VARCHAR(64)", "FK → USER", False),
    ("src_host_id", "VARCHAR(64)", "FK → HOST", False),
    ("dst_host_id", "VARCHAR(64)", "FK → HOST", False),
    ("auth_type", "VARCHAR(50)", "", False),
    ("success", "BOOLEAN", "", False),
    ("logon_type", "VARCHAR(20)", "CHECK", False),
    ("source_event_ref", "TEXT", "", False),
    ("is_synthetic", "BOOLEAN", "", False),
], tint=GOOD)

panel(12.75, T1, 11.95, [
    "WHY IT BREAKS 2NF",
    "LOGIN_EVENT is range-partitioned on ts, and PostgreSQL requires the partition key inside the primary",
    "key of a partitioned table.  So the only key the schema can declare is (event_id, ts) — which makes ts a",
    "prime attribute.  But ts is never needed to determine anything:",
    "",
    "        event_id   →   source_user_id, target_user_id, src_host_id, dst_host_id, auth_type, success,",
    "                            logon_type, source_event_ref, is_synthetic                    (and  event_id → ts)",
    "",
    "Every non-prime attribute depends on event_id, a PROPER SUBSET of the key.  That is a partial",
    "dependency, so 2NF is violated.",
    "",
    "WHAT THE SPLIT BUYS YOU   — the real payoff, not just a tidier normal form",
    "After the split, event_id is a single-column PK on an ordinary, unpartitioned relation.  So",
    "ALERT_PATH_HOP.event_id and REDTEAM_LABEL.event_id can become REAL enforced foreign keys, and the",
    "FK*  “logical link only — enforced in application code”  note on the ER diagram disappears.",
    "",
    "Lossless:  the shared attribute event_id is the key of LOGIN_EVENT(detail), so the natural join rebuilds",
    "the original exactly (Heath’s theorem).  Dependency-preserving: both FDs survive as key constraints.",
    "",
    "COST, stated honestly:  the detail relation is no longer partitioned, so a time-range query must join",
    "LOGIN_EVENT_TIME to prune partitions.  That matters for the Phase-4 optimization study.",
], fs=7.9)

# ================================================================== BAND 2 3NF
band(H - 9.22, "2.   THIRD NORMAL FORM  —  USER (app_user)",
     "transitive dependency — an org chart stored flat on the person row")

T2 = H - 9.82
B2 = table("u_before", 0.3, T2, 5.5, "USER  (app_user)   (as built)", [
    ("user_id", "VARCHAR(64)", "PK", True),
    ("username_hash", "VARCHAR(255)", "", False),
    ("roles", "VARCHAR(100)", "", False),
    ("origin", "VARCHAR(50)", "", False),
    ("first_seen", "TIMESTAMP", "", False),
    ("email_hash", "VARCHAR(255)", "", False),
    ("business_unit", "VARCHAR(100)", "transitive", False),
    ("functional_unit", "VARCHAR(100)", "transitive", False),
    ("department", "VARCHAR(100)", "transitive", False),
    ("team", "VARCHAR(100)", "determinant", False),
    ("supervisor", "VARCHAR(255)", "", False),
    ("terminated_date", "DATE", "NULL = employed", False),
], tint=BAD)
mark(B2, 6, 9, "↑  team determines all three — so they do not belong on the person")

arrow_r(6.05, B2["mid"])

table("u_after", 7.15, T2, 5.2, "USER  (app_user)", [
    ("user_id", "VARCHAR(64)", "PK", True),
    ("username_hash", "VARCHAR(255)", "UNIQUE", False),
    ("email_hash", "VARCHAR(255)", "UNIQUE", False),
    ("roles", "VARCHAR(100)", "", False),
    ("origin", "VARCHAR(50)", "", False),
    ("first_seen", "TIMESTAMP", "", False),
    ("team", "VARCHAR(100)", "FK → TEAM", False),
    ("supervisor", "VARCHAR(64)", "FK → USER", False),
    ("terminated_date", "DATE", "", False),
], tint=GOOD)

A4 = table("team", 12.75, T2, 4.6, "TEAM", [
    ("team", "VARCHAR(100)", "PK", True),
    ("department", "VARCHAR(100)", "FK → DEPARTMENT", False),
], tint=GOOD)
A5 = table("dept", 12.75, A4["y"] - 0.34, 4.6, "DEPARTMENT", [
    ("department", "VARCHAR(100)", "PK", True),
    ("functional_unit", "VARCHAR(100)", "FK → FUNCTIONAL_UNIT", False),
], tint=GOOD)
table("fu", 12.75, A5["y"] - 0.34, 4.6, "FUNCTIONAL_UNIT", [
    ("functional_unit", "VARCHAR(100)", "PK", True),
    ("business_unit", "VARCHAR(100)", "", False),
], tint=GOOD)

panel(17.75, T2, 6.95, [
    "WHY IT BREAKS 3NF",
    "      user_id → team → department",
    "                        → functional_unit → business_unit",
    "",
    "team is not a superkey (38 teams, 1 000 users) and",
    "department is not prime — so department reaches the",
    "key only THROUGH team.  Transitive ⇒ 3NF ✗",
    "",
    "VERIFIED ON THE REAL DATA",
    "16 743 LDAP rows, 18 snapshots, blanks excluded:",
    "      team → department                 0 viol / 14 549",
    "      department → functional_unit     0 viol / 16 491",
    "      functional_unit → business_unit  0 viol / 16 707",
    "Stable across all 17 months — so these are real FDs,",
    "not an artefact of one snapshot.",
    "",
    "      supervisor → department  FAILS (6 counter-",
    "      examples), so supervisor STAYS on USER.  It holds",
    "      a NAME, not a user_id — make it a self-ref FK.",
    "",
    "ANOMALIES REMOVED",
    "update   move a team to another department and every",
    "              member row must change together, or the",
    "              table contradicts itself",
    "insert     a team cannot exist until someone joins it",
    "delete    the last member leaves → the team’s",
    "              department is lost",
    "",
    "COST: zero.  business_unit / functional_unit /",
    "department / team are write-only — loaded by",
    "load_ldap.py and read by no query in the repo.",
], fs=7.4)

# ============================================================ BAND 3 3NF pair
band(H - 15.55, "3.   THIRD NORMAL FORM  —  REDTEAM_LABEL  and  ALERT",
     "two more transitive dependencies — a value encoded inside another, and a "
     "copy of the triggering event")

T3 = H - 16.15

# ---- left: REDTEAM_LABEL
B3 = table("l_before", 0.3, T3, 4.75, "REDTEAM_LABEL   (as built)", [
    ("label_id", "BIGINT", "PK  (identity)", True),
    ("ts", "TIMESTAMP", "", False),
    ("source", "VARCHAR(100)", "determinant", False),
    ("scenario", "VARCHAR(20)", "transitive", False),
    ("user_id", "VARCHAR(64)", "FK → USER", False),
    ("source_event_ref", "TEXT", "", False),
    ("event_id", "BIGINT", "FK → LOGIN_EVENT", False),
], tint=BAD)
mark(B3, 2, 3, "↑  source → scenario")
arrow_r(5.25, B3["mid"])

A7 = table("l_after", 6.2, T3, 4.75, "REDTEAM_LABEL", [
    ("label_id", "BIGINT", "PK  (identity)", True),
    ("ts", "TIMESTAMP", "", False),
    ("source", "VARCHAR(100)", "FK → LABEL_SOURCE", False),
    ("user_id", "VARCHAR(64)", "FK → USER", False),
    ("source_event_ref", "TEXT", "", False),
    ("event_id", "BIGINT", "FK → LOGIN_EVENT", False),
], tint=GOOD)
table("l_src", 6.2, A7["y"] - 0.34, 4.75, "LABEL_SOURCE", [
    ("source", "VARCHAR(100)", "PK", True),
    ("scenario", "VARCHAR(20)", "", False),
    ("origin", "VARCHAR(20)", "CHECK", False),
], tint=GOOD)

panel(11.35, T3, 4.75, [
    "WHY IT BREAKS 3NF",
    "load_labels.py builds the value:",
    "      src = f\"cert-scenario-{scen}\"",
    "so scenario is literally a substring of",
    "source.  Only four pairs ever exist:",
    "      cert-scenario-1  →  1",
    "      cert-scenario-2  →  2",
    "      cert-scenario-3  →  3",
    "      synthetic           →  LM",
    "",
    "source → scenario;  source is not a key",
    "(thousands of labels share one) and",
    "scenario is not prime ⇒ transitive ⇒ 3NF ✗",
    "",
    "Blast radius: one line.  scenario is read",
    "only by v_labeled_events — score.py",
    "filters on source, never on scenario.",
], fs=7.4)

# ---- right: ALERT
B4 = table("a_before", 16.6, T3, 4.7, "ALERT   (as built)", [
    ("alert_id", "BIGINT", "PK  (identity)", True),
    ("detected_ts", "TIMESTAMP", "transitive", False),
    ("causal_user_id", "VARCHAR(64)", "transitive", False),
    ("rule_triggered", "VARCHAR(100)", "", False),
    ("score", "REAL", "", False),
    ("trigger_event_id", "BIGINT", "determinant", False),
    ("confirmed_true_positive", "BOOLEAN", "", False),
], tint=BAD)
mark(B4, 1, 2, "↑  copies of the trigger event’s ts and user")
arrow_d(B4["x"] + B4["w"] / 2, B4["y"] - 0.46)

table("a_after", 16.6, B4["y"] - 0.95, 4.7, "ALERT", [
    ("alert_id", "BIGINT", "PK  (identity)", True),
    ("trigger_event_id", "BIGINT", "UNIQUE, FK → LOGIN_EVENT", True),
    ("rule_triggered", "VARCHAR(100)", "", False),
    ("score", "REAL", "", False),
    ("confirmed_true_positive", "BOOLEAN", "", False),
], tint=GOOD)

panel(21.55, T3, 3.15, [
    "WHY IT BREAKS 3NF",
    "detect/score.py writes the alert",
    "straight off the event:",
    "",
    "   INSERT INTO alert (detected_ts,",
    "     causal_user_id, …)",
    "   SELECT ts, uid, … FROM scored",
    "",
    "so detected_ts IS the event’s ts, and",
    "causal_user_id IS its target_user_id:",
    "",
    "   alert_id → trigger_event_id",
    "                  → detected_ts,",
    "                     causal_user_id",
    "",
    "trigger_event_id is NOT declared",
    "UNIQUE, so by the rule at the top of",
    "this sheet it is not a key — the two",
    "columns reach alert_id only through",
    "it.  Transitive ⇒ 3NF ✗",
    "",
    "FIX: declare it UNIQUE and drop both",
    "copies; read them from LOGIN_EVENT",
    "by join.  The live path’s NOT EXISTS",
    "guard is not race-safe, so that",
    "constraint is needed regardless.",
], fs=7.3, ls=1.5)

# ===================================================================== footer
ax.add_patch(Rectangle((0.3, 0.30), W - 0.6, 1.30, fc="#fafafa",
                       ec="#bbb", lw=0.9, zorder=2))
ax.text(0.5, 1.44,
        "ALREADY NORMALISED — NOT DECOMPOSED:    "
        "HOST    ·    USER_HOST_BASELINE    ·    ALERT_REASON    ·    "
        "ALERT_PATH_HOP",
        ha="left", va="top", fontsize=8.3, fontweight="bold", zorder=5)
ax.text(0.5, 1.14,
        "USER_HOST_BASELINE (user_id, host_id) is already in 2NF: build_baseline.py "
        "computes every column with  GROUP BY target_user_id, dst_host_id, so each "
        "statistic depends on the WHOLE pair, not on either half — no partial "
        "dependency.  ALERT_PATH_HOP (alert_id, hop_order) → event_id is full in the "
        "same way.\n"
        "Three dependencies that LOOK like violations are not, and must NOT be "
        "decomposed:  host.sensitivity → host_type  and  auth_type → logon_type  hold "
        "only because synthesize.py sets each pair in a single statement (the lab "
        "hosts in lab_topology.json already break the first), and  signal → points\n"
        "fails outright because damp() halves two of the eleven weights for ITAdmins. "
        "Constant columns (business_unit, activity) and derived ones "
        "(host.hostname_hash = md5 of the primary key) are a separate, "
        "BCNF-degenerate matter — see docs/normalization.md §4.5 and §5.",
        ha="left", va="top", fontsize=7.3, linespacing=1.6, zorder=5)

os.makedirs("docs/er", exist_ok=True)
fig.savefig("docs/er/normalization.png", dpi=150, facecolor="white",
            bbox_inches="tight", pad_inches=0.14)
print("wrote docs/er/normalization.png")
