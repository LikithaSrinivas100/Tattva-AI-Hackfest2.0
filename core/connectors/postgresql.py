"""
core/connectors/postgresql.py
PostgreSQLConnector — connects via a psycopg2 connection string.
"""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from .base import AbstractConnector


class PostgreSQLConnector(AbstractConnector):
    """
    Connector for PostgreSQL databases.

    Accepts a standard SQLAlchemy connection string and returns an engine.
    Requires psycopg2 to be installed:  pip install psycopg2-binary

    Accepted formats:
        postgresql://user:password@host:5432/dbname
        postgresql+psycopg2://user:password@host:5432/dbname

    Args:
        connection_string (str): Full SQLAlchemy-compatible PostgreSQL URL.
    """

    def __init__(self, connection_string: str):
        if not connection_string.strip():
            raise ValueError("PostgreSQL connection string cannot be empty.")
        self.connection_string = connection_string.strip()

    def get_engine(self) -> Engine:
        """
        Create and return a SQLAlchemy engine for the PostgreSQL database.

        Returns:
            Engine: SQLAlchemy engine connected to PostgreSQL.

        Raises:
            ConnectionError: If the engine cannot connect.
        """
        # Normalise: ensure we use the psycopg2 dialect explicitly
        cs = self.connection_string
        if cs.startswith("postgresql://") and "+psycopg2" not in cs:
            cs = cs.replace("postgresql://", "postgresql+psycopg2://", 1)

        try:
            engine = create_engine(cs, echo=False, pool_pre_ping=True)
            return engine
        except Exception as exc:
            raise ConnectionError(
                f"Failed to create PostgreSQL engine: {exc}"
            ) from exc
