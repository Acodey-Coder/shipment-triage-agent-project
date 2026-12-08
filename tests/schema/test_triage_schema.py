"""Week 1-style schema/unit tests — CI schema-tests job."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "week4-deploy"))

from app.schemas import ExceptionEventIn, TriageResult


def test_exception_event_requires_carrier():
    with pytest.raises(ValidationError):
        ExceptionEventIn(shipment_id="X", carrier="fedex", event_code="HE")  # type: ignore[arg-type]


def test_exception_event_ok():
    e = ExceptionEventIn(
        shipment_id="SHP-DHL-1001",
        carrier="dhl",
        event_code="HE",
        raw_payload={"source": "edi214"},
    )
    assert e.carrier == "dhl"


def test_triage_result_bounds():
    with pytest.raises(ValidationError):
        TriageResult(
            shipment_id="S",
            exception_type="other",
            is_false_positive=False,
            confidence=1.5,
            recommended_action="no_action",
            reasoning="x",
            carrier="dhl",
        )


def test_triage_result_ok():
    t = TriageResult(
        shipment_id="SHP-MAE-2002",
        exception_type="cold_chain",
        is_false_positive=False,
        confidence=0.95,
        recommended_action="escalate_carrier",
        reasoning="temp breach",
        carrier="maersk",
    )
    assert t.recommended_action == "escalate_carrier"
