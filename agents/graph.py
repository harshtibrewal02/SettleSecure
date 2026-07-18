"""
Assembles the 5 agent nodes into a LangGraph pipeline:
retrieval -> graph_reasoning -> financial_analysis -> action -> report

Usage:
    python3 agents/graph.py BATCH-18A
"""
import sys
import asyncio
from langgraph.graph import StateGraph, END

from state import CaseState
from nodes import retrieval_agent, graph_reasoning_agent, financial_analysis_agent, action_agent, report_agent
from langfuse_setup import get_langfuse_callbacks


def build_graph():
    graph = StateGraph(CaseState)

    graph.add_node("retrieval", retrieval_agent)
    graph.add_node("graph_reasoning", graph_reasoning_agent)
    graph.add_node("financial_analysis", financial_analysis_agent)
    graph.add_node("action", action_agent)
    graph.add_node("report", report_agent)

    graph.set_entry_point("retrieval")
    graph.add_edge("retrieval", "graph_reasoning")
    graph.add_edge("graph_reasoning", "financial_analysis")
    graph.add_edge("financial_analysis", "action")
    graph.add_edge("action", "report")
    graph.add_edge("report", END)

    return graph.compile()


async def investigate(batch_id: str) -> CaseState:
    app = build_graph()
    config = {"callbacks": get_langfuse_callbacks(), "metadata": {"batch_id": batch_id}}
    result = await app.ainvoke({"batch_id": batch_id}, config=config)
    return result


if __name__ == "__main__":
    batch_id = sys.argv[1] if len(sys.argv) > 1 else "BATCH-18A"
    print(f"Investigating {batch_id}...\n")
    final_state = asyncio.run(investigate(batch_id))

    print("=" * 60)
    print("ROOT CAUSE NARRATIVE")
    print("=" * 60)
    print(final_state["root_cause_narrative"])

    print("\n" + "=" * 60)
    print(f"SEVERITY: {final_state['severity']}  |  CONFIDENCE: {final_state['confidence_pct']}%")
    print(f"DECISION: {final_state['decision']}  |  ESCALATED TO HUMAN: {final_state['escalated_to_human']}")
    print("=" * 60)

    print("\n" + "=" * 60)
    print("FINAL REPORT")
    print("=" * 60)
    print(final_state["final_report"])