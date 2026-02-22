"""
core/connectors/sqlserver.py
SQLServerConnector — connects via a pyodbc / mssql connection string.
"""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from .base import AbstractConnector


class SQLServerConnector(AbstractConnector):
    """
    Connector for Microsoft SQL Server databases.

    Accepts a standard SQLAlchemy / ODBC connection string.
    Requires pyodbc:  pip install pyodbc

    Accepted formats:
        mssql+pyodbc://user:password@host/dbname?driver=ODBC+Driver+17+for+SQL+Server
        mssql://user:password@host/dbname

    Args:
        connection_string (str): Full SQLAlchemy-compatible SQL Server URL.
    """

    def __init__(self, connection_string: str):
        if not connection_string.strip():
            raise ValueError("SQL Server connection string cannot be empty.")
        self.connection_string = connection_string.strip()

    def get_engine(self) -> Engine:
        """
        Create and return a SQLAlchemy engine for SQL Server.

        Returns:
            Engine: SQLAlchemy engine connected to SQL Server.

        Raises:
            ConnectionError: If the engine cannot be created.
        """
        cs = self.connection_string
        # Normalise to pyodbc dialect if missing
        if cs.startswith("mssql://") and "+pyodbc" not in cs:
            cs = cs.replace("mssql://", "mssql+pyodbc://", 1)

        try:
            engine = create_engine(cs, echo=False, pool_pre_ping=True)
            return engine
        except Exception as exc:
            raise ConnectionError(
                f"Failed to create SQL Server engine: {exc}"
            ) from exc
