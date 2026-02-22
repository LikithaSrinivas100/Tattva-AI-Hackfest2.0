"""
app.py — Tattva AI: Multi-Page SaaS Flask Application

Routes:
    GET/POST /login           → login page
    GET      /logout          → clears session, redirects to /login
    GET      /                → connect.html (connection page; requires login)
    POST     /connect         → runs schema extraction, stores in session, redirects to /overview
    GET      /overview        → overview dashboard
    GET      /table/<name>    → single-table detail page
    GET      /quality         → data quality report
    GET      /er              → ER diagram page
    GET      /chat            → AI chat interface
    POST     /chat/message    → single-turn AI Q&A (JSON API)
    POST     /disconnect      → clears session, redirects to /
"""

import os
import uuid
import json
import tempfile
import re

from flask import (
    Flask, render_template, request, jsonify,
    session, redirect, url_for, flash
)
from werkzeug.exceptions import HTTPException
from flask_session import Session
from sqlalchemy import text as sa_text

from core.connectors import get_connector
from core.schema_engine import SchemaEngine
from core.ai_engine import generate_schema_summary, generate_sql_from_text, explain_sql_result
from core.profiler import profile_schema
from core.connectors import get_connector as _get_connector

# ---------------------------------------------------------------------------
# App Setup
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "tattva-dev-secret-key-change-in-prod")

# Server-side session (filesystem) — avoids 4 KB cookie limit for large schemas
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_FILE_DIR"] = os.path.join(tempfile.gettempdir(), "tattva_sessions")
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_USE_SIGNER"] = True

Session(app)

ALLOWED_EXTENSIONS = {"db", "sqlite", "sqlite3"}
# Persistent directory for uploaded SQLite files (kept alive for live queries)
SQLITE_STORE = os.path.join(tempfile.gettempdir(), "tattva_sqlite_store")
os.makedirs(SQLITE_STORE, exist_ok=True)

# ── User store (JSON file) ────────────────────────────────────────
USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")


def _load_users() -> dict:
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r") as f:
            return json.load(f)
    return {}


def _save_users(users: dict):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def require_login(fn):
    """Decorator: redirect to /login if user is not logged in."""
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def require_schema(fn):
    """
    Decorator: redirect to / if no schema is loaded in the session.
    Used on all pages that need an active database connection.
    """
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        if "schema" not in session:
            return redirect(url_for("connect"))
        return fn(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------------------------
# Global error handlers — always return appropriate responses
# ---------------------------------------------------------------------------

@app.errorhandler(HTTPException)
def handle_http(e):
    if request.path.startswith("/chat/"):
        return jsonify({"error": e.description}), e.code
    return render_template("error.html", error=e.description, code=e.code), e.code


@app.errorhandler(Exception)
def handle_exception(e):
    if request.path.startswith("/chat/"):
        return jsonify({"error": str(e)}), 500
    return render_template("error.html", error=str(e), code=500), 500


# ---------------------------------------------------------------------------
# Route: /login  /logout  /register
# ---------------------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    """Show login page and handle credential submission."""
    if session.get("logged_in"):
        return redirect(url_for("connect"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        users    = _load_users()
        if username in users and users[username] == password:
            session["logged_in"]  = True
            session["login_user"] = username
            return redirect(url_for("connect"))
        else:
            error = "Invalid username or password. Please try again."

    return render_template("login.html", error=error, mode="login")


@app.route("/register", methods=["POST"])
def register():
    """Handle new account creation."""
    username = request.form.get("username", "").strip().lower()
    password = request.form.get("password", "")
    confirm  = request.form.get("confirm_password", "")

    if len(username) < 3:
        return render_template("login.html", error="Username must be at least 3 characters.", mode="register")
    if len(password) < 6:
        return render_template("login.html", error="Password must be at least 6 characters.", mode="register")
    if password != confirm:
        return render_template("login.html", error="Passwords do not match.", mode="register")

    users = _load_users()
    if username in users:
        return render_template("login.html", error=f"Username '{username}' is already taken.", mode="register")

    users[username] = password
    _save_users(users)

    # Auto-login after successful registration
    session["logged_in"]  = True
    session["login_user"] = username
    return redirect(url_for("connect"))


@app.route("/logout")
def logout():
    """Clear session and redirect to login."""
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Route: / — Connection page (requires login)
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
@require_login
def connect():
    """Render the database connection page."""
    return render_template("connect.html")


# ---------------------------------------------------------------------------
# Route: /connect — Handle form submit, run schema extraction
# ---------------------------------------------------------------------------

@app.route("/connect", methods=["POST"])
def do_connect():
    """
    Handle the connection form:
      1. Build a connector from the submitted DB type + credentials.
      2. Run SchemaEngine.extract() to get schema JSON.
      3. Run AI summary generation.
      4. Store everything in the session.
      5. Redirect to /overview.
    """
    db_type = request.form.get("db_type", "sqlite")
    temp_path = None

    try:
        # ── SQLite: handle file upload ──────────────────────────────────────
        if db_type == "sqlite":
            if "file" not in request.files or request.files["file"].filename == "":
                return render_template("connect.html", error="Please select a SQLite file.")

            file = request.files["file"]
            if not allowed_file(file.filename):
                return render_template("connect.html",
                    error="Invalid file type. Please upload a .db, .sqlite, or .sqlite3 file.")

            temp_filename = f"tattva_{uuid.uuid4().hex}.sqlite"
            temp_path = os.path.join(SQLITE_STORE, temp_filename)
            file.save(temp_path)

            connector = get_connector("sqlite", db_path=temp_path)

        # ── PostgreSQL / SQL Server / MySQL: connection string ──────────────
        elif db_type in ("postgresql", "sqlserver", "mysql"):
            conn_str = request.form.get("connection_string", "").strip()
            if not conn_str:
                return render_template("connect.html",
                    error="Please enter a connection string.")
            connector = get_connector(db_type, connection_string=conn_str)
            session["connection_string"] = conn_str   # persist for live queries

        # ── Snowflake: placeholder ─────────────────────────────────────────
        elif db_type == "snowflake":
            return render_template("connect.html",
                error="Snowflake support is coming soon. Please use SQLite, PostgreSQL, or SQL Server.")

        else:
            return render_template("connect.html", error=f"Unknown database type: {db_type}")

        # ── Schema extraction ───────────────────────────────────────────────
        engine = connector.get_engine()
        schema_engine = SchemaEngine(engine=engine)

        # Optional table filter — comma-separated form field
        raw_include = request.form.get("include_tables", "").strip()
        include_tables = (
            [t.strip() for t in raw_include.split(",") if t.strip()]
            if raw_include else None
        )

        # Display name for sidebar
        if db_type == "sqlite":
            db_name = request.files["file"].filename
        else:
            db_name = db_type.upper()

        # Internal helper tables created by FK scripts — hide from schema view
        INTERNAL_TABLES = {
            "mysql":      ["olist_geolocation_zip_ref"],
            "postgresql": [],
            "sqlserver":  [],
            "sqlite":     [],
        }
        exclude_tables = INTERNAL_TABLES.get(db_type, []) or None

        schema = schema_engine.extract(
            include_tables=include_tables,
            exclude_tables=exclude_tables,
            db_name=db_name,
            db_type=db_type,
        )
        engine.dispose()

        # ── AI documentation (non-blocking — errors stored as string) ───────
        ai_summary = generate_schema_summary(schema)
        schema["ai_summary"] = ai_summary

        # db_display_name already set by extract() via database_info.name;
        # keep it as a top-level key for template compatibility.
        schema["db_display_name"] = db_name

        # ── Persist to server-side session ──────────────────────────────────
        session["schema"] = schema
        session["db_type"] = db_type
        if db_type == "sqlite" and temp_path:
            session["sqlite_temp_path"] = temp_path

        return redirect(url_for("overview"))

    except Exception as exc:
        return render_template("connect.html", error=str(exc))

    # Note: SQLite temp file is intentionally NOT deleted here.
    # It is kept in SQLITE_STORE for live SQL execution (/sql/run, /profile).
    # The file will be removed on /disconnect.


# ---------------------------------------------------------------------------
# Route: /overview — Schema dashboard
# ---------------------------------------------------------------------------

@app.route("/overview")
@require_schema
def overview():
    schema = session["schema"]
    return render_template("overview.html", schema=schema)


# ---------------------------------------------------------------------------
# Route: /table/<table_name> — Single table detail
# ---------------------------------------------------------------------------

@app.route("/table/<table_name>")
@require_schema
def table_detail(table_name):
    schema = session["schema"]
    table = next(
        (t for t in schema.get("tables", []) if t["name"] == table_name),
        None
    )
    if table is None:
        return render_template("error.html",
            error=f"Table '{table_name}' not found.", code=404), 404

    # Attach FK lookup for easy template rendering
    fk_map = {fk["column"]: fk for fk in table.get("foreign_keys", [])}
    return render_template("table_detail.html",
        schema=schema, table=table, fk_map=fk_map)


# ---------------------------------------------------------------------------
# Route: /quality — Data quality report
# ---------------------------------------------------------------------------

@app.route("/quality")
@require_schema
def quality():
    schema = session["schema"]

    # Compute per-table quality metrics
    quality_data = []
    for table in schema.get("tables", []):
        total_cols   = len(table.get("columns", []))
        nullable_cols = sum(1 for c in table.get("columns", []) if c.get("nullable", True))
        fk_count     = len(table.get("foreign_keys", []))
        pk_count     = len(table.get("primary_keys", []))

        quality_data.append({
            "name":           table["name"],
            "total_columns":  total_cols,
            "nullable_count": nullable_cols,
            "fk_count":       fk_count,
            "has_pk":         pk_count > 0,
            "null_pct":       round(100 * nullable_cols / total_cols) if total_cols else 0,
        })

    # Attach severity scores to loopholes
    SEVERITY_MAP = {
        "missing_primary_key":   "CRITICAL",
        "orphan_foreign_key":    "HIGH",
        "duplicate_column_name": "HIGH",
        "unindexed_foreign_key": "MEDIUM",
        "high_nullability":      "LOW",
    }
    loopholes = []
    for lh in schema.get("loopholes", []):
        lh_copy = dict(lh)
        lh_copy["severity"] = SEVERITY_MAP.get(lh["type"], "LOW")
        loopholes.append(lh_copy)

    # Sort by severity
    sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    loopholes.sort(key=lambda x: sev_order.get(x["severity"], 9))

    return render_template("quality.html", schema=schema,
                           quality_data=quality_data,
                           loopholes=loopholes)


# ---------------------------------------------------------------------------
# Route: /schema.json — Download enterprise schema JSON
# ---------------------------------------------------------------------------

@app.route("/schema.json")
@require_schema
def schema_json_download():
    """Return a clean enterprise-grade JSON for download or inspection."""
    schema = session["schema"]
    # Build the portable enterprise payload (omit backward-compat aliases)
    payload = {
        "database_info":         schema.get("database_info", {}),
        "entities":              schema.get("entities", []),
        "relationships":         schema.get("relationships", []),
        "schema_scope":          schema.get("schema_scope", {}),
        "loopholes":             schema.get("loopholes", []),
        "generated_sql_samples": schema.get("generated_sql_samples", []),
    }
    resp = jsonify(payload)
    resp.headers["Content-Disposition"] = 'attachment; filename="tattva_schema.json"'
    return resp



@app.route("/er")
@require_schema
def er_diagram():
    schema = session["schema"]
    # Pass tables + relationships as JSON strings for the JS renderer
    tables_json = json.dumps([
        {"name": t["name"], "columns": [c["name"] for c in t.get("columns", [])]}
        for t in schema.get("tables", [])
    ])
    rels_json = json.dumps(schema.get("relationships", []))
    return render_template("er.html", schema=schema,
                           tables_json=tables_json, rels_json=rels_json)


# ---------------------------------------------------------------------------
# Route: /chat  — AI chat interface
# ---------------------------------------------------------------------------

MAX_HISTORY = 40      # max stored messages (user + assistant combined)
GROQ_MODEL  = "llama-3.3-70b-versatile"
GROQ_URL    = "https://api.groq.com/openai/v1/chat/completions"


def _build_schema_context(schema: dict) -> str:
    """
    Build a compact but rich schema context string for the system prompt.
    Keeps tokens low while maximising schema coverage.
    """
    lines = []

    # Tables with columns, types, PK/FK flags
    for t in schema.get("tables", []):
        pk_set = set(t.get("primary_keys", []))
        fk_map = {fk["column"]: fk for fk in t.get("foreign_keys", [])}
        col_parts = []
        for c in t.get("columns", []):
            flags = []
            if c["name"] in pk_set:
                flags.append("PK")
            if c["name"] in fk_map:
                fk = fk_map[c["name"]]
                flags.append(f"FK->{fk['references_table']}.{fk['references_column']}")
            if not c.get("nullable", True):
                flags.append("NOT NULL")
            flag_str = " [" + ", ".join(flags) + "]" if flags else ""
            col_parts.append(f"  {c['name']}: {c['type']}{flag_str}")
        lines.append(f"TABLE {t['name']}\n" + "\n".join(col_parts))

    # Relationships
    rels = schema.get("relationships", [])
    if rels:
        lines.append("\nRELATIONSHIPS:")
        for r in rels:
            lines.append(
                f"  {r['source_table']}.{r['source_column']} "
                f"-> {r['target_table']}.{r['target_column']}"
            )

    # Detected loopholes (feed as quality issues context)
    loopholes = schema.get("loopholes", [])
    if loopholes:
        lines.append("\nDETECTED ISSUES:")
        for lh in loopholes:
            col_ref = f".{lh['column']}" if lh.get("column") else ""
            lines.append(f"  [{lh['type']}] {lh['table']}{col_ref}: {lh['detail']}")

    return "\n".join(lines)


def _build_system_prompt(schema: dict) -> str:
    db_name = schema.get("db_display_name") or schema.get("database_info", {}).get("name", "")
    db_type = schema.get("database_info", {}).get("type", "SQL")
    n_tables = schema.get("summary", {}).get("total_tables", "?")
    n_rels   = schema.get("summary", {}).get("total_relationships", "?")

    schema_ctx = _build_schema_context(schema)

    return f"""You are Tattva AI \u2013 an enterprise schema intelligence assistant.
You are connected to the database: {db_name} ({db_type})
It contains {n_tables} tables and {n_rels} relationships.

Your capabilities:
1. Explain table relationships and data flows clearly
2. Explain data quality issues and detected loopholes
3. Answer any structural or analytical question about the schema

Rules:
- ONLY reference tables and columns that exist in the schema below.
- Do not invent columns, tables, or relationships.
- If data is insufficient, state that clearly.
- Never hallucinate tables, columns, or relationships
- Format all SQL in fenced ```sql code blocks
- Be concise but complete; use bullet points where helpful
- For SQL queries include a brief explanation of what the query does

--- DATABASE SCHEMA ---
{schema_ctx}
--- END SCHEMA ---"""


@app.route("/chat")
@require_schema
def chat():
    schema  = session["schema"]
    history = session.get("chat_history", [])
    return render_template("chat.html", schema=schema, history=history)


@app.route("/chat/history", methods=["GET"])
@require_schema
def chat_history():
    """Return current chat history for AJAX reload."""
    return jsonify({"history": session.get("chat_history", [])})


@app.route("/chat/message", methods=["POST"])
@require_schema
def chat_message():
    """
    POST /chat/message
    Body: { "message": "..." }
    Returns: { "reply": "...", "history_length": N }

    Maintains full conversation history in the session.
    """
    import os, requests as req_lib

    data     = request.get_json(silent=True) or {}
    user_msg = data.get("message", "").strip()
    if not user_msg:
        return jsonify({"error": "Message cannot be empty."}), 400

    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return jsonify({"reply": "\u26a0 AI Chat unavailable: GROQ_API_KEY is not set."}), 200

    schema  = session["schema"]

    # Load or initialise history
    history: list = session.get("chat_history", [])

    # Append user turn
    history.append({"role": "user", "content": user_msg})

    # Enforce cap (keep most-recent messages; always drop from oldest)
    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]

    # Build messages array for Groq
    system_prompt = _build_system_prompt(schema)
    messages = [
        {"role": "system", "content": system_prompt},
        *history,          # includes the just-appended user message
    ]

    try:
        resp = req_lib.post(
            GROQ_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type":  "application/json",
            },
            json={
                "model":       GROQ_MODEL,
                "messages":    messages,
                "temperature": 0.2,
                "max_tokens":  1024,
            },
            timeout=45,
        )

        if resp.status_code != 200:
            # Don't save the failed turn to history
            history.pop()
            session["chat_history"] = history
            return jsonify({
                "reply": f"AI error (HTTP {resp.status_code}): {resp.text[:200]}"
            }), 200

        reply = resp.json()["choices"][0]["message"]["content"].strip()

        # Append assistant turn and persist
        history.append({"role": "assistant", "content": reply})
        session["chat_history"] = history
        session.modified = True

        return jsonify({"reply": reply, "history_length": len(history)})

    except Exception as exc:
        history.pop()   # don't corrupt history with failed request
        session["chat_history"] = history
        return jsonify({"reply": f"AI request failed: {exc}"}), 200


@app.route("/chat/clear", methods=["POST"])
@require_schema
def chat_clear():
    """Clear conversation history (keep schema in session)."""
    session.pop("chat_history", None)
    session.modified = True
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Route: /disconnect
# ---------------------------------------------------------------------------

@app.route("/disconnect", methods=["POST"])
def disconnect():
    """Clear session and return to connection page."""
    # Clean up SQLite temp file if it was stored
    sqlite_path = session.get("sqlite_temp_path")
    if sqlite_path and os.path.exists(sqlite_path):
        try:
            os.remove(sqlite_path)
        except OSError:
            pass
    session.clear()
    return redirect(url_for("connect"))


# ---------------------------------------------------------------------------
# Route: /playground — SQL Playground
# ---------------------------------------------------------------------------

@app.route("/playground")
@require_schema
def playground():
    schema = session["schema"]
    return render_template("playground.html", schema=schema)


# ---------------------------------------------------------------------------
# Route: /sql/run — Live SQL execution (SELECT-only, safe)
# ---------------------------------------------------------------------------

# Patterns that are NEVER allowed (destructive DDL/DML)
_UNSAFE_RE = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE|EXEC|EXECUTE|GRANT|REVOKE|ATTACH|DETACH|PRAGMA\s+\w+\s*=)\b',
    re.IGNORECASE,
)


@app.route("/sql/run", methods=["POST"])
@require_schema
def sql_run():
    """
    POST /sql/run
    Body: { "sql": "SELECT ..." }
    Returns: { "columns": [...], "rows": [[...], ...] }
             or { "error": "..." }

    Only SELECT / WITH / EXPLAIN queries are permitted.
    Results are capped at 500 rows.
    """
    data = request.get_json(silent=True) or {}
    sql  = (data.get("sql") or "").strip()

    if not sql:
        return jsonify({"error": "Empty query."}), 400

    # Safety gate: block destructive statements
    if _UNSAFE_RE.search(sql):
        return jsonify({"error": "Only SELECT queries are permitted in the Playground."}), 400

    # Rebuild the engine from session credentials
    db_type  = session.get("db_type", "sqlite")
    schema   = session["schema"]

    try:
        # Re-establish connection using the connector stored in session.
        # For SQLite: schema extraction already happened from a temp file;
        # we support re-running against the uploaded file only if a conn_str
        # was recorded.  For other DB types we have the connection_string.
        conn_str = session.get("connection_string")
        if not conn_str:
            # SQLite path is gone (temp file was deleted). We can still
            # fall back to a lightweight in-memory approach for demo DBs
            # stored in session. Attempt to use the session-cached sqlite path.
            sqlite_path = session.get("sqlite_temp_path")
            if not sqlite_path or not os.path.exists(sqlite_path):
                return jsonify({"error": "Database connection unavailable for live queries. Please reconnect."})
            connector = _get_connector("sqlite", db_path=sqlite_path)
        else:
            connector = _get_connector(db_type, connection_string=conn_str)

        engine = connector.get_engine()
        with engine.connect() as conn:
            result = conn.execute(sa_text(sql))
            columns = list(result.keys())
            rows    = [list(row) for _, row in zip(range(500), result)]
        engine.dispose()

        # Serialize non-JSON-safe types
        def _safe(v):
            if v is None:
                return None
            try:
                json.dumps(v)
                return v
            except (TypeError, ValueError):
                return str(v)

        rows = [[_safe(c) for c in row] for row in rows]
        return jsonify({"columns": columns, "rows": rows})

    except Exception as exc:
        return jsonify({"error": str(exc)})


# ---------------------------------------------------------------------------
# Route: /sql/generate — Text-to-SQL execution
# ---------------------------------------------------------------------------

@app.route("/sql/generate", methods=["POST"])
@require_schema
def sql_generate():
    """
    POST /sql/generate
    Body: { "question": "Show me the top 5 largest orders" }
    Returns: { "sql": "...", "explanation": "...", "columns": [...], "rows": [...] }
    """
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"error": "Empty question."}), 400

    schema   = session["schema"]
    db_type  = session.get("db_type", "sqlite")

    # 1. Ask Groq for the SQL
    ai_result = generate_sql_from_text(schema, question)
    if "error" in ai_result:
        return jsonify(ai_result), 500

    sql = ai_result["sql"]
    explanation = ai_result["explanation"]

    # 2. Safety Check
    if _UNSAFE_RE.search(sql):
        return jsonify({"error": "AI generated an unsafe query (non-SELECT). Execution blocked.", "sql": sql}), 400

    # 3. Execute
    try:
        conn_str = session.get("connection_string")
        if not conn_str:
            sqlite_path = session.get("sqlite_temp_path")
            if not sqlite_path or not os.path.exists(sqlite_path):
                return jsonify({"error": "Database connection unavailable. Please reconnect."})
            connector = _get_connector("sqlite", db_path=sqlite_path)
        else:
            connector = _get_connector(db_type, connection_string=conn_str)

        engine = connector.get_engine()
        with engine.connect() as conn:
            result = conn.execute(sa_text(sql))
            columns = list(result.keys())
            rows    = [list(row) for _, row in zip(range(500), result)]
        engine.dispose()

        def _safe(v):
            if v is None: return None
            try: json.dumps(v); return v
            except: return str(v)

        rows = [[_safe(c) for c in row] for row in rows]
        
        # 4. Ask Groq to explain the ACTUAL data
        final_explanation = explain_sql_result(question, sql, columns, rows)

        return jsonify({
            "sql": sql,
            "explanation": final_explanation,
            "columns": columns,
            "rows": rows
        })

    except Exception as exc:
        return jsonify({"error": f"Error running generated SQL: {exc}", "sql": sql})



# ---------------------------------------------------------------------------
# Route: /profile — Live Data Profile
# ---------------------------------------------------------------------------

@app.route("/profile")
@require_schema
def data_profile():
    """
    Run live SQL profiling queries against the connected DB and render
    per-column statistics: row counts, null %, distinct, min/max, samples.
    """
    schema   = session["schema"]
    db_type  = session.get("db_type", "sqlite")

    try:
        conn_str    = session.get("connection_string")
        sqlite_path = session.get("sqlite_temp_path")

        if conn_str:
            connector = _get_connector(db_type, connection_string=conn_str)
        elif sqlite_path and os.path.exists(sqlite_path):
            connector = _get_connector("sqlite", db_path=sqlite_path)
        else:
            # Can't profile without a live connection
            return render_template(
                "profile.html", schema=schema, profiles={},
                total_rows=None, avg_health=0,
                error="No live connection available. Please reconnect to profile data."
            )

        engine   = connector.get_engine()
        profiles = profile_schema(engine, schema.get("tables", []))
        engine.dispose()

    except Exception as exc:
        return render_template(
            "profile.html", schema=schema, profiles={},
            total_rows=None, avg_health=0, error=str(exc)
        )

    # Aggregate totals
    total_rows = sum(
        p["row_count"] for p in profiles.values()
        if p.get("row_count") is not None
    )
    health_scores = [
        p["health_score"] for p in profiles.values() if p.get("profiled")
    ]
    avg_health = round(sum(health_scores) / len(health_scores)) if health_scores else 0

    return render_template(
        "profile.html",
        schema=schema,
        profiles=profiles,
        total_rows=f"{total_rows:,}",
        avg_health=avg_health,
    )


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    port  = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
