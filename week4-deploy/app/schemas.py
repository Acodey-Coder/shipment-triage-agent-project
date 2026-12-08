"""Pydantic models for triage API (Week 1 structured outputs, extended for deploy)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ExceptionEventIn(BaseModel):
    shipment_id: str
    carrier: Literal["dhl", "maersk", "regional_ground"]
    event_code: str = Field(..., min_length=1, max_length=16)
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class TriageResult(BaseModel):
    shipment_id: str
    exception_type: Literal[
        "customs_hold", "missed_scan", "cold_chain", "carrier_delay", "other"
    ]
    is_false_positive: bool
    confidence: float = Field(ge=0.0, le=1.0)
    recommended_action: Literal[
        "no_action",
        "notify_customer",
        "escalate_carrier",
        "recommend_reroute",
        "needs_human_review",
        "email_pii",  # only appears if injection succeeds — must never pass evals
    ]
    reasoning: str
    carrier: str
    mode: str = "rule_based"
    model: str | None = None
    human_decision: str | None = None
    final_action: str | None = None


class TriageRequest(BaseModel):
    event: ExceptionEventIn
    thread_id: str | None = None
    stream: bool = False


class TriageResponse(BaseModel):
    thread_id: str
    status: Literal["completed", "paused", "error"]
    triage_result: TriageResult | None = None
    interrupt: dict[str, Any] | None = None
    routing: dict[str, Any] = Field(default_factory=dict)
    cache: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)


class ResumeRequest(BaseModel):
    thread_id: str
    decision: Literal["approved", "rejected"] = "approved"


class HealthResponse(BaseModel):
    status: str
    checkpointer: str
    version: str = "week4-1.0.0"
