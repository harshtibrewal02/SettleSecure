"""
Loads Phase 1 CSVs into Postgres. Run this against the Docker Postgres
started via `docker-compose up -d postgres`.

Usage:
    python3 load_postgres.py
"""
import os
import pandas as pd
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

DATA = Path(__file__).parent.parent / "data"

CONN_PARAMS = dict(
    host=os.getenv("PG_HOST") or "127.0.0.1",
    port=os.getenv("PG_PORT") or "5432",
    dbname=os.getenv("PG_DB") or "settlement_sentinel",
    user=os.getenv("PG_USER") or "sentinel",
    password=os.getenv("PG_PASSWORD") or "sentinel_local_pw",
)


def load():
    conn = psycopg2.connect(**CONN_PARAMS)
    cur = conn.cursor()

    # --- schema ---
    schema_sql = (Path(__file__).parent / "postgres_schema.sql").read_text()
    cur.execute(schema_sql)
    conn.commit()
    print("Schema applied.")

    # --- merchants ---
    merchants = pd.read_csv(DATA / "merchants.csv")
    for _, r in merchants.iterrows():
        cur.execute("""
            INSERT INTO merchants (merchant_id, merchant_name, region, settlement_bank_id,
                                    terminal_id, firmware_version, onboarded_date,
                                    monthly_gtv_inr, prior_incident_count)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (merchant_id) DO NOTHING
        """, (r.merchant_id, r.merchant_name, r.region, r.settlement_bank_id,
              r.terminal_id, r.firmware_version, r.onboarded_date,
              r.monthly_gtv_inr, int(r.prior_incident_count)))
    conn.commit()
    print(f"Loaded {len(merchants)} merchants.")

    # --- transactions ---
    txns = pd.read_csv(DATA / "transactions.csv")
    for _, r in txns.iterrows():
        cur.execute("""
            INSERT INTO transactions (txn_id, merchant_id, amount_inr, payment_method,
                                       gateway_status, txn_timestamp)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (txn_id) DO NOTHING
        """, (r.txn_id, r.merchant_id, r.amount_inr, r.payment_method,
              r.gateway_status, r.timestamp))
    conn.commit()
    print(f"Loaded {len(txns)} transactions.")

    # --- settlements (+ exploded join table) ---
    settlements = pd.read_csv(DATA / "settlements.csv")
    for _, r in settlements.iterrows():
        actual_date = None if pd.isna(r.actual_settlement_date) else r.actual_settlement_date
        cur.execute("""
            INSERT INTO settlements (batch_id, bank_id, merchant_ids, txn_ids,
                                      expected_settlement_date, actual_settlement_date, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (batch_id) DO NOTHING
        """, (r.batch_id, r.bank_id, r.merchant_ids, r.txn_ids,
              r.expected_settlement_date, actual_date, r.status))
        for mid in str(r.merchant_ids).split(";"):
            cur.execute("""
                INSERT INTO settlement_merchants (batch_id, merchant_id)
                VALUES (%s,%s) ON CONFLICT DO NOTHING
            """, (r.batch_id, mid))
    conn.commit()
    print(f"Loaded {len(settlements)} settlement batches.")

    # --- past incidents ---
    incidents = pd.read_csv(DATA / "past_incidents.csv")
    for _, r in incidents.iterrows():
        cur.execute("""
            INSERT INTO past_incidents (incident_id, root_cause, bank_id, firmware_version,
                                         region, resolved, resolution_time_hours, incident_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (incident_id) DO NOTHING
        """, (r.incident_id, r.root_cause, r.bank_id, r.firmware_version,
              r.region, bool(r.resolved), r.resolution_time_hours, r.date))
    conn.commit()
    print(f"Loaded {len(incidents)} past incidents.")

    # --- sanity check: recompute BATCH-18A exposure directly from DB ---
    cur.execute("""
        SELECT COUNT(DISTINCT sm.merchant_id), COALESCE(SUM(t.amount_inr), 0)
        FROM settlement_merchants sm
        JOIN transactions t ON t.merchant_id = sm.merchant_id
        WHERE sm.batch_id = 'BATCH-18A'
    """)
    n_merchants, exposure = cur.fetchone()
    print(f"\nSanity check -> BATCH-18A: {n_merchants} merchants, exposure Rs {exposure}")

    cur.close()
    conn.close()


if __name__ == "__main__":
    load()