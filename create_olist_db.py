"""
create_olist_db.py
──────────────────
Converts the Brazilian Olist E-commerce CSV dataset into a single SQLite
database file (olist.db) with proper table schemas and foreign-key
relationships defined via SQLAlchemy Core.

Usage
─────
    python create_olist_db.py

Requirements
────────────
    pip install pandas sqlalchemy

Input
─────
    CSV files in:  C:\\Users\\likitha\\Downloads\\olist_dataset\\

Output
──────
    olist.db   (created in the same directory as this script)
"""

import os
import time
import pandas as pd
from sqlalchemy import (
    create_engine, MetaData, Table, Column,
    Integer, String, Float, Text, DateTime,
    ForeignKey, inspect
)
from sqlalchemy import text

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

CSV_FOLDER  = r"C:\Users\likitha\Downloads\olist_dataset"
OUTPUT_DB   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "olist.db")
CHUNK_SIZE  = 10_000          # rows per chunk for large CSV inserts

# ─────────────────────────────────────────────────────────────────────────────
# TABLE SCHEMAS WITH FOREIGN KEYS
# Each table is defined explicitly so that SQLAlchemy can emit CREATE TABLE
# statements that include the correct FK constraints.
# ─────────────────────────────────────────────────────────────────────────────

def build_schema(metadata: MetaData) -> dict:
    """
    Define all Olist tables with their columns and foreign-key constraints.
    Returns a dict mapping table name → SQLAlchemy Table object.
    """

    # ── olist_geolocation_dataset ─────────────────────────────────────────
    # NOTE: geolocation_zip_code_prefix is NOT unique in the Olist CSV
    # (multiple lat/lng rows per zip code). We deduplicate on load and add
    # a UNIQUE constraint so foreign keys from customers/sellers can reference it.
    geolocation = Table(
        "olist_geolocation_dataset", metadata,
        Column("geolocation_zip_code_prefix", String(10), unique=True, nullable=False),
        Column("geolocation_lat",    Float),
        Column("geolocation_lng",    Float),
        Column("geolocation_city",   String(100)),
        Column("geolocation_state",  String(5)),
    )

    # ── olist_customers_dataset ───────────────────────────────────────────
    customers = Table(
        "olist_customers_dataset", metadata,
        Column("customer_id",                String(50), primary_key=True),
        Column("customer_unique_id",         String(50)),
        Column("customer_zip_code_prefix",   String(10),
               ForeignKey("olist_geolocation_dataset.geolocation_zip_code_prefix",
                          ondelete="SET NULL")),
        Column("customer_city",              String(100)),
        Column("customer_state",             String(5)),
    )

    # ── olist_sellers_dataset ─────────────────────────────────────────────
    sellers = Table(
        "olist_sellers_dataset", metadata,
        Column("seller_id",                String(50), primary_key=True),
        Column("seller_zip_code_prefix",   String(10),
               ForeignKey("olist_geolocation_dataset.geolocation_zip_code_prefix",
                          ondelete="SET NULL")),
        Column("seller_city",              String(100)),
        Column("seller_state",             String(5)),
    )

    # ── olist_products_dataset ────────────────────────────────────────────
    products = Table(
        "olist_products_dataset", metadata,
        Column("product_id",                   String(50), primary_key=True),
        Column("product_category_name",        String(100)),
        Column("product_name_lenght",          Float),
        Column("product_description_lenght",   Float),
        Column("product_photos_qty",           Float),
        Column("product_weight_g",             Float),
        Column("product_length_cm",            Float),
        Column("product_height_cm",            Float),
        Column("product_width_cm",             Float),
    )

    # ── olist_orders_dataset ──────────────────────────────────────────────
    orders = Table(
        "olist_orders_dataset", metadata,
        Column("order_id",                          String(50), primary_key=True),
        Column("customer_id",                       String(50),
               ForeignKey("olist_customers_dataset.customer_id", ondelete="CASCADE")),
        Column("order_status",                      String(30)),
        Column("order_purchase_timestamp",          String(30)),
        Column("order_approved_at",                 String(30)),
        Column("order_delivered_carrier_date",      String(30)),
        Column("order_delivered_customer_date",     String(30)),
        Column("order_estimated_delivery_date",     String(30)),
    )

    # ── olist_order_items_dataset ─────────────────────────────────────────
    order_items = Table(
        "olist_order_items_dataset", metadata,
        Column("order_id",            String(50),
               ForeignKey("olist_orders_dataset.order_id",   ondelete="CASCADE"),
               primary_key=True),
        Column("order_item_id",       Integer,  primary_key=True),
        Column("product_id",          String(50),
               ForeignKey("olist_products_dataset.product_id", ondelete="SET NULL")),
        Column("seller_id",           String(50),
               ForeignKey("olist_sellers_dataset.seller_id",  ondelete="SET NULL")),
        Column("shipping_limit_date", String(30)),
        Column("price",               Float),
        Column("freight_value",       Float),
    )

    # ── olist_order_payments_dataset ──────────────────────────────────────
    payments = Table(
        "olist_order_payments_dataset", metadata,
        Column("order_id",             String(50),
               ForeignKey("olist_orders_dataset.order_id", ondelete="CASCADE"),
               primary_key=True),
        Column("payment_sequential",   Integer,  primary_key=True),
        Column("payment_type",         String(30)),
        Column("payment_installments", Integer),
        Column("payment_value",        Float),
    )

    # ── olist_order_reviews_dataset ───────────────────────────────────────
    reviews = Table(
        "olist_order_reviews_dataset", metadata,
        Column("review_id",                  String(50), primary_key=True),
        Column("order_id",                   String(50),
               ForeignKey("olist_orders_dataset.order_id", ondelete="CASCADE")),
        Column("review_score",               Integer),
        Column("review_comment_title",       Text),
        Column("review_comment_message",     Text),
        Column("review_creation_date",       String(30)),
        Column("review_answer_timestamp",    String(30)),
    )

    # ── product_category_name_translation ────────────────────────────────
    category_translation = Table(
        "product_category_name_translation", metadata,
        Column("product_category_name",         String(100), primary_key=True),
        Column("product_category_name_english", String(100)),
    )

    return {
        "olist_geolocation_dataset":         geolocation,
        "olist_customers_dataset":           customers,
        "olist_sellers_dataset":             sellers,
        "olist_products_dataset":            products,
        "olist_orders_dataset":              orders,
        "olist_order_items_dataset":         order_items,
        "olist_order_payments_dataset":      payments,
        "olist_order_reviews_dataset":       reviews,
        "product_category_name_translation": category_translation,
    }


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def discover_csvs(folder: str) -> dict:
    """
    Scan the folder for .csv files.
    Returns { stem_name: full_path } for each CSV found.
    """
    csvs = {}
    for fname in os.listdir(folder):
        if fname.lower().endswith(".csv"):
            stem = os.path.splitext(fname)[0]          # strip .csv
            csvs[stem] = os.path.join(folder, fname)
    return csvs


def fmt_rows(n: int) -> str:
    return f"{n:,}"


# ─────────────────────────────────────────────────────────────────────────────
# DEDUPLICATION RULES
# The geolocation CSV has many rows per zip code (different lat/lng pairs).
# Since we need geolocation_zip_code_prefix to be UNIQUE (for FK references),
# we must deduplicate before inserting. Add any other tables here if needed.
# ─────────────────────────────────────────────────────────────────────────────

DEDUP_TABLES = {
    "olist_geolocation_dataset": {
        "subset": ["geolocation_zip_code_prefix"],
        "keep":   "first",
    },
}


def load_csv_to_table(csv_path: str, table_name: str, engine, chunk_size: int):
    """
    Read a CSV in chunks and insert into the database table.
    - Only columns that exist in the target table schema are kept.
    - If the table is in DEDUP_TABLES, the entire CSV is loaded at once first
      and deduplicated before inserting (necessary for uniqueness constraints).
    """
    insp = inspect(engine)
    db_cols = {col["name"] for col in insp.get_columns(table_name)}

    total_rows = 0
    t0 = time.time()

    # ── Special case: tables that need full-load deduplication ────────────
    if table_name in DEDUP_TABLES:
        rule = DEDUP_TABLES[table_name]
        print(f"   (deduplicating on {rule['subset']} before insert)")
        df = pd.read_csv(csv_path, low_memory=False, dtype=str)
        valid_cols = [c for c in df.columns if c in db_cols]
        df = df[valid_cols]
        df = df.drop_duplicates(subset=rule["subset"], keep=rule["keep"])
        df = df.where(pd.notna(df), other=None)
        df.to_sql(table_name, con=engine, if_exists="append", index=False, method="multi")
        total_rows = len(df)
        elapsed = time.time() - t0
        print(f"   {fmt_rows(total_rows)} unique rows | {elapsed:.1f}s")
        return total_rows

    # ── Normal case: chunked insert ───────────────────────────────────────
    for i, chunk in enumerate(pd.read_csv(csv_path, chunksize=chunk_size,
                                          low_memory=False, dtype=str)):
        # Keep only columns the table actually has (ignore extra CSV columns)
        valid_cols = [c for c in chunk.columns if c in db_cols]
        chunk = chunk[valid_cols]

        # Replace pandas NA / NaN with None so SQLite stores NULL
        chunk = chunk.where(pd.notna(chunk), other=None)

        chunk.to_sql(
            table_name,
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
        )

        total_rows += len(chunk)
        elapsed = time.time() - t0
        print(f"   chunk {i+1:3d} | {fmt_rows(total_rows):>10} rows | {elapsed:.1f}s", end="\r")

    print()   # newline after the \r progress line
    return total_rows


# ─────────────────────────────────────────────────────────────────────────────
# INSERTION ORDER
# Tables must be inserted in dependency order (parents before children) so
# that foreign-key constraints are not violated.
# ─────────────────────────────────────────────────────────────────────────────

INSERT_ORDER = [
    "olist_geolocation_dataset",          # no FK dependencies
    "product_category_name_translation",  # no FK dependencies
    "olist_customers_dataset",            # → geolocation
    "olist_sellers_dataset",              # → geolocation
    "olist_products_dataset",             # no FK dependencies
    "olist_orders_dataset",               # → customers
    "olist_order_items_dataset",          # → orders, products, sellers
    "olist_order_payments_dataset",       # → orders
    "olist_order_reviews_dataset",        # → orders
]


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  Tattva AI — Olist SQLite DB Builder")
    print("=" * 60)
    print(f"\n  Input  : {CSV_FOLDER}")
    print(f"  Output : {OUTPUT_DB}\n")

    # ── 1. Validate CSV folder ────────────────────────────────────────────
    if not os.path.isdir(CSV_FOLDER):
        raise FileNotFoundError(
            f"CSV folder not found: {CSV_FOLDER}\n"
            "Please update the CSV_FOLDER path at the top of this script."
        )

    csvs = discover_csvs(CSV_FOLDER)
    print(f"  Found {len(csvs)} CSV file(s):")
    for name in sorted(csvs):
        size_mb = os.path.getsize(csvs[name]) / 1_048_576
        print(f"    • {name}.csv  ({size_mb:.1f} MB)")
    print()

    # ── 2. Create SQLite engine ───────────────────────────────────────────
    # Remove existing DB so we start fresh every run
    if os.path.exists(OUTPUT_DB):
        os.remove(OUTPUT_DB)
        print(f"  Removed existing {os.path.basename(OUTPUT_DB)}.")

    engine = create_engine(
        f"sqlite:///{OUTPUT_DB}",
        echo=False,
        connect_args={"check_same_thread": False},
    )

    # ── 3. Enable foreign-key enforcement (SQLite is lax by default) ──────
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys = ON"))
        conn.execute(text("PRAGMA journal_mode = WAL"))   # faster bulk inserts
        conn.commit()

    # ── 4. Create tables ──────────────────────────────────────────────────
    print("  Creating tables...")
    metadata = MetaData()
    schema   = build_schema(metadata)
    metadata.create_all(engine)
    print(f"  ✓ {len(schema)} tables created.\n")

    # ── 5. Insert data in dependency order ────────────────────────────────
    grand_total = 0
    skipped     = []

    for table_name in INSERT_ORDER:
        if table_name not in csvs:
            print(f"  ⚠  No CSV found for '{table_name}' — skipping.")
            skipped.append(table_name)
            continue

        csv_path = csvs[table_name]
        size_mb  = os.path.getsize(csv_path) / 1_048_576
        print(f"  → Loading '{table_name}'  ({size_mb:.1f} MB)...")

        try:
            rows = load_csv_to_table(csv_path, table_name, engine, CHUNK_SIZE)
            grand_total += rows
            print(f"     ✓ {fmt_rows(rows)} rows inserted.")
        except Exception as exc:
            print(f"     ✗ ERROR: {exc}")
        print()

    # ── 6. Summary ────────────────────────────────────────────────────────
    db_size_mb = os.path.getsize(OUTPUT_DB) / 1_048_576 if os.path.exists(OUTPUT_DB) else 0

    print("=" * 60)
    print("  Done!")
    print(f"  Total rows inserted : {fmt_rows(grand_total)}")
    print(f"  Database size       : {db_size_mb:.1f} MB")
    print(f"  Output file         : {OUTPUT_DB}")
    if skipped:
        print(f"  Skipped tables      : {', '.join(skipped)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
