<div align="center">

<img src="https://img.shields.io/badge/Tattva%20AI-BETA-6C63FF?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xMiAyQzYuNDggMiAyIDYuNDggMiAxMnM0LjQ4IDEwIDEwIDEwIDEwLTQuNDggMTAtMTBTMTcuNTIgMiAxMiAyem0tMSAxNEg5VjhoMnY4em00IDBoLTJWOGgydjh6Ii8+PC9zdmc+" alt="Tattva AI"/>

# 🧬 Tattva AI
### *Intelligent Schema Intelligence Platform*

> **Any database should be able to explain itself.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![Groq](https://img.shields.io/badge/Groq-LLaMA%203.3-F54E00?style=flat-square&logo=meta&logoColor=white)](https://groq.com)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?style=flat-square)](https://sqlalchemy.org)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)
[![Hackfest](https://img.shields.io/badge/Tattva%20AI%20Hackfest-2.0-6C63FF?style=flat-square)](https://github.com/LikithaSrinivas100/Tattva-AI-Hackfest2.0)

<br/>

**[🚀 Live Demo](https://tattva-ai.onrender.com)** · **[📖 Docs](#-setup)** · **[🎬 Video](#-demo)**

</div>

---

## 🧠 What is Tattva AI?

Data engineers spend **40% of their time** just understanding unfamiliar databases.

**Tattva AI** connects to any SQL database and instantly transforms it into a **self-explaining, AI-readable knowledge base** — in seconds. No documentation needed. No data dictionary. No reverse-engineering.

Just connect → understand → analyze.

```
🔌 Connect any DB  →  🧬 Instant Schema Map  →  🤖 Ask AI anything  →  📊 Live Profiling  →  ⚡ Run SQL
```

---

## ✨ Features

<table>
<tr>
<td width="50%">

### 🧬 Auto Schema Extraction
Tables, columns, PKs, FKs, types and relationships — extracted via SQLAlchemy in seconds. Works across SQLite, MySQL, PostgreSQL, SQL Server.

</td>
<td width="50%">

### 📜 AI Documentation
**Groq-powered LLaMA 3.3** auto-generates a business-readable data dictionary from raw metadata. No prompt engineering needed.

</td>
</tr>
<tr>
<td width="50%">

### 💬 AI Chat Assistant
Ask natural-language questions about your schema — get **SQL queries + plain-English explanations**, grounded only in your actual data.

</td>
<td width="50%">

### ⚡ Live SQL Playground
Write and execute `SELECT` queries live against your DB. AI-assisted query generation, execution timing, and **one-click CSV export**.

</td>
</tr>
<tr>
<td width="50%">

### 📊 Live Data Profile
Per-column **null rates, distinct counts, min/max, sample values and health scores** — computed from real data, not just schema metadata.

</td>
<td width="50%">

### 🕸️ ER Diagram
Interactive, drag-and-drop **Entity-Relationship graph** — visualize your entire database structure in one screen.

</td>
</tr>
<tr>
<td colspan="2">

### 🛡️ Data Quality Report
Severity-scored anomaly detection — **CRITICAL / HIGH / MEDIUM / LOW** — surfacing missing PKs, orphan FKs, unindexed columns, and high nullability automatically.

</td>
</tr>
</table>

---

## 🏗️ Architecture

```
Browser
  └── Flask App (app.py)
        ├── /login            → Session auth (JSON user store)
        ├── /connect          → SchemaEngine + AI documentation
        ├── /overview         → Schema dashboard
        ├── /table/<name>     → Per-table column detail
        ├── /quality          → Severity-scored anomaly report
        ├── /er               → Interactive ER diagram (D3.js)
        ├── /chat             → AI chat (conversation history)
        ├── /sql/run          → Live SQL execution (SELECT-only)
        ├── /sql/generate     → Natural language → SQL → execute
        └── /profile          → Live column statistics profiler

core/
  ├── connectors/       → SQLite / MySQL / PostgreSQL / SQL Server
  ├── schema_engine.py  → FK extraction + loophole detection
  ├── ai_engine.py      → Groq LLaMA 3.3 integration
  └── profiler.py       → Dialect-aware live statistical profiling
```

---

## 🗄️ Supported Databases

| Database | Connection | Status |
|----------|-----------|--------|
| SQLite | File upload (.db / .sqlite) | ✅ Full support |
| MySQL | `mysql+pymysql://user:pass@host/db` | ✅ Full support |
| PostgreSQL | `postgresql://user:pass@host/db` | ✅ Full support |
| SQL Server | `mssql+pyodbc://...` | ✅ Full support |
| Snowflake | — | 🔜 Coming soon |

---

## 🚀 Setup

### Prerequisites
- Python 3.10+
- A free **Groq API key** → [console.groq.com](https://console.groq.com)

### Quick Start

```bash
# 1. Clone
git clone https://github.com/LikithaSrinivas100/Tattva-AI-Hackfest2.0.git
cd Tattva-AI-Hackfest2.0

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set your Groq API key
set GROQ_API_KEY=gsk_your_key_here   # Windows
# export GROQ_API_KEY=...             # macOS/Linux

# 5. Run
python app.py
```

Open **http://localhost:5000** · Login: `admin` / `admin123`

> **Try it instantly:** Use the included `olist.db` — a fully-loaded Brazilian e-commerce dataset with 9 tables, 5,335 rows, and 8 FK relationships.

---

## 🎬 Demo

> Connect `olist.db` → get a fully documented, profiled, queryable knowledge base in under 10 seconds.

| Page | What you see |
|------|-------------|
| **Overview** | 9 tables · 52 columns · 8 relationships — with AI summaries |
| **Data Profile** | 5,335 total rows · 92% avg health · per-column null rates |
| **SQL Playground** | `SELECT * FROM olist_customers_dataset LIMIT 100` → 100 rows in 0.7s |
| **AI Chat** | *"What are the top selling product categories?"* → AI writes + runs the SQL |
| **ER Diagram** | Drag-and-drop relational graph — 9 nodes, 8 FK links |
| **Data Quality** | Finds missing PKs, unindexed FKs, high nullability — severity-scored |

---

## 🤖 AI Stack

| Component | Detail |
|-----------|--------|
| **Model** | `llama-3.3-70b-versatile` via Groq |
| **Schema context** | Injected as structured text (tables, columns, FK annotations, loopholes) |
| **Chat history** | Last 40 messages preserved per session |
| **SQL safety** | DDL/DML blocked server-side — SELECT-only execution |
| **Temperature** | 0.2 for SQL (deterministic) · 0.4 for documentation |

---

## 🔐 Security

- Uploaded SQLite files stored in a per-session temp directory, auto-deleted on disconnect
- SQL Playground **blocks all DDL/DML** (regex + driver-level enforcement)
- Server-side sessions (filesystem backend) — no schema stored in cookies
- MySQL/PostgreSQL connections: `connect_timeout=10`, eager verification before accepting

---

## 📁 Project Structure

```
tattva_ai/
├── app.py                  # Flask routes — all business logic
├── requirements.txt        # Python dependencies
├── Procfile                # Render/Railway deployment
├── runtime.txt             # Python version pin
├── users.json              # User store (demo)
├── olist.db                # Pre-loaded demo SQLite database
├── core/
│   ├── ai_engine.py        # Groq LLM — docs, SQL, explain
│   ├── schema_engine.py    # SQLAlchemy metadata + loophole detector
│   ├── profiler.py         # Live data profiling engine
│   ├── utils.py            # Type normalizer
│   └── connectors/         # DB connector adapters (4 dialects)
├── templates/              # Jinja2 HTML templates (9 pages)
└── static/                 # CSS + JavaScript (dark mode, animations)
```

---

## 🌐 Deployment

### Render (Recommended)
1. Fork this repo
2. Go to [render.com](https://render.com) → New → Web Service → Connect repo
3. Build: `pip install -r requirements.txt` | Start: `python app.py`
4. Add env var: `GROQ_API_KEY` = your key
5. Deploy → live in ~2 minutes

### Railway
```bash
# Install Railway CLI
npm install -g @railway/cli
railway login && railway init && railway up
```

---

## 👩‍💻 Team

Built for **Tattva AI Hackfest 2.0** by:

| Name | Role |
|------|------|
| **Likitha Srinivas** | Full-Stack Engineer, AI Integration |
| **Anuska Ghosh** | AI/ML Developer, Data Engineering |

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<div align="center">

**⭐ Star this repo if Tattva AI saved you hours of database archaeology ⭐**

*"Any database should be able to explain itself."*

</div>
