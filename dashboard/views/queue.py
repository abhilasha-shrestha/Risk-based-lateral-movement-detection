"""Alert queue — every alert with its score, top signal and a download button."""
from __future__ import annotations

import streamlit as st

from core import alerts, auth, report, theme as T
from core.db import transaction
from core.validation import esc
from views.common import card

PAGE_SIZE = 12
# score | alert+user | top signal | detected | path | status | investigate | pdf
COLS = [0.7, 2.1, 1.7, 1.7, 0.9, 1.2, 1.35, 0.55]
STATUS_LABEL = {"open": "Open", "investigating": "Investigating",
                "false_positive": "False positive", "confirmed": "Confirmed"}


@st.cache_data(show_spinner=False, max_entries=500)
def _pdf(aid: int, score: float, hops: int, triage: str | None, username: str,
         analyst_id: int, role: str) -> bytes:
    # score/hops/triage are part of the cache key so the PDF follows the data
    user = {"analyst_id": analyst_id, "username": username, "role": role}
    with transaction() as cur:
        return report.prepare(cur, user, aid)


def _log_download(user, aid):
    with transaction() as cur:
        report.record_download(cur, user, aid)


def _goto(aid):
    st.session_state["selected_alert"] = int(aid)
    st.session_state["nav"] = "Investigate"


def download_button(user, row, key, label="⬇", **kw):
    if not auth.can(user, "download"):
        st.button(label, key=key, disabled=True, help="Your role cannot download reports",
                  **kw)
        return
    data = _pdf(int(row.alert_id), float(row.score), int(row.path_hops), row.triage,
                user["username"], user["analyst_id"], user["role"])
    st.download_button(label, data=data, file_name=f"alert_{int(row.alert_id)}.pdf",
                       mime="application/pdf", key=key, help="Download alert report (PDF)",
                       on_click=_log_download, args=(user, int(row.alert_id)), **kw)


def _rows(user, df):
    h = st.columns(COLS)
    for c, t in zip(h, ["Score", "Alert · user", "Top signal", "Detected", "Path",
                        "Status", "", ""]):
        c.markdown(f"<span class='qhead'>{t}</span>", unsafe_allow_html=True)
    for r in df.itertuples():
        with card():
            c = st.columns(COLS,
                           vertical_alignment="center")
            c[0].markdown(T.badge(r.score), unsafe_allow_html=True)
            chips = ("<span class='chip lab'>live lab</span>" if r.origin == "lab" else "") + \
                    ("<span class='chip truth'>ground truth</span>" if r.labeled else "")
            c[1].markdown(f"<span class='row-user'>#{int(r.alert_id)} · {esc(r.user_id)}</span>"
                          f"<br><span class='muted'>{esc(r.role)}</span> {chips}",
                          unsafe_allow_html=True)
            c[2].markdown(f"<span class='chip'>{esc(r.top_signal)}</span>",
                          unsafe_allow_html=True)
            c[3].markdown(f"<span class='muted'>{esc(str(r.detected_ts)[:19])}</span>",
                          unsafe_allow_html=True)
            c[4].markdown(f"<span class='muted'>{int(r.path_hops)} hop(s)</span>"
                          if r.path_hops else "<span class='muted'>—</span>",
                          unsafe_allow_html=True)
            stt = r.triage if isinstance(r.triage, str) else None
            c[5].markdown(f"<span class='chip st-{stt or 'open'}'>"
                          f"{STATUS_LABEL.get(stt, 'New')}</span>", unsafe_allow_html=True)
            if c[6].button("Investigate", key=f"inv_{r.alert_id}", on_click=_goto,
                           args=(r.alert_id,), use_container_width=True):
                st.rerun()
            with c[7]:
                download_button(user, r, key=f"dl_{r.alert_id}")


def render(user):
    st.markdown("<p class='page-title'>Alert queue</p>"
                "<p class='page-sub'>Scored logons that crossed the alert threshold, "
                "highest risk first. Open one to replay its attack graph.</p>",
                unsafe_allow_html=True)

    f = st.columns([1.1, 1.8, 1.4, 1.2, 1.1], vertical_alignment="bottom")
    min_score = f[0].selectbox("Minimum score", list(range(50, 101, 5)), index=0)
    user_filter = f[1].text_input("User contains", max_chars=64, placeholder="e.g. bob")
    only_truth = f[2].toggle("Ground truth only", value=False)
    live = f[3].toggle("Live mode", value=False,
                       help="Newest first; refreshes automatically so new alerts appear")
    refresh = f[4].selectbox("Refresh every", [2, 3, 5, 10], index=1, disabled=not live,
                             format_func=lambda s: f"{s} s")

    uf = user_filter.strip()[:64]

    @st.fragment(run_every=refresh if live else None)
    def table():
        with transaction() as cur:
            df = alerts.queue(cur, min_score, only_truth, live, uf)
        if df.empty:
            st.info("No alerts match these filters.")
            return
        pages = max(1, -(-len(df) // PAGE_SIZE))
        top = st.columns([5, 1], vertical_alignment="center")
        top[0].markdown(f"<span class='muted'>{len(df)} alert(s)"
                        f"{' · live, refreshing every ' + str(refresh) + ' s' if live else ''}"
                        f"</span>", unsafe_allow_html=True)
        page = top[1].number_input("Page", 1, pages, 1,
                                   key=f"q_page_{min_score}_{only_truth}_{live}_{uf}",
                                   label_visibility="collapsed") if pages > 1 else 1
        _rows(user, df.iloc[(page - 1) * PAGE_SIZE: page * PAGE_SIZE])

    table()
