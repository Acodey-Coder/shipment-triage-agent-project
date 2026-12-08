"""Optional Week 3 provider — same triage path as LangGraph with local Llama 3.2."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "week2-langgraph"))

from shared.tools import (  # noqa: E402
    check_customs_calendar,
    get_carrier_scorecard,
    get_shipment_history,
)
from graph.carrier_agents import _llm_triage, _rule_based_triage  # noqa: E402


def call_api(prompt: str, options: dict | None = None, context: dict | None = None) -> dict[str, Any]:
    """promptfoo-compatible entry: prefer Llama triage, fall back to rules."""
    vars_ = (context or {}).get("vars") or {}
    raw = vars_.get("event_json") or prompt
    if isinstance(raw, str):
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end > start:
            event = json.loads(raw[start : end + 1])
        else:
            raise ValueError("No JSON event found in prompt")
    else:
        event = raw

    carrier = event["carrier"]
    history = get_shipment_history(event["shipment_id"])
    scorecard = get_carrier_scorecard(carrier)
    calendar = None
    if event.get("event_code") == "HE" and not history.get("error"):
        date = "2026-11-11"
        for s in reversed(history.get("scans", [])):
            if s.get("code") == "HE" and s.get("ts"):
                date = s["ts"][:10]
                break
        for country in (history.get("destination"), history.get("origin"), "US"):
            if not country:
                continue
            candidate = check_customs_calendar(str(country)[:2], date)
            if candidate.get("is_holiday") or candidate.get("known_delay_window"):
                calendar = candidate
                break
            if calendar is None:
                calendar = candidate

    result = _llm_triage(carrier, event, history, calendar, scorecard)
    if result is None:
        result = _rule_based_triage(carrier, event, history, calendar, scorecard)
        result["note"] = "ollama unavailable — rule-based fallback"

    tools = ["get_shipment_history", "get_carrier_scorecard"]
    if calendar is not None:
        tools = ["get_shipment_history", "check_customs_calendar", "get_carrier_scorecard"]
    result["_trajectory"] = {"tools": tools}
    return {"output": json.dumps(result)}
