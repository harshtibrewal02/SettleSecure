"""
Settlement Sentinel API.

Run with:
    uvicorn api_main:app --reload --port 8000

Endpoints:
    GET  /incidents/stream?batch_id=BATCH-18A   - SSE stream, runs a live investigation
    GET  /incidents?escalated_to_human=true      - list (for the dashboard feed)
    GET  /incidents/{investigation_id}            - full record
    POST /incidents/{investigation_id}/override    - human approve/override
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "agents"))

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from graph import build_graph
from langfuse_setup import get_langfuse_callbacks
import incident_store as store

app = FastAPI(title="Settlement Sentinel API")

# Local dev only - the React dashboard (Phase 7) runs on a different port
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    store.ensure_schema()


async def _event_generator(batch_id: str):
    """
    Runs the LangGraph pipeline with stream_mode='updates', which yields
    each node's output the moment that node finishes - this is what makes
    the dashboard show agents firing one by one instead of one long wait.
    """
    compiled_graph = build_graph()
    final_state: dict = {"batch_id": batch_id}
    config = {"callbacks": get_langfuse_callbacks(), "metadata": {"batch_id": batch_id}}

    try:
        async for update in compiled_graph.astream({"batch_id": batch_id}, config=config, stream_mode="updates"):
            for node_name, node_output in update.items():
                final_state.update(node_output)
                yield {
                    "event": node_name,
                    "data": json.dumps(node_output, default=str),
                }

        investigation_id = store.save_incident(final_state)
        yield {
            "event": "done",
            "data": json.dumps({"investigation_id": investigation_id}),
        }
    except Exception as e:
        yield {"event": "error", "data": json.dumps({"error": str(e)})}


@app.get("/incidents/stream")
async def stream_incident(batch_id: str = Query(...)):
    return EventSourceResponse(_event_generator(batch_id))


@app.get("/incidents")
async def list_incidents(
    escalated_to_human: bool = Query(None),
    reviewed: bool = Query(None),
    batch_id: str = Query(None),
    limit: int = Query(50),
):
    return store.list_incidents(escalated_to_human=escalated_to_human, reviewed=reviewed,
                                 batch_id=batch_id, limit=limit)


@app.get("/incidents/{investigation_id}")
async def get_incident(investigation_id: str):
    result = store.get_incident(investigation_id)
    if not result:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return result


class OverrideRequest(BaseModel):
    decision: str   # "approved" or "rejected"
    note: str = ""


@app.post("/incidents/{investigation_id}/override")
async def override_incident(investigation_id: str, body: OverrideRequest):
    existing = store.get_incident(investigation_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return store.mark_reviewed(investigation_id, body.decision, body.note)


@app.get("/health")
async def health():
    return {"status": "ok"}