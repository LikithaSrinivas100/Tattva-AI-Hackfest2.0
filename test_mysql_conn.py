"""
test_mysql_conn.py — Quickly test MySQL connection and show auth plugin.
Run: venv\Scripts\python test_mysql_conn.py
"""
import pymysql

MYSQL_USER     = "root"
MYSQL_PASSWORD = "@Likitha2006"
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306

print(f"Trying to connect as '{MYSQL_USER}' on {MYSQL_HOST}:{MYSQL_PORT}...")

try:
    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8mb4",
    )
    print("✅ Connection successful!")
    with conn.cursor() as cur:
        cur.execute("SELECT user, host, plugin FROM mysql.user WHERE user = 'root';")
        rows = cur.fetchall()
        print("Root user entries:")
        for row in rows:
            print(f"  user={row[0]}, host={row[1]}, plugin={row[2]}")
    conn.close()

except Exception as e:
    print(f"❌ Connection failed: {e}")
    print("\nTips:")
    print("  1. Check your MySQL password is correct")
    print("  2. In MySQL Workbench, run: ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY '@Likitha2006';")
    print("  3. Then run: FLUSH PRIVILEGES;")
