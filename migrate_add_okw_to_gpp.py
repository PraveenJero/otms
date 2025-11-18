from sqlalchemy import text

from db import engine


def _column_exists(conn) -> bool:
    rows = conn.execute(text("PRAGMA table_info('gpp_production_records')")).fetchall()
    return any(row[1] == "okw_production" for row in rows)


def main():
    print("Running migration: add 'okw_production' to gpp_production_records...")

    alter_sql = """
    ALTER TABLE gpp_production_records
    ADD COLUMN okw_production REAL NOT NULL DEFAULT 0.0
    """

    with engine.begin() as conn:
        if _column_exists(conn):
            print("Column already exists. Nothing to do.")
            return
        conn.execute(text(alter_sql))

    print("Migration completed: 'okw_production' column added successfully.")


if __name__ == "__main__":
    main()
