"""
MCP Server: bank_ops
-----------------------------
Exposes the "action" tools the Action Agent calls: escalate to bank ops,
notify merchant, auto-retry settlement. Each action posts a real, formatted
message to Slack via a free Incoming Webhook - this is what makes the demo
look real instead of simulated (a real message lands in a real channel).

Setup (free, ~2 minutes):
    1. Go to https://api.slack.com/apps -> Create New App -> From scratch
    2. Pick your workspace, name it "Settlement Sentinel"
    3. Left sidebar -> Incoming Webhooks -> toggle ON
    4. Click "Add New Webhook to Workspace" -> choose a channel (e.g. #settlement-ops)
    5. Copy the Webhook URL (looks like https://hooks.slack.com/services/T.../B.../xxxx)
    6. Put it in .env as SLACK_WEBHOOK_URL=<that url>

Run standalone for testing:
    python3 mcp_servers/bank_ops_server.py
"""
import os
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv(Path(__file__).parent.parent / ".env")

mcp = FastMCP("bank_ops")

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL") or ""


def _post_to_slack(blocks: list, fallback_text: str) -> bool:
    """Posts a Block Kit message to Slack. Returns True if delivered."""
    if not SLACK_WEBHOOK_URL:
        print("[bank_ops] SLACK_WEBHOOK_URL not set - skipping real post, logging only:")
        print(fallback_text)
        return False
    resp = requests.post(SLACK_WEBHOOK_URL, json={"text": fallback_text, "blocks": blocks}, timeout=10)
    return resp.status_code == 200


@mcp.tool()
def escalate_to_bank(batch_id: str, bank_id: str, root_cause: str, exposure_inr: float,
                      affected_merchant_count: int, confidence_pct: int) -> str:
    """
    Escalates a settlement failure to the acquiring bank's operations desk.
    Posts a formatted incident summary to the #settlement-ops Slack channel.
    Use for MEDIUM/HIGH severity breaches per the Settlement SLA Policy.
    """
    fallback = (f"🚨 ESCALATION: {batch_id} ({bank_id}) — {affected_merchant_count} merchants, "
                f"Rs {exposure_inr:,.2f} exposure. Root cause: {root_cause} (confidence {confidence_pct}%)")
    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": f"🚨 Settlement Escalation: {batch_id}"}},
        {"type": "section", "fields": [
            {"type": "mrkdwn", "text": f"*Bank:*\n{bank_id}"},
            {"type": "mrkdwn", "text": f"*Affected Merchants:*\n{affected_merchant_count}"},
            {"type": "mrkdwn", "text": f"*Exposure:*\nRs {exposure_inr:,.2f}"},
            {"type": "mrkdwn", "text": f"*Confidence:*\n{confidence_pct}%"},
        ]},
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*Root cause:*\n{root_cause}"}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": "Escalated by Settlement Sentinel — action required within SLA window."}]},
    ]
    delivered = _post_to_slack(blocks, fallback)
    return json.dumps({"action": "escalate_to_bank", "batch_id": batch_id, "delivered_to_slack": delivered})


@mcp.tool()
def notify_merchant(merchant_id: str, batch_id: str, expected_resolution_hours: float) -> str:
    """
    Sends a proactive notification about a delayed settlement, before the
    merchant raises a support ticket. Reduces chargeback risk per the
    Chargeback Risk and Provisional Credit Guidelines circular.
    """
    fallback = (f"📣 Notifying {merchant_id}: settlement for {batch_id} delayed, "
                f"expected resolution in ~{expected_resolution_hours}h")
    blocks = [{"type": "section", "text": {"type": "mrkdwn",
               "text": f"📣 *Merchant Notification Sent*\nMerchant: `{merchant_id}`\nBatch: `{batch_id}`\n"
                       f"Expected resolution: ~{expected_resolution_hours}h"}}]
    delivered = _post_to_slack(blocks, fallback)
    return json.dumps({"action": "notify_merchant", "merchant_id": merchant_id, "delivered_to_slack": delivered})


@mcp.tool()
def auto_retry_settlement(batch_id: str) -> str:
    """
    Triggers an automatic settlement retry for LOW severity breaches, per
    the Settlement SLA Policy. Use only when severity is LOW - MEDIUM/HIGH
    should go through escalate_to_bank instead.
    """
    fallback = f"🔁 Auto-retry triggered for {batch_id}"
    blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": f"🔁 *Auto-Retry Triggered*\nBatch: `{batch_id}`"}}]
    delivered = _post_to_slack(blocks, fallback)
    return json.dumps({"action": "auto_retry_settlement", "batch_id": batch_id, "delivered_to_slack": delivered})


@mcp.tool()
def open_investigation_ticket(batch_id: str, summary: str) -> str:
    """
    Opens a manual investigation ticket for cases where confidence is too
    low for an automated decision. This is what routes a case into the
    'Escalated to Human' dashboard tab.
    """
    fallback = f"🎫 Investigation ticket opened for {batch_id}: {summary}"
    blocks = [{"type": "section", "text": {"type": "mrkdwn",
               "text": f"🎫 *Investigation Ticket Opened*\nBatch: `{batch_id}`\n{summary}"}}]
    delivered = _post_to_slack(blocks, fallback)
    return json.dumps({"action": "open_investigation_ticket", "batch_id": batch_id, "delivered_to_slack": delivered})


if __name__ == "__main__":
    mcp.run()
