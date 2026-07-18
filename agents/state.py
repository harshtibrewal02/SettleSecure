"""
The Case state - flows through every node in the LangGraph pipeline.
Each agent reads what it needs and adds its own findings, so by the end
the full investigation trail is visible in one object (this IS your audit
trail for the dashboard later).
"""
from typing import TypedDict, Optional


class CaseState(TypedDict, total=False):
    # --- input ---
    batch_id: str

    # --- Retrieval Agent output ---
    batch_details: dict

    # --- Graph Reasoning Agent output ---
    shared_attributes: dict
    matching_past_incidents: dict
    policy_context: list          # policy chunks retrieved for grounding
    root_cause_narrative: str     # LLM-written explanation of WHY this happened

    # --- Financial Analysis Agent output ---
    severity: str                 # LOW / MEDIUM / HIGH per Settlement SLA Policy
    resolution_rate_pct: float    # historical resolution rate of matching incidents
    confidence_pct: int           # = resolution_rate_pct, this IS the confidence basis

    # --- Action Agent output ---
    decision: str                 # e.g. "escalate_to_bank", "open_investigation_ticket"
    action_results: list          # results of MCP tool calls actually executed
    escalated_to_human: bool      # True if confidence too low for automated action

    # --- Report Agent output ---
    final_report: str
