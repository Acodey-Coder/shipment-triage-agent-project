"""Structured, actionable MCP error objects — never raw stack traces to the model."""

from __future__ import annotations

from typing import Any


def structured_error(code: str, message: str, recoverable: bool = True, **extra: Any) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "recoverable": recoverable,
            **extra,
        }
    }
