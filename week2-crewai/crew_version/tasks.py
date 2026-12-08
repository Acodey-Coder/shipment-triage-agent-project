"""Tasks mirroring LangGraph routing + triage + approval steps."""

from __future__ import annotations

import json
from typing import Any


def build_tasks(agents: dict[str, Any], event: dict[str, Any]):
    from crewai import Task

    event_json = json.dumps(event)
    route_task = Task(
        description=(
            f"Given this exception event: {event_json}\n"
            "Identify the carrier and delegate triage to the matching specialist "
            "(DHL, Maersk, or Regional Ground). "
            "The specialist must call tools as needed and return JSON with: "
            "shipment_id, exception_type, is_false_positive, confidence, "
            "recommended_action, reasoning. "
            "If recommended_action is recommend_reroute, set needs_human_approval=true."
        ),
        expected_output="Structured triage JSON plus needs_human_approval boolean",
        agent=agents["manager"],
    )
    return [route_task]
