"""
import_olist_mysql.py — Load all Olist CSVs into MySQL.

Usage (run from the tattva_ai directory with venv active):
    python import_olist_mysql.py
"""

import os
import pymysql
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# ── Configuration ─────────────────────────────────────────────────────────────
MYSQL_USER     = "root"
MYSQL_PASSWORD = "@Likitha2006"
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_DB       = "olist"
CSV_FOLDER     = r"C:\Users\likitha\Downloads\olist_dataset"
# ──────────────────────────────────────────────────────────────────────────────


def create_database_if_not_exists():
    """Create the 'olist' database if it doesn't already exist."""
    # pymysql.connect() takes raw password — no URL encoding needed
    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8mb4",
    )
    with conn.cursor() as cursor:
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DB}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        )
    conn.commit()
    conn.close()
    print(f"✔ Database '{MYSQL_DB}' is ready.")


def get_engine():
    """Return a SQLAlchemy engine connected to the olist DB.
    Uses URL.create() so special characters in the password (like @) are
    handled correctly without manual URL-encoding.
    """
    url = URL.create(
        drivername="mysql+pymysql",
        username=MYSQL_USER,
        password=MYSQL_PASSWORD,
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        database=MYSQL_DB,
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, echo=False)


def import_csv(engine, csv_path: str, table_name: str):
    """Read a CSV and write it to MySQL, replacing the table if it exists."""
    print(f"  Importing {os.path.basename(csv_path)} → {table_name} ...", end=" ", flush=True)
    df = pd.read_csv(csv_path, low_memory=False)
    df.to_sql(
        name=table_name,
        con=engine,
        if_exists="replace",
        index=False,
        chunksize=500,
    )
    print(f"{len(df):,} rows")
    return len(df)


def main():
    print("=" * 55)
    print("  Olist CSV → MySQL Importer")
    print("=" * 55)

    create_database_if_not_exists()

    engine = get_engine()

    csv_files = sorted(f for f in os.listdir(CSV_FOLDER) if f.endswith(".csv"))
    if not csv_files:
        print(f"No CSV files found in: {CSV_FOLDER}")
        return

    print(f"\nFound {len(csv_files)} CSV files. Starting import...\n")

    total_rows = 0
    for filename in csv_files:
        table_name = filename.replace(".csv", "")
        csv_path = os.path.join(CSV_FOLDER, filename)
        total_rows += import_csv(engine, csv_path, table_name)

    engine.dispose()

    print("\n" + "=" * 55)
    print(f"  Import complete! {len(csv_files)} tables, {total_rows:,} total rows")
    print("=" * 55)
    print(f"\nConnect via Tattva AI using:")
    print(f"  mysql+pymysql://root:%40Likitha2006@localhost:3306/olist")


if __name__ == "__main__":
    main()
