"""Per-alert investigation report (PDF), built only from existing tables:
ALERT, ALERT_REASON, ALERT_PATH_HOP + LOGIN_EVENT, HOST, ALERT_TRIAGE."""
from __future__ import annotations
from datetime import datetime

from fpdf import FPDF

from . import alerts, audit, auth
from . import validation as V
from .theme import hex_rgb, TEAL, SKY, SAND, MIST, CREAM, TERRA, OCHRE, INK


def report_data(cur, aid: int) -> dict:
    h = alerts.head(cur, aid)
    if h is None:
        raise V.ValidationError(f"Alert #{aid} does not exist.")
    rs = alerts.reasons(cur, aid)
    p = alerts.path(cur, aid)
    t = alerts.triage_history(cur, aid)
    return {
        "alert_id": int(h.alert_id), "score": int(h.score),
        "user": h.causal_user_id, "role": h.roles or "?",
        "detected": str(h.detected_ts), "top_signal": h.rule_triggered,
        "trigger_event": int(h.trigger_event_id) if h.trigger_event_id is not None else None,
        "label": h.label_source,
        "reasons": [(r.signal, int(r.points), r.detail or "") for r in rs.itertuples()],
        "base_score": alerts.base_score(rs),
        "chain": alerts.chain(p),
        "hops": [(int(r.hop_order), str(r.ts), r.src_host_id or "", r.dst_host_id or "",
                  r.actor or "", r.account or "", r.sensitivity or "")
                 for r in p.itertuples()],
        "triage": [(str(r.created_at)[:19], r.analyst, r.status, r.notes or "")
                   for r in t.itertuples()],
    }


def _t(s) -> str:
    """Core PDF fonts are latin-1: replace anything else."""
    return str(s).replace("→", "->").encode("latin-1", "replace").decode("latin-1")


class _PDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*hex_rgb(TEAL))
        self.cell(0, 6, _t(f"Lateral Movement Investigation  |  page {self.page_no()}"),
                  align="C")


def pdf_bytes(d: dict, generated_by: str) -> bytes:
    pdf = _PDF(format="A4")
    pdf.set_compression(False)          # plain text in the file: easy to verify
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    W = pdf.w - 20

    # header band
    pdf.set_fill_color(*hex_rgb(TEAL))
    pdf.rect(0, 0, pdf.w, 30, "F")
    pdf.set_xy(10, 8)
    pdf.set_text_color(*hex_rgb(CREAM))
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 8, _t(f"Alert #{d['alert_id']} - investigation report"))
    pdf.set_xy(10, 18)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, _t(f"Generated {datetime.now():%Y-%m-%d %H:%M} by {generated_by}"))

    # score chip
    sc = d["score"]
    col = TERRA if sc >= 80 else OCHRE if sc >= 65 else SKY
    pdf.set_fill_color(*hex_rgb(col))
    pdf.set_xy(pdf.w - 42, 7)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(32, 16, _t(f"{sc}/100"), align="C", fill=True)

    pdf.set_text_color(*hex_rgb(INK))
    pdf.set_y(36)

    def section(title):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(*hex_rgb(TEAL))
        pdf.cell(0, 7, _t(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*hex_rgb(SAND))
        pdf.line(10, pdf.get_y(), 10 + W, pdf.get_y())
        pdf.ln(2)
        pdf.set_text_color(*hex_rgb(INK))

    section("Summary")
    pdf.set_font("Helvetica", "", 10)
    rows = [("User", f"{d['user']}  ({d['role']})"), ("Detected", d["detected"]),
            ("Top signal", d["top_signal"]), ("Trigger event", d["trigger_event"]),
            ("Score", f"{d['base_score']} from signals, {d['score']} after path bonus"),
            ("Ground truth", d["label"] or "not in the labeled set")]
    for k, v in rows:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(38, 6, _t(k))
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, _t(v), new_x="LMARGIN", new_y="NEXT")

    section("Why it fired - score breakdown")
    mx = max([p for _, p, _ in d["reasons"]] + [1])
    for sig, pts, det in d["reasons"]:
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(48, 6, _t(sig))
        x, y = pdf.get_x(), pdf.get_y()
        pdf.set_fill_color(*hex_rgb(MIST))
        pdf.rect(x, y + 1.2, 50 * pts / mx, 3.6, "F")
        pdf.set_x(x + 52)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(12, 6, _t(f"+{pts}"))
        pdf.cell(0, 6, _t(det[:70]), new_x="LMARGIN", new_y="NEXT")

    section("Reconstructed attack path")
    pdf.set_font("Helvetica", "B", 11)
    if d["chain"]:
        pdf.multi_cell(0, 7, _t("  ->  ".join(d["chain"])), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
        widths = (10, 42, 34, 34, 24, 24, 22)
        heads = ("#", "Time", "From", "To", "Actor", "Account", "Sensitivity")
        pdf.set_fill_color(*hex_rgb(SAND))
        pdf.set_font("Helvetica", "B", 8)
        for w, hd in zip(widths, heads):
            pdf.cell(w, 6, hd, border=0, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for row in d["hops"]:
            for w, v in zip(widths, row):
                pdf.cell(w, 5.5, _t(str(v)[:24]))
            pdf.ln()
    else:
        pdf.set_font("Helvetica", "I", 10)
        pdf.cell(0, 7, "Not reconstructed yet (open the alert and build the attack graph).",
                 new_x="LMARGIN", new_y="NEXT")

    section("Triage history")
    pdf.set_font("Helvetica", "", 9)
    if d["triage"]:
        for ts, who, stt, nt in d["triage"]:
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(0, 5.5, _t(f"{ts}  {who}  -  {stt}"), new_x="LMARGIN", new_y="NEXT")
            if nt:
                pdf.set_font("Helvetica", "", 9)
                pdf.multi_cell(0, 5, _t(nt), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "No triage decisions recorded.", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(*hex_rgb(TEAL))
    pdf.multi_cell(0, 4.5, "A high score is a reason to investigate, not proof that a person "
                   "acted maliciously.")
    return bytes(pdf.output())


def prepare(cur, user: dict, aid_raw) -> bytes:
    """Permission-checked PDF for one alert (logging happens on click)."""
    aid = V.alert_id(aid_raw)
    auth.require(cur, user, "download", aid)
    return pdf_bytes(report_data(cur, aid), user["username"])


def record_download(cur, user: dict, aid: int) -> None:
    auth.require(cur, user, "download", aid)
    audit.log(cur, user["username"], "download", aid)
