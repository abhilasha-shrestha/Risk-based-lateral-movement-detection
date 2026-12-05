"""Live monitor — the lab network as the listener sees it."""
from __future__ import annotations
import json

import streamlit as st

from core import component, graph, theme as T
from core.db import ROOT, transaction
from core.validation import esc
from views.common import card, header

WINDOWS = {"15 min": 15, "1 hour": 60, "24 hours": 1440, "7 days": 10080}


def _topology_order() -> list[str]:
    try:
        topo = json.loads((ROOT / "lab" / "lab_topology.json").read_text())
        return [h["host_id"] for h in topo["hosts"]]
    except Exception:
        return []


def _goto(aid):
    st.session_state["selected_alert"] = int(aid)
    st.session_state["nav"] = "Investigate"


def render(user):
    header("Live monitor", "Lab hosts and SSH logons as they reach the syslog listener. "
                           "Hosts pulse when they receive a logon; red links raised an alert.")
    f = st.columns([1.4, 1, 1.2, 3], vertical_alignment="bottom")
    win = f[0].selectbox("Window", list(WINDOWS), index=2)
    auto = f[1].toggle("Auto-refresh", value=True)
    every = f[2].selectbox("Refresh every", [2, 3, 5, 10], index=1, disabled=not auto,
                           format_func=lambda s: f"{s} s")
    topo = _topology_order()

    @st.fragment(run_every=every if auto else None)
    def body():
        with transaction() as cur:
            hosts, events = graph.live_graph(cur, WINDOWS[win])
        n_ok = int(events["success"].sum()) if len(events) else 0
        n_fail = len(events) - n_ok
        n_alert = int(events["alert_id"].notna().sum()) if len(events) else 0
        st.markdown(
            f"<span class='chip'>{len(hosts)} lab hosts</span>"
            f"<span class='chip'>{n_ok} successful logons</span>"
            f"<span class='chip st-investigating'>{n_fail} failed</span>"
            f"<span class='chip st-confirmed'>{n_alert} alert(s)</span>",
            unsafe_allow_html=True)

        left, right = st.columns([2.3, 1])
        with left:
            if hosts.empty:
                st.info("No lab hosts yet. Start ingest/listener.py: it seeds the lab "
                        "topology on startup.")
            else:
                component.live_graph(hosts, events, topo)
        with right, card():
            st.markdown(f"<h4 style='margin:0 0 .4rem 0;color:{T.TEAL}'>Event feed</h4>",
                        unsafe_allow_html=True)
            if events.empty:
                st.markdown("<span class='muted'>No lab logons in this window. Run "
                            "<code>demo/simulate_attack.py</code> or the lab VMs.</span>",
                            unsafe_allow_html=True)
            rows = []
            for e in events.head(30).itertuples():
                alerted = e.alert_id == e.alert_id and e.alert_id is not None
                cls = "alert" if alerted else ("" if e.success else "fail")
                tag = (f" <span class='badge' style='background:{T.score_color(e.score)};"
                       f"font-size:.72rem;padding:.1rem .45rem'>{int(e.score)}</span>"
                       if alerted else "")
                rows.append(
                    f"<div class='ev {cls}'><b>{'✓' if e.success else '✗'} {esc(e.account)}</b>"
                    f" {esc(e.src_host_id)} → <b>{esc(e.dst_host_id)}</b>{tag}<br>"
                    f"<span class='muted'>{esc(str(e.ts)[:19])}</span></div>")
            st.markdown("<div class='feed'>" + "".join(rows) + "</div>",
                        unsafe_allow_html=True)
            al = events[events["alert_id"].notna()].drop_duplicates("alert_id").head(4)
            for a in al.itertuples():
                if st.button(f"Investigate alert #{int(a.alert_id)}", key=f"lv_{int(a.alert_id)}",
                             on_click=_goto, args=(a.alert_id,), use_container_width=True):
                    st.rerun()

    body()
