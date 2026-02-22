"""
core/ai_engine.py — Groq LLM integration for Tattva AI.

Provides generate_schema_summary(schema_json) which sends the extracted
database schema to the Groq chat completion API and returns a structured
business documentation string.
"""

import os
import json
import requests

# ─────────────────────────────────────────────────────────────────────────────
# GROQ API CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL   = "llama-3.3-70b-versatile"
TEMPERATURE  = 0.2
TIMEOUT_SEC  = 30   # seconds to wait for API response before giving up


# ─────────────────────────────────────────────────────────────────────────────
# PROMPT BUILDER
# ─────────────────────────────────────────────────────────────────────────────

def _build_prompt(schema_json: dict) -> str:
    """
    Construct a professional Data Dictionary prompt from the schema JSON.

    Builds a compact, human-readable schema block (tables + columns with
    PK/FK annotations + relationships) and embeds it into a structured
    5-section documentation prompt that the LLM must fill out strictly
    using only the provided schema — no hallucinated content.
    """
    # ── Build per-table blocks ──────────────────────────────────────────
    tables_text = []
    for table in schema_json.get("tables", []):
        pk_set = set(table.get("primary_keys", []))
        fk_map = {
            fk["column"]: f"{fk['references_table']}.{fk['references_column']}"
            for fk in table.get("foreign_keys", [])
        }

        col_lines = []
        for col in table.get("columns", []):
            annotations = []
            if col["name"] in pk_set:
                annotations.append("PK")
            if col["name"] in fk_map:
                annotations.append(f"FK → {fk_map[col['name']]}")
            ann_str = f"  [{', '.join(annotations)}]" if annotations else ""
            col_lines.append(f"    - {col['name']} ({col['type']}){ann_str}")

        tables_text.append(
            f"Table: {table['name']}\n" + "\n".join(col_lines)
        )

    # ── Build relationship list ─────────────────────────────────────────
    rel_lines = []
    for rel in schema_json.get("relationships", []):
        rel_lines.append(
            f"  {rel['source_table']}.{rel['source_column']} "
            f"→ {rel['target_table']}.{rel['target_column']}"
        )

    tables_block = "\n\n".join(tables_text) if tables_text else "No tables found."
    rel_block    = "\n".join(rel_lines)      if rel_lines   else "No relationships found."

    # ── Compose the full prompt ─────────────────────────────────────────
    prompt = f"""You are an enterprise database documentation expert.

Based on the following database schema and relationships:

─── TABLES ───────────────────────────────────────────────────────────
{tables_block}

─── RELATIONSHIPS ────────────────────────────────────────────────────
{rel_block}
──────────────────────────────────────────────────────────────────────

Generate a professional Data Dictionary document in MARKDOWN format.

Follow this EXACT structure and return ONLY the Markdown document (no preamble):

# Tattva AI – Intelligent Data Dictionary

## 1. System Overview
Provide a concise explanation of what type of system this database represents (e.g., e-commerce platform, SaaS product, analytics system).
Explain the overall architecture in business terms.

## 2. Core Entities
Identify the central tables and explain their role in the system.

## 3. Table Documentation

For EACH table listed in the schema, produce the following block:

### Table: <Table Name>

**Business Purpose:**
Explain what this table represents in real-world business terms.

**Key Columns:**
List important columns and explain their meaning.

**Primary Keys:**
List primary keys.

**Foreign Keys & Relationships:**
Explain how this table connects to others and why.

---

## 4. Relationship Architecture
Explain how tables interact together.
Describe the main data flow (e.g., Customers → Orders → Payments).

---

## 5. Observations & Structural Insights
Mention:
- Table centrality (which table is the hub of the schema)
- Relational patterns observed
- System complexity level

Rules you MUST follow:
- You are a schema explanation assistant. 
- Only use the provided schema_json. 
- Do not invent columns, tables, or relationships. 
- If data is insufficient, state that clearly.
- Do NOT use placeholders.
- Keep descriptions professional, structured, and concise.
- Return only valid Markdown — no explanations before or after the document.
"""
    return prompt



# ─────────────────────────────────────────────────────────────────────────────
# MAIN PUBLIC FUNCTION
# ─────────────────────────────────────────────────────────────────────────────

def generate_schema_summary(schema_json: dict) -> str:
    """
    Send the extracted schema to Groq and return AI-generated documentation.

    Args:
        schema_json (dict): The full schema dict from SchemaEngine.extract().

    Returns:
        str: AI-generated business documentation, or an error message string.
    """
    # ── 1. Validate API key ────────────────────────────────────────────────
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return (
            "⚠ AI summary unavailable: GROQ_API_KEY environment variable is not set.\n"
            "Set it with:  set GROQ_API_KEY=your_key_here  (Windows)\n"
            "              export GROQ_API_KEY=your_key_here  (Linux/Mac)"
        )

    # ── 2. Build prompt ────────────────────────────────────────────────────
    prompt = _build_prompt(schema_json)

    # ── 3. Build request payload ───────────────────────────────────────────
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
    }

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role":    "system",
                "content": (
                    "You are a schema explanation assistant. Only use the provided schema_json. "
                    "Do not invent columns, tables, or relationships. "
                    "If data is insufficient, state that clearly."
                ),
            },
            {
                "role":    "user",
                "content": prompt,
            },
        ],
        "temperature": TEMPERATURE,
    }

    # ── 4. Call Groq API ───────────────────────────────────────────────────
    try:
        response = requests.post(
            GROQ_API_URL,
            headers=headers,
            json=payload,
            timeout=TIMEOUT_SEC,
        )

        # Surface non-200 status codes clearly
        if response.status_code != 200:
            err_body = response.text[:400]   # truncate long error bodies
            return (
                f"AI generation failed (HTTP {response.status_code}): {err_body}"
            )

        # ── 5. Parse and return the generated text ─────────────────────────
        result = response.json()
        ai_text = result["choices"][0]["message"]["content"].strip()
        return ai_text

    except requests.exceptions.Timeout:
        return "AI generation failed: request timed out. Please try again."

    except requests.exceptions.ConnectionError:
        return "AI generation failed: could not connect to Groq API. Check your internet connection."

    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        return "⚠ Error communicating with AI service."

    except Exception as exc:
        return f"⚠ Failed to generate AI summary: {exc}"


# ─────────────────────────────────────────────────────────────────────────────
# NEW: TEXT-TO-SQL
# ─────────────────────────────────────────────────────────────────────────────

def generate_sql_from_text(schema_json: dict, user_question: str) -> dict:
    """
    Convert a natural language question into a SQL query using the DB schema.
    Returns: {"sql": "SELECT ...", "explanation": "This query..."}
    """
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return {"error": "GROQ_API_KEY environment variable is not set."}

    # Build schema context (more compact than full doc prompt)
    tables_text = []
    for table in schema_json.get("tables", []):
        cols = [f"{c['name']} ({c['type']})" for c in table.get("columns", [])]
        tables_text.append(f"Table: {table['name']}\nColumns: {', '.join(cols)}")
    schema_context = "\n\n".join(tables_text)

    prompt = f"""You are an expert SQL assistant.
Given the following database schema:

{schema_context}

Write a SQL query to answer the user's question.
User question: "{user_question}"

CRITICAL RULES:
- ONLY output a JSON object. No markdown formatting, no explanations outside the JSON.
- The JSON must have exactly two keys: "sql" and "explanation".
- "sql": the raw SQL query, strictly SELECT statements only.
- "explanation": a 1-2 sentence human-readable explanation of what the query does and/or insights.
- Do NOT output ```json ... ``` blocks. Just the raw JSON object starting with {{ and ending with }}.

Example output:
{{"sql": "SELECT COUNT(*) FROM users", "explanation": "This query counts the total number of registered users in the database."}}
"""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
    }
    payload = {
        "model": GROQ_MODEL, # Use the global GROQ_MODEL constant
        "messages": [
            {"role": "system", "content": "You are a specialized text-to-SQL API that outputs strict, valid JSON only."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1, # Extremely low temperature for reliable JSON/SQL formatting
        "response_format": {"type": "json_object"} # Groq supports this for Llama 3!
    }

    try:
        response = requests.post(
            GROQ_API_URL, headers=headers, json=payload, timeout=TIMEOUT_SEC
        )
        if response.status_code != 200:
            return {"error": f"API Error: {response.text}"}
        
        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)
        
        # Ensure keys exist
        if "sql" not in result or "explanation" not in result:
             return {"error": "AI returned a malformed response.", "raw": content}
             
        # Safety enforcement (double check client-side block)
        sql = result["sql"].strip()
        if not sql.upper().startswith("SELECT") and not sql.upper().startswith("WITH"):
             return {"error": "AI generated a non-SELECT query, which is blocked for safety."}
             
        return result

    except json.JSONDecodeError:
        return {"error": "AI failed to return valid JSON."}
    except Exception as exc:
        return {"error": str(exc)}


def explain_sql_result(question: str, sql: str, columns: list, rows: list) -> str:
    """
    Given the user's question, the SQL, and the actual execution result,
    generate a 1-2 sentence English explanation of the answer.
    """
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return "Explanation unavailable: Missing API key."

    # Serialize up to 10 rows to avoid blowing up context
    sample_data = [dict(zip(columns, row)) for row in rows[:10]]
    data_str = json.dumps(sample_data, default=str)

    prompt = f"""You are a data analyst.
The user asked: "{question}"
We ran this SQL: {sql}
The database returned this data:
{data_str}
{"" if len(rows) <= 10 else "(Note: results were truncated to 10 rows)"}

Write a direct, 1-2 sentence human-readable answer to the user's question based strictly on this data. Do not mention the SQL query itself, just provide the insight.
"""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
    }
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": "You are a concise data analyst. Answer directly."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
    }

    try:
        response = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=15)
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"].strip()
        return "Explanation unavailable: API error."
    except Exception:
        return "Explanation unavailable: Network error."
