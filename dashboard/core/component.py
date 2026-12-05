"""Embeds the vis-network mind map (static/kg.js) as a Streamlit HTML
component. vis-network is vendored in static/, so the demo works offline."""
from __future__ import annotations
import json
import math
from functools import lru_cache
from pathlib import Path

import streamlit.components.v1 as components

from . import theme as T

STATIC = Path(__file__).resolve().parent.parent / "static"
COLORS = {"teal": T.TEAL, "sky": T.SKY, "sand": T.SAND, "mist": T.MIST, "cream": T.CREAM,
          "terra": T.TERRA, "ochre": T.OCHRE, "ink": T.INK}
ICONS = {"user": T.ICONS["user"], "actor": T.ICONS["actor"], "unknown": T.ICONS["unknown"]}


@lru_cache(maxsize=None)
def _asset(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def _json(obj) -> str:
    # safe inside <script>: no '</script>' break-out, no HTML comment tricks
    return (json.dumps(obj, default=str).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026"))


_DEVICES = f"""
  <span><img src="{T.ICONS['workstation']}">Workstation</span>
  <span><img src="{T.ICONS['server']}">Server</span>
  <span><img src="{T.ICONS['fileserver']}">File server</span>
  <span><img src="{T.ICONS['dc']}">Domain ctrl</span>
  <span><i style="border-color:{T.MIST}"></i>Low</span>
  <span><i style="border-color:{T.OCHRE}"></i>Medium</span>
  <span><i style="border-color:{T.TERRA}"></i>High sensitivity</span>"""

LIVE_LEGEND = f"""<div class="legend">{_DEVICES}
  <span><b style="background:{T.SKY}"></b>Successful logons</span>
  <span><b style="background:{T.OCHRE}"></b>Failed only</span>
  <span><b style="background:{T.TERRA}"></b>Raised an alert</span>
</div>"""

LEGEND = f"""
<div class="legend">
  <span><img src="{T.ICONS['workstation']}">Workstation</span>
  <span><img src="{T.ICONS['server']}">Server</span>
  <span><img src="{T.ICONS['fileserver']}">File server</span>
  <span><img src="{T.ICONS['dc']}">Domain ctrl</span>
  <span><i style="border-color:{T.MIST}"></i>Low</span>
  <span><i style="border-color:{T.OCHRE}"></i>Medium</span>
  <span><i style="border-color:{T.TERRA}"></i>High sensitivity</span>
  <span><b style="background:{T.OCHRE}"></b>Credential switch</span>
  <span><b style="background:{T.TERRA}"></b>Attack path</span>
</div>"""

BASE_CSS = f"""
* {{ box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }}
body {{ margin:0; background: transparent; color:{T.INK}; }}
.wrap {{ background:#fff; border:1px solid {T.SAND}; border-radius:16px; overflow:hidden; }}
#net {{ width:100%; background:
        radial-gradient(circle at 1px 1px, {T.SAND} 1px, transparent 0) 0 0/22px 22px, #fffdfb; }}
.bar {{ display:flex; align-items:center; gap:.5rem; padding:.55rem .8rem; border-bottom:1px solid {T.SAND};
        background:{T.CREAM}; }}
.bar button, .bar select {{ border:1px solid {T.SAND}; background:#fff; color:{T.TEAL}; border-radius:9px;
        padding:.3rem .7rem; font-weight:600; cursor:pointer; font-size:.82rem; }}
.bar button:hover {{ border-color:{T.SKY}; }}
.bar button.primary {{ background:{T.TEAL}; color:{T.CREAM}; border-color:{T.TEAL}; }}
.track {{ flex:1; height:6px; background:{T.SAND}; border-radius:9px; overflow:hidden; }}
#bar {{ height:100%; width:0; background:linear-gradient(90deg,{T.SKY},{T.TERRA}); transition:width .5s; }}
.risk {{ font-size:.75rem; color:#7d8b8c; text-align:right; line-height:1; }}
.risk b {{ font-size:1.5rem; display:block; color:{T.SKY}; }}
#caption {{ padding:.5rem .9rem; font-size:.86rem; min-height:2.1rem; border-top:1px solid {T.SAND}; }}
.tag {{ background:{T.CREAM}; border:1px solid {T.SAND}; border-radius:99px; padding:.05rem .45rem;
        font-size:.72rem; }}
#done {{ display:none; position:absolute; top:62px; right:14px; background:{T.TERRA}; color:#fff;
        border-radius:10px; padding:.35rem .7rem; font-size:.78rem; font-weight:600;
        box-shadow:0 4px 14px rgba(192,103,90,.35); animation: pop .4s ease; }}
@keyframes pop {{ from {{ transform:scale(.6); opacity:0 }} to {{ transform:scale(1); opacity:1 }} }}
.legend {{ display:flex; flex-wrap:wrap; gap:.25rem .9rem; padding:.45rem .9rem; font-size:.74rem;
        color:#6f7f80; border-top:1px solid {T.SAND}; background:{T.CREAM}; }}
.legend span {{ display:flex; align-items:center; gap:.3rem; }}
.legend img {{ width:18px; height:18px; border-radius:50%; border:1px solid {T.SAND}; }}
.legend i {{ width:12px; height:12px; border-radius:50%; border:3px solid; display:inline-block; }}
.legend b {{ width:18px; height:4px; border-radius:3px; display:inline-block; }}
div.vis-tooltip {{ background:#fff; border:1px solid {T.SAND}; border-radius:10px; color:{T.INK};
        font-size:.8rem; padding:.45rem .6rem; box-shadow:0 4px 14px rgba(0,0,0,.08); white-space:pre; }}
"""


def _host_payload(info: dict) -> dict:
    return {h: {"type": v["type"], "sens": v["sens"], "icon": T.icon(v["type"]),
                "ip": v.get("ip")} for h, v in info.items()}


def attack_graph(g: dict, height: int = 520):
    components.html(attack_html(g, height), height=height + 160, scrolling=False)


def attack_html(g: dict, height: int = 520) -> str:
    data = {
        "mode": "attack", "colors": COLORS, "icons": ICONS,
        "hosts": _host_payload(g["hosts"]), "moves": g["moves"], "actor": g["actor"],
        "dst": g["dst"], "chain": g["chain"], "base_score": g["base_score"],
        "final_score": g["final_score"],
    }
    done = f"+{g['bonus']} path bonus" if g["bonus"] else (
        "path already scored" if g["replay"] else "no path bonus")
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head>
<body><div class="wrap" style="position:relative">
  <div class="bar">
    <button id="play" class="primary">▶ Play</button>
    <button id="replay">↺ Replay</button>
    <button id="skip">⏭ Skip</button>
    <select id="speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option>
      <option value="2">2×</option></select>
    <div class="track"><div id="bar"></div></div>
    <div class="risk">risk<b id="score">{g['base_score']}</b></div>
  </div>
  <div id="done">Path found · {done}</div>
  <div id="net" style="height:{height}px"></div>
  <div id="caption"></div>
  {LEGEND}
</div>
<script>{_asset("vis-network.min.js")}</script>
<script>window.KG_DATA = {_json(data)};</script>
<script>{_asset("kg.js")}</script>
</body></html>"""
    return html


def _layout(host_ids: list[str], topo_order: list[str]) -> dict:
    """Topology hosts left-to-right on a gentle wave (kill-chain order);
    any other lab host (raw IPs, ad-hoc names) on an arc underneath."""
    pos = {}
    main = [h for h in topo_order if h in host_ids]
    for i, h in enumerate(main):
        pos[h] = (i * 210 - (len(main) - 1) * 105, -60 if i % 2 else 40)
    extra = [h for h in host_ids if h not in pos]
    for i, h in enumerate(extra):
        ang = math.pi * (0.15 + 0.7 * (i + 0.5) / max(1, len(extra)))
        pos[h] = (math.cos(ang) * -520, 160 + math.sin(ang) * 120)
    return pos


def live_graph(hosts_df, events_df, topo_order: list[str], height: int = 470):
    components.html(live_html(hosts_df, events_df, topo_order, height),
                    height=height + 60, scrolling=False)


def live_html(hosts_df, events_df, topo_order: list[str], height: int = 470) -> str:
    ids = hosts_df["host_id"].tolist()
    info = {r.host_id: {"type": r.host_type or "workstation", "sens": r.sensitivity or "low",
                        "ip": r.ip_address}
            for r in hosts_df.itertuples()}
    pos = _layout(ids, topo_order)
    last_age, alerted_host = {}, set()
    links = {}
    for r in events_df.itertuples():
        for h in (r.dst_host_id,):
            last_age[h] = min(last_age.get(h, 10**9), r.age_s)
        if r.alert_id is not None and r.alert_id == r.alert_id:
            alerted_host.add(r.dst_host_id)
        if r.src_host_id and r.src_host_id != r.dst_host_id and r.src_host_id in info:
            k = (r.src_host_id, r.dst_host_id)
            L = links.setdefault(k, {"src": k[0], "dst": k[1], "n_ok": 0, "n_fail": 0,
                                     "alerted": False, "age_s": 10**9, "last": ""})
            L["n_ok" if r.success else "n_fail"] += 1
            L["alerted"] = L["alerted"] or (r.alert_id is not None and r.alert_id == r.alert_id)
            if r.age_s < L["age_s"]:
                L["age_s"], L["last"] = r.age_s, str(r.ts)[:19]
    data = {
        "mode": "live", "colors": COLORS, "icons": ICONS, "hosts": _host_payload(info),
        "nodes": [{"id": h, "x": pos[h][0], "y": pos[h][1],
                   "age_s": last_age.get(h), "alerted": h in alerted_host} for h in ids],
        "links": list(links.values()),
    }
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head>
<body><div class="wrap"><div id="net" style="height:{height}px"></div>{LIVE_LEGEND}</div>
<script>{_asset("vis-network.min.js")}</script>
<script>window.KG_DATA = {_json(data)};</script>
<script>{_asset("kg.js")}</script></body></html>"""
    return html
