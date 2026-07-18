"""
The 5 agents. Each is a node function: (CaseState) -> partial CaseState update.
Tool calls (which data to fetch) are deterministic - the LLM's job is to
REASON over what's fetched, not decide what to fetch. See design note in
the Phase 5 write-up for why.
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.runnables import RunnableConfig

from state import CaseState
from mcp_tools import get_tools_by_name

load_dotenv(Path(__file__).parent.parent / ".env")

_llm = None


def get_llm():
    global _llm
    if _llm is None:
        _llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.2,
                         api_key=os.getenv("GROQ_API_KEY"))
    return _llm


def _extract_text(raw) -> str:
    """
    Newer langchain-mcp-adapters versions return tool results as a list of
    content blocks (e.g. [{"type": "text", "text": "..."}]) instead of a
    raw string. Handle both formats so this doesn't break on version bumps.
    """
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        parts = []
        for item in raw:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(item["text"])
            else:
                parts.append(str(item))
        return "".join(parts)
    return str(raw)


async def _call_tool(tools: dict, name: str, args: dict, config: RunnableConfig = None) -> dict:
    raw = await tools[name].ainvoke(args, config=config)
    return json.loads(_extract_text(raw))



# ---------------------------------------------------------------------------
# 1. Retrieval Agent
# ---------------------------------------------------------------------------
async def retrieval_agent(state: CaseState, config: RunnableConfig = None) -> dict:
    tools = await get_tools_by_name()
    batch_details = await _call_tool(tools, "get_batch_details", {"batch_id": state["batch_id"]}, config)
    return {"batch_details": batch_details}


# ---------------------------------------------------------------------------
# 2. Graph Reasoning Agent - finds the pattern, writes the root-cause narrative
# ---------------------------------------------------------------------------
async def graph_reasoning_agent(state: CaseState, config: RunnableConfig = None) -> dict:
    tools = await get_tools_by_name()

    shared = await _call_tool(tools, "find_shared_attributes", {"batch_id": state["batch_id"]}, config)
    clusters = shared.get("shared_attribute_clusters", [])
    if not clusters:
        return {"shared_attributes": shared, "matching_past_incidents": {}, "policy_context": [],
                "root_cause_narrative": "No shared attribute cluster found - likely an isolated incident."}

    top = clusters[0]  # dominant cluster
    past = await _call_tool(tools, "get_past_incidents", {
        "bank_id": top["bank"], "firmware_version": top["firmware"], "region": top["region"],
    }, config)
    policy_raw = await _call_tool(tools, "search_policy", {
        "query": f"why does settlement fail for {top['bank']} firmware {top['firmware']} {top['region']}",
        "top_k": 3,
    }, config)
    policy_chunks = policy_raw.get("results", [])

    llm = get_llm()
    prompt = f"""You are a payments operations analyst. Given the facts below, write a 3-4 sentence
root-cause explanation for why this settlement batch failed. Cite the policy document ID(s) by name
(e.g. "per ADV-BANKC-007") where they support your explanation. Be specific and factual, no hedging.

DOMINANT SHARED ATTRIBUTE CLUSTER (all affected merchants share this):
{json.dumps(top, indent=2)}

MATCHING HISTORICAL INCIDENTS ({past['matching_incident_count']} found):
{json.dumps(past['incidents'], indent=2)}

RELEVANT POLICY DOCUMENTS:
{json.dumps(policy_chunks, indent=2)}
"""
    response = await llm.ainvoke(prompt, config=config)
    return {
        "shared_attributes": shared,
        "matching_past_incidents": past,
        "policy_context": policy_chunks,
        "root_cause_narrative": response.content.strip(),
    }


# ---------------------------------------------------------------------------
# 3. Financial Analysis Agent - deterministic calculation, per SLA policy thresholds
# ---------------------------------------------------------------------------
def _severity(merchant_count: int, exposure_inr: float) -> str:
    """Thresholds taken directly from SOP-SETL-014 section 3."""
    if merchant_count > 10 or exposure_inr > 500_000:
        return "HIGH"
    if merchant_count == 1 and exposure_inr < 50_000:
        return "LOW"
    return "MEDIUM"


async def financial_analysis_agent(state: CaseState, config: RunnableConfig = None) -> dict:
    details = state["batch_details"]
    severity = _severity(details["affected_merchant_count"], details["total_exposure_inr"])

    past = state.get("matching_past_incidents", {"incidents": []})
    incidents = past.get("incidents", [])
    if incidents:
        resolved_count = sum(1 for i in incidents if i["resolved"])
        resolution_rate_pct = round((resolved_count / len(incidents)) * 100, 1)
    else:
        resolution_rate_pct = 50.0  # no history -> neutral default confidence

    # Confidence IS the historical resolution rate - explainable, not a black box
    confidence_pct = int(round(resolution_rate_pct))

    return {
        "severity": severity,
        "resolution_rate_pct": resolution_rate_pct,
        "confidence_pct": confidence_pct,
    }


# ---------------------------------------------------------------------------
# 4. Action Agent - rule-based decision per SOP-RISK-022's 80% threshold
# ---------------------------------------------------------------------------
async def action_agent(state: CaseState, config: RunnableConfig = None) -> dict:
    tools = await get_tools_by_name()
    details = state["batch_details"]
    severity = state["severity"]
    confidence = state["confidence_pct"]

    action_results = []

    if severity == "LOW":
        result = await _call_tool(tools, "auto_retry_settlement", {"batch_id": state["batch_id"]}, config)
        decision, escalated_to_human = "auto_retry_settlement", False

    elif confidence >= 80:
        # High confidence + known pattern -> automated escalation per SOP-RISK-022
        result = await _call_tool(tools, "escalate_to_bank", {
            "batch_id": state["batch_id"], "bank_id": details["bank_id"],
            "root_cause": state["root_cause_narrative"][:300],
            "exposure_inr": details["total_exposure_inr"],
            "affected_merchant_count": details["affected_merchant_count"],
            "confidence_pct": confidence,
        }, config)
        decision, escalated_to_human = "escalate_to_bank", False

    else:
        # Confidence too low for automated action -> human review
        summary = (f"{severity} severity, {confidence}% confidence - below 80% auto-action "
                    f"threshold per SOP-RISK-022. Needs manual review.")
        result = await _call_tool(tools, "open_investigation_ticket",
                                   {"batch_id": state["batch_id"], "summary": summary}, config)
        decision, escalated_to_human = "open_investigation_ticket", True

    action_results.append(result)
    return {"decision": decision, "action_results": action_results, "escalated_to_human": escalated_to_human}


# ---------------------------------------------------------------------------
# 5. Report Agent - final auditor-style synthesis
# ---------------------------------------------------------------------------
async def report_agent(state: CaseState, config: RunnableConfig = None) -> dict:
    llm = get_llm()
    details = state["batch_details"]

    # Ask the LLM ONLY for qualitative text - it never gets a chance to retype
    # a number we've already computed exactly, which is what caused the
    # confidence mismatch (83% -> hallucinated to 90%) in testing.
    prompt = f"""Given this root-cause narrative and decision, produce exactly two things.

1. A condensed 1-2 sentence root cause summary that cites the policy doc ID(s) by name.
2. A single-sentence recommended next step for a human reviewer.

Root cause narrative: {state['root_cause_narrative']}
Decision taken: {state['decision']}
Escalated to human: {state['escalated_to_human']}

Respond in EXACTLY this format, nothing else, no extra commentary:
ROOT_CAUSE: <your 1-2 sentence summary>
NEXT_STEP: <your 1 sentence next step>
"""
    response = await llm.ainvoke(prompt, config=config)
    content = response.content.strip()

    root_cause_summary, next_step = "", ""
    for line in content.splitlines():
        if line.startswith("ROOT_CAUSE:"):
            root_cause_summary = line[len("ROOT_CAUSE:"):].strip()
        elif line.startswith("NEXT_STEP:"):
            next_step = line[len("NEXT_STEP:"):].strip()

    # fallback if the LLM didn't follow the format exactly
    if not root_cause_summary:
        root_cause_summary = state["root_cause_narrative"][:250]
    if not next_step:
        next_step = ("Manual review required before any action is taken." if state["escalated_to_human"]
                      else "Confirm resolution with the bank once the batch settles.")

    # Reflect what actually happened, not what we assumed would happen -
    # delivered_to_slack comes straight from the MCP tool's real response.
    delivered = bool(state["action_results"]) and state["action_results"][0].get("delivered_to_slack", False)
    slack_note = "notification delivered to Slack" if delivered else "Slack notification NOT sent (webhook not configured or failed - logged only)"

    action_taken_map = {
        "escalate_to_bank": f"Escalated to {details['bank_id']} operations - {slack_note}",
        "auto_retry_settlement": f"Automatic settlement retry triggered - {slack_note}",
        "open_investigation_ticket": f"Investigation ticket opened for human review - {slack_note}",
    }
    action_taken = action_taken_map.get(state["decision"], state["decision"])

    # Every number below comes straight from state - the LLM never touches these.
    final_report = f"""Incident: {state['batch_id']}
Severity: {state['severity']}
Root cause: {root_cause_summary}
Exposure: Rs {details['total_exposure_inr']:,.2f} across {details['affected_merchant_count']} merchants
Confidence: {state['confidence_pct']}% (based on historical resolution rate of similar incidents)
Action taken: {action_taken}
Recommended next step: {next_step}"""

    return {"final_report": final_report}