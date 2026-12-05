"""Read queries for alerts + the triage write. All parameterized."""
from __future__ import annotations

from . import audit, auth
from . import validation as V
from .db import df


def queue(cur, min_score: int, only_truth: bool, live: bool, user_filter: str = "",
          limit: int = 300):
    """Same ordering rule as the original dashboard: live lab alerts first,
    else ~1000 CERT alerts push them past the LIMIT."""
    order = "a.alert_id DESC" if live else "a.score DESC, a.detected_ts"
    truth = "AND EXISTS (SELECT 1 FROM redteam_label l WHERE l.event_id = a.trigger_event_id)" \
        if only_truth else ""
    return df(cur, f"""
        SELECT a.alert_id, a.detected_ts, a.causal_user_id AS user_id,
               COALESCE(u.roles,'?') AS role, u.origin, a.score,
               a.rule_triggered AS top_signal,
               EXISTS (SELECT 1 FROM redteam_label l
                       WHERE l.event_id = a.trigger_event_id) AS labeled,
               (SELECT count(*) FROM alert_path_hop h
                 WHERE h.alert_id = a.alert_id) AS path_hops,
               (SELECT t.status FROM alert_triage t WHERE t.alert_id = a.alert_id
                 ORDER BY t.created_at DESC, t.triage_id DESC LIMIT 1) AS triage
        FROM alert a
        LEFT JOIN app_user u ON u.user_id = a.causal_user_id
        WHERE a.score >= %s {truth}
          AND (%s = '' OR a.causal_user_id ILIKE %s)
        ORDER BY (u.origin = 'lab') DESC NULLS LAST, {order}
        LIMIT %s""",
        (min_score, user_filter, f"%{user_filter}%", limit))


def head(cur, aid: int):
    d = df(cur, """
        SELECT a.alert_id, a.detected_ts, a.causal_user_id, u.roles, u.origin,
               a.score, a.rule_triggered, a.trigger_event_id,
               e.dst_host_id, e.src_host_id,
               (SELECT source FROM redteam_label l
                 WHERE l.event_id = a.trigger_event_id LIMIT 1) AS label_source
        FROM alert a
        LEFT JOIN app_user u ON u.user_id = a.causal_user_id
        LEFT JOIN login_event e ON e.event_id = a.trigger_event_id
        WHERE a.alert_id = %s""", (aid,))
    return None if d.empty else d.iloc[0]


def reasons(cur, aid: int):
    return df(cur, """SELECT signal, points, detail FROM alert_reason
                      WHERE alert_id = %s ORDER BY points DESC, signal""", (aid,))


def path(cur, aid: int):
    return df(cur, """
        SELECT h.hop_order, e.event_id, e.ts, e.src_host_id, e.dst_host_id,
               e.source_user_id AS actor, e.target_user_id AS account,
               ho.host_type, ho.sensitivity
        FROM alert_path_hop h
        JOIN login_event e ON e.event_id = h.event_id
        LEFT JOIN host ho ON ho.host_id = e.dst_host_id
        WHERE h.alert_id = %s ORDER BY h.hop_order""", (aid,))


def chain(path_df) -> list[str]:
    """Host chain A -> B -> C from the hop rows."""
    if path_df is None or path_df.empty:
        return []
    hosts = []
    first = path_df.iloc[0]
    if first.src_host_id and first.src_host_id != first.dst_host_id:
        hosts.append(str(first.src_host_id))
    for _, r in path_df.iterrows():
        if not hosts or hosts[-1] != r.dst_host_id:
            hosts.append(str(r.dst_host_id))
    return hosts


def base_score(reasons_df) -> int:
    """Score before the path bonus: the capped sum of the reason rows."""
    return min(100, int(reasons_df["points"].sum())) if len(reasons_df) else 0


# ------------------------------------------------------------------ triage
def triage_history(cur, aid: int):
    return df(cur, """
        SELECT t.created_at, an.username AS analyst, t.status, t.notes
        FROM alert_triage t JOIN analyst an ON an.analyst_id = t.analyst_id
        WHERE t.alert_id = %s ORDER BY t.created_at DESC, t.triage_id DESC""", (aid,))


def save_triage(cur, user: dict, aid_raw, status_raw, notes_raw) -> int:
    aid = V.alert_id(aid_raw)
    auth.require(cur, user, "triage", aid)
    st = V.status(status_raw)
    nt = V.notes(st, notes_raw)
    V.alert_exists(cur, aid)
    cur.execute("""INSERT INTO alert_triage (alert_id, analyst_id, status, notes)
                   VALUES (%s,%s,%s,%s) RETURNING triage_id""",
                (aid, user["analyst_id"], st, nt))
    tid = cur.fetchone()[0]
    audit.log(cur, user["username"], "triage", aid, detail=st)
    return tid
