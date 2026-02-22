"""
core/connectors/__init__.py
Factory function to get the right connector based on DB type.
"""

from .sqlite import SQLiteConnector
from .postgresql import PostgreSQLConnector
from .sqlserver import SQLServerConnector
from .mysql import MySQLConnector


def get_connector(db_type: str, **kwargs):
    """
    Factory: return the correct connector instance for the given db_type.

    Args:
        db_type: One of "sqlite", "postgresql", "sqlserver", "mysql"
        **kwargs: Connector-specific arguments:
            sqlite      → db_path (str)
            postgresql  → connection_string (str)
            sqlserver   → connection_string (str)

    Returns:
        An AbstractConnector subclass instance.

    Raises:
        ValueError: for unsupported db_type values.
    """
    if db_type == "sqlite":
        return SQLiteConnector(db_path=kwargs["db_path"])
    elif db_type == "postgresql":
        return PostgreSQLConnector(connection_string=kwargs["connection_string"])
    elif db_type == "sqlserver":
        return SQLServerConnector(connection_string=kwargs["connection_string"])
    elif db_type == "mysql":
        return MySQLConnector(connection_string=kwargs["connection_string"])
    else:
        raise ValueError(
            f"Unsupported database type: '{db_type}'. "
            "Choose from: sqlite, postgresql, sqlserver, mysql."
        )


__all__ = [
    "get_connector",
    "SQLiteConnector",
    "PostgreSQLConnector",
    "SQLServerConnector",
    "MySQLConnector",
]
