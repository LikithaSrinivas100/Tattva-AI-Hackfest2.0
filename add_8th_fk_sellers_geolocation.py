"""
add_8th_fk_sellers_geolocation.py
Adds the 8th Olist FK: sellers.seller_zip_code_prefix → geolocation.geolocation_zip_code_prefix

The geolocation table has duplicate zip codes (multiple lat/lon per zip),
so we must first create a deduplicated reference version before adding the FK.

Run: venv\Scripts\python add_8th_fk_sellers_geolocation.py
"""

from sqlalchemy.engine import URL
from sqlalchemy import create_engine, text

MYSQL_USER     = "root"
MYSQL_PASSWORD = "@Likitha2006"
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_DB       = "olist"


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

        # Step 1: Make seller_zip_code_prefix an INT (it may be TEXT from CSV import)
        print("Fixing seller_zip_code_prefix column type...")
        try:
            conn.execute(text(
                "ALTER TABLE `olist_sellers_dataset` "
                "MODIFY `seller_zip_code_prefix` INT NOT NULL;"
            ))
            print("  OK  seller_zip_code_prefix -> INT")
        except Exception as e:
            print(f"  SKIP: {str(e)[:100]}")

        # Step 2: Fix geolocation_zip_code_prefix column type
        print("Fixing geolocation_zip_code_prefix column type...")
        try:
            conn.execute(text(
                "ALTER TABLE `olist_geolocation_dataset` "
                "MODIFY `geolocation_zip_code_prefix` INT NOT NULL;"
            ))
            print("  OK  geolocation_zip_code_prefix -> INT")
        except Exception as e:
            print(f"  SKIP: {str(e)[:100]}")

        # Step 3: Deduplicate geolocation — keep one representative row per zip
        # Create a helper table of unique zip codes
        print("\nCreating deduplicated geolocation zip reference table...")
        try:
            conn.execute(text("DROP TABLE IF EXISTS `olist_geolocation_zip_ref`;"))
            conn.execute(text("""
                CREATE TABLE `olist_geolocation_zip_ref` AS
                SELECT
                    geolocation_zip_code_prefix,
                    AVG(geolocation_lat) AS geolocation_lat,
                    AVG(geolocation_lng) AS geolocation_lng,
                    MAX(geolocation_city) AS geolocation_city,
                    MAX(geolocation_state) AS geolocation_state
                FROM `olist_geolocation_dataset`
                GROUP BY geolocation_zip_code_prefix;
            """))
            print("  OK  olist_geolocation_zip_ref created")
        except Exception as e:
            print(f"  FAIL: {str(e)[:120]}")

        # Step 4: Add UNIQUE index to geolocation_zip_ref (required for FK)
        print("\nAdding UNIQUE index to geolocation_zip_ref...")
        try:
            conn.execute(text(
                "ALTER TABLE `olist_geolocation_zip_ref` "
                "ADD PRIMARY KEY (`geolocation_zip_code_prefix`);"
            ))
            print("  OK  PRIMARY KEY added to olist_geolocation_zip_ref")
        except Exception as e:
            print(f"  SKIP: {str(e)[:100]}")

        # Step 5: Add index on sellers zip
        print("\nAdding index on seller_zip_code_prefix...")
        try:
            conn.execute(text(
                "ALTER TABLE `olist_sellers_dataset` "
                "ADD INDEX `idx_sellers_zip` (`seller_zip_code_prefix`);"
            ))
            print("  OK  idx_sellers_zip")
        except Exception as e:
            print(f"  SKIP: {str(e)[:100]}")

        # Step 6: Add the FK constraint
        print("\nAdding 8th FK: sellers.seller_zip_code_prefix -> geolocation_zip_ref...")
        try:
            conn.execute(text("""
                ALTER TABLE `olist_sellers_dataset`
                ADD CONSTRAINT `fk_sellers_geo_zip`
                FOREIGN KEY (`seller_zip_code_prefix`)
                REFERENCES `olist_geolocation_zip_ref` (`geolocation_zip_code_prefix`);
            """))
            print("  OK  fk_sellers_geo_zip added!")
        except Exception as e:
            print(f"  FAIL: {str(e)[:120]}")

        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        conn.commit()

    # Verify all FKs
    print("\nVerifying all FK constraints in 'olist' database:")
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME "
            "FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = 'olist' AND REFERENCED_TABLE_NAME IS NOT NULL "
            "ORDER BY TABLE_NAME;"
        )).fetchall()
    print(f"Total FK constraints: {len(rows)}")
    for r in rows:
        print(f"  {r[0]}.{r[1]} -> {r[2]}.{r[3]}")


if __name__ == "__main__":
    print("=" * 60)
    print("  Adding 8th FK: sellers -> geolocation (zip code)")
    print("=" * 60 + "\n")
    engine = get_engine()
    run(engine)
    engine.dispose()
    print("\nDone! Reconnect in Tattva AI to see 8 relationships.")
