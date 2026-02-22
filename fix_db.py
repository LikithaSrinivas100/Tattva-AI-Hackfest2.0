"""
fix_db.py — Attempts to recover data from a corrupted SQLite database.
Run this from the tattva_ai directory:
    python fix_db.py
"""

import sqlite3
import os

CORRUPT_DB = "olist.db"
RECOVERED_DB = "olist_recovered.db"

def try_recover():
    print(f"Checking integrity of '{CORRUPT_DB}'...")

    # Step 1: Integrity check
    try:
        conn = sqlite3.connect(CORRUPT_DB)
        cursor = conn.cursor()
        result = cursor.execute("PRAGMA integrity_check;").fetchall()
        print("Integrity check result:", result)
        conn.close()
    except Exception as e:
        print(f"Integrity check failed: {e}")

    # Step 2: List whatever tables are readable
    print("\nAttempting to list tables...")
    try:
        conn = sqlite3.connect(CORRUPT_DB)
        cursor = conn.cursor()
        tables = cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()
        print(f"Readable tables: {tables}")
        conn.close()
    except Exception as e:
        print(f"Could not list tables: {e}")

    # Step 3: Try sqlite .recover equivalent via dump
    print(f"\nAttempting to dump and re-import into '{RECOVERED_DB}'...")
    try:
        if os.path.exists(RECOVERED_DB):
            os.remove(RECOVERED_DB)

        source = sqlite3.connect(CORRUPT_DB)
        dest = sqlite3.connect(RECOVERED_DB)

        # iterdump skips corrupted pages where possible
        for line in source.iterdump():
            try:
                dest.execute(line)
            except Exception as e:
                print(f"  Skipped line (error: {e}): {line[:80]}")

        dest.commit()
        source.close()
        dest.close()
        print(f"\nRecovery complete. Check '{RECOVERED_DB}'.")
        print("If it looks good, rename it to 'olist.db' and restart the app.")

    except Exception as e:
        print(f"\nRecovery failed: {e}")
        print("\n--- RECOMMENDATION ---")
        print("The database is too corrupted to recover automatically.")
        print("Please re-create 'olist.db' from the original source CSVs.")
        print("You can use the olist CSV files from Kaggle and re-import them.")


if __name__ == "__main__":
    try_recover()
