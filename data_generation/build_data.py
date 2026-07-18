"""
Settlement Sentinel - Data Builder (DETERMINISTIC, hand-authored)
--------------------------------------------------------------------
No randomness anywhere. Every merchant, transaction, and batch is placed
on purpose so we (and later, the agents) can reason about exactly why
each row exists. See the investigation narrative in the project README.
"""
import pandas as pd
import json
from pathlib import Path

OUT = Path(__file__).parent.parent / "data"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 1. MERCHANTS - every single one placed deliberately
# ---------------------------------------------------------------------------
categories = ["Retail", "QSR", "Grocery", "Electronics", "Apparel"]
merchants = []

# --- Cluster: MER-0001..0037 -> Bank_C, South, firmware v2.3 (THE affected group)
for i in range(1, 38):
    merchants.append({
        "merchant_id": f"MER-{i:04d}",
        "merchant_name": f"Merchant {i:04d} - {categories[i % 5]}",
        "region": "South",
        "settlement_bank_id": "Bank_C",
        "terminal_id": f"POS-{i:04d}",
        "firmware_version": "v2.3",
        "onboarded_date": "2024-11-10",
        "monthly_gtv_inr": 200000 + i * 18500,
        "prior_incident_count": 1 if i % 4 == 0 else 0,
    })

# --- Controls: designed to isolate each variable
controls = [
    # id,  region,    bank,     firmware, note
    (38, "North",   "Bank_A", "v2.1"),
    (39, "East",    "Bank_B", "v2.4"),
    (40, "West",    "Bank_D", "v3.0"),
    (41, "Central", "Bank_E", "v2.2"),
    (42, "South",   "Bank_A", "v2.1"),   # same region as cluster, different bank+firmware
    (43, "North",   "Bank_C", "v2.3"),   # same bank+firmware, different region -> KEY CONTROL
    (44, "South",   "Bank_C", "v2.1"),   # same bank+region, different firmware -> KEY CONTROL
    (45, "South",   "Bank_B", "v2.3"),   # same region+firmware, different bank -> KEY CONTROL
    (46, "East",    "Bank_D", "v2.2"),
    (47, "West",    "Bank_E", "v2.4"),
    (48, "Central", "Bank_A", "v3.0"),
    (49, "North",   "Bank_B", "v2.1"),
    (50, "South",   "Bank_D", "v2.4"),
]
for i, region, bank, fw in controls:
    merchants.append({
        "merchant_id": f"MER-{i:04d}",
        "merchant_name": f"Merchant {i:04d} - {categories[i % 5]}",
        "region": region,
        "settlement_bank_id": bank,
        "terminal_id": f"POS-{i:04d}",
        "firmware_version": fw,
        "onboarded_date": "2024-03-05",
        "monthly_gtv_inr": 200000 + i * 18500,
        "prior_incident_count": 0,
    })

# --- Scenario 2: BATCH-25C -> Bank_D, East, firmware v3.0. Genuinely novel
# combo - checked against every row in past_incidents below, zero matches.
# This is what forces confidence down to the 50% default -> escalates to human.
for i in range(51, 56):
    merchants.append({
        "merchant_id": f"MER-{i:04d}",
        "merchant_name": f"Merchant {i:04d} - {categories[i % 5]}",
        "region": "East",
        "settlement_bank_id": "Bank_D",
        "terminal_id": f"POS-{i:04d}",
        "firmware_version": "v3.0",
        "onboarded_date": "2025-05-12",
        "monthly_gtv_inr": 200000 + i * 18500,
        "prior_incident_count": 0,
    })

# --- Scenario 3: BATCH-31D -> single merchant, small exposure -> LOW severity
# per SOP-SETL-014 ("single merchant, under Rs 50,000") -> auto-retry path.
merchants.append({
    "merchant_id": "MER-0056",
    "merchant_name": "Merchant 0056 - QSR",
    "region": "North",
    "settlement_bank_id": "Bank_B",
    "terminal_id": "POS-0056",
    "firmware_version": "v3.0",
    "onboarded_date": "2025-08-01",
    "monthly_gtv_inr": 200000 + 56 * 18500,
    "prior_incident_count": 0,
})

# --- Scenario 4: BATCH-40E -> Bank_A, South, firmware v2.4, 12 merchants.
# HIGH severity (>10 merchants) but LOW confidence (1 of 2 matching incidents
# unresolved -> 50%) -> a DIFFERENT route to "escalate to human" than scenario 2,
# proving severity and confidence are independent axes, not the same thing.
for i in range(57, 69):
    merchants.append({
        "merchant_id": f"MER-{i:04d}",
        "merchant_name": f"Merchant {i:04d} - {categories[i % 5]}",
        "region": "South",
        "settlement_bank_id": "Bank_A",
        "terminal_id": f"POS-{i:04d}",
        "firmware_version": "v2.4",
        "onboarded_date": "2025-02-18",
        "monthly_gtv_inr": 200000 + i * 18500,
        "prior_incident_count": 0,
    })

# --- Scenario 5: BATCH-52F -> Bank_E, West, firmware v2.1, 6 merchants.
# MEDIUM severity, but 100% historical resolution rate -> confidently
# auto-escalated, not sent to human review. The "everything's fine, handle it
# automatically" case, as a contrast to scenarios 2 and 4.
for i in range(69, 75):
    merchants.append({
        "merchant_id": f"MER-{i:04d}",
        "merchant_name": f"Merchant {i:04d} - {categories[i % 5]}",
        "region": "West",
        "settlement_bank_id": "Bank_E",
        "terminal_id": f"POS-{i:04d}",
        "firmware_version": "v2.1",
        "onboarded_date": "2025-04-30",
        "monthly_gtv_inr": 200000 + i * 18500,
        "prior_incident_count": 0,
    })

merchants_df = pd.DataFrame(merchants)
merchants_df.to_csv(OUT / "merchants.csv", index=False)

CLUSTER_IDS = [f"MER-{i:04d}" for i in range(1, 38)]
NOVEL_CLUSTER_IDS = [f"MER-{i:04d}" for i in range(51, 56)]
LOW_CONFIDENCE_HIGH_SEV_IDS = [f"MER-{i:04d}" for i in range(57, 69)]
HIGH_CONFIDENCE_MED_SEV_IDS = [f"MER-{i:04d}" for i in range(69, 75)]

# ---------------------------------------------------------------------------
# 2. POS TERMINAL LOGS - the v2.3 timeout event lives here (the real clue)
# ---------------------------------------------------------------------------
pos_logs = []
for m in merchants:
    events = [{"event": "heartbeat_ok", "timestamp": "2026-06-01T09:00:00"}]
    # The v2.3 bug: EVERY v2.3 terminal logs this timeout event, regardless of bank.
    # It's a firmware bug, not a bank bug -> agent must connect it to bank retry policy.
    if m["firmware_version"] == "v2.3":
        events.append({"event": "batch_upload_timeout", "timestamp": "2026-06-02T02:14:00"})
        events.append({"event": "online", "timestamp": "2026-06-02T02:16:00"})
    pos_logs.append({
        "terminal_id": m["terminal_id"],
        "merchant_id": m["merchant_id"],
        "firmware_version": m["firmware_version"],
        "region": m["region"],
        "last_heartbeat": "2026-06-02T08:45:00",
        "events": events,
    })
with open(OUT / "pos_terminal_logs.json", "w") as f:
    json.dump(pos_logs, f, indent=2)

# ---------------------------------------------------------------------------
# 3. TRANSACTIONS - 2 per merchant, deterministic amounts (no randomness)
# ---------------------------------------------------------------------------
transactions = []
txn_counter = 80001
for m in merchants:
    for k in range(2):
        idx = int(m["merchant_id"].split("-")[1])
        amount = 500 + (idx * 137 + k * 911) % 38000  # deterministic formula, fully known
        transactions.append({
            "txn_id": f"TXN-{txn_counter}",
            "merchant_id": m["merchant_id"],
            "amount_inr": round(amount + 0.50, 2),
            "payment_method": "UPI" if idx % 2 == 0 else "Card",
            "gateway_status": "approved",
            "timestamp": f"2026-06-01T{10 + k:02d}:{(idx*7)%60:02d}:00",
        })
        txn_counter += 1
txns_df = pd.DataFrame(transactions)
txns_df.to_csv(OUT / "transactions.csv", index=False)

# ---------------------------------------------------------------------------
# 4. SETTLEMENT BATCHES - explicit groupings, explicit outcomes
# ---------------------------------------------------------------------------
def txns_for(mids):
    return ";".join(txns_df[txns_df.merchant_id.isin(mids)].txn_id.tolist())

batches = [
    # batch_id      bank      merchant group                         status     actual_date
    ("BATCH-18A",  "Bank_C", CLUSTER_IDS,                             "MISSING", None),
    ("BATCH-A1",   "Bank_A", ["MER-0038", "MER-0042", "MER-0048"],    "SETTLED", "2026-06-02"),
    ("BATCH-B1",   "Bank_B", ["MER-0039", "MER-0045", "MER-0049"],    "SETTLED", "2026-06-02"),
    ("BATCH-C-CTL","Bank_C", ["MER-0043", "MER-0044"],                "SETTLED", "2026-06-02"),
    ("BATCH-D1",   "Bank_D", ["MER-0040", "MER-0046", "MER-0050"],    "SETTLED", "2026-06-02"),
    ("BATCH-E1",   "Bank_E", ["MER-0041", "MER-0047"],                "SETTLED", "2026-06-02"),
    # Scenario 2: novel failure, no historical precedent -> escalates to human
    ("BATCH-25C",  "Bank_D", NOVEL_CLUSTER_IDS,                       "MISSING", None),
    # Scenario 3: single merchant, small exposure -> LOW severity -> auto-retry
    ("BATCH-31D",  "Bank_B", ["MER-0056"],                             "MISSING", None),
    # Scenario 4: HIGH severity (12 merchants) + low confidence -> escalates to human
    ("BATCH-40E",  "Bank_A", LOW_CONFIDENCE_HIGH_SEV_IDS,               "MISSING", None),
    # Scenario 5: MEDIUM severity + high confidence -> confidently auto-escalated
    ("BATCH-52F",  "Bank_E", HIGH_CONFIDENCE_MED_SEV_IDS,               "MISSING", None),
]
batch_rows = []
for batch_id, bank, mids, status, actual_date in batches:
    batch_rows.append({
        "batch_id": batch_id,
        "bank_id": bank,
        "merchant_ids": ";".join(mids),
        "txn_ids": txns_for(mids),
        "expected_settlement_date": "2026-06-02",
        "actual_settlement_date": actual_date,
        "status": status,
    })
settlements_df = pd.DataFrame(batch_rows)
settlements_df.to_csv(OUT / "settlements.csv", index=False)

# ---------------------------------------------------------------------------
# 5. PAST INCIDENTS - explicit history, some match the pattern, some are noise
# ---------------------------------------------------------------------------
past_incidents = [
    ("INC-1001", "Bank_C batch settlement missing - v2.3 terminals, South region, no auto-retry", "Bank_C", "v2.3", "South", True, 6.5, "2026-04-14"),
    ("INC-1002", "Bank_C batch settlement missing - v2.3 terminals, South region, no auto-retry", "Bank_C", "v2.3", "South", True, 5.0, "2026-05-02"),
    ("INC-1003", "Bank_C batch settlement missing - v2.3 terminals, South region, no auto-retry", "Bank_C", "v2.3", "South", True, 7.5, "2026-05-20"),
    ("INC-1004", "Terminal firmware v2.3 batch upload timeout, Bank_B auto-retry succeeded, no merchant impact", "Bank_B", "v2.3", "South", True, 0.5, "2026-05-03"),
    ("INC-1005", "Regional network outage during nightly settlement job", "Bank_D", "v2.4", "West", True, 3.0, "2026-03-11"),
    ("INC-1006", "Duplicate batch ID collision at acquirer, resolved by manual reconciliation", "Bank_A", "v3.0", "North", True, 12.0, "2026-02-18"),
    ("INC-1007", "Bank reconciliation server maintenance window overlap", "Bank_E", "v2.2", "Central", True, 2.0, "2026-04-01"),
    ("INC-1008", "Bank_C batch settlement missing - v2.3 terminals, South region, no auto-retry", "Bank_C", "v2.3", "South", True, 8.0, "2026-06-01"),
    ("INC-1009", "Card network downtime, unrelated to settlement pipeline", "Bank_B", "v2.1", "East", True, 1.5, "2026-01-22"),
    ("INC-1010", "Terminal offline due to power outage, single merchant only", "Bank_D", "v2.2", "West", True, 4.0, "2026-03-29"),
    ("INC-1011", "Bank_C batch settlement missing - v2.3 terminals, South region, escalated to bank ops, no fix deployed yet", "Bank_C", "v2.3", "South", False, 24.0, "2026-06-10"),
    ("INC-1012", "Merchant onboarding data mismatch caused settlement rejection", "Bank_A", "v2.1", "North", True, 3.5, "2026-02-05"),
    ("INC-1013", "Bank_E gateway certificate expiry, batch rejected", "Bank_E", "v2.4", "Central", True, 9.0, "2026-04-25"),
    ("INC-1014", "Bank_C batch settlement missing - v2.3 terminals, South region, no auto-retry", "Bank_C", "v2.3", "South", True, 6.0, "2026-06-08"),
    ("INC-1015", "Chargeback spike investigation, unrelated to settlement delay", "Bank_B", "v2.4", "East", True, 15.0, "2026-01-10"),
    # Supports scenario 4 (Bank_A/v2.4/South): 1 of 2 resolved -> 50% confidence
    ("INC-1016", "Bank_A batch settlement missing - v2.4 terminals, South region, root cause unclear", "Bank_A", "v2.4", "South", True, 30.0, "2026-03-02"),
    ("INC-1017", "Bank_A batch settlement missing - v2.4 terminals, South region, still under investigation", "Bank_A", "v2.4", "South", False, 40.0, "2026-05-28"),
    # Supports scenario 5 (Bank_E/v2.1/West): all 3 resolved -> 100% confidence
    ("INC-1018", "Bank_E batch settlement missing - v2.1 terminals, West region, resolved via manual retry", "Bank_E", "v2.1", "West", True, 4.0, "2026-02-14"),
    ("INC-1019", "Bank_E batch settlement missing - v2.1 terminals, West region, resolved via manual retry", "Bank_E", "v2.1", "West", True, 3.5, "2026-04-09"),
    ("INC-1020", "Bank_E batch settlement missing - v2.1 terminals, West region, resolved via manual retry", "Bank_E", "v2.1", "West", True, 5.0, "2026-05-15"),
]
cols = ["incident_id", "root_cause", "bank_id", "firmware_version", "region", "resolved", "resolution_time_hours", "date"]
past_df = pd.DataFrame(past_incidents, columns=cols)
past_df.to_csv(OUT / "past_incidents.csv", index=False)

print("Merchants:", len(merchants_df), "| Original cluster size:", len(CLUSTER_IDS))
print("Transactions:", len(txns_df))
print("Batches:", len(settlements_df), "| MISSING:", (settlements_df.status == "MISSING").sum())
print("Past incidents:", len(past_df), "| Matching Bank_C/v2.3/South pattern:",
      past_df.root_cause.str.contains("Bank_C batch settlement missing").sum())

# --- Validate scenario 2: BATCH-25C's combo must have ZERO matches in past_incidents,
# otherwise it won't actually test the "escalate to human" path as intended.
novel_matches = past_df[(past_df.bank_id == "Bank_D") & (past_df.firmware_version == "v3.0") &
                         (past_df.region == "East")]
assert len(novel_matches) == 0, f"BATCH-25C combo is NOT novel - found {len(novel_matches)} matches, fix the combo"
print(f"\nBATCH-25C (Bank_D/v3.0/East): {len(novel_matches)} historical matches confirmed "
      f"-> will default to 50% confidence -> escalates to human")

# --- Validate scenario 3: BATCH-31D must actually be LOW severity (single merchant, <Rs 50,000)
batch_31d_exposure = txns_df[txns_df.merchant_id == "MER-0056"].amount_inr.sum()
print(f"BATCH-31D (MER-0056 only): exposure Rs {batch_31d_exposure:,.2f} "
      f"-> {'LOW severity confirmed' if batch_31d_exposure < 50000 else 'WARNING: exceeds LOW threshold, check formula'}")
assert batch_31d_exposure < 50000, "BATCH-31D exposure too high for LOW severity - adjust merchant index or formula"

# --- Validate scenario 4: BATCH-40E must have exactly 2 matches, 1 resolved -> 50% confidence
s4_matches = past_df[(past_df.bank_id == "Bank_A") & (past_df.firmware_version == "v2.4") & (past_df.region == "South")]
s4_rate = round((s4_matches.resolved.sum() / len(s4_matches)) * 100) if len(s4_matches) else None
s4_exposure = txns_df[txns_df.merchant_id.isin(LOW_CONFIDENCE_HIGH_SEV_IDS)].amount_inr.sum()
print(f"\nBATCH-40E (Bank_A/v2.4/South): {len(s4_matches)} matches, {s4_rate}% resolution rate, "
      f"12 merchants (>10 -> HIGH), exposure Rs {s4_exposure:,.2f} -> HIGH severity + {s4_rate}% confidence -> escalates to human")
assert s4_rate == 50, f"Expected 50% resolution rate for BATCH-40E, got {s4_rate}%"

# --- Validate scenario 5: BATCH-52F must have 3 matches, all resolved -> 100% confidence
s5_matches = past_df[(past_df.bank_id == "Bank_E") & (past_df.firmware_version == "v2.1") & (past_df.region == "West")]
s5_rate = round((s5_matches.resolved.sum() / len(s5_matches)) * 100) if len(s5_matches) else None
s5_exposure = txns_df[txns_df.merchant_id.isin(HIGH_CONFIDENCE_MED_SEV_IDS)].amount_inr.sum()
severity_5 = "HIGH" if (6 > 10 or s5_exposure > 500000) else "MEDIUM"
print(f"BATCH-52F (Bank_E/v2.1/West): {len(s5_matches)} matches, {s5_rate}% resolution rate, "
      f"6 merchants, exposure Rs {s5_exposure:,.2f} -> {severity_5} severity + {s5_rate}% confidence -> auto-escalated")
assert s5_rate == 100, f"Expected 100% resolution rate for BATCH-52F, got {s5_rate}%"

print("\nFiles written to:", OUT.resolve())