"""Read-only MCP resources (vs tools = actions)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from shared.tools import get_carrier_scorecard  # noqa: E402

RESOURCES = [
    {
        "uri": "scorecard://dhl",
        "name": "DHL Carrier Scorecard",
        "mimeType": "application/json",
        "description": "DHL on-time and false-positive HE notes",
    },
    {
        "uri": "scorecard://maersk",
        "name": "Maersk Carrier Scorecard",
        "mimeType": "application/json",
        "description": "Maersk congestion and cold-chain notes",
    },
    {
        "uri": "scorecard://regional_ground",
        "name": "Regional Ground Scorecard",
        "mimeType": "application/json",
        "description": "Regional ground HOS / missed-scan notes",
    },
]


def read_resource(uri: str) -> str:
    if not uri.startswith("scorecard://"):
        raise ValueError(f"Unsupported resource URI: {uri}")
    carrier = uri.removeprefix("scorecard://")
    data = get_carrier_scorecard(carrier)
    if data.get("error"):
        raise FileNotFoundError(f"Resource not found: {uri}")
    return json.dumps(data, indent=2)
