"""
Connects to all 3 MCP servers (settlement_data, knowledge_base, bank_ops)
via stdio and loads their tools as LangChain-compatible tools. This is the
real MCP protocol - each server runs as its own subprocess.
"""
import sys
from pathlib import Path
from langchain_mcp_adapters.client import MultiServerMCPClient

PROJECT_ROOT = Path(__file__).parent.parent
PYTHON = sys.executable

MCP_SERVERS = {
    "settlement_data": {
        "command": PYTHON,
        "args": [str(PROJECT_ROOT / "mcp_servers" / "settlement_data_server.py")],
        "transport": "stdio",
    },
    "knowledge_base": {
        "command": PYTHON,
        "args": [str(PROJECT_ROOT / "mcp_servers" / "knowledge_base_server.py")],
        "transport": "stdio",
    },
    "bank_ops": {
        "command": PYTHON,
        "args": [str(PROJECT_ROOT / "mcp_servers" / "bank_ops_server.py")],
        "transport": "stdio",
    },
}

_tools_cache = None


async def get_tools_by_name() -> dict:
    """Returns {tool_name: tool} for every tool across all 3 MCP servers."""
    global _tools_cache
    if _tools_cache is None:
        client = MultiServerMCPClient(MCP_SERVERS)
        tools = await client.get_tools()
        _tools_cache = {t.name: t for t in tools}
    return _tools_cache


if __name__ == "__main__":
    import asyncio

    async def _test():
        tools = await get_tools_by_name()
        print(f"Loaded {len(tools)} tools across all MCP servers:")
        for name in tools:
            print(f"  - {name}")

    asyncio.run(_test())
