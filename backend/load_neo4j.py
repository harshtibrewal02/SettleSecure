"""
Loads Phase 1 CSVs into Neo4j as a graph. Run against Docker Neo4j
started via `docker-compose up -d neo4j`.

Usage:
    python3 load_neo4j.py
"""
import os
import pandas as pd
from pathlib import Path
from neo4j import GraphDatabase, basic_auth
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

DATA = Path(__file__).parent.parent / "data"

URI = os.getenv("NEO4J_URI") or "bolt://localhost:7687"
NEO4J_USER = os.getenv("NEO4J_USER") or "neo4j"
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD") or "sentinel_local_pw"
AUTH = basic_auth(NEO4J_USER, NEO4J_PASSWORD)
print(f"[load_neo4j] connecting to URI={URI!r} user={NEO4J_USER!r}")


def load(tx_driver):
    with tx_driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")  # clean slate each run

        # --- constraints for fast lookups ---
        for label, prop in [("Merchant", "id"), ("Bank", "id"), ("Terminal", "id"),
                             ("Region", "name"), ("Firmware", "version"),
                             ("Batch", "id"), ("Incident", "id")]:
            session.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE")

        merchants = pd.read_csv(DATA / "merchants.csv")
        for _, r in merchants.iterrows():
            session.run("""
                MERGE (m:Merchant {id: $mid})
                SET m.name = $name, m.gtv = $gtv
                MERGE (b:Bank {id: $bank})
                MERGE (t:Terminal {id: $terminal})
                MERGE (f:Firmware {version: $firmware})
                MERGE (rg:Region {name: $region})
                MERGE (m)-[:SETTLES_THROUGH]->(b)
                MERGE (m)-[:USES_TERMINAL]->(t)
                MERGE (t)-[:RUNS_FIRMWARE]->(f)
                MERGE (m)-[:IN_REGION]->(rg)
            """, mid=r.merchant_id, name=r.merchant_name, gtv=float(r.monthly_gtv_inr),
                 bank=r.settlement_bank_id, terminal=r.terminal_id,
                 firmware=r.firmware_version, region=r.region)
        print(f"Loaded {len(merchants)} merchants into graph.")

        settlements = pd.read_csv(DATA / "settlements.csv")
        for _, r in settlements.iterrows():
            session.run("""
                MERGE (batch:Batch {id: $batch_id})
                SET batch.status = $status, batch.bank_id = $bank_id
                MERGE (b:Bank {id: $bank_id})
                MERGE (batch)-[:PROCESSED_BY]->(b)
            """, batch_id=r.batch_id, status=r.status, bank_id=r.bank_id)
            for mid in str(r.merchant_ids).split(";"):
                session.run("""
                    MATCH (m:Merchant {id: $mid}), (batch:Batch {id: $batch_id})
                    MERGE (m)-[:PART_OF]->(batch)
                """, mid=mid, batch_id=r.batch_id)
        print(f"Loaded {len(settlements)} batches into graph.")

        incidents = pd.read_csv(DATA / "past_incidents.csv")
        for _, r in incidents.iterrows():
            session.run("""
                MERGE (i:Incident {id: $iid})
                SET i.root_cause = $cause, i.resolved = $resolved,
                    i.resolution_hours = $hours, i.date = $date
                MERGE (b:Bank {id: $bank})
                MERGE (f:Firmware {version: $firmware})
                MERGE (rg:Region {name: $region})
                MERGE (i)-[:INVOLVED_BANK]->(b)
                MERGE (i)-[:INVOLVED_FIRMWARE]->(f)
                MERGE (i)-[:INVOLVED_REGION]->(rg)
            """, iid=r.incident_id, cause=r.root_cause, resolved=bool(r.resolved),
                 hours=float(r.resolution_time_hours), date=r.date,
                 bank=r.bank_id, firmware=r.firmware_version, region=r.region)
        print(f"Loaded {len(incidents)} past incidents into graph.")

        # --- sanity check: the actual pattern-discovery query the Graph Agent will run ---
        result = session.run("""
            MATCH (m:Merchant)-[:PART_OF]->(batch:Batch {id: 'BATCH-18A'})
            MATCH (m)-[:SETTLES_THROUGH]->(b:Bank)
            MATCH (m)-[:USES_TERMINAL]->(:Terminal)-[:RUNS_FIRMWARE]->(f:Firmware)
            MATCH (m)-[:IN_REGION]->(rg:Region)
            RETURN b.id AS bank, f.version AS firmware, rg.name AS region, count(m) AS n
            ORDER BY n DESC
        """)
        print("\nSanity check -> shared attributes of BATCH-18A merchants:")
        for record in result:
            print(f"  Bank={record['bank']}, Firmware={record['firmware']}, "
                  f"Region={record['region']}, Count={record['n']}")


if __name__ == "__main__":
    driver = GraphDatabase.driver(URI, auth=AUTH)
    load(driver)
    driver.close()