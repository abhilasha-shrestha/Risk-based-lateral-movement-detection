"""Render the as-built ER / relational schema diagram to docs/er/er_schema.png.

Same format and same attribute set as the hand-drawn ER diagram; only the
keys, types and relationships are corrected to match schema/01_tables.sql.
Columns that exist in the schema but not in the ER diagram are deliberately
NOT drawn here.
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrow

W, H = 18.5, 11.15
TITLE_H, HEAD_H, ROW_H = 0.42, 0.32, 0.268
FS_TITLE, FS_HEAD, FS_ROW, FS_REL = 10.5, 7.6, 7.2, 7.6
FRACS = (0.345, 0.235, 0.42)
ARROW, DASH = "→", (0, (4, 3))

fig, ax = plt.subplots(figsize=(W, H), dpi=150)
ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
ax.set_position([0, 0, 1, 1])
fig.patch.set_facecolor("white")

boxes = {}


def table(key, x, top, w, title, rows):
    """rows: list of (name, type, constraint, bold)"""
    h = TITLE_H + HEAD_H + ROW_H * len(rows)
    bot = top - h
    ax.add_patch(Rectangle((x, bot), w, h, fill=False, lw=1.6, ec="black", zorder=3))
    ax.plot([x, x + w], [top - TITLE_H] * 2, color="black", lw=1.6, zorder=3)
    ax.text(x + w / 2, top - TITLE_H / 2, title, ha="center", va="center",
            fontsize=FS_TITLE, fontweight="bold", zorder=4)
    cx = [x, x + w * FRACS[0], x + w * (FRACS[0] + FRACS[1]), x + w]
    y = top - TITLE_H
    ax.plot([x, x + w], [y - HEAD_H] * 2, color="black", lw=1.2, zorder=3)
    for i, lbl in enumerate(("Attribute Name", "Data Type", "Key / Constraint")):
        ax.text((cx[i] + cx[i + 1]) / 2, y - HEAD_H / 2, lbl, ha="center",
                va="center", fontsize=FS_HEAD, fontweight="bold", zorder=4)
    y -= HEAD_H
    for name, typ, con, bold in rows:
        ax.plot([x, x + w], [y - ROW_H] * 2, color="black", lw=0.6, zorder=3)
        wgt = "bold" if bold else "normal"
        ax.text(cx[0] + 0.1, y - ROW_H / 2, name, ha="left", va="center",
                fontsize=FS_ROW, fontweight=wgt, zorder=4)
        ax.text((cx[1] + cx[2]) / 2, y - ROW_H / 2, typ, ha="center", va="center",
                fontsize=FS_ROW, zorder=4)
        ax.text((cx[2] + cx[3]) / 2, y - ROW_H / 2, con, ha="center", va="center",
                fontsize=FS_ROW, fontweight=wgt, zorder=4)
        y -= ROW_H
    for i in (1, 2):
        ax.plot([cx[i]] * 2, [bot, top - TITLE_H], color="black", lw=1.0, zorder=3)
    boxes[key] = dict(x=x, y=bot, w=w, h=h, top=top, right=x + w,
                      hdr=top - TITLE_H - HEAD_H)
    return boxes[key]


def row_y(key, i):
    return boxes[key]["hdr"] - ROW_H * i - ROW_H / 2


def link(pts, label=None, lx=None, ly=None, ha="center", fs=FS_REL,
         dashed=False, rot=0):
    style = DASH if dashed else "solid"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        ax.plot([x0, x1], [y0, y1], color="black", lw=1.3, ls=style, zorder=2)
    (px, py), (qx, qy) = pts[-2], pts[-1]
    dx, dy = qx - px, qy - py
    n = (dx ** 2 + dy ** 2) ** 0.5
    ax.add_patch(FancyArrow(qx - dx / n * 0.01, qy - dy / n * 0.01,
                            dx / n * 0.01, dy / n * 0.01, width=0,
                            head_width=0.13, head_length=0.17,
                            color="black", length_includes_head=True, zorder=2))
    if label:
        ax.text(lx, ly, label, ha=ha, va="center", fontsize=fs, zorder=5,
                rotation=rot,
                bbox=dict(boxstyle="square,pad=0.18", fc="white", ec="none"))


TOP = 10.8

# ------------------------------------------------------------------ tables
table("user", 0.25, TOP, 4.55, "USER  (app_user)", [
    ("user_id", "VARCHAR(64)", "PK", True),
    ("username_hash", "VARCHAR(255)", "", False),
    ("roles", "VARCHAR(100)", "", False),
    ("origin", "VARCHAR(50)", "", False),
    ("first_seen", "TIMESTAMP", "", False),
    ("terminated_date", "DATE", "NULL", True),
])

table("baseline", 6.05, TOP, 5.25, "USER_HOST_BASELINE", [
    ("user_id", "VARCHAR(64)", "PK, FK " + ARROW + " USER", True),
    ("host_id", "VARCHAR(64)", "PK, FK " + ARROW + " HOST", True),
    ("first_login_ts", "TIMESTAMP", "", False),
    ("last_login_ts", "TIMESTAMP", "", False),
    ("login_count", "INTEGER", "", False),
    ("typical_hour_start", "INTEGER", "", False),
    ("typical_hour_end", "INTEGER", "", False),
])

table("host", 12.55, TOP, 4.8, "HOST", [
    ("host_id", "VARCHAR(64)", "PK", True),
    ("hostname_hash", "VARCHAR(255)", "", False),
    ("host_type", "VARCHAR(50)", "", False),
    ("origin", "VARCHAR(50)", "", False),
    ("ip_address", "VARCHAR(45)", "", False),
    ("sensitivity", "VARCHAR(20)", "CHECK", False),
])

table("event", 6.05, 7.45, 5.25, "LOGIN_EVENT", [
    ("event_id", "BIGINT", "PK (identity)", True),
    ("ts", "TIMESTAMP", "PK (partition key)", True),
    ("source_user_id", "VARCHAR(64)", "FK " + ARROW + " USER(user_id)", False),
    ("target_user_id", "VARCHAR(64)", "FK " + ARROW + " USER(user_id)", True),
    ("src_host_id", "VARCHAR(64)", "FK " + ARROW + " HOST(host_id)", False),
    ("dst_host_id", "VARCHAR(64)", "FK " + ARROW + " HOST(host_id)", False),
    ("auth_type", "VARCHAR(50)", "", False),
    ("logon_type", "VARCHAR(20)", "CHECK", True),
    ("success", "BOOLEAN", "", False),
    ("is_new_host", "–", "derived (view)", False),
])

table("alert", 0.25, 5.25, 4.55, "ALERT", [
    ("alert_id", "BIGINT", "PK (identity)", True),
    ("detected_ts", "TIMESTAMP", "", False),
    ("causal_user_id", "VARCHAR(64)", "FK " + ARROW + " USER(user_id)", False),
    ("rule_triggered", "VARCHAR(100)", "", False),
    ("score", "REAL", "", False),
    ("trigger_event_id", "BIGINT", "FK* " + ARROW + " LOGIN_EVENT", False),
    ("confirmed_true_positive", "BOOLEAN", "", False),
])

table("reason", 0.75, 2.15, 5.0, "ALERT_REASON", [
    ("reason_id", "BIGINT", "PK (identity)", True),
    ("alert_id", "BIGINT", "FK " + ARROW + " ALERT  (cascade)", True),
    ("signal", "VARCHAR(100)", "UNIQUE (alert_id, signal)", True),
    ("points", "INTEGER", "", False),
    ("detail", "TEXT", "", False),
])

table("hop", 6.35, 2.6, 4.95, "ALERT_PATH_HOP", [
    ("alert_id", "BIGINT", "PK, FK " + ARROW + " ALERT", True),
    ("hop_order", "INTEGER", "PK (partial key)", True),
    ("event_id", "BIGINT", "FK* " + ARROW + " LOGIN_EVENT", False),
])

table("label", 12.55, 5.0, 4.8, "REDTEAM_LABEL", [
    ("label_id", "BIGINT", "PK (identity)", True),
    ("ts", "TIMESTAMP", "", False),
    ("source", "VARCHAR(100)", "", False),
    ("user_id", "VARCHAR(64)", "FK " + ARROW + " USER(user_id)", False),
    ("event_id", "BIGINT", "FK* " + ARROW + " LOGIN_EVENT", True),
])

# --------------------------------------------------------------- relations
U, B, HO, E, A, R, P, L = (boxes[k] for k in
                           ("user", "baseline", "host", "event", "alert",
                            "reason", "hop", "label"))

link([(U["right"], row_y("user", 0)), (B["x"], row_y("baseline", 0))],
     "HAS_BASELINE_ON", (U["right"] + B["x"]) / 2, row_y("user", 0) + 0.27, fs=6.8)

link([(HO["x"], row_y("host", 0)), (B["right"], row_y("baseline", 1))],
     "IS_BASELINED_BY", (HO["x"] + B["right"]) / 2, row_y("host", 0) + 0.27, fs=6.8)

link([(2.6, U["y"]), (2.6, row_y("event", 2)), (E["x"], row_y("event", 2))],
     "ACTS_AS  (source_user)", 3.75, row_y("event", 2) + 0.26, ha="left")
link([(3.5, U["y"]), (3.5, row_y("event", 3)), (E["x"], row_y("event", 3))],
     "AUTHENTICATES_AS  (target_user)", 3.75, row_y("event", 3) - 0.26, ha="left")

link([(14.0, HO["y"]), (14.0, row_y("event", 4)), (E["right"], row_y("event", 4))],
     "IS_SOURCE_OF  (src_host)", 14.15, 6.6, ha="left")
link([(15.4, HO["y"]), (15.4, row_y("event", 5)), (E["right"], row_y("event", 5))],
     "IS_DESTINATION_OF  (dst_host)", 15.55, 6.0, ha="left")

link([(1.5, U["y"]), (1.5, A["top"])],
     "TRIGGERS" + chr(10) + "(causal_user)", 1.72, 7.0, ha="left")

link([(2.5, A["y"]), (2.5, R["top"])], "HAS_REASON", 2.7, 2.39, ha="left")

link([(E["x"], 4.3), (5.55, 4.3), (5.55, row_y("alert", 5)),
      (A["right"], row_y("alert", 5))], "TRIGGERED_BY", 5.4, 4.52, dashed=True)

link([(A["right"], row_y("alert", 6)), (6.0, row_y("alert", 6)),
      (6.0, row_y("hop", 0)), (P["x"], row_y("hop", 0))],
     "CONSISTS_OF", 6.25, 2.3, ha="right")

link([(8.8, E["y"]), (8.8, P["top"])], "IS_A_HOP_IN", 9.0, 3.3,
     ha="left", dashed=True)

link([(E["right"], 4.3), (L["x"], 4.3)], "MAY_BE_LABELED_BY", 11.93, 4.52,
     dashed=True, fs=7.0)

# USER -> REDTEAM_LABEL (user_id): routed clear of every other link
link([(2.2, U["top"]), (2.2, 10.95), (17.95, 10.95), (17.95, 3.6),
      (L["right"], 3.6)],
     "IS_ATTRIBUTED_TO  (user_id)", 18.17, 7.2, fs=7.0, rot=90)

# ------------------------------------------------------------------ legend
ax.text(6.3, 0.95,
        "FK*   logical link only — not an enforced foreign key. LOGIN_EVENT is "
        "range-partitioned on ts, so its PK is (event_id, ts) and a\n"
        "          single-column reference to event_id is not possible. Enforced "
        "in application code; indexed.\n"
        "dashed arrow = logical link (FK*)      solid arrow = enforced foreign key\n"
        "CHECK   host.sensitivity ∈ {low, medium, high}      "
        "logon_type ∈ {interactive, remote, service}\n"
        "is_new_host is not stored — computed per point in time by the view "
        "v_login_enriched (schema/04_views.sql).",
        ha="left", va="top", fontsize=7.4, linespacing=1.7)

os.makedirs("docs/er", exist_ok=True)
fig.savefig("docs/er/er_schema.png", dpi=150, facecolor="white",
            bbox_inches="tight", pad_inches=0.12)
print("wrote docs/er/er_schema.png")
