"""Graph data for the animated views.

build_attack_graph() drives the EXISTING backend unchanged:
  1. graph/project.project()          Postgres (24 h of the actor's logons) -> Neo4j
  2. read the subgraph back from Neo4j (read-only Cypher) -> what we draw
  3. graph/reconstruct.reconstruct_alert()   re-projects, traverses, writes
     ALERT_PATH_HOP + path bonus, tears the subgraph down
     (or, if the alert already has a path, only tear down: re-running
      reconstruct would add the path bonus a second time)
Neo4j is left empty in both cases — the on-demand guarantee holds.
"""
from __future__ import annotations
import time

from . import alerts, audit, auth
from . import validation as V
from .db import df

import project as P            # graph/project.py      (unchanged)
import reconstruct as R        # graph/reconstruct.py  (unchanged)

READ_SUBGRAPH = """
MATCH (s:Host {aid:$aid})-[m:MOVE]->(d:Host {aid:$aid})
RETURN s.host_id AS src, d.host_id AS dst, m.ts AS ts, m.event_id AS event_id,
       m.acct AS acct, m.actor AS actor, m.sensitive AS sensitive,
       m.switch AS switch, m.new_host AS new_host
ORDER BY m.ts, m.event_id
"""
TEARDOWN = "MATCH (n:Host {aid:$aid}) DETACH DELETE n"
COUNT_AID = "MATCH (n:Host {aid:$aid}) RETURN count(n) AS c"


def host_info(cur, host_ids) -> dict:
    ids = sorted({h for h in host_ids if h})
    if not ids:
        return {}
    cur.execute("SELECT host_id, host_type, sensitivity FROM host WHERE host_id = ANY(%s)",
                (ids,))
    info = {r[0]: {"type": r[1] or "workstation", "sens": r[2] or "low"}
            for r in cur.fetchall()}
    for h in ids:
        info.setdefault(h, {"type": "unknown", "sens": "low"})
    return info


def build_attack_graph(cur, session, user: dict, aid_raw) -> dict:
    """Returns everything the animation needs plus pipeline stats."""
    aid = V.alert_id(aid_raw)
    auth.require(cur, user, "reconstruct", aid)
    V.alert_exists(cur, aid)

    already = bool(alerts.path(cur, aid).shape[0])
    t0 = time.perf_counter()
    actor, trigger_ts, dst = P.alert_context(cur, aid)
    try:
        dst_host, n_edges = P.project(cur, session, aid)             # step 1
        nodes_in_neo = session.run(COUNT_AID, aid=aid).single()["c"]
        moves = [dict(r) for r in session.run(READ_SUBGRAPH, aid=aid)]   # step 2
        bonus = 0
        if already:
            session.run(TEARDOWN, aid=aid)                           # step 3 (replay)
        else:
            res = R.reconstruct_alert(aid, cur, session)            # step 3
            bonus = res["bonus"]
    finally:
        session.run(TEARDOWN, aid=aid)       # belt and braces: never leave nodes
    left = session.run(COUNT_AID, aid=aid).single()["c"]
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    hops = alerts.path(cur, aid)
    path_events = [int(x) for x in hops["event_id"].tolist()]
    chain = alerts.chain(hops)
    reasons = alerts.reasons(cur, aid)
    cur.execute("SELECT score FROM alert WHERE alert_id=%s", (aid,))
    final_score = int(cur.fetchone()[0])

    hosts = {dst} | {m["src"] for m in moves} | {m["dst"] for m in moves} | set(chain)
    info = host_info(cur, hosts)

    audit.log(cur, user["username"], "graph_replay" if already else "reconstruct", aid,
              detail=f"{len(chain)} hosts, +{bonus}")
    return {
        "alert_id": aid, "actor": actor, "dst": dst,
        "trigger_ts": str(trigger_ts),
        "moves": [{**m, "ts": str(m["ts"]), "on_path": int(m["event_id"]) in path_events}
                  for m in moves],
        "hosts": info, "chain": chain, "path_events": path_events,
        "base_score": alerts.base_score(reasons), "final_score": final_score,
        "bonus": bonus, "replay": already,
        "stats": {"pulled": n_edges, "nodes_in_neo": nodes_in_neo, "edges": len(moves),
                  "hops": len(path_events), "left": left, "ms": elapsed_ms},
    }


# -------------------------------------------------------------- live map
def live_graph(cur, minutes: int):
    """Lab network state from PostgreSQL (the listener's writes).
    'now' comes from Python, the same clock the listener stamps events
    with (datetime.now()), not the container's UTC clock."""
    from datetime import datetime
    now = datetime.now()
    hosts = df(cur, """SELECT host_id, host_type, sensitivity, ip_address
                       FROM host WHERE origin = 'lab' ORDER BY host_id""")
    events = df(cur, """
        SELECT e.event_id, e.ts, e.src_host_id, e.dst_host_id, e.target_user_id AS account,
               e.source_user_id AS actor, e.success,
               a.alert_id, a.score,
               EXTRACT(EPOCH FROM (%s::timestamp - e.ts))::int AS age_s
        FROM login_event e
        JOIN host h ON h.host_id = e.dst_host_id AND h.origin = 'lab'
        LEFT JOIN alert a ON a.trigger_event_id = e.event_id
        WHERE e.ts > %s::timestamp - make_interval(mins => %s)
        ORDER BY e.ts DESC
        LIMIT 500""", (now, now, minutes))
    return hosts, events
