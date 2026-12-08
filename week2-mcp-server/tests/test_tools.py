"""Unit tests for MCP tool handlers + auth — run without Inspector."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.auth import AuthError, validate_bearer
from server.tools import handle_tool


def test_get_shipment_history_ok():
    result = handle_tool("get_shipment_history", {"shipment_id": "SHP-DHL-1001"})
    assert result["carrier"] == "dhl"
    assert len(result["scans"]) >= 1


def test_shipment_not_found_structured():
    result = handle_tool("get_shipment_history", {"shipment_id": "SHP-MISSING"})
    assert result["error"]["code"] == "shipment_not_found"
    assert result["error"]["recoverable"] is True


def test_customs_calendar_holiday():
    result = handle_tool(
        "check_customs_calendar",
        {"country_code": "US", "date": "2026-11-11"},
    )
    assert result["is_holiday"] is True


def test_auth_requires_bearer():
    with pytest.raises(AuthError):
        validate_bearer(None)


def test_auth_iss_and_scope():
    ctx = validate_bearer("Bearer dev-token-shipment-read", ["shipment:read"])
    assert ctx.sub == "local-dev"
    with pytest.raises(AuthError):
        validate_bearer("Bearer readonly-no-exfil", ["calendar:read"])
