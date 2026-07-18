# Settlement Sentinel

**Agentic AI that autonomously investigates merchant payment settlement failures — the way a human ops analyst would.**

> An AI agent pipeline that detects a failed settlement batch, investigates *why* it failed by cross-referencing transaction data, a relationship graph, and internal policy documents, decides what to do about it, and either acts automatically or escalates to a human — with a full audit trail of every step.

🎥 **Demo video:** 

https://github.com/user-attachments/assets/e9b5e78a-3007-47d2-8dc4-6bc230e7c274

---

## Table of Contents

1. [Problem statement](#problem-statement)
2. [How this solves it](#how-this-solves-it)
3. [Architecture](#architecture)
4. [Tech stack & justification](#tech-stack--justification)
5. [Project structure](#project-structure)
6. [The data](#the-data)
7. [The five agents](#the-five-agents)
8. [MCP servers](#mcp-servers)
9. [API reference](#api-reference)
10. [Setup & installation](#setup--installation)
11. [Environment variables](#environment-variables)
12. [Dashboard walkthrough — all 5 scenarios](#dashboard-walkthrough--all-5-scenarios)
13. [Observability with Langfuse](#observability-with-langfuse)
14. [Notifications with Slack](#notifications-with-slack)
15. [Key design decisions](#key-design-decisions)
16. [Limitations & future work](#limitations--future-work)

---

## Problem statement

### The industry context

Payment gateways, POS providers, and issuing processors sit in the middle of every merchant transaction — money flows customer → gateway → acquiring bank → merchant, typically settling within a T+1 or T+2 window. At any meaningful scale, a fraction of these settlements fail: the customer's payment is approved, but the merchant's money doesn't arrive on schedule. The cause could be a missing settlement batch from the bank, a terminal firmware issue, a reconciliation mismatch, or a dozen other things — and the evidence for figuring out which one is scattered across the gateway's transaction logs, the bank's settlement files, the POS terminal's own logs, and the merchant's account history, none of which live in the same system.

This is not a rare edge case. It is one of the largest, most repetitive operational cost centers for any company running merchant-payments infrastructure — settlement reconciliation, exception handling, and the chargeback risk that builds up when a merchant isn't notified quickly enough all trace back to this same underlying workflow.

### Why it's still a manual problem

Most "AI for fintech" tooling in this space — and most portfolio projects that attempt it — focus on **fraud classification**: a model trained to output a fraud/not-fraud label from transaction features. That's a well-worn problem with public datasets and a clear evaluation metric, which is exactly why it doesn't reflect where the real operational cost actually sits.

Settlement investigation is a different kind of problem. It isn't "classify this transaction" — it's "figure out, across four disconnected systems, why this specific batch of money didn't move, whether this has happened before, what the internal policy says to do about it, and whether the confidence in that conclusion is high enough to act on without a human." Existing reconciliation tooling generally solves the *matching* problem (does this bank record correspond to this gateway transaction) — matching is necessary but is not the same problem as *explaining why a mismatch happened in the first place*. That gap — causal investigation, not record-matching — is what's still done manually today, and it's the gap this project targets.

### Why this is a good fit for agentic AI specifically

This problem has a shape that plays to an agent pipeline's actual strengths, rather than being agentic for its own sake:

- **The evidence is genuinely scattered** across systems with different data models (relational facts, a relationship network, unstructured policy text) — a single model or a single database query can't reason across all three.
- **The right response depends on both severity *and* historical confidence**, which are independent variables — a large incident isn't automatically a well-understood one, and a small incident with no precedent still deserves caution. That's a multi-step reasoning problem, not a lookup.
- **The output needs to be auditable**, not just accurate — a root-cause explanation that can't cite *which* policy document or *which* historical incidents it's based on isn't usable in a real ops or compliance context.

---

## How this solves it

**Settlement Sentinel** is a five-agent investigation pipeline that mirrors how a human analyst would actually work a case, rather than a single model producing a single prediction:

1. **Retrieve** the failing batch's exact facts (who's affected, how much money, which bank).
2. **Reason over a relationship graph** to find what the affected merchants share in common that unaffected ones don't — this is the step that turns "these 37 merchants happened to fail" into a provable, specific cause, using control-group merchants in the data that share two of three risk attributes but still settled fine.
3. **Retrieve and cite actual internal policy** relevant to that specific failure pattern, so the explanation is grounded in a real document, not just plausible-sounding text.
4. **Calculate — not guess — a confidence score**, defined as the real historical resolution rate of similar past incidents, so "83% confidence" means something auditable rather than a black-box number.
5. **Decide the action** using the same severity and confidence thresholds defined in the actual policy documents — auto-resolve when confidence clears the threshold, escalate to a human when it doesn't, regardless of how convincing the narrative sounds.

Every step produces a permanent, inspectable record: which tools were called, what the LLM was given, what it concluded, and why the final decision was made — viewable end-to-end in Langfuse, and summarized in a dashboard built for the people who'd actually use this (ops analysts reviewing escalations, not just an engineer testing an API).

The specific scenario implemented — merchant settlement batch failures — is deliberately **general to the payments industry**, not built around any single company's product, while still being concrete and fully working end to end: real (synthetic) data, real databases, real MCP tool servers, a real multi-agent pipeline, and a real dashboard, not a slide deck describing what it would do.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  SYNTHETIC OPERATIONAL DATA                                       │
│  CSV/JSON (merchants, transactions, settlements, past incidents)  │
│  + 3 PDF bank policy circulars                                    │
└──────────────────────────────┬──────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
        ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
        │  PostgreSQL   │ │    Neo4j      │ │   Qdrant      │
        │  exact facts  │ │ relationships │ │ policy vectors│
        └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
               │                │                │
               ▼                ▼                ▼
        ┌─────────────────────────────────────────────────┐
        │              MCP TOOL SERVERS                     │
        │  settlement_data  │  knowledge_base  │  bank_ops  │
        └──────────────────────┬──────────────────────────┘
                                │  tool calls (real MCP protocol)
                                ▼
        ┌─────────────────────────────────────────────────┐
        │        LANGGRAPH MULTI-AGENT PIPELINE              │
        │                                                     │
        │  Retrieval → Graph Reasoning → Financial Analysis   │
        │       → Action → Report                             │
        │                                                     │
        │  LLM reasoning: Groq (Llama 3.3 70B)                │
        └──────────────────────┬──────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
            ┌──────────────┐        ┌──────────────┐
            │   FastAPI     │        │   Langfuse    │
            │  + SSE stream │◄ - - - │  full tracing │
            └──────┬───────┘        └──────────────┘
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
┌──────────────┐        ┌──────────────┐
│ React          │        │    Slack      │
│ Dashboard      │        │ notifications │
└──────────────┘        └──────────────┘

    All infrastructure containerized via Docker Compose.
    100% free-tier stack — no paid APIs anywhere.
```

**Why three separate databases instead of one?** Each stores a fundamentally different *shape* of data, and using the right tool for each avoids forcing awkward queries onto the wrong engine:

- **Postgres** holds exact transactional facts. When the Financial Analysis Agent needs `SUM(amount) WHERE batch_id = X`, that's a SQL aggregation problem — Postgres is the right tool.
- **Neo4j** holds *relationships*. The Graph Reasoning Agent's core question — "what do these 37 failing merchants share that the settled ones don't?" — is a graph traversal problem, not an aggregation problem. Modeling merchants, banks, terminals, and firmware as a graph makes that pattern discoverable with a single Cypher query instead of a pile of nested SQL joins.
- **Qdrant** holds vector embeddings of policy PDFs. Root-cause explanations need to *cite* the actual internal advisory that documents a known failure mode — that's semantic retrieval, which is what a vector database is for.

---

## Tech stack & justification

| Layer | Technology | Why this, and why free |
|---|---|---|
| LLM inference | **Groq** (Llama 3.3 70B) | Free tier, extremely fast inference (matters for a live-streaming demo where you're watching agents "think" in real time) |
| Embeddings | **sentence-transformers** (`all-MiniLM-L6-v2`) | Runs fully locally, zero API cost, no rate limits, no data leaves your machine |
| Structured data | **PostgreSQL** | Industry-standard, exact aggregation queries, free via Docker |
| Graph data | **Neo4j** (Community Edition) | Purpose-built for relationship/pattern queries; free, self-hosted |
| Vector store | **Qdrant** | Free, self-hosted, simple REST API, no vendor lock-in |
| Agent orchestration | **LangGraph** | Explicit state-graph model rather than a hidden agent loop — makes the pipeline's control flow inspectable and testable, which matters for a system whose whole selling point is auditability |
| Tool protocol | **MCP (Model Context Protocol)** | Rather than hardcoding Python function calls as "tools," exposing them as real MCP servers demonstrates the actual protocol-level pattern the industry is converging on for agent-tool communication |
| Backend API | **FastAPI** + Server-Sent Events | SSE gives real-time streaming of agent progress to the dashboard without the complexity of WebSockets, for a fundamentally one-directional (server → client) data flow |
| Frontend | **React** + Vite | Live dashboard with an actual SSE consumer, not a static mockup |
| Notifications | **Slack** (free Incoming Webhooks) | Free on any workspace tier, and reads as realistic enterprise tooling for a "bank ops escalation" |
| Observability | **Langfuse** (Cloud free tier) | Full trace tree of every agent, tool call, and LLM generation — the audit-trail layer that makes "the AI decided X" a verifiable claim, not a black box |
| Infrastructure | **Docker Compose** | One command spins up Postgres, Neo4j, and Qdrant identically on any machine |

**Deliberate constraint:** every single component above has a genuinely free tier or is fully self-hostable. No step in this project requires a credit card.

---

## Project structure

```
settlement-sentinel/
├── data/                          # generated data (see below)
│   └── bank_circulars/            # 3 policy PDFs — the RAG corpus
├── data_generation/
│   ├── build_data.py              # deterministic CSV/JSON generator
│   └── build_circulars.py         # generates the policy PDFs
├── backend/
│   ├── postgres_schema.sql
│   ├── incident_schema.sql
│   ├── load_postgres.py
│   ├── load_neo4j.py
│   ├── embed_and_store.py         # PDF → chunks → embeddings → Qdrant
│   ├── extract_chunks.py
│   ├── rag_query.py
│   ├── incident_store.py          # investigation history persistence
│   ├── api_main.py                # FastAPI app, SSE streaming
│   ├── reset_dashboard.py
│   └── requirements.txt
├── mcp_servers/
│   ├── settlement_data_server.py  # wraps Postgres + Neo4j
│   ├── knowledge_base_server.py   # wraps Qdrant/RAG
│   └── bank_ops_server.py         # Slack-integrated action tools
├── agents/
│   ├── state.py                   # the Case state definition
│   ├── mcp_tools.py                # MCP client, loads tools from all 3 servers
│   ├── nodes.py                    # the 5 agent implementations
│   ├── graph.py                    # LangGraph pipeline assembly
│   └── langfuse_setup.py
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       └── components/
│           ├── AgentTrace.jsx      # live SSE-driven investigation view
│           ├── IncidentTable.jsx
│           ├── IncidentDetail.jsx
│           └── KpiStrip.jsx
├── docker-compose.yml
└── .env
```

---

## The data

All data is **synthetic and deterministic** — every value was chosen deliberately, not randomly generated, so the "correct answer" for every investigation is known in advance and independently verifiable.

### Source files

| File | Contents | Loaded into |
|---|---|---|
| `merchants.csv` | 74 merchants — id, region, settlement bank, terminal, firmware version, GTV | Postgres + Neo4j |
| `transactions.csv` | 148 approved gateway transactions | Postgres |
| `settlements.csv` | 10 settlement batches — which ones are `MISSING` vs `SETTLED` | Postgres + Neo4j |
| `past_incidents.csv` | 20 historical incidents with resolution outcomes | Postgres + Neo4j |
| `pos_terminal_logs.json` | Firmware timeout events (the actual technical clue) | reference data |
| `bank_circulars/*.pdf` | 3 internal policy documents | Qdrant (chunked + embedded) |

### The core failure story (`BATCH-18A`)

The flagship scenario is engineered like a real root-cause investigation, with **control groups that isolate each variable**:

- **37 merchants** on **Bank_C + firmware v2.3 + South region** all fail to settle.
- Three deliberate control merchants prove *why*: one shares bank+firmware but is in a different region (settles fine), one shares bank+region but different firmware (settles fine), one shares firmware+region but a different bank (settles fine). Only the exact combination fails — which is what lets the Graph Reasoning Agent *prove* causation, not just notice a coincidence.
- The underlying technical cause — firmware v2.3 has a batch-upload timeout bug, but only Bank_C lacks automatic retry logic — is documented in `ADV-BANKC-007`, one of the three policy PDFs, which the agent retrieves and cites by name.
- 6 of the 20 historical incidents match this exact pattern, giving a genuine, calculable historical resolution rate rather than an invented confidence score.

### All 5 test scenarios

| Batch | Merchants | Bank/Firmware/Region | Severity | Confidence | Outcome |
|---|---|---|---|---|---|
| `BATCH-18A` | 37 | Bank_C / v2.3 / South | HIGH | 83% | Auto-escalate to bank |
| `BATCH-25C` | 5 | Bank_D / v3.0 / East (**zero historical precedent**) | MEDIUM | 50% | **Escalates to human** |
| `BATCH-31D` | 1 | Bank_B / v3.0 / North (small exposure) | LOW | — | Auto-retry |
| `BATCH-40E` | 12 | Bank_A / v2.4 / South (1 of 2 past incidents unresolved) | HIGH | 50% | **Escalates to human** |
| `BATCH-52F` | 6 | Bank_E / v2.1 / West (all 3 past incidents resolved) | MEDIUM | 100% | Confidently auto-escalated |

These five were deliberately designed to exercise every branch of the Action Agent's decision logic — not just "it works," but "it works correctly across every severity/confidence combination."

---

## The five agents

Each agent is a node in a LangGraph `StateGraph`. **Design principle:** *which* tool each agent calls is deterministic (hardcoded), but *what the LLM reasons about* with the results is genuinely AI-driven. A fully autonomous "the LLM decides which tool to call" design was considered and rejected — it's less reliable for a demo and, more importantly, this deterministic-tool / LLM-reasoning split is how most production agent systems are actually architected.

1. **Retrieval Agent** — calls `get_batch_details` (Postgres). Pulls the failing batch's bank, status, exposure, and affected merchant count. No LLM call — this is pure data-fetching.

2. **Graph Reasoning Agent** — calls `find_shared_attributes` (Neo4j graph traversal) to find the dominant shared cluster, `get_past_incidents` (Postgres) to check historical precedent, and `search_policy` (Qdrant RAG) to retrieve relevant internal circulars. The LLM then writes a root-cause narrative grounded in all three, citing policy documents by ID.

3. **Financial Analysis Agent** — pure computation, no LLM call. Severity (LOW/MEDIUM/HIGH) is calculated directly from thresholds defined in the actual SLA policy PDF. Confidence is literally the historical resolution rate of matching past incidents — not a black-box number, a calculated, explainable one.

4. **Action Agent** — rule-based decision using the 80% confidence threshold from the actual risk policy PDF: below 80% confidence routes to human review (`open_investigation_ticket`) regardless of how "sure" the narrative sounds; LOW severity always auto-retries; everything else auto-escalates to the bank via a real Slack message.

5. **Report Agent** — synthesizes the final auditor-style report. **Deliberately restricted:** the LLM only generates the qualitative text (root-cause summary, next steps) — every number in the final report (exposure, confidence, severity) is inserted via direct Python string formatting from already-computed state, never retyped by the LLM. This was a fix for a real bug caught during testing (see [Key Design Decisions](#key-design-decisions)).

---

## MCP servers

Tools are exposed via real [Model Context Protocol](https://modelcontextprotocol.io) servers rather than plain Python functions, using the `mcp` Python SDK and `langchain-mcp-adapters` to connect LangGraph to them over stdio.

| Server | Wraps | Tools |
|---|---|---|
| `settlement_data_server.py` | Postgres + Neo4j | `get_batch_details`, `get_merchant_profile`, `find_shared_attributes`, `get_past_incidents` |
| `knowledge_base_server.py` | Qdrant | `search_policy` |
| `bank_ops_server.py` | Slack webhook | `escalate_to_bank`, `notify_merchant`, `auto_retry_settlement`, `open_investigation_ticket` |

---

## API reference

| Endpoint | Method | Purpose |
|---|---|---|
| `/incidents/stream?batch_id=X` | GET (SSE) | Runs a live investigation, streaming each agent's output as it completes |
| `/incidents` | GET | List investigation history (filterable by `escalated_to_human`, `reviewed`, `batch_id`) |
| `/incidents/{id}` | GET | Full record for one investigation |
| `/incidents/{id}/override` | POST | Human approve/reject for an escalated case |
| `/health` | GET | Liveness check |

Interactive docs available at `/docs` once the API is running.

---

## Setup & installation

### Prerequisites
- Docker Desktop
- Python 3.12+
- Node.js 18+
- A free [Groq](https://console.groq.com) API key
- A free [Langfuse Cloud](https://cloud.langfuse.com) account (optional — pipeline runs fine without it)
- A Slack workspace with an Incoming Webhook (optional — falls back to logging only)

### 1. Environment
```bash
cp env.template .env
# edit .env: add GROQ_API_KEY, SLACK_WEBHOOK_URL, LANGFUSE_PUBLIC_KEY/SECRET_KEY
```

### 2. Infrastructure
```bash
docker-compose up -d
```

### 3. Python environment
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
```

### 4. Generate data
```bash
python3 data_generation/build_data.py
python3 data_generation/build_circulars.py
```

### 5. Load data
```bash
python3 backend/load_postgres.py
python3 backend/load_neo4j.py
python3 backend/embed_and_store.py
```

### 6. Run the backend
```bash
cd backend
uvicorn api_main:app --reload --port 8000
```

### 7. Run the frontend
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### Resetting for a clean demo
```bash
python3 backend/reset_dashboard.py
```
Clears investigation history only — source data (merchants, transactions, etc.) is untouched, so all 5 scenarios remain re-runnable with identical results.

---

## Environment variables

| Variable | Purpose | Required? |
|---|---|---|
| `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, `PG_PASSWORD` | Postgres connection | Yes (defaults match `docker-compose.yml`) |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | Neo4j connection | Yes |
| `QDRANT_HOST`, `QDRANT_PORT` | Qdrant connection | Yes |
| `GROQ_API_KEY` | LLM inference | Yes — pipeline cannot reason without it |
| `SLACK_WEBHOOK_URL` | Real notifications | No — logs instead of posting if unset |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Tracing | No — tracing silently disables if unset |

---

## Dashboard walkthrough — all 5 scenarios

**Live Investigation tab:** enter a batch ID, click Investigate, and watch a live vertical trace as each of the 5 agents fires in real time over Server-Sent Events — not a progress bar, the actual output of each agent as it completes.

- **`BATCH-18A`** — the flagship case. High severity, 83% confidence, auto-escalates. Watch for the root-cause narrative citing `ADV-BANKC-007` by name, and check Slack for the real message that lands.
- **`BATCH-52F`** — medium severity but 100% historical resolution rate. Confidently auto-escalated — contrast this confidence level with `BATCH-18A`'s 83%.
- **`BATCH-31D`** — single merchant, small exposure. The only scenario that triggers auto-retry instead of escalation — a genuinely different action path.
- **`BATCH-40E`** — high severity (12 merchants) but only 50% historical resolution. **Escalates to human** — proves severity and confidence are independent axes; a big incident isn't automatically a confident one.
- **`BATCH-25C`** — a genuinely novel failure combination with zero historical precedent and no matching policy document. **Escalates to human** via a different route than `BATCH-40E` (novelty rather than a poor track record). This is the best scenario for showing the LLM reasoning honestly with minimal grounding.

**Escalated to Human tab:** both `BATCH-25C` and `BATCH-40E` land here until reviewed. Click into either for the full report and an Approve/Reject panel with an optional reviewer note.

**Reports Archive tab:** every investigation, filterable, click any row for the full report in a detail drawer.

**KPI strip:** total investigations, total exposure, auto-resolved %, count needing human review, average confidence — computed live from investigation history.

**Duplicate detection:** re-investigating a batch that already has a prior investigation surfaces a warning listing every prior run (timestamp, severity, decision) before proceeding — not a silent block, a real "are you sure" with full context.

---

## Observability with Langfuse

Every investigation produces one full trace: a parent span for the whole pipeline run, nested child spans for each of the 5 agents, and within those, spans for every individual MCP tool call and every Groq LLM generation — complete with the exact prompt, response, latency, and token usage. This is what turns "the AI decided X" into a claim you can actually click through and verify, rather than trusting a black box.

---

## Notifications with Slack

The Action Agent's escalation decisions post real, formatted messages (via Slack's Block Kit) to a live channel — not a simulated log line. This is deliberately using a free Incoming Webhook rather than a paid notification service, and reads as realistic enterprise tooling for a bank-ops escalation workflow.

---

## Key design decisions

A few choices worth calling out explicitly, since they came from real debugging during development, not just upfront planning:

- **Deterministic tool calls, LLM-driven reasoning.** Considered a fully autonomous ReAct-style agent where the LLM picks which tool to call at each step. Rejected it — less reliable for a demo, and arguably less representative of how production agent systems are actually built.
- **Numbers are templated, never re-generated by the LLM.** Early testing surfaced a real bug: the Report Agent's LLM call re-stated a confidence score that had already been computed exactly (83%) and hallucinated a different number (90%) when asked to write the full report in one pass. Fixed by restricting the LLM to only the qualitative text and inserting every number via direct Python string formatting. General principle: never let an LLM retype a number you've already computed.
- **Confidence = historical resolution rate, not an invented score.** Every confidence percentage traces back to a real, auditable calculation (resolved incidents ÷ matching incidents), not something the model asserts.
- **Control-group data design.** The core failure scenario includes merchants that share exactly two of three risk attributes but still settle fine — this is what lets the Graph Reasoning Agent's conclusion be *provable* rather than a coincidence dressed up as causation.
- **Warn on duplicates, don't block them.** In a real ops system, re-investigating the same batch can be legitimate (status changes over time). The dashboard surfaces prior investigations as context rather than silently preventing a re-run.

---

## Limitations & future work

- All data is synthetic — this demonstrates the investigation *pattern*, not a production system trained on real transaction data.
- The Action Agent's severity/confidence thresholds are hardcoded from the policy documents' stated values; a production version would likely make these configurable.
- No authentication/authorization layer — this is a portfolio demo, not a deployable multi-tenant system.
- Human review actions (approve/reject) don't currently trigger any downstream automation (e.g., an approved escalation doesn't re-call `escalate_to_bank`) — a natural next step.
