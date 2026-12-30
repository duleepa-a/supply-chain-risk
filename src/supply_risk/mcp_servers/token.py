"""Signs in and prints the Claude Desktop settings for the three servers.

Usage: mcp-token <email> [--hours N]
"""

import argparse
import getpass
import json
import sys
from datetime import timedelta

import psycopg

from supply_risk.access.passwords import verify_password
from supply_risk.access.tokens import create_token
from supply_risk.config import ApiSettings
from supply_risk.database.users import find_user
from supply_risk.mcp_servers.__main__ import project_home
from supply_risk.mcp_servers.client import Server

MAX_HOURS = 24


def desktop_config(token: str) -> dict[str, object]:
    """Return the settings entry for every server."""
    env = {"SUPPLY_RISK_TOKEN": token, "SUPPLY_RISK_HOME": str(project_home())}
    return {
        "mcpServers": {
            f"supply-risk-{server}": {
                "command": sys.executable,
                "args": ["-m", "supply_risk.mcp_servers", server.value],
                "env": env,
            }
            for server in Server
        }
    }


def main() -> None:
    """Check the password and print the settings."""
    parser = argparse.ArgumentParser(description="Create a token for Claude Desktop")
    parser.add_argument("email")
    parser.add_argument("--hours", type=int, default=8)
    options = parser.parse_args()
    if not 0 < options.hours <= MAX_HOURS:
        sys.exit(f"Hours must be 1 to {MAX_HOURS}")

    settings = ApiSettings()  # type: ignore[call-arg]
    with psycopg.connect(settings.app_conninfo) as conn:
        user = find_user(conn, options.email)
    password = getpass.getpass("Password: ")
    valid = verify_password(password, user.password_hash if user else None)
    if user is None or not valid:
        sys.exit("Wrong email or password")

    token = create_token(
        user.to_context(),
        settings.jwt_secret.get_secret_value(),
        timedelta(hours=options.hours),
    )
    print(json.dumps(desktop_config(token), indent=2))


if __name__ == "__main__":
    main()
