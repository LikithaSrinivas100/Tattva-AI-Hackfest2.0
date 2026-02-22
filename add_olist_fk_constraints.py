"""
add_olist_fk_constraints.py - Add FK constraints to the MySQL olist database.

pandas.to_sql() creates bare tables with no foreign keys.
This script adds all known Olist FK relationships.

Run: venv\Scripts\python add_olist_fk_constraints.py
"""

import sys
from sqlalchemy.engine import URL
from sqlalchemy import create_engine, text

# ── Config ────────────────────────────────────────────────────────────────────
MYSQL_USER     = "root"
MYSQL_PASSWORD = "@Likitha2006"
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_DB       = "olist"
# ──────────────────────────────────────────────────────────────────────────────

def p(msg):
    """Print with ASCII-safe fallback for Windows console."""
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", errors="replace").decode("ascii"))


def get_engine():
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


def run(engine):
    with engine.connect() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        p("FK checks disabled.\n")

        # ── Step 1: Fix product_category_name column to VARCHAR ───────────────
        # TEXT columns cannot be used as FK in MySQL — must be VARCHAR
        p("Fixing column types for FK compatibility...")
        type_fixes = [
            ("olist_products_dataset",
             "ALTER TABLE `olist_products_dataset` MODIFY `product_category_name` VARCHAR(100);"),
            ("product_category_name_translation",
             "ALTER TABLE `product_category_name_translation` MODIFY `product_category_name` VARCHAR(100);"),
            ("olist_orders_dataset",
             "ALTER TABLE `olist_orders_dataset` MODIFY `order_id` VARCHAR(50) NOT NULL, "
             "MODIFY `customer_id` VARCHAR(50) NOT NULL;"),
            ("olist_customers_dataset",
             "ALTER TABLE `olist_customers_dataset` MODIFY `customer_id` VARCHAR(50) NOT NULL;"),
            ("olist_order_items_dataset",
             "ALTER TABLE `olist_order_items_dataset` MODIFY `order_id` VARCHAR(50) NOT NULL, "
             "MODIFY `product_id` VARCHAR(50) NOT NULL, MODIFY `seller_id` VARCHAR(50) NOT NULL;"),
            ("olist_products_dataset",
             "ALTER TABLE `olist_products_dataset` MODIFY `product_id` VARCHAR(50) NOT NULL;"),
            ("olist_sellers_dataset",
             "ALTER TABLE `olist_sellers_dataset` MODIFY `seller_id` VARCHAR(50) NOT NULL;"),
            ("olist_order_payments_dataset",
             "ALTER TABLE `olist_order_payments_dataset` MODIFY `order_id` VARCHAR(50) NOT NULL;"),
            ("olist_order_reviews_dataset",
             "ALTER TABLE `olist_order_reviews_dataset` MODIFY `order_id` VARCHAR(50) NOT NULL;"),
        ]
        for label, sql in type_fixes:
            try:
                conn.execute(text(sql))
                p(f"  OK  type fix: {label}")
            except Exception as e:
                p(f"  WARN type fix {label}: {e}")

        # ── Step 2: Add indexes ───────────────────────────────────────────────
        p("\nAdding indexes...")
        indexes = [
            ("olist_orders_dataset",           "order_id",              "idx_orders_oid"),
            ("olist_orders_dataset",           "customer_id",           "idx_orders_cid"),
            ("olist_customers_dataset",        "customer_id",           "idx_customers_cid"),
            ("olist_order_items_dataset",      "order_id",              "idx_items_oid"),
            ("olist_order_items_dataset",      "product_id",            "idx_items_pid"),
            ("olist_order_items_dataset",      "seller_id",             "idx_items_sid"),
            ("olist_products_dataset",         "product_id",            "idx_products_pid"),
            ("olist_products_dataset",         "product_category_name", "idx_products_cat"),
            ("olist_sellers_dataset",          "seller_id",             "idx_sellers_sid"),
            ("olist_order_payments_dataset",   "order_id",              "idx_payments_oid"),
            ("olist_order_reviews_dataset",    "order_id",              "idx_reviews_oid"),
            ("product_category_name_translation", "product_category_name", "idx_cat_name"),
        ]
        for table, col, idx in indexes:
            try:
                conn.execute(text(f"ALTER TABLE `{table}` ADD INDEX `{idx}` (`{col}`);"))
                p(f"  OK  index {idx}")
            except Exception as e:
                p(f"  SKIP index {idx}: {str(e)[:80]}")

        # ── Step 3: Add FK constraints ────────────────────────────────────────
        p("\nAdding FK constraints...")
        fks = [
            ("olist_orders_dataset", "customer_id",
             "olist_customers_dataset", "customer_id", "fk_orders_customer"),
            ("olist_order_items_dataset", "order_id",
             "olist_orders_dataset", "order_id", "fk_items_order"),
            ("olist_order_items_dataset", "product_id",
             "olist_products_dataset", "product_id", "fk_items_product"),
            ("olist_order_items_dataset", "seller_id",
             "olist_sellers_dataset", "seller_id", "fk_items_seller"),
            ("olist_order_payments_dataset", "order_id",
             "olist_orders_dataset", "order_id", "fk_payments_order"),
            ("olist_order_reviews_dataset", "order_id",
             "olist_orders_dataset", "order_id", "fk_reviews_order"),
            ("olist_products_dataset", "product_category_name",
             "product_category_name_translation", "product_category_name", "fk_products_cat"),
        ]
        for child_t, child_c, parent_t, parent_c, name in fks:
            try:
                sql = (
                    f"ALTER TABLE `{child_t}` ADD CONSTRAINT `{name}` "
                    f"FOREIGN KEY (`{child_c}`) REFERENCES `{parent_t}` (`{parent_c}`);"
                )
                conn.execute(text(sql))
                p(f"  OK  {name}: {child_t}.{child_c} -> {parent_t}.{parent_c}")
            except Exception as e:
                msg = str(e)
                if "Duplicate" in msg or "already exists" in msg.lower():
                    p(f"  SKIP {name}: already exists")
                else:
                    p(f"  FAIL {name}: {msg[:120]}")

        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        conn.commit()

    p("\n" + "=" * 55)
    p("  Done! Reconnect in Tattva AI to see relationships.")
    p("=" * 55)


if __name__ == "__main__":
    p("=" * 55)
    p("  Olist FK Constraint Adder")
    p("=" * 55 + "\n")
    engine = get_engine()
    run(engine)
    engine.dispose()
