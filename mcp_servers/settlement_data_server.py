"""
MCP Server: settlement_data
-----------------------------
Wraps Postgres (exact facts) and Neo4j (relationships/patterns) as MCP tools.
This is what the Retrieval Agent and Graph Reasoning Agent call - they never
touch SQL or Cypher directly.

Run standalone for testing:
    python3 mcp_servers/settlement_data_server.py
"""
import os
import json
import psycopg2
from neo4j import GraphDatabase, basic_auth
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("settlement_data")

PG_PARAMS = dict(
    host=os.getenv("PG_HOST", "127.0.0.1"),
    port=os.getenv("PG_PORT", "5432"),
    dbname=os.getenv("PG_DB", "settlement_sentinel"),
    user=os.getenv("PG_USER", "sentinel"),
    password=os.getenv("PG_PASSWORD", "sentinel_local_pw"),
)
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_AUTH = basic_auth(os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "sentinel_local_pw"))


def _pg_conn():
    return psycopg2.connect(**PG_PARAMS)


def _neo4j_driver():
    return GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)


@mcp.tool()
def get_batch_details(batch_id: str) -> str:
    """
    Fetch full details for a settlement batch: bank, status, expected/actual
    dates, and total exposure (sum of transaction amounts for merchants in
    this batch). Use this first when investigating a settlement incident.
    """
    conn = _pg_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.batch_id, s.bank_id, s.status, s.expected_settlement_date,
               s.actual_settlement_date, COUNT(DISTINCT sm.merchant_id) AS n_merchants,
               COALESCE(SUM(t.amount_inr), 0) AS exposure_inr
        FROM settlements s
        LEFT JOIN settlement_merchants sm ON sm.batch_id = s.batch_id
        LEFT JOIN transactions t ON t.merchant_id = sm.merchant_id
        WHERE s.batch_id = %s
        GROUP BY s.batch_id, s.bank_id, s.status, s.expected_settlement_date, s.actual_settlement_date
    """, (batch_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        return json.dumps({"error": f"No batch found with id {batch_id}"})
    return json.dumps({
        "batch_id": row[0], "bank_id": row[1], "status": row[2],
        "expected_settlement_date": str(row[3]), "actual_settlement_date": str(row[4]) if row[4] else None,
        "affected_merchant_count": row[5], "total_exposure_inr": float(row[6]),
    })


@mcp.tool()
def get_merchant_profile(merchant_id: str) -> str:
    """
    Fetch a single merchant's profile: region, settlement bank, terminal,
    firmware version, GTV, and prior incident count.
    """
    conn = _pg_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT merchant_id, merchant_name, region, settlement_bank_id,
               terminal_id, firmware_version, monthly_gtv_inr, prior_incident_count
        FROM merchants WHERE merchant_id = %s
    """, (merchant_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        return json.dumps({"error": f"No merchant found with id {merchant_id}"})
    return json.dumps({
        "merchant_id": row[0], "merchant_name": row[1], "region": row[2],
        "settlement_bank_id": row[3], "terminal_id": row[4], "firmware_version": row[5],
        "monthly_gtv_inr": float(row[6]), "prior_incident_count": row[7],
    })


@mcp.tool()
def find_shared_attributes(batch_id: str) -> str:
    """
    THE core root-cause query. For all merchants in a given batch, finds
    which (bank, firmware_version, region) combination they share, using
    the Neo4j graph. A single dominant combination with a high count
    indicates a systemic failure, not isolated incidents.
    """
    driver = _neo4j_driver()
    with driver.session() as session:
        result = session.run("""
            MATCH (m:Merchant)-[:PART_OF]->(batch:Batch {id: $batch_id})
            MATCH (m)-[:SETTLES_THROUGH]->(b:Bank)
            MATCH (m)-[:USES_TERMINAL]->(:Terminal)-[:RUNS_FIRMWARE]->(f:Firmware)
            MATCH (m)-[:IN_REGION]->(rg:Region)
            RETURN b.id AS bank, f.version AS firmware, rg.name AS region, count(m) AS n
            ORDER BY n DESC
        """, batch_id=batch_id)
        rows = [{"bank": r["bank"], "firmware": r["firmware"], "region": r["region"], "count": r["n"]}
                for r in result]
    driver.close()
    return json.dumps({"batch_id": batch_id, "shared_attribute_clusters": rows})


@mcp.tool()
def get_past_incidents(bank_id: str, firmware_version: str, region: str) -> str:
    """
    Finds historical incidents matching a given (bank, firmware, region)
    combination, to determine whether a current failure is a known,
    recurring pattern versus a novel incident. Use after find_shared_attributes.
    """
    conn = _pg_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT incident_id, root_cause, resolved, resolution_time_hours, incident_date
        FROM past_incidents
        WHERE bank_id = %s AND firmware_version = %s AND region = %s
        ORDER BY incident_date DESC
    """, (bank_id, firmware_version, region))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    incidents = [
        {"incident_id": r[0], "root_cause": r[1], "resolved": r[2],
         "resolution_time_hours": float(r[3]), "date": str(r[4])}
        for r in rows
    ]
    return json.dumps({
        "matching_incident_count": len(incidents),
        "incidents": incidents,
    })


if __name__ == "__main__":
    mcp.run()