"""Normalization sheet for the whole schema.

PANEL 1   FD diagrams for all 8 as-built relations + the Normalization Check
          Matrix (1NF / 2NF / 3NF / BCNF) + a note on every flag.
PANEL 2   1NF split, then the 2NF/3NF decompositions drawn in the
          Elmasri & Navathe Figure 10.10 style: the offending relation with
          its FDs, a "2NF / 3NF Normalization" arrow, then the resulting
          relations each carrying the FD it now enforces.

FD LINES NEVER CROSS.  Attributes are ordered so that every FD spans a
contiguous block: the key first, then the attributes it determines directly,
then any transitive chain trailing off to the right.  This is the same
device the textbook figure uses, and it is why its lines stay clean.

Keys are judged by what the schema can ENFORCE: a uniqueness invariant that
lives only in application code is not a candidate key.  See
docs/normalization.md for the evidence behind every FD drawn here.

Run:  python docs/make_normalization_sheet.py
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Polygon, Circle

# ----------------------------------------------------------------- palette
BODY = "#e6edfb"
PERI = "#7e9cef"
PERI2 = "#b8c8f6"
GREEN = "#a8cf8c"
DARK = "#2a2f36"
OK = "#2fb36b"
WARN = "#d9890f"
RED = "#c0392b"

W, H = 31.0, 43.8
fig, ax = plt.subplots(figsize=(W, H), dpi=112)
ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
ax.set_position([0, 0, 1, 1])
fig.patch.set_facecolor("white")

CW_CHAR, CW_PAD, CW_MIN = 0.068, 0.28, 0.95
CELL_H, FD_GAP, NAME_H = 0.42, 0.40, 0.34
FS_CELL = 8.3


def frame(x, y, w, h):
    ax.add_patch(Rectangle((x, y), w, h, fc="white", ec=DARK, lw=2.6, zorder=1))


def cellw(n):
    return max(CW_MIN, CW_CHAR * len(n) + CW_PAD)


def tabw(attrs):
    return sum(cellw(n) for n, _ in attrs)


def head_up(x, ytip, col, s=1.0):
    """Solid triangular arrowhead pointing up, tip at ytip."""
    hw, hh = 0.085 * s, 0.17 * s
    ax.add_patch(Polygon([[x, ytip], [x - hw, ytip - hh], [x + hw, ytip - hh]],
                         closed=True, fc=col, ec=col, lw=0.4, zorder=7))


def head_down(x, ytip, col, s=1.0):
    hw, hh = 0.11 * s, 0.24 * s
    ax.add_patch(Polygon([[x, ytip], [x - hw, ytip + hh], [x + hw, ytip + hh]],
                         closed=True, fc=col, ec=col, lw=0.4, zorder=7))


def relation(x, top, name, attrs, fds, name_fs=12.0, show_name=True):
    """attrs: [(name, is_key)].  fds: [(label, [det], [dep], colour)].

    Returns (bottom_y, width).  FD rows are stacked downwards, one per FD,
    and because attrs are ordered so each FD is contiguous, no line crosses
    another.
    """
    if show_name:
        ax.text(x, top, name, ha="left", va="center", fontsize=name_fs,
                fontweight="bold", color=DARK, zorder=5)
        ytop = top - NAME_H
    else:
        ytop = top
    ybot = ytop - CELL_H
    cx, cur = [], x
    for nm, k in attrs:
        w = cellw(nm)
        cx.append(cur + w / 2)
        # Border in DARK, not PERI: adjacent key cells share a fill, so a pale
        # border makes the divider between e.g. user_id | host_id invisible.
        ax.add_patch(Rectangle((cur, ybot), w, CELL_H, fc=PERI2 if k else BODY,
                               ec=DARK, lw=0.95, zorder=3))
        ax.text(cur + w / 2, ybot + CELL_H / 2, nm, ha="center", va="center",
                fontsize=FS_CELL, fontweight="bold" if k else "normal",
                color=DARK, zorder=4)
        if k:
            tw = 0.0545 * len(nm)
            ax.plot([cur + w / 2 - tw / 2, cur + w / 2 + tw / 2],
                    [ybot + CELL_H / 2 - 0.112] * 2, color=DARK, lw=1.0, zorder=4)
        cur += w
    y = ybot
    for label, det, dep, col in fds:
        y -= FD_GAP
        dxs = [cx[i] for i in det]
        xs = dxs + [cx[i] for i in dep]
        ax.plot([min(xs), max(xs)], [y] * 2, color=col, lw=1.6,
                solid_capstyle="butt", zorder=5)
        for dx in dxs:                     # determinant: plain stem, no head
            ax.plot([dx, dx], [y, ybot], color=col, lw=1.6, zorder=5)
        for i in dep:                      # dependent: stem + solid head
            ax.plot([cx[i]] * 2, [y, ybot - 0.17], color=col, lw=1.6, zorder=5)
            head_up(cx[i], ybot - 0.004, col)
        ax.text(x - 0.16, y, label, ha="right", va="center", fontsize=8.0,
                fontweight="bold", color=col, zorder=5)
    return y - 0.24, cur - x


# ===================================================================== PANEL 1
P1_TOP = H - 0.35
P1_BOT = H - 17.60
frame(0.35, P1_BOT, W - 0.70, P1_TOP - P1_BOT)
ax.add_patch(FancyBboxPatch((4.5, P1_TOP - 1.37), 22.0, 0.95,
                            boxstyle="round,pad=0,rounding_size=0.06",
                            fc=GREEN, ec="none", zorder=3))
ax.text(15.5, P1_TOP - 0.90,
        "Normalization (1NF, 2NF, 3NF, BCNF):  Lateral-Movement Investigation",
        ha="center", va="center", color="white", fontsize=21,
        fontweight="bold", zorder=4)

# Attributes are REORDERED (key, then direct dependents, then the transitive
# chain) so that every FD covers a contiguous run and no two lines cross.
SCHEMA = [
    ("USER  (app_user)", [
        ("user_id", 1), ("username_hash", 0), ("email_hash", 0), ("roles", 0),
        ("origin", 0), ("first_seen", 0), ("supervisor", 0),
        ("terminated_date", 0), ("team", 0), ("department", 0),
        ("functional_unit", 0), ("business_unit", 0)], [
        ("FD1", [0], [1, 2, 3, 4, 5, 6, 7, 8], DARK),
        ("FD2", [8], [9], WARN),
        ("FD3", [9], [10], WARN),
        ("FD4", [10], [11], WARN)]),
    ("HOST", [
        ("host_id", 1), ("hostname_hash", 0), ("host_type", 0), ("origin", 0),
        ("ip_address", 0), ("sensitivity", 0)], [
        ("FD1", [0], [1, 2, 3, 4, 5], DARK)]),
    ("USER_HOST_BASELINE", [
        ("user_id", 1), ("host_id", 1), ("first_login_ts", 0),
        ("last_login_ts", 0), ("login_count", 0), ("typical_hour_start", 0),
        ("typical_hour_end", 0)], [
        ("FD1", [0, 1], [2, 3, 4, 5, 6], DARK)]),
    ("LOGIN_EVENT", [
        ("event_id", 1), ("ts", 1), ("source_user_id", 0),
        ("target_user_id", 0), ("src_host_id", 0), ("dst_host_id", 0),
        ("auth_type", 0), ("success", 0), ("logon_type", 0),
        ("source_event_ref", 0), ("is_synthetic", 0)], [
        ("FD1", [0], [2, 3, 4, 5, 6, 7, 8, 9, 10], WARN)]),
    ("ALERT", [
        ("alert_id", 1), ("rule_triggered", 0), ("score", 0),
        ("confirmed_true_positive", 0), ("trigger_event_id", 0),
        ("detected_ts", 0), ("causal_user_id", 0)], [
        ("FD1", [0], [1, 2, 3, 4], DARK),
        ("FD2", [4], [5, 6], WARN)]),
    ("ALERT_REASON", [
        ("reason_id", 1), ("alert_id", 0), ("signal", 0), ("points", 0),
        ("detail", 0)], [
        ("FD1", [0], [1, 2, 3, 4], DARK)]),
    ("ALERT_PATH_HOP", [
        ("alert_id", 1), ("hop_order", 1), ("event_id", 0)], [
        ("FD1", [0, 1], [2], DARK)]),
    ("REDTEAM_LABEL", [
        ("label_id", 1), ("ts", 0), ("user_id", 0), ("source_event_ref", 0),
        ("event_id", 0), ("source", 0), ("scenario", 0)], [
        ("FD1", [0], [1, 2, 3, 4, 5], DARK),
        ("FD2", [5], [6], WARN)]),
]

y = P1_TOP - 2.20
for nm, attrs, fds in SCHEMA:
    y, _ = relation(1.25, y, nm, attrs, fds)
    y -= 0.10

ax.text(1.25, y + 0.04,
        "Orange = the dependency that breaks the form.   Key cells are shaded "
        "and underlined.   Attributes are ordered so each FD spans a "
        "contiguous run — that is why no two FD lines cross.\n"
        "LOGIN_EVENT FD1 is drawn from event_id alone: that is the whole "
        "point — the key is (event_id, ts), so this is a PARTIAL dependency.  "
        "ALERT_REASON has a single FD and no violation (its UNIQUE "
        "(alert_id, signal) is an alternate key, not drawn).",
        ha="left", va="top", fontsize=8.6, style="italic", color="#555",
        linespacing=1.6, zorder=5)

# --------------------------------------------------------------- the matrix
MX, MTOP, TBLW, COLW, RH = 16.6, P1_TOP - 1.95, 4.9, 2.05, 0.80
MW = TBLW + COLW * 4
ax.add_patch(Rectangle((MX, MTOP - 0.80), MW, 0.80, fc=GREEN, ec="none", zorder=3))
ax.text(MX + MW / 2, MTOP - 0.40, "Normalization Check Matrix", ha="center",
        va="center", fontsize=15, fontweight="bold", color="white", zorder=4)

hy = MTOP - 1.58
ax.add_patch(Rectangle((MX, hy), TBLW, 0.78, fc=PERI, ec="white", lw=1.4, zorder=3))
ax.text(MX + TBLW / 2, hy + 0.39, "Table", ha="center", va="center",
        fontsize=12.5, fontweight="bold", color="white", zorder=4)
for i, nf in enumerate(("1NF", "2NF", "3NF", "BCNF")):
    ax.add_patch(Rectangle((MX + TBLW + i * COLW, hy), COLW, 0.78, fc=PERI,
                           ec="white", lw=1.4, zorder=3))
    ax.text(MX + TBLW + (i + 0.5) * COLW, hy + 0.39, nf, ha="center",
            va="center", fontsize=12.5, fontweight="bold", color="white", zorder=4)

VERDICTS = [
    ("USER  (app_user)", ["o", "o", "w", "w"]),
    ("HOST", ["o", "o", "o", "o"]),
    ("USER_HOST_BASELINE", ["o", "o", "o", "o"]),
    ("LOGIN_EVENT", ["o", "w", "w", "w"]),
    ("ALERT", ["o", "o", "w", "w"]),
    ("ALERT_REASON", ["o", "o", "o", "o"]),
    ("ALERT_PATH_HOP", ["o", "o", "o", "o"]),
    ("REDTEAM_LABEL", ["o", "o", "w", "w"]),
]
ry = hy
for name, marks in VERDICTS:
    ry -= RH
    ax.add_patch(Rectangle((MX, ry), TBLW, RH, fc=BODY, ec="white", lw=1.4, zorder=3))
    ax.text(MX + TBLW - 0.18, ry + RH / 2, name, ha="right", va="center",
            fontsize=10.6, fontweight="bold", color=DARK, zorder=4)
    for i, m in enumerate(marks):
        cxx = MX + TBLW + (i + 0.5) * COLW
        ax.add_patch(Rectangle((MX + TBLW + i * COLW, ry), COLW, RH, fc="white",
                               ec=PERI, lw=1.0, zorder=3))
        col = OK if m == "o" else WARN
        ax.add_patch(Circle((cxx, ry + RH / 2), 0.195, fc=col, ec="none", zorder=4))
        ax.text(cxx, ry + RH / 2, "✓" if m == "o" else "!", ha="center",
                va="center", fontsize=13 if m == "o" else 14,
                fontweight="bold", color="white", zorder=5)

NOTES = [
    ("LOGIN_EVENT", "FD1  event_id → every non-prime attribute, but the "
     "enforceable key is (event_id, ts) — PostgreSQL requires the\n"
     "partition key inside the PK of a partitioned table.  The determinant is "
     "only PART of the key, so this is a partial\n"
     "dependency and 2NF fails (3NF/BCNF follow).  Payoff of the split: "
     "event_id becomes referenceable, so the FK* links become real FKs."),
    ("USER", "FD2/FD3/FD4  team → department → functional_unit → "
     "business_unit.  Transitive, so 3NF/BCNF fail.  Verified on the\n"
     "real data: 0 violations in 16 491 LDAP rows, stable across all 17 "
     "monthly snapshots.  supervisor → department FAILS\n"
     "(6 counterexamples), so supervisor stays on USER as a direct dependent "
     "of user_id."),
    ("ALERT", "FD2  trigger_event_id → detected_ts, causal_user_id — both "
     "are copies of the trigger event's ts and target_user_id.\n"
     "trigger_event_id is not declared UNIQUE, so it is not a key and the "
     "dependency is transitive."),
    ("REDTEAM_LABEL", "FD2  source → scenario.  load_labels.py builds "
     "src = f\"cert-scenario-{scen}\", so scenario is literally a substring\n"
     "of source and only four pairs ever exist.  Transitive ⇒ 3NF/BCNF fail."),
]
ny = ry - 0.55
for tbl, bodytxt in NOTES:
    ax.add_patch(Circle((MX + 0.22, ny - 0.10), 0.175, fc=WARN, ec="none", zorder=4))
    ax.text(MX + 0.22, ny - 0.10, "!", ha="center", va="center", fontsize=12.5,
            fontweight="bold", color="white", zorder=5)
    ax.text(MX + 0.56, ny, tbl + ":", ha="left", va="top", fontsize=9.6,
            fontweight="bold", color=DARK, zorder=5)
    ax.text(MX + 0.60 + 0.085 * len(tbl) + 0.26, ny, bodytxt, ha="left",
            va="top", fontsize=9.0, color=DARK, linespacing=1.52, zorder=5)
    ny -= 0.30 + 0.195 * (bodytxt.count("\n") + 1) + 0.24

# ===================================================================== PANEL 2
P2_TOP = P1_BOT - 0.30
P2_BOT = 0.35
frame(0.35, P2_BOT, W - 0.70, P2_TOP - P2_BOT)

# ------------------------------------------------------------- 1NF (compact)
ax.text(1.25, P2_TOP - 0.60, "Step 1   —   First Normal Form",
        ha="left", va="center", fontsize=14.5, fontweight="bold", color=DARK)

UNF = [
    "Event_ID", "TS", "Source_User_ID", "Target_User_ID", "Username_Hash",
    "Roles", "Email_Hash", "Business_Unit", "Functional_Unit", "Department",
    "Team", "Supervisor", "Terminated_Date", "First_Seen", "Src_Host_ID",
    "Dst_Host_ID", "Hostname_Hash", "Host_Type", "IP_Address", "Sensitivity",
    "Auth_Type", "Success", "Logon_Type", "Source_Event_Ref", "Is_Synthetic",
    "Baseline_First_Login_TS *", "Baseline_Last_Login_TS *",
    "Baseline_Login_Count *", "Typical_Hour_Start *", "Typical_Hour_End *",
    "Alert_ID *", "Detected_TS *", "Rule_Triggered *", "Score *",
    "Confirmed_TP *", "Signal *", "Points *", "Detail *", "Hop_Order *",
    "Hop_Event_ID *", "Label_Source *", "Scenario *",
]
UROWS = 7
UCOLS = [UNF[i:i + UROWS] for i in range(0, len(UNF), UROWS)]
UX, UW = 2.6, 25.8
UTOP = P2_TOP - 1.20
uh = 0.44 + 0.265 * UROWS + 0.58
ax.add_patch(Rectangle((UX, UTOP - uh), UW, uh, fc=BODY, ec=PERI, lw=1.4, zorder=3))
ax.add_patch(Rectangle((UX, UTOP - 0.44), UW, 0.44, fc=PERI, ec=PERI, lw=1.4, zorder=4))
ax.text(UX + UW / 2, UTOP - 0.22, "Initial UNF   (LATERAL_MOVEMENT_RECORD)",
        ha="center", va="center", fontsize=12.0, fontweight="bold",
        color="white", zorder=5)
for ci, colv in enumerate(UCOLS):
    cxx = UX + 0.28 + ci * (UW - 0.45) / len(UCOLS)
    yy = UTOP - 0.44 - 0.08
    for t in colv:
        yy -= 0.265
        rep = t.endswith("*")
        ax.text(cxx, yy + 0.1325, t, ha="left", va="center", fontsize=8.3,
                color=RED if rep else DARK,
                fontweight="bold" if rep else "normal", zorder=5)
ax.text(UX + UW / 2, UTOP - uh + 0.22,
        "*  =  repeating group  (many baseline hosts, alerts, reasons, hops "
        "and labels per user / event)",
        ha="center", va="center", fontsize=8.6, color=RED, style="italic", zorder=5)

ax.plot([15.5, 15.5], [UTOP - uh - 0.06, UTOP - uh - 0.74], color=DARK, lw=2.4, zorder=5)
head_down(15.5, UTOP - uh - 0.92, DARK, s=1.25)
ax.text(15.9, UTOP - uh - 0.50,
        "1NF Normalization   —   one relation per entity and per repeating "
        "group; all values atomic, keys added",
        ha="left", va="center", fontsize=10.2, fontweight="bold", color=DARK, zorder=5)

CHIP_Y = UTOP - uh - 1.00
CHIPS = ["USER", "HOST", "USER_HOST_BASELINE", "LOGIN_EVENT", "ALERT",
         "ALERT_REASON", "ALERT_PATH_HOP", "REDTEAM_LABEL"]
cw, cgap = 3.40, 0.26
for i, nm in enumerate(CHIPS):
    cxx = 0.95 + i * (cw + cgap)
    ax.add_patch(Rectangle((cxx, CHIP_Y - 0.52), cw, 0.52, fc=PERI2, ec=PERI,
                           lw=1.2, zorder=3))
    ax.text(cxx + cw / 2, CHIP_Y - 0.26, nm, ha="center", va="center",
            fontsize=9.6, fontweight="bold", color=DARK, zorder=5)
ax.text(15.5, CHIP_Y - 0.78,
        "All eight are now in 1NF.  HOST, USER_HOST_BASELINE, ALERT_REASON and "
        "ALERT_PATH_HOP are already in BCNF and need no further work — the "
        "four below do.",
        ha="center", va="center", fontsize=9.2, color="#555", style="italic",
        zorder=5)

# ------------------------------------------- Fig-10.10 style decompositions
ax.text(1.25, CHIP_Y - 1.65, "Step 2   —   Normalizing into 2NF and 3NF",
        ha="left", va="center", fontsize=14.5, fontweight="bold", color=DARK)


def norm_arrow(x, ytop, label, sub=None):
    ax.plot([x, x], [ytop, ytop - 0.62], color=DARK, lw=2.4, zorder=5)
    head_down(x, ytop - 0.80, DARK, s=1.25)
    ax.text(x + 0.38, ytop - 0.34, label, ha="left", va="center",
            fontsize=11.0, fontweight="bold", color=DARK, zorder=5)
    if sub:
        ax.text(x + 0.38, ytop - 0.66, sub, ha="left", va="center",
                fontsize=8.8, color="#555", style="italic", zorder=5)


BLK = CHIP_Y - 2.15

# ---- (a) LOGIN_EVENT : 2NF
ax.text(1.25, BLK, "(a)   LOGIN_EVENT   —   partial dependency on "
        "event_id, a proper subset of the key (event_id, ts)",
        ha="left", va="center", fontsize=11.4, fontweight="bold", color=DARK)
yb, _ = relation(1.25, BLK - 0.42, "LOGIN_EVENT", SCHEMA[3][1], SCHEMA[3][2],
                 name_fs=11.0)
norm_arrow(3.4, yb - 0.10, "2NF Normalization",
           "split the key pairing off from the detail")
ytab = yb - 1.12
y1, w1 = relation(1.25, ytab, "LOGIN_EVENT_TIME",
                  [("event_id", 1), ("ts", 1)],
                  [("FD1", [0], [1], DARK)], name_fs=11.0)
y2, _ = relation(1.25 + w1 + 1.60, ytab, "LOGIN_EVENT", [
    ("event_id", 1), ("source_user_id", 0), ("target_user_id", 0),
    ("src_host_id", 0), ("dst_host_id", 0), ("auth_type", 0), ("success", 0),
    ("logon_type", 0), ("source_event_ref", 0), ("is_synthetic", 0)],
    [("FD1", [0], [1, 2, 3, 4, 5, 6, 7, 8, 9], DARK)], name_fs=11.0)

ax.text(16.3, ytab + 0.16,
        "Why LOGIN_EVENT_TIME is already in 2NF",
        ha="left", va="top", fontsize=10.2, fontweight="bold", color=DARK, zorder=5)
ax.text(16.3, ytab - 0.18,
        "FD1  event_id → ts  is a real dependency and it IS drawn — but 2NF "
        "constrains only NON-PRIME attributes, and this\n"
        "relation has none: event_id and ts are both part of the key.  An "
        "all-key relation satisfies 2NF vacuously, so the\n"
        "partial dependency has nothing left to bite on.  Contrast the relation "
        "it came from, where event_id determined nine\n"
        "non-prime attributes — that is what broke 2NF, not the arrow itself.\n"
        "\n"
        "That same FD is what makes the split LOSSLESS: it means event_id is a "
        "key of LOGIN_EVENT_TIME, so joining the two\n"
        "halves back on event_id returns exactly the original rows and no "
        "spurious ones.",
        ha="left", va="top", fontsize=8.9, color="#555", linespacing=1.62, zorder=5)

BLK = min(y1, y2) - 0.62

# ---- (b) USER : 3NF
ax.text(1.25, BLK, "(b)   USER (app_user)   —   transitive chain "
        "team → department → functional_unit → business_unit",
        ha="left", va="center", fontsize=11.4, fontweight="bold", color=DARK)
yb, _ = relation(1.25, BLK - 0.42, "USER  (app_user)", SCHEMA[0][1], SCHEMA[0][2],
                 name_fs=11.0)
norm_arrow(3.4, yb - 0.10, "3NF Normalization",
           "one relation per determinant in the chain")
ytab = yb - 1.12
xcur, bots = 1.25, []
for nm, at, fd in [
    ("USER  (app_user)", [
        ("user_id", 1), ("username_hash", 0), ("email_hash", 0), ("roles", 0),
        ("origin", 0), ("first_seen", 0), ("supervisor", 0),
        ("terminated_date", 0), ("team", 0)],
     [("FD1", [0], [1, 2, 3, 4, 5, 6, 7, 8], DARK)]),
    ("TEAM", [("team", 1), ("department", 0)], [("FD2", [0], [1], DARK)]),
    ("DEPARTMENT", [("department", 1), ("functional_unit", 0)],
     [("FD3", [0], [1], DARK)]),
    ("FUNCTIONAL_UNIT", [("functional_unit", 1), ("business_unit", 0)],
     [("FD4", [0], [1], DARK)]),
]:
    b, ww = relation(xcur, ytab, nm, at, fd, name_fs=11.0)
    bots.append(b); xcur += ww + 1.30
BLK = min(bots) - 0.62

# ---- (c) ALERT and (d) REDTEAM_LABEL side by side : 3NF
RX = 16.9
ax.text(1.25, BLK, "(c)   ALERT   —   trigger_event_id is not a declared "
        "key, so FD2 is transitive",
        ha="left", va="center", fontsize=11.4, fontweight="bold", color=DARK)
ax.text(RX, BLK, "(d)   REDTEAM_LABEL   —   source → scenario is "
        "transitive",
        ha="left", va="center", fontsize=11.4, fontweight="bold", color=DARK)

yc, _ = relation(1.25, BLK - 0.42, "ALERT", SCHEMA[4][1], SCHEMA[4][2], name_fs=11.0)
yd, _ = relation(RX, BLK - 0.42, "REDTEAM_LABEL", SCHEMA[7][1], SCHEMA[7][2],
                 name_fs=11.0)
ylow = min(yc, yd)
norm_arrow(3.4, ylow - 0.10, "3NF Normalization",
           "lift FD2's determinant into its own relation")
norm_arrow(RX + 2.1, ylow - 0.10, "3NF Normalization",
           "lift the determinant into its own relation")
ytab = ylow - 1.12
ya1, wa1 = relation(1.25, ytab, "ALERT", [
    ("alert_id", 1), ("rule_triggered", 0), ("score", 0),
    ("confirmed_true_positive", 0), ("trigger_event_id", 0)],
    [("FD1", [0], [1, 2, 3, 4], DARK)], name_fs=11.0)
ya2, _ = relation(1.25 + wa1 + 1.30, ytab, "TRIGGER_EVENT", [
    ("trigger_event_id", 1), ("detected_ts", 0), ("causal_user_id", 0)],
    [("FD2", [0], [1, 2], DARK)], name_fs=11.0)
ya = min(ya1, ya2)
yr1, wr1 = relation(RX, ytab, "REDTEAM_LABEL", [
    ("label_id", 1), ("ts", 0), ("user_id", 0), ("source_event_ref", 0),
    ("event_id", 0), ("source", 0)],
    [("FD1", [0], [1, 2, 3, 4, 5], DARK)], name_fs=11.0)
yr2, _ = relation(RX + wr1 + 1.30, ytab, "LABEL_SOURCE", [
    ("source", 1), ("scenario", 0)],
    [("FD2", [0], [1], DARK)], name_fs=11.0)

ax.text(1.25, ya - 0.34,
        "TRIGGER_EVENT is the relation FD2 demands, and trigger_event_id is now "
        "a key in both — declare it UNIQUE on ALERT.\n"
        "In the physical schema TRIGGER_EVENT is then DROPPED, because it is "
        "already a projection of LOGIN_EVENT:\ndetected_ts is that event's ts "
        "and causal_user_id is its target_user_id.  Both are read back through "
        "the foreign key.",
        ha="left", va="top", fontsize=8.9, color="#555", linespacing=1.6, zorder=5)
ax.text(RX, min(yr1, yr2) - 0.34,
        "Only four (source, scenario) pairs exist, so LABEL_SOURCE holds "
        "exactly four rows.\nscenario is read today only by v_labeled_events, "
        "which joins it back through source.",
        ha="left", va="top", fontsize=8.9, color="#555", linespacing=1.6, zorder=5)

ax.text(15.5, min(ya, yr1, yr2) - 1.32,
        "Every split is lossless: the determinant becomes the PK of the new "
        "relation and stays behind as a foreign key, so the natural join "
        "rebuilds the original exactly (Heath’s theorem),\n"
        "and every FD is preserved as a key constraint — the decomposition "
        "is both lossless-join and dependency-preserving.",
        ha="center", va="top", fontsize=9.6, color="#444", linespacing=1.7,
        zorder=5)

os.makedirs("docs/er", exist_ok=True)
fig.savefig("docs/er/normalization_sheet.png", dpi=112, facecolor="white",
            bbox_inches="tight", pad_inches=0.10)
print("wrote docs/er/normalization_sheet.png")
