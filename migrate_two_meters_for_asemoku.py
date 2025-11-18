# migrate_two_meters_for_asemoku.py
import sqlite3, os

DB_URL = os.getenv("DB_URL", "sqlite:///otms.db")
if DB_URL.startswith("sqlite:///"):
    db_path = DB_URL.replace("sqlite:///", "")
else:
    # Fallback for a plain filename like "otms.db"
    db_path = DB_URL if DB_URL.endswith(".db") else "otms.db"

conn = sqlite3.connect(db_path)
cur = conn.cursor()

def ensure_column(table, col, coltype):
    cur.execute(f"PRAGMA table_info({table})")
    cols = {r[1].lower() for r in cur.fetchall()}
    if col.lower() not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {coltype}")
        print(f"[OK] Added {col} to {table}")

# Add Meter-2 columns to meter_transactions
ensure_column("meter_transactions", "opening_meter2_reading", "REAL")
ensure_column("meter_transactions", "closing_meter2_reading", "REAL")

conn.commit()
conn.close()
print("Done. You can now use Meter 2 fields.")
