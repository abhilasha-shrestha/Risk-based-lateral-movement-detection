"""Shared page helpers."""
from __future__ import annotations
import logging

from core.auth import AccessDenied
from core.db import transaction
from core.maintenance import CommandRefused
from core.validation import ValidationError

log = logging.getLogger("dashboard")
EXPECTED = (AccessDenied, ValidationError, CommandRefused)


def guarded(fn, *args, **kw):
    """Run fn(cur, ...) in one transaction. Expected refusals (bad input,
    missing permission) are returned as a message AND committed, so the
    audit row written before the refusal is kept. Anything else rolls back
    and shows a generic message (details go to the server log only)."""
    try:
        with transaction() as cur:
            try:
                return fn(cur, *args, **kw), None
            except EXPECTED as e:
                return None, str(e)
    except Exception:
        log.exception("action failed")
        return None, "Something went wrong. The action was not saved."


def header(title: str, sub: str):
    import streamlit as st
    st.markdown(f"<p class='page-title'>{title}</p><p class='page-sub'>{sub}</p>",
                unsafe_allow_html=True)


def card():
    """A bordered container that is also painted as a white card. Streamlit
    gives every vertical block the same test id, so the marker span is what
    lets the CSS tell real cards apart from layout wrappers."""
    import streamlit as st
    box = st.container(border=True)
    box.markdown("<span class='cardmark'></span>", unsafe_allow_html=True)
    return box
