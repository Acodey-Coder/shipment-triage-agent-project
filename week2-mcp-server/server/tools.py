"""MCP tool schemas (JSON Schema 2020-12 style with $defs) + handlers."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from shared.tools import (  # noqa: E402
    check_customs_calendar,
    get_shipment_history,
)

# Shared $defs for schema reuse across tools
SCHEMA_DEFS = {
    "ShipmentID": {
        "type": "string",
        "pattern": "^SHP-[A-Z0-9-]+$",
        "description": "Canonical shipment identifier",
    },
    "CountryCode": {
        "type": "string",
        "minLength": 2,
        "maxLength": 2,
        "description": "ISO 3166-1 alpha-2 country code",
    },
    "ISODate": {
        "type": "string",
        "format": "date",
        "description": "ISO 8601 date (YYYY-MM-DD)",
    },
}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "get_shipment_history",
        "description": "Fetch scan history and metadata for a shipment by ID.",
        "inputSchema": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "$defs": SCHEMA_DEFS,
            "properties": {
                "shipment_id": {"$ref": "#/$defs/ShipmentID"},
            },
            "required": ["shipment_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "check_customs_calendar",
        "description": "Check whether a country/date is a customs holiday or known delay window.",
        "inputSchema": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "$defs": SCHEMA_DEFS,
            "properties": {
                "country_code": {"$ref": "#/$defs/CountryCode"},
                "date": {"$ref": "#/$defs/ISODate"},
            },
            "required": ["country_code", "date"],
            "additionalProperties": False,
        },
    },
]


def handle_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "get_shipment_history":
        result = get_shipment_history(arguments["shipment_id"])
        if result.get("error") == "shipment_not_found":
            return {
                "error": {
                    "code": "shipment_not_found",
                    "message": f"No shipment with id {arguments['shipment_id']}",
                    "recoverable": True,
                }
            }
        return result
    if name == "check_customs_calendar":
        return check_customs_calendar(arguments["country_code"], arguments["date"])
    return {
        "error": {
            "code": "unknown_tool",
            "message": f"Unknown tool: {name}",
            "recoverable": False,
        }
    }
