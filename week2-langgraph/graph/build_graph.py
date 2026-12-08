"""Assemble the multi-carrier triage StateGraph with HITL interrupt."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .carrier_agents import dhl_agent, maersk_agent, regional_agent
from .state import TriageState
from .supervisor import route_to_carrier, select_carrier


def human_approval_node(state: TriageState) -> dict[str, Any]:
    """HITL gate: pause only when recommend_reroute is proposed."""
    triage = state.get("triage_result") or {}
    action = triage.get("recommended_action")
    if action != "recommend_reroute":
        return {"needs_human_approval": False, "human_decision": None}

    # Pause graph execution — resume later with Command(resume=...)
    decision = interrupt(
        {
            "message": "Reroute requires human approval",
            "triage_result": triage,
            "shipment_id": triage.get("shipment_id"),
        }
    )
    # decision is whatever was passed to Command(resume=...)
    if isinstance(decision, dict):
        choice = decision.get("decision", "rejected")
    else:
        choice = str(decision)

    return {
        "needs_human_approval": True,
        "human_decision": "approved" if choice == "approved" else "rejected",
        "triage_result": {
            **triage,
            "human_decision": choice,
            "final_action": (
                "recommend_reroute" if choice == "approved" else "needs_human_review"
            ),
        },
    }


def build_graph(checkpointer: Any):
    graph = StateGraph(TriageState)
    graph.add_node("route", route_to_carrier)
    graph.add_node("dhl", dhl_agent)
    graph.add_node("maersk", maersk_agent)
    graph.add_node("regional_ground", regional_agent)
    graph.add_node("human_approval", human_approval_node)

    graph.add_edge(START, "route")
    graph.add_conditional_edges(
        "route",
        select_carrier,
        {
            "dhl": "dhl",
            "maersk": "maersk",
            "regional_ground": "regional_ground",
        },
    )
    graph.add_edge("dhl", "human_approval")
    graph.add_edge("maersk", "human_approval")
    graph.add_edge("regional_ground", "human_approval")
    graph.add_edge("human_approval", END)

    return graph.compile(checkpointer=checkpointer)
