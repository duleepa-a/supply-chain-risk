"""Creates the database schema and the restricted application user."""

from importlib.resources import files

from psycopg import Connection, sql

from supply_risk.config import DB_APP_USER, DB_SCHEMA


def recreate_schema(conn: Connection, app_password: str) -> None:
    """Drop and rebuild the project schema. All data in it is lost."""
    schema = sql.Identifier(DB_SCHEMA)
    conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(schema))
    conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
    conn.execute(sql.SQL("CREATE EXTENSION vector SCHEMA {}").format(schema))
    _ensure_app_user(conn, app_password)
    _run_schema_files(conn)


def _ensure_app_user(conn: Connection, password: str) -> None:
    """Create or update the user that must always obey the access rules."""
    user = sql.Identifier(DB_APP_USER)
    exists = conn.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s", [DB_APP_USER]
    ).fetchone()
    action = sql.SQL("ALTER" if exists else "CREATE")
    conn.execute(
        sql.SQL(
            "{} ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE "
            "PASSWORD {}"
        ).format(action, user, sql.Literal(password))
    )
    conn.execute(
        sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
            sql.Identifier(DB_SCHEMA), user
        )
    )


def _run_schema_files(conn: Connection) -> None:
    """Run every schema file in name order."""
    folder = files("supply_risk.database") / "schema"
    scripts = [item for item in folder.iterdir() if item.name.endswith(".sql")]
    for script in sorted(scripts, key=lambda item: item.name):
        conn.execute(script.read_text(encoding="utf-8").encode())


def ensure_database(maintenance: Connection, name: str) -> None:
    """Create a database if it does not exist. The connection must autocommit."""
    query = "SELECT 1 FROM pg_database WHERE datname = %s"
    if maintenance.execute(query, [name]).fetchone() is None:
        maintenance.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
