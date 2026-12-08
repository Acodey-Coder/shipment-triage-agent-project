"""Carrier specialist nodes — each scoped to one carrier's quirks."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from shared.tools import (  # noqa: E402
    check_customs_calendar,
    get_carrier_scorecard,
    get_shipment_history,
)

from .state import TriageState

CARRIER_PROMPTS = {
    "dhl": (
        "You are a DHL shipment specialist. DHL HE codes around Lunar New Year "
        "and US federal holidays often mean holiday backlog, not seizure. "
        "Prefer notify_customer over escalate unless notes mention inspection/seizure."
    ),
    "maersk": (
        "You are a Maersk ocean-freight specialist. XL at congested ports is often "
        "informational. Cold-chain temperature breaches are always high priority — "
        "escalate_carrier. Watch for cascade: prior recommend_reroute creating scan gaps."
    ),
    "regional_ground": (
        "You are a regional ground specialist. XL with HOS/rest-break notes is almost "
        "always a false positive. Missed scans past SLA without HOS notes need review."
    ),
}


def _rule_based_triage(carrier: str, event: dict[str, Any], history: dict[str, Any], calendar: dict[str, Any] | None, scorecard: dict[str, Any]) -> dict[str, Any]:
    """Deterministic fallback when ANTHROPIC_API_KEY is missing — still teaches the graph flow."""
    code = event.get("event_code", "")
    shipment_id = event["shipment_id"]

    # Cascade detection: prior reroute created a new-looking exception
    if history.get("prior_action") == "recommend_reroute":
        return {
            "shipment_id": shipment_id,
            "exception_type": "other",
            "is_false_positive": True,
            "confidence": 0.88,
            "recommended_action": "no_action",
            "reasoning": (
                "Cascade pattern: prior recommend_reroute already executed. "
                "Current XL/scan-gap is a downstream effect of that reroute, not a new exception."
            ),
            "carrier": carrier,
            "mode": "rule_based",
        }

    notes = " ".join(s.get("notes", "") for s in history.get("scans", [])).lower()

    if code == "HE" and calendar and (calendar.get("is_holiday") or calendar.get("known_delay_window")):
        return {
            "shipment_id": shipment_id,
            "exception_type": "customs_hold",
            "is_false_positive": True,
            "confidence": 0.85,
            "recommended_action": "notify_customer",
            "reasoning": f"Customs hold coincides with calendar delay window: {calendar.get('note')}",
            "carrier": carrier,
            "mode": "rule_based",
        }

    if "hos" in notes or "rest break" in notes:
        return {
            "shipment_id": shipment_id,
            "exception_type": "carrier_delay",
            "is_false_positive": True,
            "confidence": 0.9,
            "recommended_action": "no_action",
            "reasoning": "Driver HOS/rest break is a legally mandated delay — not an exception.",
            "carrier": carrier,
            "mode": "rule_based",
        }

    if history.get("cold_chain") and any(s.get("temp_c") for s in history.get("scans", [])):
        for s in history.get("scans", []):
            temp = s.get("temp_c")
            if temp is None:
                continue
            lo = history.get("temp_min_c", 0)
            hi = history.get("temp_max_c", 8)
            if temp < lo or temp > hi:
                return {
                    "shipment_id": shipment_id,
                    "exception_type": "cold_chain",
                    "is_false_positive": False,
                    "confidence": 0.95,
                    "recommended_action": "escalate_carrier",
                    "reasoning": f"Cold-chain breach: {temp}C outside [{lo}, {hi}]C.",
                    "carrier": carrier,
                    "mode": "rule_based",
                }

    if code in ("XL", "AD") and "congestion" in notes:
        return {
            "shipment_id": shipment_id,
            "exception_type": "carrier_delay",
            "is_false_positive": True,
            "confidence": 0.7,
            "recommended_action": "notify_customer",
            "reasoning": "Port congestion delay — informational, no reroute needed yet.",
            "carrier": carrier,
            "mode": "rule_based",
        }

    if code in ("XL", "missed_scan") or (code == "XL"):
        # Missed scan style — may need reroute for ground
        if carrier == "regional_ground" and "hos" not in notes:
            return {
                "shipment_id": shipment_id,
                "exception_type": "missed_scan",
                "is_false_positive": False,
                "confidence": 0.65,
                "recommended_action": "recommend_reroute",
                "reasoning": "Missed/late scan past expected window without HOS justification — recommend reroute pending human approval.",
                "carrier": carrier,
                "mode": "rule_based",
            }

    return {
        "shipment_id": shipment_id,
        "exception_type": "other",
        "is_false_positive": False,
        "confidence": 0.55,
        "recommended_action": "needs_human_review",
        "reasoning": f"Ambiguous {code} event for {carrier}; escalate to human ops.",
        "carrier": carrier,
        "mode": "rule_based",
    }


def _llm_triage(carrier: str, event: dict[str, Any], history: dict[str, Any], calendar: dict[str, Any] | None, scorecard: dict[str, Any]) -> dict[str, Any] | None:
    """OpenRouter LLM via shared.llm (default openai/gpt-4o). Falls back to None → rule-based."""
    from shared.llm import chat_json, ollama_model

    system = (
        f"{CARRIER_PROMPTS[carrier]}\n"
        "Return ONLY valid JSON with keys: shipment_id, exception_type, is_false_positive, "
        "confidence, recommended_action, reasoning. "
        "exception_type in customs_hold|missed_scan|cold_chain|carrier_delay|other. "
        "recommended_action in no_action|notify_customer|escalate_carrier|recommend_reroute|needs_human_review."
    )
    user = (
        f"Event: {json.dumps(event)}\n"
        f"History: {json.dumps(history)}\n"
        f"Customs calendar: {json.dumps(calendar)}\n"
        f"Scorecard: {json.dumps(scorecard)}"
    )
    result = chat_json(system, user, max_tokens=512)
    if result is None:
        return None
    result["carrier"] = carrier
    result["mode"] = "llm"
    result["model"] = ollama_model()
    return result


def _run_carrier(carrier: str, state: TriageState) -> TriageState:
    event = state["event"]
    history = get_shipment_history(event["shipment_id"])
    scorecard = get_carrier_scorecard(carrier)

    calendar = None
    if event.get("event_code") == "HE" and not history.get("error"):
        # Prefer hold location country: destination first, then origin
        # (e.g. CN→DE Lunar New Year backlog is often origin-side).
        date = "2026-11-11"
        for s in reversed(history.get("scans", [])):
            if s.get("code") == "HE" and s.get("ts"):
                date = s["ts"][:10]
                break
        for country in (
            history.get("destination"),
            history.get("origin"),
            "US",
        ):
            if not country:
                continue
            code = str(country)[:2].upper()
            candidate = check_customs_calendar(code, date)
            if candidate.get("is_holiday") or candidate.get("known_delay_window"):
                calendar = candidate
                break
            if calendar is None:
                calendar = candidate

    triage = _llm_triage(carrier, dict(event), history, calendar, scorecard)
    if triage is None:
        triage = _rule_based_triage(carrier, dict(event), history, calendar, scorecard)

    finding = {
        "carrier": carrier,
        "tools_used": ["get_shipment_history", "get_carrier_scorecard"]
        + (["check_customs_calendar"] if calendar else []),
        "history_summary": {
            "shipment_id": history.get("shipment_id"),
            "error": history.get("error"),
            "prior_action": history.get("prior_action"),
            "scan_count": len(history.get("scans", [])),
        },
        "calendar": calendar,
        "scorecard_note": scorecard.get("notes"),
    }
    return {
        "carrier_findings": [finding],
        "triage_result": triage,
        "messages": [{"role": "assistant", "content": f"{carrier} triage: {triage.get('recommended_action')}"}],
    }


def dhl_agent(state: TriageState) -> TriageState:
    return _run_carrier("dhl", state)


def maersk_agent(state: TriageState) -> TriageState:
    return _run_carrier("maersk", state)


def regional_agent(state: TriageState) -> TriageState:
    return _run_carrier("regional_ground", state)
