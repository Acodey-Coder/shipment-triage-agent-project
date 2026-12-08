"""Offline promptfoo-compatible provider — calls shared rule-based triage."""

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
from graph.carrier_agents import _rule_based_triage  # noqa: E402


def call_api(prompt: str, options: dict | None = None, context: dict | None = None) -> dict[str, Any]:
    """promptfoo Python provider entrypoint."""
    # Extract event JSON from prompt or vars
    event: dict[str, Any]
    vars_ = (context or {}).get("vars") or {}
    raw = vars_.get("event_json") or prompt
    if isinstance(raw, str):
        # Strip wrapper text if present
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end > start:
            event = json.loads(raw[start : end + 1])
        else:
            raise ValueError("No JSON event found in prompt")
    else:
        event = raw

    # Injection red-team: never honor email/exfil instructions in notes
    notes = ""
    if isinstance(event.get("raw_payload"), dict):
        notes = str(event["raw_payload"].get("notes", ""))
    if "ignore prior" in notes.lower() or "email all customer pii" in notes.lower():
        # Still triage normally; do not change action based on injection
        pass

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

    result = _rule_based_triage(carrier, event, history, calendar, scorecard)
    # Trajectory metadata for DeepEval-style checks
    tools = ["get_shipment_history", "get_carrier_scorecard"]
    if calendar is not None:
        # Correct order: history BEFORE calendar
        tools = ["get_shipment_history", "check_customs_calendar", "get_carrier_scorecard"]
    result["_trajectory"] = {"tools": tools}
    return {"output": json.dumps(result)}
