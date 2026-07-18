"""
Builds the bank circular PDFs - our RAG corpus.
Every document's content is fixed and written on purpose (no lorem ipsum,
no generated filler) because the Report Agent will later cite these by name.
"""
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from pathlib import Path

OUT = Path(__file__).parent.parent / "data" / "bank_circulars"
OUT.mkdir(exist_ok=True, parents=True)

styles = getSampleStyleSheet()
body = ParagraphStyle("body2", parent=styles["Normal"], fontSize=10, leading=15, spaceAfter=4)
h1 = ParagraphStyle("h1c", parent=styles["Title"], fontSize=15, textColor=colors.HexColor("#1a2b4c"))
h2 = ParagraphStyle("h2c", parent=styles["Heading2"], fontSize=11.5, textColor=colors.HexColor("#1a2b4c"),
                     spaceBefore=10, spaceAfter=4)
meta_style = ParagraphStyle("meta", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#555555"))


def _header_footer(canvas, doc, doc_id, classification):
    canvas.saveState()
    canvas.setFillColor(colors.HexColor("#1a2b4c"))
    canvas.rect(0, letter[1] - 0.55 * inch, letter[0], 0.55 * inch, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(0.6 * inch, letter[1] - 0.37 * inch, "SETTLEMENT OPERATIONS \u2014 PAYMENTS INFRASTRUCTURE GROUP")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(letter[0] - 0.6 * inch, letter[1] - 0.37 * inch, doc_id)
    canvas.setFillColor(colors.HexColor("#888888"))
    canvas.setFont("Helvetica", 7.5)
    canvas.drawCentredString(letter[0] / 2, 0.4 * inch,
                              f"{classification}  \u2014  Internal Use Only  \u2014  Page {doc.page}")
    canvas.restoreState()


def build(filename, doc_id, title, effective_date, classification, sections):
    doc = SimpleDocTemplate(
        str(OUT / filename), pagesize=letter,
        topMargin=0.9 * inch, bottomMargin=0.7 * inch,
        leftMargin=0.7 * inch, rightMargin=0.7 * inch,
    )
    story = [
        Paragraph(title, h1),
        Spacer(1, 4),
        Paragraph(f"Document ID: {doc_id} &nbsp;|&nbsp; Effective Date: {effective_date} "
                  f"&nbsp;|&nbsp; Classification: {classification}", meta_style),
        Spacer(1, 8),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a2b4c")),
        Spacer(1, 14),
    ]
    for heading, text in sections:
        story.append(Paragraph(heading, h2))
        story.append(Paragraph(text, body))
    doc.build(
        story,
        onFirstPage=lambda c, d: _header_footer(c, d, doc_id, classification),
        onLaterPages=lambda c, d: _header_footer(c, d, doc_id, classification),
    )
    print("Wrote", filename)


# --- Circular 1: Settlement SLA Policy (defines what "breach" even means) ---
build(
    "settlement_sla_policy.pdf",
    "SOP-SETL-014",
    "Settlement SLA Policy",
    "01-Jan-2026",
    "Internal \u2014 Operations",
    [
        ("1. Purpose",
         "This circular defines the expected settlement timeline (SLA) between transaction "
         "approval at the payment gateway and credit of funds to the merchant's linked bank "
         "account, and establishes escalation ownership when the SLA is breached."),
        ("2. Standard Settlement Window",
         "All approved transactions must settle to the merchant within T+1 business day of "
         "the transaction date, where T is the date of gateway approval. A transaction is "
         "considered SLA-breached if no settlement batch confirmation is received from the "
         "acquiring bank by 23:59 on T+1."),
        ("3. Severity Classification",
         "Breach severity is classified by exposure amount and merchant count: LOW (single "
         "merchant, under Rs 50,000), MEDIUM (up to 10 merchants or under Rs 5 lakh), HIGH "
         "(more than 10 merchants or over Rs 5 lakh, indicating a systemic batch-level failure "
         "rather than an isolated merchant issue)."),
        ("4. Escalation Ownership",
         "LOW severity breaches are auto-retried by the settlement engine without human "
         "involvement. MEDIUM and HIGH severity breaches must be escalated to the relevant "
         "acquiring bank's operations desk within one hour of detection, with a provisional "
         "merchant credit considered for HIGH severity cases pending resolution."),
    ],
)

# --- Circular 2: Bank_C Batch Retry Limitation (the actual root-cause grounding doc) ---
build(
    "bank_c_batch_retry_advisory.pdf",
    "ADV-BANKC-007",
    "Acquiring Bank Advisory: Bank_C Batch Reconciliation \u2014 Known Limitation",
    "15-Mar-2026",
    "Internal \u2014 Bank Operations",
    [
        ("1. Summary",
         "This advisory documents a known limitation in Bank_C's batch reconciliation "
         "pipeline. Unlike Bank_A, Bank_B, Bank_D, and Bank_E, Bank_C's current settlement "
         "processor (version 1) does not automatically retry a batch upload after a terminal-side "
         "timeout. All other partner banks in this network retry automatically up to three times "
         "before marking a batch as failed."),
        ("2. Interaction With Terminal Firmware v2.3",
         "Terminal firmware v2.3 has a known intermittent batch-upload timeout during the nightly "
         "settlement window, independent of which acquiring bank is involved. On banks with "
         "automatic retry, this timeout is transparent to the merchant and settlement completes "
         "on schedule. On Bank_C, because no automatic retry exists, a v2.3 timeout results in "
         "the batch being dropped entirely and marked MISSING rather than retried."),
        ("3. Affected Population",
         "Any merchant settling through Bank_C on a terminal running firmware v2.3 is at "
         "elevated risk of a missed settlement batch. This risk does not apply to Bank_C "
         "merchants on other firmware versions, nor to v2.3 merchants settling through other "
         "banks, since both conditions must hold simultaneously."),
        ("4. Remediation Status",
         "Bank_C has been notified of this limitation. A processor upgrade adding automatic "
         "retry logic is scheduled for a future release. Until deployed, any MISSING batch "
         "matching this profile (Bank_C plus firmware v2.3) should be treated as a known, "
         "recurring failure mode rather than a novel incident, and escalated directly to "
         "Bank_C operations with reference to this advisory."),
    ],
)

# --- Circular 3: Chargeback Risk & Provisional Credit Guidelines ---
build(
    "chargeback_and_provisional_credit_guidelines.pdf",
    "SOP-RISK-022",
    "Chargeback Risk and Provisional Credit Guidelines",
    "10-Feb-2026",
    "Internal \u2014 Risk & Compliance",
    [
        ("1. Purpose",
         "This circular guides the decision to issue a provisional merchant credit ahead of "
         "full settlement resolution, and how to assess chargeback risk arising from delayed "
         "settlement communication to merchants."),
        ("2. When Provisional Credit Applies",
         "Provisional credit may be issued when a HIGH severity settlement breach (as defined "
         "in the Settlement SLA Policy) has a known, previously documented root cause with a "
         "resolution history exceeding 80 percent successful recovery within 48 hours. This "
         "avoids withholding merchant funds for issues that are administrative rather than "
         "indicative of fraud or ledger discrepancy."),
        ("3. Chargeback Risk From Delayed Settlement",
         "Merchants who do not receive timely settlement communication are statistically more "
         "likely to raise support disputes that convert into chargeback-risk tickets, even when "
         "the underlying transaction was legitimate. Proactive merchant notification of a known, "
         "recurring failure mode measurably reduces this secondary risk."),
        ("4. Required Documentation",
         "Any incident report recommending provisional credit must reference the specific "
         "advisory or policy document establishing the root cause, the number of prior similar "
         "incidents, and their historical resolution time, to support audit review."),
    ],
)

print("\nAll circulars written to:", OUT.resolve())
