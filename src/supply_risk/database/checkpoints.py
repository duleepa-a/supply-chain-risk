"""Storage for paused workflows, in a schema of its own.

Saved state has no row-level rules, so it must only be read through the
investigation service, which first checks who owns the investigation.
"""

from typing import Any

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection, sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from supply_risk.config import DB_APP_USER

SCHEMA = "checkpoints"


def _conninfo(conninfo: str) -> str:
    """Point a connection at the checkpoint schema."""
    return make_conninfo(conninfo, options=f"-c search_path={SCHEMA}")


def recreate_checkpoints(admin_conninfo: str) -> None:
    """Drop and create the checkpoint tables."""
    schema = sql.Identifier(SCHEMA)
    user = sql.Identifier(DB_APP_USER)
    with Connection[DictRow].connect(
        _conninfo(admin_conninfo), autocommit=True, row_factory=dict_row
    ) as conn:
        conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(schema))
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        PostgresSaver(conn).setup()
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, user))
        conn.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {} TO {}"
            ).format(schema, user)
        )


def checkpoint_pool(app_conninfo: str) -> ConnectionPool[Connection[DictRow]]:
    """Return an unopened pool configured as the saver needs."""
    options: dict[str, Any] = {"autocommit": True, "row_factory": dict_row}
    return ConnectionPool(_conninfo(app_conninfo), kwargs=options, open=False)
