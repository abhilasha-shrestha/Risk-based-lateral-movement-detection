"""Admin — analyst accounts, audit log, fixed maintenance commands."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import auth, maintenance as M, theme as T
from core import validation as V
from core.db import df, get_driver, transaction
from views.common import guarded, header


def _run_cmd(cur, user, cmd, pw, ok):
    if cmd == "VERIFY_GRAPH_EMPTY":
        with get_driver() as driver:
            return M.run(cur, user, cmd, pw, ok, driver=driver)
    return M.run(cur, user, cmd, pw, ok)


def render(user):
    # server-side check: the sidebar hides this page, but that is not the control
    if not auth.can(user, "admin"):
        guarded(lambda cur: auth.require(cur, user, "admin"))
        st.error("Access denied: the Admin page needs the admin role.")
        return

    header("Admin", "Analyst accounts, the audit trail and maintenance commands.")
    t1, t2, t3 = st.tabs(["👥  Analysts", "📜  Audit log", "🛠  Maintenance"])

    # ------------------------------------------------------------ analysts
    with t1:
        with transaction() as cur:
            people = df(cur, """SELECT analyst_id, username, role, locked, failed_attempts,
                                       last_login, created_at FROM analyst ORDER BY username""")
        st.dataframe(people, hide_index=True, use_container_width=True,
                     column_config={"locked": st.column_config.CheckboxColumn("locked")})

        c1, c2 = st.columns(2)
        with c1, st.form("new_analyst", clear_on_submit=True):
            st.markdown(f"<h4 style='margin:0;color:{T.TEAL}'>Add analyst</h4>",
                        unsafe_allow_html=True)
            u = st.text_input("Username", max_chars=32, help="3-32 chars: a-z, 0-9, _")
            p1 = st.text_input("Password", type="password", max_chars=72,
                               help="8+ characters with a letter and a digit")
            p2 = st.text_input("Confirm password", type="password", max_chars=72)
            r = st.selectbox("Role", V.ROLES, index=1)
            if st.form_submit_button("Create account", use_container_width=True):
                if p1 != p2:
                    st.error("Passwords do not match.")
                else:
                    _, err = guarded(auth.create_analyst, user, u, p1, r)
                    st.error(err) if err else st.success(f"Account '{u.strip().lower()}' created.")

        with c2, st.form("lock_unlock"):
            st.markdown(f"<h4 style='margin:0;color:{T.TEAL}'>Lock / unlock</h4>",
                        unsafe_allow_html=True)
            names = {f"{x.username} ({'locked' if x.locked else 'active'})": int(x.analyst_id)
                     for x in people.itertuples()}
            who = st.selectbox("Analyst", list(names) or ["—"])
            action = st.radio("Action", ["Unlock (reset failed attempts)", "Lock"],
                              horizontal=True)
            if st.form_submit_button("Apply", use_container_width=True) and names:
                _, err = guarded(auth.set_locked, user, names[who], action == "Lock")
                if err:
                    st.error(err)
                else:
                    st.rerun()

    # ------------------------------------------------------------ audit
    with t2:
        c = st.columns([1.2, 1.2, 1])
        who = c[0].text_input("Username contains", max_chars=64)
        act = c[1].multiselect("Actions", ["login_ok", "login_fail", "login_locked", "logout",
                                           "session_timeout", "reconstruct", "graph_replay",
                                           "triage", "download", "analyst_create",
                                           "analyst_unlock", "analyst_lock", "maintenance",
                                           "maintenance_denied", "access_denied"])
        lim = c[2].select_slider("Rows", [50, 100, 250, 500], value=100)
        with transaction() as cur:
            log = df(cur, """SELECT ts, username, action, alert_id, detail FROM audit_log
                             WHERE (%s = '' OR username ILIKE %s)
                               AND (cardinality(%s::text[]) = 0 OR action = ANY(%s::text[]))
                             ORDER BY ts DESC, audit_id DESC LIMIT %s""",
                     (who.strip(), f"%{who.strip()}%", act, act, lim))
        st.dataframe(log, hide_index=True, use_container_width=True)
        st.caption("The audit log is append-only: a database trigger blocks UPDATE, DELETE "
                   "and TRUNCATE.")

    # ------------------------------------------------------------ maintenance
    with t3:
        with st.form("maint", clear_on_submit=True):
            cmd = st.selectbox("Command", list(M.COMMANDS),
                               format_func=lambda k: f"{k}  ·  {M.COMMANDS[k]}")
            pw = st.text_input("Re-enter your password", type="password", max_chars=72)
            ok = st.checkbox("I confirm I want to run this command")
            go = st.form_submit_button("Run command", use_container_width=True)
        if go:
            with st.spinner(f"Running {cmd}…"):
                res, err = guarded(_run_cmd, user, cmd, pw, ok)
            if err:
                st.error(err)
            else:
                msg, rows = res
                st.success(msg)
                if rows:
                    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
