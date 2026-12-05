"""Generate the DFD PNGs (Level 0, Level 1, Level 2 for processes 1.0-7.0).

    python docs/make_dfd_png.py          ->  docs/dfd/*.png

Drawn with matplotlib only (no graphviz needed). Notation: Yourdon-DeMarco
  rectangle = external entity, circle = process, open box = data store,
  dashed box = a process from another diagram (shown only for balancing).
"""
from __future__ import annotations
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch, Patch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dfd")
os.makedirs(OUT, exist_ok=True)

C = dict(proc_f="#dbeafe", proc_e="#1d4ed8", ent_f="#fef3c7", ent_e="#b45309",
         sto_f="#dcfce7", sto_e="#15803d", ref_f="#f3f4f6", ref_e="#6b7280",
         flow="#374151", text="#111827")


class Canvas:
    def __init__(self, ax, w, h, fs=1.0):
        self.ax, self.w, self.h, self.fs = ax, w, h, fs
        ax.set_xlim(0, w)
        ax.set_ylim(0, h)
        ax.set_aspect("equal")
        ax.axis("off")
        self.s = {}

    # ------------------------------------------------------------ shapes
    def entity(self, k, x, y, w, h, text):
        self.s[k] = ("r", x, y, w, h)
        self.ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=C["ent_f"],
                                    ec=C["ent_e"], lw=2.2, zorder=2))
        self.ax.text(x, y, text, ha="center", va="center", fontsize=10.5 * self.fs,
                     fontweight="bold", color=C["text"], zorder=3, linespacing=1.15)

    def process(self, k, x, y, r, num, name):
        self.s[k] = ("c", x, y, r)
        self.ax.add_patch(Circle((x, y), r, fc=C["proc_f"], ec=C["proc_e"], lw=2.2, zorder=2))
        cy = y + 0.42 * r
        half = math.sqrt(r * r - (0.42 * r) ** 2)
        self.ax.plot([x - half, x + half], [cy, cy], color=C["proc_e"], lw=1.3, zorder=3)
        self.ax.text(x, y + 0.71 * r, num, ha="center", va="center",
                     fontsize=10.5 * self.fs, fontweight="bold", color=C["proc_e"], zorder=3)
        self.ax.text(x, y - 0.14 * r, name, ha="center", va="center",
                     fontsize=9.3 * self.fs, color=C["text"], zorder=3, linespacing=1.12)

    def store(self, k, x, y, w, h, sid, name):
        self.s[k] = ("r", x, y, w, h)
        l, b = x - w / 2, y - h / 2
        self.ax.add_patch(Rectangle((l, b), w, h, fc=C["sto_f"], ec="none", zorder=2))
        e = C["sto_e"]
        self.ax.plot([l, l + w], [b + h, b + h], color=e, lw=2.2, zorder=3)
        self.ax.plot([l, l + w], [b, b], color=e, lw=2.2, zorder=3)
        self.ax.plot([l, l], [b, b + h], color=e, lw=2.2, zorder=3)
        idw = 0.95
        self.ax.plot([l + idw, l + idw], [b, b + h], color=e, lw=1.3, zorder=3)
        self.ax.text(l + idw / 2, y, sid, ha="center", va="center",
                     fontsize=10 * self.fs, fontweight="bold", color=e, zorder=3)
        self.ax.text(l + idw + (w - idw) / 2, y, name, ha="center", va="center",
                     fontsize=9.5 * self.fs, color=C["text"], zorder=3)

    def ref(self, k, x, y, w, h, text):
        self.s[k] = ("r", x, y, w, h)
        self.ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                         boxstyle="round,pad=0.02,rounding_size=0.45",
                                         fc=C["ref_f"], ec=C["ref_e"], lw=1.8, ls="--", zorder=2))
        self.ax.text(x, y, text, ha="center", va="center", fontsize=9.3 * self.fs,
                     color=C["text"], zorder=3, linespacing=1.15)

    # ------------------------------------------------------------ geometry
    @staticmethod
    def anchor(sh, tx, ty):
        if sh[0] == "c":
            _, x, y, r = sh
            dx, dy = tx - x, ty - y
            n = math.hypot(dx, dy) or 1
            return x + r * dx / n, y + r * dy / n
        _, x, y, w, h = sh
        dx, dy = tx - x, ty - y
        sx = (w / 2) / abs(dx) if dx else float("inf")
        sy = (h / 2) / abs(dy) if dy else float("inf")
        sc = min(sx, sy)
        return x + dx * sc, y + dy * sc

    # ------------------------------------------------------------ flows
    def flow(self, a, b, label, off=0.0, vert=False, t=0.5, side=None,
             dx=0.0, dy=0.0, both=False, fs=None, hz=False):
        A, B = self.s[a], self.s[b]
        if hz and A[0] == "r" and B[0] != "r":
            yy = B[2] + off
            sgn = 1 if B[1] > A[1] else -1
            start = (A[1] + sgn * A[3] / 2, yy)
            end = self.anchor(B, *start)
        elif hz and B[0] == "r" and A[0] != "r":
            yy = A[2] + off
            sgn = 1 if A[1] > B[1] else -1
            end = (B[1] + sgn * B[3] / 2, yy)
            start = self.anchor(A, *end)
        elif vert and A[0] == "r" and B[0] != "r":
            sx = min(max(B[1] + off, A[1] - A[3] / 2 + 0.3), A[1] + A[3] / 2 - 0.3)
            sgn = -1 if B[2] < A[2] else 1
            start = (sx, A[2] + sgn * A[4] / 2)
            end = self.anchor(B, *start)
        elif vert and B[0] == "r" and A[0] != "r":
            ex = min(max(A[1] + off, B[1] - B[3] / 2 + 0.3), B[1] + B[3] / 2 - 0.3)
            sgn = -1 if A[2] < B[2] else 1
            end = (ex, B[2] + sgn * B[4] / 2)
            start = self.anchor(A, *end)
        else:
            ax_, ay_, bx_, by_ = A[1], A[2], B[1], B[2]
            ln = math.hypot(bx_ - ax_, by_ - ay_) or 1
            nx, ny = -(by_ - ay_) / ln, (bx_ - ax_) / ln
            start = self.anchor(A, bx_ + nx * off, by_ + ny * off)
            end = self.anchor(B, ax_ + nx * off, ay_ + ny * off)
            start = (start[0] + nx * off, start[1] + ny * off)
            end = (end[0] + nx * off, end[1] + ny * off)
        style = "<|-|>" if both else "-|>"
        self.ax.annotate("", xy=end, xytext=start, zorder=1,
                         arrowprops=dict(arrowstyle=style, color=C["flow"], lw=1.4,
                                         shrinkA=0, shrinkB=0, mutation_scale=15))
        px = start[0] + t * (end[0] - start[0]) + dx
        py = start[1] + t * (end[1] - start[1]) + dy
        kw = dict(fontsize=(fs or 8.6) * self.fs, color=C["text"], zorder=4,
                  linespacing=1.12, va="center")
        box = dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.93)
        if side == "r":
            self.ax.text(px + 0.14, py, label, ha="left", bbox=box, **kw)
        elif side == "l":
            self.ax.text(px - 0.14, py, label, ha="right", bbox=box, **kw)
        else:
            self.ax.text(px, py, label, ha="center", bbox=box, **kw)

    def route(self, pts, label, at, side=None, fs=None):
        """Polyline arrow through pts (last segment carries the arrowhead)."""
        xs = [p[0] for p in pts[:-1]]
        ys = [p[1] for p in pts[:-1]]
        self.ax.plot(xs, ys, color=C["flow"], lw=1.4, zorder=1)
        self.ax.annotate("", xy=pts[-1], xytext=pts[-2], zorder=1,
                         arrowprops=dict(arrowstyle="-|>", color=C["flow"], lw=1.4,
                                         shrinkA=0, shrinkB=0, mutation_scale=15))
        kw = dict(fontsize=(fs or 8.6) * self.fs, color=C["text"], zorder=4,
                  linespacing=1.12, va="center",
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.93))
        ha = {"r": "left", "l": "right"}.get(side, "center")
        self.ax.text(at[0] + (0.14 if side == "r" else -0.14 if side == "l" else 0), at[1],
                     label, ha=ha, **kw)


def legend(fig, y=0.012):
    hs = [Patch(fc=C["ent_f"], ec=C["ent_e"], lw=2, label="External entity"),
          Patch(fc=C["proc_f"], ec=C["proc_e"], lw=2, label="Process"),
          Patch(fc=C["sto_f"], ec=C["sto_e"], lw=2, label="Data store (ER table / Neo4j graph)"),
          Patch(fc=C["ref_f"], ec=C["ref_e"], lw=1.6, ls="--", label="Process from another diagram")]
    fig.legend(handles=hs, loc="lower center", ncol=4, frameon=False, fontsize=10,
               bbox_to_anchor=(0.5, y))


def new_fig(w, h, title, sub, fs=1.0, dpi=100, scale=1.0):
    fig = plt.figure(figsize=(w * scale, (h + 1.6) * scale), dpi=dpi)
    ax = fig.add_axes([0, 0.05, 1, 0.86])
    cv = Canvas(ax, w, h, fs)
    fig.text(0.5, 0.965, title, ha="center", va="center", fontsize=19 * scale ** 0.5,
             fontweight="bold", color=C["text"])
    fig.text(0.5, 0.935, sub, ha="center", va="center", fontsize=11.5 * scale ** 0.5, color="#4b5563")
    return fig, cv


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    print("wrote", path)


# ====================================================================
# LEVEL 0
# ====================================================================
def level0():
    fig, c = new_fig(17, 9, "DFD Level 0 - Context Diagram",
                     "Risk-Based Lateral Movement Investigation System", fs=1.2, scale=0.9)
    c.process("P0", 8.5, 4.5, 2.1, "0", "Lateral Movement\nInvestigation\nSystem")
    c.entity("E1", 2.6, 7.4, 4.2, 1.6, "E1\nCERT r4.2 Archive")
    c.entity("E2", 2.6, 1.6, 4.2, 1.7, "E2\nLab Network\n(VMs / attack simulator)")
    c.entity("E3", 14.4, 7.4, 4.2, 1.6, "E3\nSecurity Analyst")
    c.entity("E4", 14.4, 1.6, 4.2, 1.6, "E4\nEvaluator / Report")
    c.flow("E1", "P0", "logon records, LDAP roles,\nanswer key", dy=0.55)
    c.flow("E2", "P0", "sshd auth.log lines\n(live syslog)", dy=-0.55)
    c.flow("E3", "P0", "min-score filter, alert pick,\nreconstruct request", off=0.3, dy=0.62)
    c.flow("P0", "E3", "alert queue, score breakdown,\nattack path", off=0.3, dy=-0.62)
    c.flow("P0", "E4", "precision, recall,\nalerts/day, latency", dy=-0.55)
    legend(fig)
    save(fig, "dfd_level0.png")




# ====================================================================
# LEVEL 1
# A store drawn more than once (same ID) is the SAME table; it is repeated
# beside each process that uses it only to keep the arrows short.
# ====================================================================
def level1():
    fig, c = new_fig(31, 25.5, "DFD Level 1 - Major Processes",
                     "Same store ID = same table (repeated only to keep arrows short).  "
                     "D1-D8 = PostgreSQL tables, D9 = Neo4j scratch graph",
                     fs=1.0, scale=0.82)
    SX, R = 15.2, 1.2
    ys = dict(P1=21.4, P2=18.2, P3=15.0, P4=11.8, P5=8.6, P6=5.4, P7=2.2)
    names = dict(P1=("1.0", "Ingest &\nLoad Events"), P2=("2.0", "Synthesize\n& Enrich"),
                 P3=("3.0", "Build\nBaseline"), P4=("4.0", "Score Events\n& Raise Alerts"),
                 P5=("5.0", "Reconstruct\nAttack Path"), P6=("6.0", "Present Alerts\n& Paths"),
                 P7=("7.0", "Evaluate\nDetection"))
    for k, (n, nm) in names.items():
        c.process(k, SX, ys[k], R, n, nm)

    LX, RX, SW = 4.4, 26.4, 5.8
    for k, y, sid, nm in [("D3a", 21.6, "D3", "login_event"), ("D2a", 20.0, "D2", "host"),
                          ("D1a", 18.4, "D1", "app_user"), ("D8a", 16.8, "D8", "redteam_label"),
                          ("D4", 15.2, "D4", "user_host_baseline"),
                          ("D3b", 13.6, "D3", "login_event"), ("D1b", 11.6, "D1", "app_user"),
                          ("D2b", 10.0, "D2", "host"), ("D3c", 8.0, "D3", "login_event"),
                          ("D8b", 1.6, "D8", "redteam_label")]:
        c.store(k, LX, y, SW, 1.0, sid, nm)
    for k, y, sid, nm in [("D6", 13.6, "D6", "alert_reason"), ("D5", 11.4, "D5", "alert"),
                          ("D9", 8.8, "D9", "Neo4j subgraph"), ("D7", 7.0, "D7", "alert_path_hop"),
                          ("D6b", 5.2, "D6", "alert_reason"), ("D5b", 3.4, "D5", "alert")]:
        c.store(k, RX, y, SW, 1.0, sid, nm)
    c.entity("E1", 9.0, 24.2, 4.8, 1.4, "E1\nCERT r4.2 Archive")
    c.entity("E2", 21.5, 24.2, 4.8, 1.4, "E2\nLab Network")
    c.entity("E3", 4.4, 4.8, 4.8, 1.4, "E3\nSecurity Analyst")
    c.entity("E4", RX, 1.4, 4.8, 1.4, "E4\nEvaluator / Report")

    f = c.flow
    f("E1", "P1", "logon.csv, LDAP/*.csv,\nanswers/", t=0.4)
    f("E2", "P1", "sshd syslog lines", t=0.4)
    # 1.0
    f("P1", "D3a", "events / refs", both=True, t=0.72, dy=0.3)
    f("P1", "D2a", "hosts / ip map", both=True, t=0.72, dy=0.28)
    f("P1", "D1a", "users", t=0.72, dy=0.25)
    f("P1", "D8a", "labels", t=0.72, dy=0.25)
    c.route([(SX + R, ys["P1"]), (19.4, ys["P1"]), (19.4, ys["P4"]), (SX + R, ys["P4"])],
            "new event_id\n(live scoring)", (19.4, 16.6), side="r")
    # 2.0
    f("D3a", "P2", "logons / enriched", both=True, t=0.65, dy=-0.3)
    f("D2a", "P2", "hosts / sensitivity", both=True, t=0.65, dy=-0.28)
    f("D1a", "P2", "roles", t=0.65, dy=0.0)
    f("D8a", "P2", "labels", both=True, t=0.65, dy=-0.1)
    f("D4", "P2", "ITAdmin main host", t=0.65, dy=0.2)
    # 3.0
    f("D3b", "P3", "Jan-Feb 2010 logons", t=0.72, dy=-0.4)
    f("P3", "D4", "per (user, host) profile", t=0.72, dy=0.4)
    # 4.0
    f("D3b", "P4", "events", t=0.38, dy=-0.05)
    f("D4", "P4", "known hosts,\ntypical hours", t=0.3, dy=-0.1)
    f("D1b", "P4", "role, terminated_date", t=0.38, dy=0.1)
    f("D2b", "P4", "sensitivity", t=0.38, dy=0.0)
    f("E3", "P4", "threshold T", t=0.3, dx=-0.3)
    f("P4", "D5", "alert if score >= T", t=0.55, dy=-0.4)
    f("P4", "D6", "one reason per\nfired signal", t=0.55, dy=0.4)
    # 5.0
    f("D3c", "P5", "user's +/-24 h events", t=0.5, dy=0.32)
    f("P5", "D5", "alert context / final score", both=True, t=0.55, dy=-0.4)
    f("P5", "D9", "edges / paths", both=True, t=0.5, dy=0.3)
    f("P5", "D7", "best path hops", t=0.55, dy=0.3)
    f("P6", "P5", "reconstruct\nrequest", off=-0.5, side="l", t=0.5)
    f("P5", "P6", "hops, bonus", off=0.5, side="r", t=0.5)
    # 6.0
    f("D5b", "P6", "ranked alerts", t=0.5, dy=-0.36)
    f("D6b", "P6", "score breakdown", t=0.5, dy=0.32)
    f("D7", "P6", "hop sequence", t=0.5, dy=-0.1)
    f("D8b", "P6", "ground-truth label", t=0.35, dy=0.3)
    f("E3", "P6", "min score, alert pick,\nReconstruct click", off=0.35, t=0.5, dy=0.55)
    f("P6", "E3", "queue, detail,\npath view", off=0.35, t=0.5, dy=-0.5)
    # 7.0
    f("D5b", "P7", "alerts + scores", t=0.6, dy=0.3)
    f("D8b", "P7", "ground truth", t=0.5, dy=0.3)
    f("P7", "E4", "precision, recall,\nalerts/day, latency", t=0.5, dy=-0.55)
    legend(fig)
    save(fig, "dfd_level1.png")


# ====================================================================
# LEVEL 2 - one image per process
# ====================================================================
def sub(num, title, extra=""):
    return f"DFD Level 2 - Process {num} {title}", extra


def level2_p1():
    fig, c = new_fig(27.5, 14.8, *sub("1.0", "Ingest & Load Events",
                     "Batch load of the CERT archive (1.1-1.3, top) and live syslog ingest (1.4-1.5, bottom)"),
                     fs=1.05, scale=0.9)
    c.entity("E1", 2.8, 10.4, 4.6, 1.6, "E1\nCERT r4.2 Archive")
    c.entity("E2", 2.8, 1.7, 4.6, 1.9, "E2\nLab Network\n(VMs / simulator)")
    c.process("P11", 10.2, 13.0, 1.25, "1.1", "Stream\nlogon.csv")
    c.process("P12", 10.2, 10.4, 1.25, "1.2", "Load\nanswer\nkey")
    c.process("P13", 10.2, 7.8, 1.25, "1.3", "Merge 17\nLDAP\nsnapshots")
    c.store("D2", 22.0, 13.6, 5.2, 1.0, "D2", "host")
    c.store("D3", 22.0, 11.4, 5.2, 1.0, "D3", "login_event")
    c.store("D8", 22.0, 9.2, 5.2, 1.0, "D8", "redteam_label")
    c.store("D1", 22.0, 7.0, 5.2, 1.0, "D1", "app_user")
    # live lane (same tables, repeated so the arrows stay short)
    c.store("D1c", 6.0, 5.2, 3.8, 1.0, "D1", "app_user")
    c.store("D3c", 10.4, 5.2, 3.8, 1.0, "D3", "login_event")
    c.store("D2c", 14.8, 5.2, 3.8, 1.0, "D2", "host")
    c.process("P14", 10.2, 1.7, 1.2, "1.4", "Parse\nsshd\nlines")
    c.process("P15", 19.0, 1.7, 1.2, "1.5", "Score on\narrival")
    c.ref("R4", 24.6, 1.7, 5.2, 1.7, "4.0 Score Events\n& Raise Alerts")
    f = c.flow
    f("E1", "P11", "logon.csv rows", t=0.55, dy=0.3)
    f("E1", "P12", "insiders.csv,\nr4.2-3/*.csv", t=0.5, dy=0.4)
    f("E1", "P13", "LDAP/*.csv (monthly)", t=0.5, dy=-0.45)
    f("P11", "D2", "distinct pc\nas hosts", t=0.5, dy=0.4)
    f("P11", "D3", "COPY events\n(ts, user, pc)", t=0.5, dy=-0.5)
    f("D3", "P12", "event refs\n(label lookup)", t=0.5, dy=0.5)
    f("P12", "D8", "labels with\nevent_id", t=0.5, dy=0.45)
    f("P13", "D1", "role, supervisor,\nterminated_date", t=0.5, dy=-0.45)
    f("E2", "P14", "syslog lines\n(Accepted / Failed)", t=0.5, dy=0.5)
    f("P14", "D1c", "new users", vert=True, off=-3.0, side="l", t=0.5)
    f("P14", "D3c", "login_event rows\n(success / fail)", vert=True, off=0.0, side="r", t=0.5, both=False)
    f("P14", "D2c", "ip map / new hosts", vert=True, off=3.0, side="r", t=0.55, both=True)
    f("P14", "P15", "successful\nevent_id", t=0.5, dy=0.6)
    f("P15", "R4", "event_id to score", t=0.5, dy=0.55)
    legend(fig)
    save(fig, "dfd_level2_p1_ingest.png")


def level2_p2():
    fig, c = new_fig(31, 14.5, *sub("2.0", "Synthesize & Enrich",
                     "Fills the fields CERT does not have; every generated row is flagged is_synthetic"),
                     fs=1.05, scale=0.9)
    c.store("D3", 18.3, 12.6, 13.0, 1.0, "D3", "login_event")
    c.store("D8", 28.2, 12.6, 4.4, 1.0, "D8", "redteam_label")
    c.store("D4", 2.6, 9.0, 4.4, 1.0, "D4", "user_host_baseline")
    c.store("D1a", 2.6, 5.4, 4.4, 1.0, "D1", "app_user")
    c.store("D2", 15.5, 1.8, 17.0, 1.0, "D2", "host")
    c.store("D1b", 28.2, 1.8, 4.4, 1.0, "D1", "app_user")
    for k, x, nm in [("P21", 8.6, "Tag host\nsensitivity"), ("P22", 13.8, "Set auth_type,\nremote\nsrc_host"),
                     ("P23", 19.0, "Inject\nbenign\nfailures"), ("P24", 24.2, "Inject 20\nattack\ncampaigns")]:
        c.process(k, x, 7.3, 1.35, "2." + k[-1], nm)
    f = c.flow
    f("D4", "P21", "ITAdmin's\nmain host", t=0.5, dy=0.42)
    f("D1a", "P21", "role = ITAdmin", t=0.5, dy=-0.4)
    f("D2", "P21", "hosts", vert=True, off=-0.45, side="l", t=0.5)
    f("P21", "D2", "sensitivity,\nhost_type", vert=True, off=0.45, side="r", t=0.5)
    f("D2", "P22", "host_type", vert=True, off=-0.4, side="l", t=0.5)
    f("D3", "P22", "user's previous\nhost + logons", vert=True, off=-0.4, side="l", t=0.5)
    f("P22", "D3", "auth_type, remote\nsrc_host, logon_type", vert=True, off=0.4, side="r", t=0.5)
    f("D3", "P23", "successful logons\n(post-cutoff)", vert=True, off=-0.4, side="l", t=0.5)
    f("P23", "D3", "2 failed logins\n(is_synthetic)", vert=True, off=0.4, side="r", t=0.5)
    f("D2", "P24", "hosts by\nsensitivity", vert=True, off=-0.4, side="l", t=0.5)
    f("D1b", "P24", "users", t=0.5, dy=0.3)
    f("P24", "D3", "chain events:\nbrute force, credential\nswitch, sensitive end", vert=True, off=-0.4, side="l", t=0.5)
    f("P24", "D8", "existing insiders (read) /\nsynthetic labels (write)", both=True, vert=True, off=1.0, side="r", t=0.5)
    legend(fig)
    save(fig, "dfd_level2_p2_synthesize.png")


def level2_p3():
    fig, c = new_fig(31, 5.8, *sub("3.0", "Build Baseline",
                     "Training window is fixed (before 2010-03-01) so no attack can leak into its own baseline"),
                     fs=1.05, scale=0.9)
    c.store("D3", 2.8, 3.6, 4.6, 1.1, "D3", "login_event")
    c.process("P31", 9.4, 3.6, 1.4, "3.1", "Filter\ntraining\nwindow")
    c.process("P32", 15.0, 3.6, 1.4, "3.2", "Aggregate\nper user,\nhost")
    c.process("P33", 20.6, 3.6, 1.4, "3.3", "Compute\ntypical\nhours")
    c.process("P34", 26.2, 3.6, 1.4, "3.4", "Write +\nleakage\ncheck")
    c.store("D4", 26.2, 0.9, 5.6, 1.0, "D4", "user_host_baseline")
    f = c.flow
    f("D3", "P31", "login_event\nrows", t=0.5, dy=0.5)
    f("P31", "P32", "logons before\n2010-03-01", t=0.5, dy=0.7)
    f("P32", "P33", "per (user, host):\nfirst, last, count", t=0.5, dy=0.75)
    f("P33", "P34", "typical_hour_start / end\n(5th / 95th percentile)", t=0.5, dy=0.8)
    f("P34", "D4", "baseline rows\n(none after cutoff)", vert=True, side="r", t=0.5)
    legend(fig, y=0.0)
    save(fig, "dfd_level2_p3_baseline.png")


def level2_p4():
    fig, c = new_fig(32.2, 12.6, *sub("4.0", "Score Events & Raise Alerts",
                     "Runs in batch over the test period, and on arrival for each live login"),
                     fs=1.05, scale=0.9)
    c.store("D1", 2.4, 9.4, 3.8, 1.0, "D1", "app_user")
    c.store("D2", 2.4, 7.4, 3.8, 1.0, "D2", "host")
    c.store("D4", 2.4, 5.4, 3.8, 1.0, "D4", "baseline")
    c.store("D3", 10.9, 1.6, 6.4, 1.0, "D3", "login_event")
    c.ref("R1", 8.8, 11.0, 5.0, 1.5, "1.0 Ingest\n(live event)")
    c.entity("E3", 27.2, 11.0, 4.0, 1.5, "E3\nSecurity Analyst")
    c.store("D5", 23.6, 1.6, 4.0, 1.0, "D5", "alert")
    c.store("D6", 29.4, 1.6, 4.6, 1.0, "D6", "alert_reason")
    for k, x, nm in [("P41", 8.8, "Read\nenriched\nevent"), ("P42", 13.4, "Evaluate\nsignals"),
                     ("P43", 18.0, "Apply\nITAdmin\ndamping"), ("P44", 22.6, "Sum &\ncap at 100"),
                     ("P45", 27.2, "Write\nalert +\nreasons")]:
        c.process(k, x, 6.0, 1.15, "4." + k[-1], nm)
    f = c.flow
    f("R1", "P41", "new event_id\nto score", vert=True, t=0.5, side="r")
    f("D1", "P41", "role,\nterminated_date", t=0.45, dy=0.55)
    f("D2", "P41", "dst sensitivity", t=0.5, dy=0.1)
    f("D4", "P41", "known hosts,\ntypical hours", t=0.5, dy=-0.5)
    f("D3", "P41", "event fields", vert=True, off=-0.6, side="l", t=0.5)
    f("P41", "P42", "enriched row\n(is_new_host, credential\nswitch, after_termination)", t=0.5, dy=1.0, fs=8.2)
    f("D3", "P42", "preceding events\n(15 m / 60 m / 30 d)", vert=True, off=0.6, side="r", t=0.5)
    f("P42", "P43", "fired signals\n(signal, points, detail)\n+ role, sensitivity", t=0.5, dy=1.0, fs=8.2)
    f("P43", "P44", "damped points\n(ITAdmin x 0.5)", t=0.5, dy=0.85)
    f("P44", "P45", "score =\nLEAST(100, SUM)", t=0.5, dy=0.85)
    f("E3", "P45", "threshold T", vert=True, side="r", t=0.5)
    f("P45", "D5", "alert if\nscore >= T", t=0.5, dy=0.1, dx=-0.5)
    f("P45", "D6", "one row per\nfired signal", t=0.5, dy=0.1, dx=0.6)
    legend(fig)
    save(fig, "dfd_level2_p4_score.png")


def level2_p5():
    fig, c = new_fig(30.0, 12.6, *sub("5.0", "Reconstruct Attack Path",
                     "Runs when the analyst clicks Reconstruct; the Neo4j subgraph exists only for that investigation"),
                     fs=1.05, scale=0.9)
    c.store("D5a", 4.8, 10.8, 4.4, 1.0, "D5", "alert")
    c.ref("R6", 15.0, 10.8, 5.6, 1.6, "6.0 Present Alerts\n& Paths")
    c.store("D5b", 25.0, 10.8, 4.4, 1.0, "D5", "alert")
    c.store("D3", 4.8, 1.4, 4.4, 1.0, "D3", "login_event")
    c.store("D9", 15.0, 1.4, 12.0, 1.0, "D9", "Neo4j subgraph (scratch)")
    c.store("D7", 26.0, 1.4, 4.4, 1.0, "D7", "alert_path_hop")
    for k, x, nm in [("P51", 4.8, "Load alert\n+ pull +/-24 h\nevents"), ("P52", 10.0, "MERGE\nsubgraph\nin Neo4j"),
                     ("P53", 15.0, "Cypher\ntraversal\n(1..6 hops)"), ("P54", 20.0, "Score path\n(hop bonus)"),
                     ("P55", 25.0, "Write hops,\ndrop\nsubgraph")]:
        c.process(k, x, 6.0, 1.35, "5." + k[-1], nm)
    f = c.flow
    f("D5a", "P51", "alert_id, causal user,\ntrigger event", vert=True, off=-0.4, side="l", t=0.5)
    f("R6", "P51", "alert_id to\ninvestigate", t=0.45, dy=0.5)
    f("D3", "P51", "user's events\n(alert_ts - 24 h .. alert_ts)", vert=True, off=0.4, side="r", t=0.5)
    f("P51", "P52", "50-400 events\n(src, dst, ts, score)", t=0.5, dy=-0.95)
    f("P52", "D9", "Host nodes +\nLOGIN edges", vert=True, off=-0.2, side="l", t=0.5)
    f("D9", "P53", "time-ordered paths\n(gap <= 24 h)", vert=True, off=0.0, side="r", t=0.5)
    f("P53", "P54", "top 5 paths\n(longest first)", t=0.5, dy=-0.85)
    f("P54", "P55", "best path\n+ bonus", t=0.5, dy=-0.85)
    f("P55", "D5b", "final score\n(cap 100)", vert=True, off=-0.4, side="l", t=0.5)
    f("P55", "D7", "alert_id, hop_order,\nevent_id", vert=True, off=0.9, side="r", t=0.5)
    f("P55", "D9", "DETACH DELETE\nscratch nodes", vert=True, off=-3.0, side="r", t=0.55)
    f("P55", "R6", "hops, bonus", t=0.5, dy=0.7)
    legend(fig)
    save(fig, "dfd_level2_p5_path.png")


def level2_p6():
    fig, c = new_fig(24.5, 13.4, *sub("6.0", "Present Alerts & Paths",
                     "Streamlit dashboard: alert queue, alert detail, attack path"),
                     fs=1.05, scale=0.95)
    c.entity("E3", 2.8, 6.6, 4.0, 11.4, "E3\nSecurity Analyst")
    c.process("P61", 11.0, 11.6, 1.3, "6.1", "Build\nalert queue")
    c.process("P62", 11.0, 8.4, 1.3, "6.2", "Show alert\ndetail")
    c.process("P63", 11.0, 5.2, 1.3, "6.3", "Request\nreconstruction")
    c.process("P64", 11.0, 2.0, 1.3, "6.4", "Show attack\npath")
    SX, SW = 21.4, 4.8
    c.store("D5a", SX, 12.8, SW, 1.0, "D5", "alert")
    c.store("D8a", SX, 10.8, SW, 1.0, "D8", "redteam_label")
    c.store("D5b", SX, 9.6, SW, 1.0, "D5", "alert")
    c.store("D8b", SX, 8.2, SW, 1.0, "D8", "redteam_label")
    c.store("D6", SX, 6.8, SW, 1.0, "D6", "alert_reason")
    c.ref("R5", SX, 5.0, SW, 1.5, "5.0 Reconstruct\nAttack Path")
    c.store("D7", SX, 2.0, SW, 1.0, "D7", "alert_path_hop")
    f = c.flow
    f("E3", "P61", "min score,\nlabeled-only filter", hz=True, off=0.38, t=0.5, dy=0.55)
    f("P61", "E3", "ranked alert queue", hz=True, off=-0.38, t=0.5, dy=-0.4)
    f("E3", "P62", "selected alert_id", hz=True, off=0.38, t=0.5, dy=0.4)
    f("P62", "E3", "alert detail,\nscore-breakdown chart", hz=True, off=-0.38, t=0.5, dy=-0.55)
    f("E3", "P63", "click Reconstruct", hz=True, off=0.0, t=0.5, dy=0.4)
    f("P64", "E3", "Host A > B > C\n(credential switch,\nsensitive host marked)", hz=True, off=0.0, t=0.5, dy=0.7)
    f("D5a", "P61", "alerts, scores", t=0.5, dy=0.35)
    f("D8a", "P61", "labeled flag", t=0.5, dy=-0.3)
    f("D5b", "P62", "alert header", t=0.5, dy=0.3)
    f("D8b", "P62", "ground-truth\nsource", t=0.5, dy=-0.45)
    f("D6", "P62", "signal, points,\ndetail", t=0.5, dy=-0.5)
    f("P63", "R5", "alert_id", t=0.5, off=0.35, dy=0.5)
    f("R5", "P63", "hops, bonus", t=0.5, off=0.35, dy=-0.5)
    f("D7", "P64", "hop events,\nhosts", t=0.5, dy=0.5)
    legend(fig)
    save(fig, "dfd_level2_p6_present.png")


def level2_p7():
    fig, c = new_fig(33.0, 8.2, *sub("7.0", "Evaluate Detection",
                     "Planned eval/metrics.py - real CERT scenario-3 and injected campaigns are reported separately"),
                     fs=1.05, scale=0.9)
    c.store("D5", 3.0, 3.6, 4.8, 1.1, "D5", "alert")
    c.store("D8", 14.0, 7.2, 4.8, 1.0, "D8", "redteam_label")
    c.entity("E4", 31.0, 3.6, 3.8, 1.8, "E4\nEvaluator / Report")
    for k, x, nm in [("P71", 9.0, "Select alerts\nper threshold"), ("P72", 14.4, "Match to\nground truth"),
                     ("P73", 19.8, "Compute\nmetrics"), ("P74", 25.2, "Compile\nresult\ntables")]:
        c.process(k, x, 3.6, 1.4, "7." + k[-1], nm)
    f = c.flow
    f("D5", "P71", "alerts + scores", t=0.5, dy=0.4)
    f("P71", "P72", "alerts at each\nT = 30..70", t=0.5, dy=0.75)
    f("D8", "P72", "ground-truth labels\n(real / synthetic)", vert=True, side="r", t=0.5)
    f("P72", "P73", "TP / FP / FN\n(real vs synthetic)", t=0.5, dy=0.75)
    f("P73", "P74", "precision, recall,\nalerts/day, latency", t=0.5, dy=0.75)
    f("P74", "E4", "results tables", t=0.5, dy=0.45)
    legend(fig, y=0.0)
    save(fig, "dfd_level2_p7_evaluate.png")


if __name__ == "__main__":
    level0()
    level1()
    level2_p1()
    level2_p2()
    level2_p3()
    level2_p4()
    level2_p5()
    level2_p6()
    level2_p7()
