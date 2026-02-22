"""
core/utils.py – Utility helpers for Tattva AI schema extraction.
"""

from sqlalchemy import types as sa_types


def normalize_type(col_type) -> str:
    """
    Convert a SQLAlchemy column type object to a clean, human-readable string.

    SQLAlchemy can return complex type objects (e.g., VARCHAR(255)).
    We simplify these into readable labels for the frontend.

    Args:
        col_type: A SQLAlchemy type instance.

    Returns:
        str: A simplified type string (e.g., "TEXT", "INTEGER", "FLOAT").
    """
    # Map SQLAlchemy type classes to friendly names
    type_map = {
        sa_types.Integer: "INTEGER",
        sa_types.BigInteger: "BIGINT",
        sa_types.SmallInteger: "SMALLINT",
        sa_types.Float: "FLOAT",
        sa_types.Numeric: "NUMERIC",
        sa_types.Boolean: "BOOLEAN",
        sa_types.String: "TEXT",
        sa_types.Text: "TEXT",
        sa_types.Unicode: "TEXT",
        sa_types.UnicodeText: "TEXT",
        sa_types.DateTime: "DATETIME",
        sa_types.Date: "DATE",
        sa_types.Time: "TIME",
        sa_types.LargeBinary: "BLOB",
        sa_types.JSON: "JSON",
        sa_types.Enum: "ENUM",
    }

    for sa_class, friendly_name in type_map.items():
        if isinstance(col_type, sa_class):
            return friendly_name

    # Fallback: use SQLAlchemy's own string representation and strip parameters
    raw = str(col_type)
    # Strip length/precision parameters e.g. "VARCHAR(255)" → "VARCHAR"
    return raw.split("(")[0].upper()
