"""Connections — reuses the project's existing helpers unchanged.

PostgreSQL: etl/common.connect()     Neo4j: graph/neo.get_driver()
Both read the same .env as the loaders, scorer and listener.
"""
from __future__ import annotations
import sys
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
for sub in ("etl", "graph"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from common import connect          # noqa: E402  (etl/common.py)
from neo import get_driver          # noqa: E402  (graph/neo.py)

__all__ = ["connect", "get_driver", "transaction", "df", "ROOT"]


@contextmanager
def transaction():
    """One connection + cursor; commit on success, roll back on error.
    The core modules never commit themselves — the caller (a page, or
    the test runner, which always rolls back) owns the transaction."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def df(cur, sql: str, params=None) -> pd.DataFrame:
    """Run a parameterized query and return a DataFrame."""
    cur.execute(sql, params or ())
    cols = [c.name for c in cur.description]
    return pd.DataFrame(cur.fetchall(), columns=cols)
