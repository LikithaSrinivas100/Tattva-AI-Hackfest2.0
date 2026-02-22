"""
core/schema_engine.py – Enterprise-grade schema extraction engine for Tattva AI.

Produces a portable, enterprise-grade schema JSON with:
  - database_info   : DB metadata
  - entities        : Tables with fully annotated columns (PK/FK flags inline)
  - relationships   : Flat FK link list
  - schema_scope    : Which tables were analyzed / excluded
  - loopholes       : Automatically detected structural issues
  - generated_sql_samples : SELECT / COUNT / JOIN samples per table

Backward-compatible aliases are kept so existing templates/routes continue
to work without any changes:
  schema["tables"]              → same object as schema["entities"]
  schema["summary"]             → {total_tables, total_columns, total_relationships}
  schema["adjacency_list"]      → table→[referenced_tables] map
  entity["primary_keys"]        → list of PK column names
  entity["foreign_keys"]        → [{column, references_table, references_column}]
"""

from __future__ import annotations

from sqlalchemy import create_engine, MetaData, inspect, text
from sqlalchemy.engine import Engine

from core.utils import normalize_type


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class SchemaEngine:
    """
    Extracts full structural metadata from any SQLAlchemy-supported database.

    Construction:
        SchemaEngine(db_path="/path/to/file.db")   ← SQLite shortcut
        SchemaEngine(engine=some_sa_engine)        ← connector-agnostic
    """

    def __init__(self, db_path: str = None, engine: Engine = None):
        if engine is not None:
            self.engine = engine
        elif db_path is not None:
            self.engine = create_engine(f"sqlite:///{db_path}")
        else:
            raise ValueError("Provide either db_path or engine.")
        self.metadata = MetaData()
        self._inspector = None   # lazy

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    @staticmethod
    def _q(name: str, db_type: str) -> str:
        """Return a properly-quoted identifier for the target DB dialect."""
        if db_type == "mysql":
            return f"`{name}`"
        return f'"{name}"'

    def extract(
        self,
        include_tables: list[str] | None = None,
        exclude_tables: list[str] | None = None,
        db_name: str = "",
        db_type: str = "sqlite",
    ) -> dict:
        """
        Orchestrates full schema extraction.

        Args:
            include_tables : Optional whitelist of table names to analyse.
                             If None/empty, all tables are analysed.
            exclude_tables : Optional list of table names to always skip
                             (e.g. internal helper tables created by migrations).
            db_name        : Display name for the database (e.g. filename).
            db_type        : Connector type string for database_info.

        Returns:
            Enterprise-grade schema dict (see module docstring for shape).
        """
        self._db_type = db_type  # store for SQL sample generation
        self.metadata.reflect(bind=self.engine)
        self._inspector = inspect(self.engine)

        all_table_names = list(self.metadata.tables.keys())

        # ── Schema scope ──────────────────────────────────────────────
        exclude_set = set(exclude_tables or [])
        if include_tables:
            analysed = [t for t in all_table_names if t in include_tables and t not in exclude_set]
            excluded = [t for t in all_table_names if t not in include_tables or t in exclude_set]
        else:
            analysed = [t for t in all_table_names if t not in exclude_set]
            excluded = [t for t in all_table_names if t in exclude_set]

        # ── Extract entities ──────────────────────────────────────────
        entities = self._extract_entities(analysed)

        # ── Build relationships (flat FK list) ─────────────────────────
        relationships, adjacency_list = self._build_relationships(entities)

        # ── Loophole detection ─────────────────────────────────────────
        loopholes = self._detect_loopholes(entities, relationships, analysed)

        # ── SQL samples ────────────────────────────────────────────────
        sql_samples = self._generate_sql_samples(entities, db_type)

        # ── database_info ──────────────────────────────────────────────
        total_cols = sum(len(e["columns"]) for e in entities)
        database_info = {
            "name":                db_name,
            "type":                db_type,
            "total_tables":        len(analysed),
            "total_columns":       total_cols,
            "total_relationships": len(relationships),
        }

        # ── Assemble enterprise JSON ───────────────────────────────────
        result = {
            # ── Enterprise fields ──────────────────────────────────────
            "database_info":        database_info,
            "entities":             entities,
            "relationships":        relationships,
            "schema_scope": {
                "analyzed_tables":  analysed,
                "excluded_tables":  excluded,
            },
            "loopholes":            loopholes,
            "generated_sql_samples": sql_samples,

            # ── Backward-compat aliases (used by templates / app.py) ───
            "tables":               entities,          # same object
            "adjacency_list":       adjacency_list,
            "summary": {
                "total_tables":        len(analysed),
                "total_columns":       total_cols,
                "total_relationships": len(relationships),
            },
        }
        return result

    # ------------------------------------------------------------------
    # Entity extraction
    # ------------------------------------------------------------------

    def _extract_entities(self, table_names: list[str]) -> list[dict]:
        """
        Build a list of entity dicts — one per table in table_names.
        Each entity carries BOTH the new per-column inline flags AND the
        legacy primary_keys / foreign_keys lists.
        """
        entities = []
        for tname in table_names:
            table_obj = self.metadata.tables[tname]

            # Legacy structures (used by templates)
            pk_set = {col.name for col in table_obj.primary_key.columns}
            fk_legacy = []
            fk_map: dict[str, dict] = {}
            for fk in table_obj.foreign_keys:
                entry = {
                    "column":            fk.parent.name,
                    "references_table":  fk.column.table.name,
                    "references_column": fk.column.name,
                }
                fk_legacy.append(entry)
                fk_map[fk.parent.name] = entry

            # New per-column format
            columns = []
            for col in table_obj.columns:
                is_pk = col.name in pk_set
                fk_info = fk_map.get(col.name)
                columns.append({
                    "name":             col.name,
                    "type":             normalize_type(col.type),
                    "nullable":         col.nullable,
                    # New inline flags
                    "primary_key":      is_pk,
                    "foreign_key":      bool(fk_info),
                    "referenced_table": (
                        f"{fk_info['references_table']}.{fk_info['references_column']}"
                        if fk_info else ""
                    ),
                })

            entities.append({
                "name":         tname,
                "columns":      columns,
                # Backward-compat
                "primary_keys": list(pk_set),
                "foreign_keys": fk_legacy,
            })

        return entities

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    def _build_relationships(self, entities: list[dict]) -> tuple[list, dict]:
        flat = []
        adj  = {e["name"]: [] for e in entities}

        for entity in entities:
            for fk in entity["foreign_keys"]:
                src = entity["name"]
                tgt = fk["references_table"]
                flat.append({
                    "source_table":  src,
                    "source_column": fk["column"],
                    "target_table":  tgt,
                    "target_column": fk["references_column"],
                })
                if tgt in adj and tgt not in adj[src]:
                    adj[src].append(tgt)

        return flat, adj

    # ------------------------------------------------------------------
    # Loophole detector
    # ------------------------------------------------------------------

    def _detect_loopholes(
        self,
        entities:      list[dict],
        relationships: list[dict],
        analysed_names: list[str],
    ) -> list[dict]:
        """
        Detect structural schema issues and return a list of loophole dicts.

        Each loophole: { type, table, column (optional), detail }
        """
        loopholes: list[dict] = []
        entity_names = {e["name"] for e in entities}

        for entity in entities:
            tname = entity["name"]
            cols  = entity["columns"]

            # 1. Tables without primary keys ─────────────────────────────
            if not entity["primary_keys"]:
                loopholes.append({
                    "type":   "missing_primary_key",
                    "table":  tname,
                    "column": None,
                    "detail": f"Table '{tname}' has no primary key defined.",
                })

            # 2. Columns with >50% nullable flag ─────────────────────────
            if cols:
                nullable_count = sum(1 for c in cols if c["nullable"])
                null_pct = nullable_count / len(cols)
                if null_pct > 0.50:
                    loopholes.append({
                        "type":   "high_nullability",
                        "table":  tname,
                        "column": None,
                        "detail": (
                            f"Table '{tname}' has {nullable_count}/{len(cols)} "
                            f"nullable columns ({round(null_pct*100)}%)."
                        ),
                    })

            # 3. Duplicate column names within same table ─────────────────
            col_names = [c["name"] for c in cols]
            seen: set[str] = set()
            for cn in col_names:
                if cn in seen:
                    loopholes.append({
                        "type":   "duplicate_column_name",
                        "table":  tname,
                        "column": cn,
                        "detail": f"Column '{cn}' appears more than once in '{tname}'.",
                    })
                seen.add(cn)

            # 4. Unindexed foreign keys (basic detection) ─────────────────
            if self._inspector:
                try:
                    indexed_cols: set[str] = set()
                    for idx in self._inspector.get_indexes(tname):
                        indexed_cols.update(idx.get("column_names", []))
                    for fk in entity["foreign_keys"]:
                        if fk["column"] not in indexed_cols and fk["column"] not in entity["primary_keys"]:
                            loopholes.append({
                                "type":   "unindexed_foreign_key",
                                "table":  tname,
                                "column": fk["column"],
                                "detail": (
                                    f"FK column '{tname}.{fk['column']}' → "
                                    f"'{fk['references_table']}.{fk['references_column']}' "
                                    f"has no index. This can slow JOINs."
                                ),
                            })
                except Exception:
                    pass  # Non-fatal: skip for DBs that don't support index introspection

        # 5. Orphan foreign keys (FK references a table not in analysed set)
        for rel in relationships:
            if rel["target_table"] not in entity_names:
                loopholes.append({
                    "type":   "orphan_foreign_key",
                    "table":  rel["source_table"],
                    "column": rel["source_column"],
                    "detail": (
                        f"FK '{rel['source_table']}.{rel['source_column']}' references "
                        f"'{rel['target_table']}' which is not in the analysed schema scope."
                    ),
                })

        return loopholes

    # ------------------------------------------------------------------
    # SQL Sample Generator
    # ------------------------------------------------------------------

    def _generate_sql_samples(self, entities: list[dict], db_type: str = "sqlite") -> list[dict]:
        """
        Generate SELECT *, COUNT and JOIN SQL samples for each entity.
        Uses dialect-aware quoting so MySQL uses backticks.
        Does NOT execute queries — pure string generation.
        """
        samples = []
        q = lambda n: self._q(n, db_type)   # noqa: E731

        for entity in entities:
            tname = entity["name"]
            pks   = entity["primary_keys"]
            fks   = entity["foreign_keys"]
            cols  = entity["columns"]
            qt    = q(tname)

            table_samples: dict = {
                "table":   tname,
                "queries": [],
            }

            # ── SELECT * ──────────────────────────────────────────────
            table_samples["queries"].append({
                "label": "Select all rows (preview)",
                "sql":   f'SELECT * FROM {qt} LIMIT 100;',
            })

            # ── COUNT ─────────────────────────────────────────────────
            table_samples["queries"].append({
                "label": "Row count",
                "sql":   f'SELECT COUNT(*) AS row_count FROM {qt};',
            })

            # ── Column-list SELECT (non-blob, first 8 cols) ───────────
            col_names = [c["name"] for c in cols[:8]]
            col_list  = ", ".join(q(c) for c in col_names)
            table_samples["queries"].append({
                "label": "Select key columns",
                "sql":   f'SELECT {col_list} FROM {qt} LIMIT 100;',
            })

            # ── JOIN examples (one per FK) ────────────────────────────
            for fk in fks[:2]:   # cap at 2 JOINs per table
                ref_table  = fk["references_table"]
                local_col  = fk["column"]
                remote_col = fk["references_column"]
                qr         = q(ref_table)
                qlc        = q(local_col)
                qrc        = q(remote_col)

                # Pick a readable column from ref table (not the PK if possible)
                ref_entity = next(
                    (e for e in entities if e["name"] == ref_table), None
                )
                ref_select = "*"
                if ref_entity:
                    non_pk_cols = [
                        c["name"] for c in ref_entity["columns"]
                        if c["name"] != remote_col
                    ]
                    if non_pk_cols:
                        ref_select = f'r.{q(non_pk_cols[0])}'

                table_samples["queries"].append({
                    "label": f"JOIN {tname} → {ref_table}",
                    "sql": (
                        f'SELECT t.{qlc}, {ref_select}\n'
                        f'FROM {qt} AS t\n'
                        f'JOIN {qr} AS r\n'
                        f'  ON t.{qlc} = r.{qrc}\n'
                        f'LIMIT 100;'
                    ),
                })

            samples.append(table_samples)

        return samples
