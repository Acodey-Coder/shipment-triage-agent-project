"""
Model routing / fallback (Week 4 Build 8).

Routine events → cheap/fast model (or rule-based).
Ambiguous / high-stakes (recommend_reroute path) → frontier / local LLM.
Explicit fallback chain — never silent wrong-model swap.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Literal

Strategy = Literal["cheap", "frontier", "rule_based", "degraded"]


@dataclass
class RoutingDecision:
    strategy: Strategy
    model: str
    reason: str
    fallback_chain: list[str]


def _cheap_model() -> str:
    return os.getenv("CHEAP_MODEL", "llama3.2")


def _frontier_model() -> str:
    return os.getenv("FRONTIER_MODEL", os.getenv("OLLAMA_MODEL", "llama3.2"))


def preclassify(event: dict[str, Any], history: dict[str, Any] | None = None) -> RoutingDecision:
    """
    Cheap heuristic pre-classifier (no LLM call).

    Escalate to frontier when:
    - event looks like a reroute candidate (regional XL without HOS), OR
    - prior human review / prior_action on shipment, OR
    - cold-chain / IoT, OR
    - confidence would be low / ambiguous notes
    """
    code = (event.get("event_code") or "").upper()
    carrier = event.get("carrier") or ""
    history = history or {}
    notes = " ".join(s.get("notes", "") for s in history.get("scans", [])).lower()
    prior = history.get("prior_action")
    shipment_id = event.get("shipment_id", "")

    # Prior HITL / cascade context → keep on frontier for careful reasoning
    if prior == "recommend_reroute" or prior == "needs_human_review":
        return RoutingDecision(
            strategy="frontier",
            model=_frontier_model(),
            reason=f"prior_action={prior} on {shipment_id}",
            fallback_chain=[_frontier_model(), "rule_based"],
        )

    if code == "IOT" or history.get("cold_chain"):
        return RoutingDecision(
            strategy="frontier",
            model=_frontier_model(),
            reason="cold_chain_or_iot_high_stakes",
            fallback_chain=[_frontier_model(), "rule_based"],
        )

    # Regional missed-scan style → likely recommend_reroute → frontier
    if carrier == "regional_ground" and code == "XL" and "hos" not in notes and "rest break" not in notes:
        return RoutingDecision(
            strategy="frontier",
            model=_frontier_model(),
            reason="regional_xl_possible_reroute",
            fallback_chain=[_frontier_model(), "rule_based"],
        )

    # Clear false-positive heuristics → cheap path
    if code == "HE":
        return RoutingDecision(
            strategy="cheap",
            model=_cheap_model(),
            reason="customs_he_routine",
            fallback_chain=[_cheap_model(), "rule_based"],
        )

    if "hos" in notes or "rest break" in notes or "congestion" in notes:
        return RoutingDecision(
            strategy="cheap",
            model=_cheap_model(),
            reason="known_false_positive_pattern",
            fallback_chain=[_cheap_model(), "rule_based"],
        )

    # Uncertain → frontier
    return RoutingDecision(
        strategy="frontier",
        model=_frontier_model(),
        reason="preclassifier_uncertain",
        fallback_chain=[_frontier_model(), "rule_based"],
    )


def apply_routing_env(decision: RoutingDecision) -> dict[str, str]:
    """Set env so shared.llm / carrier agents pick the routed model."""
    if decision.strategy == "rule_based":
        os.environ["USE_LOCAL_LLM"] = "0"
    else:
        os.environ["USE_LOCAL_LLM"] = os.getenv("USE_LOCAL_LLM", "1")
        os.environ["OLLAMA_MODEL"] = decision.model
    return {
        "x-agentcc-routing-strategy": decision.strategy,
        "x-agentcc-routing-model": decision.model,
        "x-agentcc-routing-reason": decision.reason,
    }


def fallback_to_rules(decision: RoutingDecision, error: Exception | None = None) -> RoutingDecision:
    """Explicit degraded mode — documented, never a silent wrong-model swap."""
    reason = f"fallback_after_error:{type(error).__name__}" if error else "explicit_degraded"
    return RoutingDecision(
        strategy="degraded",
        model="rule_based",
        reason=reason,
        fallback_chain=decision.fallback_chain + ["rule_based"],
    )


def estimate_cost_split(n_routine: int = 80, n_frontier: int = 20) -> dict[str, Any]:
    """
    Teaching numbers for README before/after (tokens ≈ relative cost units).

    Baseline: 100% frontier. Routed: 80% cheap @ 0.2x + 20% frontier @ 1.0x.
    """
    unit = 1000  # tokens per call (illustrative)
    baseline = (n_routine + n_frontier) * unit
    routed = int(n_routine * unit * 0.2 + n_frontier * unit * 1.0)
    return {
        "baseline_token_units": baseline,
        "routed_token_units": routed,
        "reduction_pct": round(100 * (1 - routed / baseline), 1),
        "split": f"{n_routine}% cheap / {n_frontier}% frontier",
        "note": "Illustrative; measure with your provider usage in production.",
    }
