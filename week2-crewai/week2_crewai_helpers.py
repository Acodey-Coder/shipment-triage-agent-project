"""Shared demos + offline triage so Crew/Flow run without API keys."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.tools import (  # noqa: E402
    check_customs_calendar,
    get_carrier_scorecard,
    get_shipment_history,
)

DEMOS = {
    "customs": {
        "shipment_id": "SHP-DHL-1001",
        "carrier": "dhl",
        "event_code": "HE",
        "raw_payload": {},
    },
    "cold_chain": {
        "shipment_id": "SHP-MAE-2002",
        "carrier": "maersk",
        "event_code": "IOT",
        "raw_payload": {},
    },
    "hos": {
        "shipment_id": "SHP-RG-3002",
        "carrier": "regional_ground",
        "event_code": "XL",
        "raw_payload": {},
    },
    "cascade": {
        "shipment_id": "SHP-DHL-CASCADE",
        "carrier": "dhl",
        "event_code": "XL",
        "raw_payload": {},
    },
    "reroute": {
        "shipment_id": "SHP-RG-3001",
        "carrier": "regional_ground",
        "event_code": "XL",
        "raw_payload": {"missed_scan": True},
    },
}


def offline_triage(event: dict[str, Any]) -> dict[str, Any]:
    """Reuse the same rule logic shape as LangGraph carrier agents."""
    # Import rule helper from langgraph package path
    sys.path.insert(0, str(ROOT / "week2-langgraph"))
    from graph.carrier_agents import _rule_based_triage  # type: ignore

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
    triage = _rule_based_triage(carrier, event, history, calendar, scorecard)
    triage["needs_human_approval"] = triage.get("recommended_action") == "recommend_reroute"
    triage["framework"] = "crewai_offline"
    return triage
