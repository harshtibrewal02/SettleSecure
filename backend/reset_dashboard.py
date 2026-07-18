"""
Clears investigation history so the dashboard starts empty for a demo
recording. Does NOT touch merchants/transactions/settlements/past_incidents -
only incident_reports, which is investigation history, not source data.

Usage:
    python3 backend/reset_dashboard.py
"""
import os
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

CONN_PARAMS = dict(
    host=os.getenv("PG_HOST") or "127.0.0.1",
    port=os.getenv("PG_PORT") or "5432",
    dbname=os.getenv("PG_DB") or "settlement_sentinel",
    user=os.getenv("PG_USER") or "sentinel",
    password=os.getenv("PG_PASSWORD") or "sentinel_local_pw",
)


def reset():
    conn = psycopg2.connect(**CONN_PARAMS)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM incident_reports")
    before = cur.fetchone()[0]

    cur.execute("TRUNCATE TABLE incident_reports")
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM incident_reports")
    after = cur.fetchone()[0]
    cur.close()
    conn.close()

    print(f"Cleared {before} investigation record(s). incident_reports now has {after} rows.")
    print("Merchants, transactions, settlements, and past_incidents are untouched -")
    print("all 5 scenarios (BATCH-18A, 25C, 31D, 40E, 52F) will produce identical results again.")


if __name__ == "__main__":
    reset()