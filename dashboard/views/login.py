"""Sign-in page."""
from __future__ import annotations
from datetime import datetime

import streamlit as st

from core import auth
from core.db import transaction


def render():
    st.markdown("<style>section[data-testid='stSidebar']{display:none}</style>",
                unsafe_allow_html=True)
    _, mid, _ = st.columns([1.2, 1, 1.2])
    with mid:
        st.markdown("""<div class="login-brand"><div class="logo">🛡️</div>
                       <h1>Lateral Movement</h1>
                       <p class="page-sub">Risk-based investigation · sign in to continue</p></div>""",
                    unsafe_allow_html=True)
        flash = st.session_state.pop("flash", None)
        if flash:
            st.info(flash)
        with st.form("login", clear_on_submit=False):
            u = st.text_input("Username", max_chars=32, placeholder="e.g. analyst1")
            p = st.text_input("Password", type="password", max_chars=72)
            ok = st.form_submit_button("Sign in", use_container_width=True)
        if ok:
            if not u.strip() or not p:
                st.error("Enter both username and password.")
                return
            with transaction() as cur:
                user, msg = auth.login(cur, u, p)
            if user:
                st.session_state["user"] = user
                st.session_state["last_seen"] = datetime.now()
                st.rerun()
            else:
                st.error(msg)
        st.markdown("<p class='muted' style='text-align:center;margin-top:1rem'>"
                    "Accounts lock after 5 failed attempts · sessions expire after 15 min idle</p>",
                    unsafe_allow_html=True)
