"""Shared LangGraph state for multi-carrier exception triage."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict


class ExceptionEvent(TypedDict):
    shipment_id: str
    carrier: Literal["dhl", "maersk", "regional_ground"]
    event_code: str
    raw_payload: dict[str, Any]


class TriageState(TypedDict, total=False):
    event: ExceptionEvent
    # reducer: append carrier findings across nodes instead of overwrite
    carrier_findings: Annotated[list[dict[str, Any]], operator.add]
    triage_result: dict[str, Any] | None
    needs_human_approval: bool
    human_decision: Literal["approved", "rejected"] | None
    messages: Annotated[list[dict[str, Any]], operator.add]
