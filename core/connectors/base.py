"""
core/connectors/base.py
Abstract base class that all database connectors must implement.
"""

from abc import ABC, abstractmethod
from sqlalchemy.engine import Engine


class AbstractConnector(ABC):
    """
    Base class for all Tattva AI database connectors.

    Subclasses must implement `get_engine()` which returns a live
    SQLAlchemy engine that SchemaEngine can immediately use.
    """

    @abstractmethod
    def get_engine(self) -> Engine:
        """
        Build and return a SQLAlchemy Engine configured for this connection.

        Returns:
            sqlalchemy.engine.Engine: A ready-to-use engine.

        Raises:
            ConnectionError: If the connection cannot be established.
        """
        ...

    def test_connection(self) -> bool:
        """
        Attempt a lightweight query to validate connectivity.

        Returns:
            True if the connection succeeds, False otherwise.
        """
        try:
            engine = self.get_engine()
            with engine.connect():
                pass
            engine.dispose()
            return True
        except Exception:
            return False
