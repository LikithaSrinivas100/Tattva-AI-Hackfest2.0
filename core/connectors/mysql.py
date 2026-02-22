"""
core/connectors/mysql.py
MySQLConnector — connects via a pymysql or mysqlconnector connection string.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .base import AbstractConnector


class MySQLConnector(AbstractConnector):
    """
    Connector for MySQL databases.

    Accepts a standard SQLAlchemy connection string and returns an engine.

    Accepted formats:
        mysql+pymysql://user:password@host:3306/dbname
        mysql://user:password@host:3306/dbname   (auto-upgraded to pymysql)
        mysql+mysqlconnector://user:password@host:3306/dbname

    Args:
        connection_string (str): Full SQLAlchemy-compatible MySQL URL.
    """

    def __init__(self, connection_string: str):
        if not connection_string.strip():
            raise ValueError("MySQL connection string cannot be empty.")
        self.connection_string = connection_string.strip()

    def get_engine(self) -> Engine:
        """
        Create and return a SQLAlchemy engine for MySQL.

        Returns:
            Engine: SQLAlchemy engine connected to MySQL.

        Raises:
            ConnectionError: If the engine cannot be created or connect fails.
        """
        cs = self.connection_string

        # Normalise: ensure a supported dialect is specified
        if cs.startswith("mysql://") and "+" not in cs.split("://")[0]:
            cs = cs.replace("mysql://", "mysql+pymysql://", 1)

        # Build connect_args based on dialect
        connect_args = {"connect_timeout": 10}
        if "+pymysql" in cs:
            connect_args["charset"] = "utf8mb4"

        try:
            engine = create_engine(
                cs,
                echo=False,
                pool_pre_ping=True,
                pool_recycle=3600,
                connect_args=connect_args,
            )
            # Eagerly verify the connection works
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return engine
        except Exception as exc:
            # Provide a helpful, specific error message
            err_str = str(exc)
            if "Access denied" in err_str:
                hint = "Check your MySQL username and password."
            elif "Can't connect" in err_str or "Connection refused" in err_str:
                hint = "MySQL server unreachable — check the host and port."
            elif "Unknown database" in err_str:
                hint = "The specified database name does not exist on this server."
            elif "No module named" in err_str:
                hint = "PyMySQL not installed. Run: pip install pymysql"
            else:
                hint = str(exc)
            raise ConnectionError(f"MySQL connection failed: {hint}") from exc
