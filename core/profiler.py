"""
core/profiler.py — Live Data Profiling Engine for Tattva AI.

Runs real SQL queries against the connected database to extract:
  - Row counts per table
  - Null counts and null percentages per column
  - Distinct value counts per column
  - Min / Max for numeric and date columns
  - Sample values (top 5 most frequent) per column
  - Health score per table (0–100)

All queries are read-only (SELECT only) and safe for production databases.
Execution is time-boxed: each table profiling is capped at TIMEOUT_PER_TABLE seconds.
"""

from __future__ import annotations

import time
import logging
from typing import Any

from sqlalchemy.engine import Engine
from sqlalchemy import text


logger = logging.getLogger(__name__)

TIMEOUT_PER_TABLE = 10  # seconds; skip profiling a table if it takes longer
MAX_SAMPLE_ROWS   = 5   # top-N most-frequent values shown as samples


def _quote(name: str, dialect: str) -> str:
    """Return a properly quoted identifier based on the DB dialect."""
    if dialect == "mysql":
        return f"`{name}`"
    return f'"{name}"'


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def profile_schema(engine: Engine, entities: list[dict]) -> dict[str, dict]:
    """
    Profile all tables and return a dict keyed by table name.

    Each value is a TableProfile dict:
        {
            "row_count": int,
            "columns":   { col_name: ColumnProfile },
            "health_score": int,   # 0-100
            "profiled": bool,      # False if profiling was skipped/failed
            "error": str | None,
        }
    """
    result: dict[str, dict] = {}
    dialect = engine.dialect.name  # e.g. "sqlite", "mysql", "postgresql"

    # ── Defensive: Validate engine connection ─────────────────────
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error(f"Profiler failed to connect to database: {exc}")
        for entity in entities:
            result[entity["name"]] = {
                "row_count": None, "columns": {}, "health_score": 0,
                "profiled": False, "error": f"Connection failed: {exc}"
            }
        return result

    # ── Profiling Loop ────────────────────────────────────────────
    with engine.connect() as conn:
        for entity in entities:
            tname = entity["name"]
            t0    = time.time()
            try:
                result[tname] = _profile_table(conn, entity, t0, dialect)
            except Exception as exc:
                logger.error(f"Failed profiling table {tname}: {exc}")
                result[tname] = {
                    "row_count":   None,
                    "columns":     {},
                    "health_score": 0,
                    "profiled":    False,
                    "error":       f"Table profile error: {exc}",
                }
    return result


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _profile_table(conn, entity: dict, t0: float, dialect: str) -> dict:
    tname   = entity["name"]
    columns = entity.get("columns", [])
    qt      = _quote(tname, dialect)

    # ── Row count ──────────────────────────────────────────────────────────
    row_count: int | None = None
    table_error = None
    try:
        row = conn.execute(text(f'SELECT COUNT(*) FROM {qt}')).fetchone()
        if row is not None:
            row_count = int(row[0]) if row[0] is not None else 0
        else:
            row_count = 0
    except Exception as exc:
        table_error = f"Count failed: {exc}"
        logger.warning(f"Row count failed for {tname}: {exc}")

    # ── Column profiling ───────────────────────────────────────────────────
    col_profiles: dict[str, dict] = {}
    for col in columns:
        if time.time() - t0 > TIMEOUT_PER_TABLE:
            col_profiles[col["name"]] = {
                "null_count": None, "null_pct": None,
                "distinct": None, "min": None, "max": None,
                "samples": [], "error": "Timeout during table profile"
            }
            continue  # time-box safety

        cname     = col["name"]
        col_type  = col["type"].upper()
        col_prof  = _profile_column(conn, tname, cname, col_type, row_count, dialect)
        col_profiles[cname] = col_prof

    # ── Health score ────────────────────────────────────────────────────────
    health = _compute_health(entity, col_profiles, row_count)

    return {
        "row_count":    row_count,
        "columns":      col_profiles,
        "health_score": health,
        "profiled":     True,
        "error":        table_error,
    }


def _profile_column(conn, tname: str, cname: str, col_type: str,
                    row_count: int | None, dialect: str) -> dict:
    profile: dict[str, Any] = {
        "null_count":   None,
        "null_pct":     None,
        "distinct":     None,
        "min":          None,
        "max":          None,
        "samples":      [],
        "error":        None
    }

    qt = _quote(tname, dialect)
    qc = _quote(cname, dialect)

    try:
        # Null count
        row = conn.execute(
            text(f'SELECT COUNT(*) FROM {qt} WHERE {qc} IS NULL')
        ).fetchone()
        null_count = int(row[0]) if row and row[0] is not None else 0
        profile["null_count"] = null_count

        if row_count is not None and row_count > 0:
            profile["null_pct"] = round(100 * null_count / row_count, 1)
        else:
            profile["null_pct"] = 0.0

        # Only run expensive queries if the table has rows
        if row_count and row_count > 0:
            # Distinct count
            try:
                row = conn.execute(
                    text(f'SELECT COUNT(DISTINCT {qc}) FROM {qt}')
                ).fetchone()
                profile["distinct"] = int(row[0]) if row and row[0] is not None else 0
            except Exception as e:
                logger.debug(f"Distinct failed for {tname}.{cname}: {e}")

            # Min / Max for numeric/date types
            numeric_hints = ("INT", "FLOAT", "DOUBLE", "DECIMAL", "NUMERIC",
                             "REAL", "BIGINT", "SMALLINT", "TINYINT",
                             "DATE", "TIME", "TIMESTAMP", "DATETIME", "YEAR")
            is_numeric = any(h in col_type for h in numeric_hints)

            if is_numeric:
                try:
                    row = conn.execute(
                        text(f'SELECT MIN({qc}), MAX({qc}) FROM {qt}')
                    ).fetchone()
                    if row:
                        profile["min"] = str(row[0]) if row[0] is not None else None
                        profile["max"] = str(row[1]) if row[1] is not None else None
                except Exception as e:
                    logger.debug(f"Min/Max failed for {tname}.{cname}: {e}")

            # Top-N sample values (most frequent non-null)
            try:
                rows = conn.execute(
                    text(
                        f'SELECT {qc}, COUNT(*) as freq '
                        f'FROM {qt} '
                        f'WHERE {qc} IS NOT NULL '
                        f'GROUP BY {qc} '
                        f'ORDER BY freq DESC '
                        f'LIMIT {MAX_SAMPLE_ROWS}'
                    )
                ).fetchall()
                profile["samples"] = [str(r[0]) for r in rows if r[0] is not None]
            except Exception as e:
                logger.debug(f"Samples failed for {tname}.{cname}: {e}")

    except Exception as exc:
        profile["error"] = str(exc)
        logger.warning(f"Profile error for {tname}.{cname}: {exc}")

    return profile


def _compute_health(entity: dict, col_profiles: dict, row_count) -> int:
    """
    Compute a 0-100 health score for a table based on:
      - Has PK? (+25)
      - Row count > 0? (+10)
      - Average null % across columns (up to +40)
      - All FK columns indexed? (+25) - simplified check via schema
    """
    score = 0

    # Primary key check
    if entity.get("primary_keys"):
        score += 25

    # Non-empty table
    if row_count and row_count > 0:
        score += 10

    # Nullability health (lower null % = better)
    pcts = [
        p["null_pct"]
        for p in col_profiles.values()
        if p.get("null_pct") is not None
    ]
    if pcts:
        avg_null = sum(pcts) / len(pcts)
        # 0% null → +40, 100% null → 0
        score += int(40 * (1 - avg_null / 100))

    # FK count (caps at 25 bonus)
    fk_count = len(entity.get("foreign_keys", []))
    if fk_count > 0:
        score += min(25, 10 + fk_count * 5)
    else:
        score += 25   # no FKs expected, bonus for root table

    return min(score, 100)
