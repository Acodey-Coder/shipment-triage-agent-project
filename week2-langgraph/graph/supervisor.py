"""Deterministic carrier router — no LLM call for routing."""

from __future__ import annotations

from typing import Literal

from .state import TriageState

CarrierName = Literal["dhl", "maersk", "regional_ground"]


def route_to_carrier(state: TriageState) -> TriageState:
    """Pass-through node; actual branch selection uses select_carrier()."""
    carrier = state["event"]["carrier"]
    return {
        "messages": [
            {
                "role": "system",
                "content": f"Supervisor routed event to carrier specialist: {carrier}",
            }
        ]
    }


def select_carrier(state: TriageState) -> CarrierName:
    """Conditional-edge function: cheap, deterministic routing."""
    carrier = state["event"]["carrier"]
    if carrier not in ("dhl", "maersk", "regional_ground"):
        raise ValueError(f"Unknown carrier: {carrier}")
    return carrier  # type: ignore[return-value]
