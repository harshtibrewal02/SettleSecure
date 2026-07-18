"""
MCP Server: knowledge_base
-----------------------------
Wraps the Qdrant-backed policy retrieval (rag_query.py) as an MCP tool.
The Report Agent calls this to ground its recommendations in an actual
internal circular, instead of just describing the pattern from memory.

Run standalone for testing:
    python3 mcp_servers/knowledge_base_server.py
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from rag_query import retrieve_policy  # noqa: E402

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("knowledge_base")


@mcp.tool()
def search_policy(query: str, top_k: int = 3) -> str:
    """
    Searches internal bank circulars and SOPs for policy relevant to a
    natural-language query (e.g. "why did settlement fail for Bank_C",
    "when should provisional credit be issued"). Returns the matching
    document ID, section heading, and full section text so the caller
    can cite it directly (e.g. "per ADV-BANKC-007, section 3").
    """
    results = retrieve_policy(query, top_k=top_k)
    return json.dumps({"query": query, "results": results})


if __name__ == "__main__":
    mcp.run()
