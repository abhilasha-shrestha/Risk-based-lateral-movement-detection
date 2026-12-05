"""Investigate one alert: score, animated Neo4j attack graph, triage, download."""
from __future__ import annotations

import streamlit as st

from core import alerts, auth, component, graph, theme as T
from core import validation as V
from core.db import get_driver, transaction
from core.validation import esc
from views.common import card, guarded, header
from views.queue import download_button, STATUS_LABEL


def _build(cur, user, aid):
    with get_driver() as driver, driver.session() as session:
        return graph.build_attack_graph(cur, session, user, aid)


def _pipeline(g):
    s = g["stats"]
    step3 = ("Cypher traversal skipped: path already stored (no double bonus)"
             if g["replay"] else f"Longest time-ordered path: {s['hops']} hop(s), +{g['bonus']} bonus")
    steps = [
        ("pg", "1 · PostgreSQL", f"{s['pulled']} movement edge(s) in the actor's 24 h window"),
        ("neo", "2 · Neo4j MERGE", f"{s['nodes_in_neo']} Host nodes · {s['edges']} MOVE edges"),
        ("neo", "3 · Cypher", step3),
        ("pg", "4 · PostgreSQL", "ALERT_PATH_HOP + score " + str(g["final_score"])),
        ("ok", "5 · Teardown", f"Neo4j nodes left: {s['left']} · {s['ms']} ms total"),
    ]
    st.markdown("<div class='pipe'>" + "".join(
        f"<div class='step {c}' style='animation-delay:{i * .12}s'><b>{t}</b>{esc(d)}</div>"
        for i, (c, t, d) in enumerate(steps)) + "</div>", unsafe_allow_html=True)


def _reasons_chart(rs):
    """One aligned row per signal: name and detail, a bar scaled to the
    largest signal, and the points. Plain HTML so labels never overlap."""
    top = max(1, int(rs["points"].max()))
    rows = []
    for r in rs.sort_values("points", ascending=False).itertuples():
        pts = int(r.points)
        col = T.TERRA if pts >= 25 else (T.TEAL if pts >= 15 else T.MIST)
        rows.append(
            f"<div class='sig'><div><div class='name'>{esc(r.signal)}</div>"
            f"<div class='detail'>{esc(r.detail)}</div></div>"
            f"<div class='track'><div class='fill' style='width:{pts / top * 100:.0f}%;"
            f"background:{col}'></div></div>"
            f"<div class='pts' style='color:{col}'>+{pts}</div></div>")
    st.markdown("".join(rows), unsafe_allow_html=True)


def _picked():
    choice = st.session_state.get("inv_pick", "—")
    if choice != "—":
        st.session_state["selected_alert"] = int(choice.split(" ")[0][1:])
    st.session_state["inv_pick"] = "—"


def render(user):
    header("Investigate", "Score breakdown, the reconstructed attack path and the analyst's "
                          "decision for one alert.")

    with transaction() as cur:
        recent = alerts.queue(cur, 50, False, True, "", limit=40)
    default = st.session_state.get("selected_alert") or (
        int(recent.iloc[0].alert_id) if len(recent) else "")

    pick = st.columns([1.3, 3, 0.8], vertical_alignment="bottom")
    raw = pick[0].text_input("Alert ID", value=str(default), max_chars=12)
    opts = ["—"] + [f"#{int(r.alert_id)} · {r.user_id} · score {int(r.score)}"
                    for r in recent.itertuples()]
    pick[1].selectbox("…or a recent alert", opts, key="inv_pick", on_change=_picked)
    try:
        aid = V.alert_id(raw)
        with transaction() as cur:
            V.alert_exists(cur, aid)
            h = alerts.head(cur, aid)
            rs = alerts.reasons(cur, aid)
            hops = alerts.path(cur, aid)
            tri = alerts.triage_history(cur, aid)
    except V.ValidationError as e:
        st.warning(str(e))
        return
    st.session_state["selected_alert"] = aid

    # ------------------------------------------------------------- header card
    with card():
        c = st.columns([1.1, 3.2, 1.6], vertical_alignment="center")
        c[0].markdown(T.ring(h.score), unsafe_allow_html=True)
        truth = (f"<span class='chip truth'>ground truth · {esc(h.label_source)}</span>"
                 if h.label_source else "<span class='chip'>not in labeled set</span>")
        lab = "<span class='chip lab'>live lab</span>" if h.origin == "lab" else ""
        cur_status = tri.iloc[0].status if len(tri) else None
        c[1].markdown(
            f"<h3 style='margin:0'>Alert #{aid}</h3>"
            f"<div style='margin:.3rem 0'><b>{esc(h.causal_user_id)}</b> "
            f"<span class='muted'>({esc(h.roles or '?')})</span> → "
            f"<b>{esc(h.dst_host_id)}</b> &nbsp;<span class='muted'>{esc(str(h.detected_ts)[:19])}</span></div>"
            f"<span class='chip'>top: {esc(h.rule_triggered)}</span>{lab}{truth}"
            f"<span class='chip st-{cur_status or 'open'}'>{STATUS_LABEL.get(cur_status, 'New')}</span>"
            "<div style='height:.5rem'></div>",
            unsafe_allow_html=True)
        with c[2]:
            row = type("R", (), {"alert_id": aid, "score": h.score, "path_hops": len(hops),
                                 "triage": cur_status})
            download_button(user, row, key=f"dl_inv_{aid}", label="⬇  Download report",
                            use_container_width=True)
            label = "▶  Replay attack graph" if len(hops) else "⚡  Build attack graph"
            go = st.button(label, type="primary", use_container_width=True,
                           disabled=not auth.can(user, "reconstruct"),
                           help=None if auth.can(user, "reconstruct")
                           else "Your role cannot run reconstructions")

    # ------------------------------------------------------------- graph
    graphs = st.session_state.setdefault("graphs", {})
    if go:
        with st.spinner("Projecting the 24 h window into Neo4j and traversing…"):
            g, err = guarded(_build, user, aid)
        if err:
            st.error(err)
        else:
            graphs[aid] = g
            st.rerun()          # refresh header/score/hops after the bonus

    with card():
        st.markdown("<h4 style='margin:0 0 .3rem 0;color:%s'>Attack graph</h4>" % T.TEAL,
                    unsafe_allow_html=True)
        if aid in graphs:
            g = graphs[aid]
            _pipeline(g)
            component.attack_graph(g)
        else:
            st.markdown(
                "<div style='text-align:center;padding:2.2rem 1rem;color:#7d8b8c'>"
                "<div style='font-size:2.4rem'>🕸️</div>"
                "The subgraph is built <b>on demand</b>: Neo4j holds nothing until you press "
                "<b>Build / Replay attack graph</b>.<br>It then animates the actor's moves in time "
                "order and lights up the reconstructed path.</div>", unsafe_allow_html=True)
        if len(hops):
            ch = alerts.chain(hops)
            arrow = f" <span style='color:{T.TERRA}'>→</span> "
            st.markdown("<div style='margin-top:.4rem'><b>Stored path:</b> "
                        + arrow.join(f"<span class='chip'>{esc(x)}</span>" for x in ch)
                        + "</div>", unsafe_allow_html=True)
            with st.expander(f"Hop details ({len(hops)})"):
                st.dataframe(hops, hide_index=True, use_container_width=True)

    # ------------------------------------------------------------- why + triage
    left, right = st.columns([1.15, 1])
    with left, card():
        st.markdown(f"<h4 style='margin:0;color:{T.TEAL}'>Why it fired</h4>"
                    f"<span class='muted'>{alerts.base_score(rs)} points from {len(rs)} signal(s)"
                    f"{', ' + str(int(h.score)) + ' after the path bonus' if int(h.score) != alerts.base_score(rs) else ''}"
                    f"</span>", unsafe_allow_html=True)
        if len(rs):
            _reasons_chart(rs)

    with right, card():
        st.markdown(f"<h4 style='margin:0 0 .4rem 0;color:{T.TEAL}'>Triage</h4>",
                    unsafe_allow_html=True)
        can_triage = auth.can(user, "triage")
        with st.form(f"triage_{aid}", clear_on_submit=True):
            status = st.selectbox("Status", V.STATUSES,
                                  format_func=lambda s: STATUS_LABEL[s],
                                  index=V.STATUSES.index(cur_status) if cur_status else 0,
                                  disabled=not can_triage)
            notes = st.text_area("Notes", max_chars=V.NOTES_MAX, height=110,
                                 placeholder="Required for False positive / Confirmed",
                                 disabled=not can_triage)
            sent = st.form_submit_button("Save decision", disabled=not can_triage,
                                         use_container_width=True)
        if not can_triage:
            st.caption("Viewers can read alerts but not record decisions.")
        if sent:
            _, err = guarded(alerts.save_triage, user, aid, status, notes)
            if err:
                st.error(err)
            else:
                st.toast("Decision saved", icon="✅")
                st.rerun()
        for t in tri.itertuples():
            st.markdown(
                f"<div class='feed'><div class='ev'><b>{esc(STATUS_LABEL.get(t.status, t.status))}</b>"
                f" · {esc(t.analyst)} <span class='muted'>{esc(str(t.created_at)[:19])}</span>"
                f"{'<br>' + esc(t.notes) if t.notes else ''}</div></div>",
                unsafe_allow_html=True)
