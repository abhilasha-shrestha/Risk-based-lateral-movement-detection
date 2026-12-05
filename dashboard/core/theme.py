"""Light cream theme. Palette 658689 / 6DABC4 / DCD3CE / 94B9CC / F5EFEA,
plus two muted danger tones (terracotta, ochre) for risk only."""
from __future__ import annotations
import base64

TEAL = "#658689"     # primary: sidebar, headers, buttons
SKY = "#6DABC4"      # accent: links, active, graph edges
SAND = "#DCD3CE"     # borders, dividers
MIST = "#94B9CC"     # secondary: bars, low-sensitivity ring
CREAM = "#F5EFEA"    # page background
TERRA = "#C0675A"    # danger: high risk / sensitive / attack path
OCHRE = "#D4A35A"    # warning: medium risk / credential switch
INK = "#2F3E40"      # body text
WHITE = "#FFFFFF"

SENS_COLOR = {"low": MIST, "medium": OCHRE, "high": TERRA}


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def score_color(score: float) -> str:
    return TERRA if score >= 80 else OCHRE if score >= 65 else SKY


def score_label(score: float) -> str:
    return "High" if score >= 80 else "Elevated" if score >= 65 else "Moderate"


# ------------------------------------------------------------------ icons
def _svg(inner: str) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
           f'<rect width="64" height="64" fill="{WHITE}"/>{inner}</svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


ICONS = {
    # laptop / workstation
    "workstation": _svg(
        f'<rect x="14" y="17" width="36" height="23" rx="2.5" fill="none" stroke="{TEAL}" stroke-width="3.5"/>'
        f'<rect x="19" y="22" width="26" height="13" fill="{MIST}"/>'
        f'<path d="M9 44 h46 l-4 5 h-38 z" fill="{TEAL}"/>'),
    # server rack
    "server": _svg(
        ''.join(f'<rect x="17" y="{y}" width="30" height="10" rx="2" fill="{TEAL}"/>'
                f'<circle cx="23" cy="{y + 5}" r="2" fill="{SKY}"/>'
                f'<rect x="29" y="{y + 4}" width="13" height="2" fill="{CREAM}"/>'
                for y in (13, 27, 41))),
    # file server: database cylinder
    "fileserver": _svg(
        f'<ellipse cx="32" cy="17" rx="15" ry="5" fill="{TEAL}"/>'
        f'<path d="M17 17 v30 a15 5 0 0 0 30 0 v-30" fill="{TEAL}"/>'
        f'<path d="M17 27 a15 5 0 0 0 30 0 M17 37 a15 5 0 0 0 30 0" fill="none" stroke="{CREAM}" stroke-width="2"/>'
        f'<ellipse cx="32" cy="17" rx="15" ry="5" fill="{MIST}"/>'),
    # domain controller: shield
    "dc": _svg(
        f'<path d="M32 10 l17 6 v13 c0 11 -8 19 -17 23 c-9 -4 -17 -12 -17 -23 v-13 z" fill="{TEAL}"/>'
        f'<path d="M25 31 l5 5 l10 -11" fill="none" stroke="{CREAM}" stroke-width="3.5"/>'),
    # unresolved source (raw IP)
    "unknown": _svg(
        f'<circle cx="32" cy="32" r="16" fill="none" stroke="{TEAL}" stroke-width="3"/>'
        f'<path d="M16 32 h32 M32 16 c-8 9 -8 23 0 32 c8 -9 8 -23 0 -32" fill="none" stroke="{TEAL}" stroke-width="2.5"/>'),
    # user / account
    "user": _svg(
        f'<circle cx="32" cy="24" r="10" fill="{SKY}"/>'
        f'<path d="M13 52 c2 -12 10 -17 19 -17 s17 5 19 17 z" fill="{SKY}"/>'),
    "actor": _svg(
        f'<circle cx="32" cy="24" r="10" fill="{OCHRE}"/>'
        f'<path d="M13 52 c2 -12 10 -17 19 -17 s17 5 19 17 z" fill="{OCHRE}"/>'),
}


def icon(host_type: str | None) -> str:
    return ICONS.get(host_type or "unknown", ICONS["unknown"])


# ------------------------------------------------------------------ CSS
CSS = f"""
<style>
:root {{ --teal:{TEAL}; --sky:{SKY}; --sand:{SAND}; --mist:{MIST}; --cream:{CREAM};
        --terra:{TERRA}; --ochre:{OCHRE}; --ink:{INK}; }}
html, body, [class*="css"] {{ font-family: "Segoe UI", "Inter", system-ui, sans-serif; }}
.stApp {{ background: var(--cream); color: var(--ink); }}
.block-container {{ padding-top: 1.6rem; max-width: 1400px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
#MainMenu, footer {{ visibility: hidden; }}

/* sidebar */
section[data-testid="stSidebar"] {{ background: {WHITE}; border-right: 1px solid {SAND}; }}
section[data-testid="stSidebar"] * {{ color: #111 !important; }}
section[data-testid="stSidebar"] div[data-testid="stVerticalBlockBorderWrapper"] {{ background: transparent; }}
section[data-testid="stSidebar"] .stButton button {{ background: {CREAM}; border: 1px solid {SAND}; }}
section[data-testid="stSidebar"] .stButton button:hover {{ background: {SAND}; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
    padding: .45rem .7rem; border-radius: 10px; margin-bottom: .2rem; width: 100%;
    transition: background .2s; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background: {CREAM}; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
    background: {SAND}; font-weight: 600; box-shadow: inset 3px 0 0 {TEAL}; }}
section[data-testid="stSidebar"] .sb-box {{ background: {CREAM}; border: 1px solid {SAND}; }}

/* headings */
h1, h2, h3 {{ color: {TEAL}; letter-spacing: -.01em; }}
.page-title {{ font-size: 1.9rem; font-weight: 700; color: {TEAL}; margin: 0; }}
.page-sub {{ color: #6f7f80; margin: .1rem 0 1.1rem 0; }}

/* cards */
.card {{ background: {WHITE}; border: 1px solid {SAND}; border-radius: 16px;
        padding: 1.1rem 1.25rem; box-shadow: 0 2px 10px rgba(101,134,137,.07);
        margin-bottom: .9rem; }}
.card h4 {{ margin: 0 0 .5rem 0; color: {TEAL}; font-size: 1.02rem; }}
/* only containers made with views.common.card() are painted white; Streamlit gives
   layout wrappers the same test id, so they are matched by the marker span */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"]
        > div[data-testid="stElementContainer"] .cardmark) {{
        background: {WHITE}; border-color: {SAND} !important; border-radius: 16px !important;
        box-shadow: 0 2px 10px rgba(101,134,137,.07); padding: 1.1rem 1.2rem 1.2rem 1.2rem; }}
div[data-testid="stElementContainer"]:has(.cardmark) {{ display: none; }}
.stButton button p, .stDownloadButton button p {{ white-space: nowrap; }}

/* why-it-fired bars */
.sig {{ display:grid; grid-template-columns: minmax(12rem, 40%) 1fr 3rem; align-items:center; gap:.7rem;
        padding:.45rem 0; border-bottom: 1px solid {CREAM}; }}
.sig:last-child {{ border-bottom: 0; }}
.sig .name {{ font-weight:600; font-size:.86rem; color:{INK}; overflow-wrap:anywhere; }}
.sig .detail {{ font-size:.78rem; color:#6f7f80; margin-top:.1rem; }}
.sig .track {{ height:12px; background:{CREAM}; border-radius:99px; overflow:hidden; }}
.sig .fill {{ height:100%; border-radius:99px; animation: grow .7s ease both; transform-origin:left; }}
.sig .pts {{ text-align:right; font-weight:700; font-size:.9rem; }}
@keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}

/* buttons */
.stButton button, .stDownloadButton button, .stFormSubmitButton button {{
    border-radius: 10px; border: 1px solid {SAND}; transition: all .15s; font-weight: 500; }}
.stButton button[kind="primary"], .stFormSubmitButton button {{
    background: {TEAL}; color: {CREAM}; border-color: {TEAL}; }}
.stButton button:hover, .stDownloadButton button:hover {{ border-color: {SKY}; color: {TEAL};
    transform: translateY(-1px); box-shadow: 0 3px 8px rgba(101,134,137,.18); }}
.stButton button[kind="primary"]:hover {{ background: #577477; color: {CREAM}; }}

/* chips and badges */
.badge {{ display:inline-block; min-width: 46px; text-align:center; padding: .28rem .55rem;
         border-radius: 999px; color: #fff; font-weight: 700; font-size: .9rem; }}
.chip {{ display:inline-block; padding: .14rem .6rem; border-radius: 999px; font-size: .78rem;
        background: {CREAM}; border: 1px solid {SAND}; color: {INK}; margin-right: .25rem; }}
.chip.truth {{ background: #f6e3df; border-color: {TERRA}; color: {TERRA}; font-weight: 600; }}
.chip.lab {{ background: #e5f1f6; border-color: {SKY}; color: #3f7f99; font-weight: 600; }}
.chip.st-open {{ background:#eef3f5; }}
.chip.st-investigating {{ background:#fbf1df; border-color:{OCHRE}; color:#9a6d22; }}
.chip.st-false_positive {{ background:#eef3f5; border-color:{MIST}; color:{TEAL}; }}
.chip.st-confirmed {{ background:#f6e3df; border-color:{TERRA}; color:{TERRA}; }}
.muted {{ color: #7d8b8c; font-size: .85rem; }}
.row-user {{ font-weight: 600; color: {INK}; }}
.qhead {{ font-size: .75rem; text-transform: uppercase; letter-spacing: .06em; color: #7d8b8c; }}

/* score ring */
.ring {{ width: 118px; height: 118px; border-radius: 50%; display:flex; align-items:center;
        justify-content:center; margin: auto; }}
.ring > div {{ width: 92px; height: 92px; border-radius: 50%; background: #fff; display:flex;
        flex-direction:column; align-items:center; justify-content:center; }}
.ring b {{ font-size: 1.9rem; line-height: 1; }}

/* pipeline strip */
.pipe {{ display:flex; gap:.4rem; flex-wrap: wrap; margin: .3rem 0 .6rem 0; }}
.pipe .step {{ flex: 1 1 140px; background: {CREAM}; border: 1px solid {SAND}; border-radius: 12px;
        padding: .5rem .65rem; font-size: .8rem; animation: fadein .5s ease both; }}
.pipe .step b {{ display:block; color: {TEAL}; font-size: .78rem; text-transform: uppercase;
        letter-spacing: .05em; }}
.pipe .step.pg {{ border-left: 4px solid {SKY}; }}
.pipe .step.neo {{ border-left: 4px solid {OCHRE}; }}
.pipe .step.ok {{ border-left: 4px solid {TEAL}; }}
@keyframes fadein {{ from {{ opacity:0; transform: translateY(6px); }} to {{ opacity:1; transform:none; }} }}

/* live feed */
.feed {{ max-height: 520px; overflow-y: auto; }}
.feed .ev {{ padding: .45rem .6rem; border-radius: 10px; margin-bottom: .3rem; background: {CREAM};
        border-left: 4px solid {MIST}; font-size: .84rem; animation: fadein .4s ease both; }}
.feed .ev.fail {{ border-left-color: {OCHRE}; }}
.feed .ev.alert {{ border-left-color: {TERRA}; background: #f8ebe7; }}

/* login */
.login-brand {{ text-align:center; margin-top: 2.5rem; }}
.login-brand .logo {{ width:68px; height:68px; border-radius: 20px; margin: 0 auto .6rem auto;
        background: linear-gradient(135deg, {TEAL}, {SKY}); display:flex; align-items:center;
        justify-content:center; color:#fff; font-size: 2rem; box-shadow: 0 8px 22px rgba(101,134,137,.35); }}
.login-brand h1 {{ margin: .2rem 0 0 0; font-size: 1.7rem; }}

div[data-testid="stForm"] {{ background: {WHITE}; border: 1px solid {SAND}; border-radius: 16px; }}
.stTabs [data-baseweb="tab-list"] {{ gap: .3rem; }}
.stTabs [data-baseweb="tab"] {{ background: {WHITE}; border-radius: 10px 10px 0 0; padding: .4rem 1rem; }}
</style>
"""


def badge(score: float) -> str:
    return (f'<span class="badge" style="background:{score_color(score)}">'
            f'{int(score)}</span>')


def ring(score: float, sub: str = "") -> str:
    c = score_color(score)
    pct = max(0, min(100, score))
    return (f'<div class="ring" style="background: conic-gradient({c} {pct}%, {SAND} 0)">'
            f'<div><b style="color:{c}">{int(score)}</b>'
            f'<span class="muted">{sub or score_label(score)}</span></div></div>')
