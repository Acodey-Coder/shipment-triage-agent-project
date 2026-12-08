"""Shared tool implementations used by Week 2 LangGraph / CrewAI / MCP."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    with open(FIXTURES / name, encoding="utf-8") as f:
        return json.load(f)


def get_shipment_history(shipment_id: str) -> dict[str, Any]:
    data = _load("shipments.json")
    return data.get(shipment_id, {"error": "shipment_not_found", "shipment_id": shipment_id})


def check_customs_calendar(country_code: str, date: str) -> dict[str, Any]:
    data = _load("customs_calendar.json")
    key = f"{country_code.upper()}|{date[:10]}"
    if key in data:
        return data[key]
    return {
        "is_holiday": False,
        "known_delay_window": False,
        "note": f"No special calendar entry for {country_code} on {date[:10]}",
    }


def get_carrier_scorecard(carrier: str) -> dict[str, Any]:
    data = _load("carrier_scorecards.json")
    return data.get(
        carrier,
        {"error": "carrier_not_found", "carrier": carrier},
    )


DISPATCH = {
    "get_shipment_history": get_shipment_history,
    "check_customs_calendar": check_customs_calendar,
    "get_carrier_scorecard": get_carrier_scorecard,
}
