"""Opens the graph database from settings."""

from neo4j import Driver, GraphDatabase, NotificationMinimumSeverity

from supply_risk.config import GraphSettings


def create_driver(settings: GraphSettings) -> Driver:
    """Return a driver for the graph database."""
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=("neo4j", settings.neo4j_password.get_secret_value()),
        notifications_min_severity=NotificationMinimumSeverity.OFF,
    )
