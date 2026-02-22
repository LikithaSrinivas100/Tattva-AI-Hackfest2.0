"""
core/connectors/sqlite.py
SQLiteConnector — wraps a local .db/.sqlite file into a SQLAlchemy engine.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from .base import AbstractConnector


class SQLiteConnector(AbstractConnector):
    """
    Connector for SQLite databases.

    Accepts a path to a local SQLite file and returns a SQLAlchemy engine
    ready for schema reflection by SchemaEngine.

    Args:
        db_path (str): Absolute path to the .db / .sqlite / .sqlite3 file.
    """

    def __init__(self, db_path: str):
        if not os.path.isfile(db_path):
            raise FileNotFoundError(f"SQLite file not found: {db_path}")
        self.db_path = db_path

    def get_engine(self) -> Engine:
        """
        Create and return a SQLAlchemy engine for the SQLite file.

        Returns:
            Engine: SQLAlchemy engine connected to the SQLite database.
        """
        url = f"sqlite:///{self.db_path}"
        engine = create_engine(
            url,
            echo=False,
            connect_args={"check_same_thread": False},
        )
        return engine
