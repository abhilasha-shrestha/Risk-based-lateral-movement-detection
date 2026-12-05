"""Lateral Movement Investigation — analyst dashboard (Phase 5 UI).

Pages: Alert queue · Investigate · Live monitor · Admin (admins only),
behind an analyst sign-in. The detection backend (etl/, detect/, graph/,
ingest/) is used unchanged; see README_PHASE5.md.

Run from the repo root (so .streamlit/config.toml is picked up):
    streamlit run dashboard/app.py
First time only:
    python dashboard/migrate.py          # adds analyst/triage/audit tables + an admin
"""
from __future__ import annotations
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

st.set_page_config(page_title="Lateral Movement Investigation", page_icon="🛡️",
                   layout="wide", initial_sidebar_state="expanded")

from core import auth, audit, theme as T          # noqa: E402
from core.db import transaction                     # noqa: E402
from core.validation import esc                     # noqa: E402
from views import login, queue, investigate, live, admin   # noqa: E402

st.markdown(T.CSS, unsafe_allow_html=True)

PAGES = {
    "Alert queue": queue.render,
    "Investigate": investigate.render,
    "Live monitor": live.render,
    "Admin": admin.render,
}
ICONS = {"Alert queue": "▤", "Investigate": "◎", "Live monitor": "◉", "Admin": "⚙"}


def sign_out(reason: str = "logout"):
    user = st.session_state.get("user")
    if user:
        try:
            with transaction() as cur:
                audit.log(cur, user["username"], reason)
        except Exception:
            pass
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    if reason == "session_timeout":
        st.session_state["flash"] = "You were signed out after 15 minutes of inactivity."


# ------------------------------------------------------------ session gate
user = st.session_state.get("user")
if user:
    if auth.is_expired(st.session_state.get("last_seen")):
        sign_out("session_timeout")
        user = None
    else:
        with transaction() as cur:
            fresh = auth.refresh(cur, user)
        if fresh is None:                       # locked or removed meanwhile
            sign_out("logout")
            st.session_state["flash"] = "Your account is no longer active."
            user = None
        else:
            st.session_state["user"] = user = fresh
            st.session_state["last_seen"] = datetime.now()

if not user:
    login.render()
    st.stop()

# ------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown(
        f"""<div style="display:flex;align-items:center;gap:.6rem;margin:.2rem 0 1.2rem 0">
              <div style="width:42px;height:42px;border-radius:12px;background:#F5EFEA;border:1px solid #DCD3CE;
                   display:flex;align-items:center;justify-content:center;font-size:1.4rem">🛡️</div>
              <div><div style="font-weight:700;font-size:1.05rem;line-height:1.1">Lateral Movement</div>
                   <div style="font-size:.78rem;opacity:.8">Risk-based investigation</div></div>
            </div>""", unsafe_allow_html=True)
    options = [p for p in PAGES if p != "Admin" or auth.can(user, "admin")]
    if st.session_state.get("nav") not in options:
        st.session_state["nav"] = options[0]
    st.radio("Navigate", options, key="nav", label_visibility="collapsed",
             format_func=lambda p: f"{ICONS[p]}   {p}")
    st.markdown("<div style='height:1.2rem'></div>", unsafe_allow_html=True)
    st.markdown(
        f"""<div class="sb-box" style="border-radius:12px;padding:.6rem .75rem;
                 font-size:.85rem">Signed in as <b>{esc(user['username'])}</b><br>
                 <span style="opacity:.8">role: {esc(user['role'])}</span></div>""",
        unsafe_allow_html=True)
    if st.button("Sign out", use_container_width=True):
        sign_out("logout")
        st.rerun()
    st.caption("A high score is a reason to look, not proof a person is malicious.")

PAGES[st.session_state["nav"]](user)
