"""
Persistence layer for investigation results. Applies incident_schema.sql
on first import, then exposes save/list/get/mark_reviewed.
"""
import os
import uuid
import psycopg2
import psycopg2.extras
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


def _conn():
    return psycopg2.connect(**CONN_PARAMS)


def ensure_schema():
    schema_sql = (Path(__file__).parent / "incident_schema.sql").read_text()
    conn = _conn()
    cur = conn.cursor()
    cur.execute(schema_sql)
    conn.commit()
    cur.close()
    conn.close()


def save_incident(final_state: dict) -> str:
    investigation_id = str(uuid.uuid4())
    details = final_state["batch_details"]
    conn = _conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO incident_reports
            (investigation_id, batch_id, severity, confidence_pct, decision,
             escalated_to_human, root_cause_narrative, final_report,
             exposure_inr, affected_merchant_count)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        investigation_id, final_state["batch_id"], final_state["severity"],
        final_state["confidence_pct"], final_state["decision"],
        final_state["escalated_to_human"], final_state["root_cause_narrative"],
        final_state["final_report"], details["total_exposure_inr"],
        details["affected_merchant_count"],
    ))
    conn.commit()
    cur.close()
    conn.close()
    return investigation_id


def list_incidents(escalated_to_human: bool = None, reviewed: bool = None,
                    batch_id: str = None, limit: int = 50) -> list:
    conn = _conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    clauses, params = [], []
    if escalated_to_human is not None:
        clauses.append("escalated_to_human = %s")
        params.append(escalated_to_human)
    if reviewed is not None:
        clauses.append("reviewed = %s")
        params.append(reviewed)
    if batch_id is not None:
        clauses.append("batch_id = %s")
        params.append(batch_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    cur.execute(f"""
        SELECT investigation_id, batch_id, severity, confidence_pct, decision,
               escalated_to_human, exposure_inr, affected_merchant_count,
               created_at, reviewed, reviewer_decision
        FROM incident_reports
        {where}
        ORDER BY created_at DESC
        LIMIT %s
    """, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]


def get_incident(investigation_id: str) -> dict:
    conn = _conn()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM incident_reports WHERE investigation_id = %s", (investigation_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return dict(row) if row else None


def mark_reviewed(investigation_id: str, reviewer_decision: str, reviewer_note: str = "") -> dict:
    conn = _conn()
    cur = conn.cursor()
    cur.execute("""
        UPDATE incident_reports
        SET reviewed = TRUE, reviewer_decision = %s, reviewer_note = %s, reviewed_at = now()
        WHERE investigation_id = %s
    """, (reviewer_decision, reviewer_note, investigation_id))
    conn.commit()
    cur.close()
    conn.close()
    return get_incident(investigation_id)