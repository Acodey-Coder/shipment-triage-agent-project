"""
Shipment tools MCP server — stdio + optional Streamable HTTP.

Stdio (Claude Desktop / Inspector):
  python -m server.main

HTTP (requires auth header):
  python -m server.main --http --port 8080
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow `python -m server.main` from week2-mcp-server/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from server.auth import AuthError, auth_status, validate_bearer
from server.errors import structured_error
from server.resources import RESOURCES, read_resource
from server.tools import TOOL_SCHEMAS, handle_tool


def build_mcp_server():
    """Build FastMCP-style server if mcp package is available."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        return None

    mcp = FastMCP("shipment-tools")

    @mcp.tool()
    def get_shipment_history(shipment_id: str) -> dict:
        """Fetch scan history and metadata for a shipment by ID."""
        return handle_tool("get_shipment_history", {"shipment_id": shipment_id})

    @mcp.tool()
    def check_customs_calendar(country_code: str, date: str) -> dict:
        """Check customs holiday / delay window for country+date."""
        return handle_tool("check_customs_calendar", {"country_code": country_code, "date": date})

    @mcp.resource("scorecard://{carrier}")
    def carrier_scorecard(carrier: str) -> str:
        """Read-only carrier scorecard resource."""
        return read_resource(f"scorecard://{carrier}")

    return mcp


def run_stdio() -> None:
    mcp = build_mcp_server()
    if mcp is None:
        print(
            "mcp package not installed. Install with: pip install mcp\n"
            "Falling back to schema dump for Inspector config.",
            file=sys.stderr,
        )
        print(json.dumps({"tools": TOOL_SCHEMAS, "resources": RESOURCES, "auth": auth_status()}, indent=2))
        return
    mcp.run(transport="stdio")


def run_http(host: str, port: int) -> None:
    """Minimal authenticated HTTP surface for tool calls (Streamable-HTTP teaching shim)."""
    try:
        from fastapi import FastAPI, Header, HTTPException, Request
        from fastapi.responses import JSONResponse
        import uvicorn
    except ImportError:
        print("Install fastapi uvicorn for HTTP mode: pip install fastapi uvicorn", file=sys.stderr)
        sys.exit(1)

    app = FastAPI(title="shipment-tools-mcp", version="0.1.0")

    @app.get("/.well-known/mcp-auth")
    def well_known():
        return auth_status()

    @app.get("/tools")
    def list_tools(authorization: str | None = Header(default=None)):
        try:
            validate_bearer(authorization, ["shipment:read"])
        except AuthError as e:
            raise HTTPException(status_code=401, detail=structured_error(e.code, e.message)) from e
        return {"tools": TOOL_SCHEMAS}

    @app.get("/resources")
    def list_resources(authorization: str | None = Header(default=None)):
        try:
            validate_bearer(authorization, ["scorecard:read"])
        except AuthError as e:
            raise HTTPException(status_code=401, detail=structured_error(e.code, e.message)) from e
        return {"resources": RESOURCES}

    @app.get("/resources/read")
    def resource_read(uri: str, authorization: str | None = Header(default=None)):
        try:
            validate_bearer(authorization, ["scorecard:read"])
            return JSONResponse({"uri": uri, "text": read_resource(uri)})
        except AuthError as e:
            raise HTTPException(status_code=401, detail=structured_error(e.code, e.message)) from e
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=404, detail=structured_error("not_found", str(e))) from e

    @app.post("/tools/call")
    async def call_tool(request: Request, authorization: str | None = Header(default=None)):
        try:
            validate_bearer(authorization, ["shipment:read"])
        except AuthError as e:
            raise HTTPException(status_code=401, detail=structured_error(e.code, e.message)) from e

        body = await request.json()
        name = body.get("name")
        arguments = body.get("arguments") or {}
        if name not in {t["name"] for t in TOOL_SCHEMAS}:
            raise HTTPException(
                status_code=400,
                detail=structured_error("unknown_tool", f"Unknown tool {name}", recoverable=False),
            )
        # Scope step-up example: calendar needs calendar:read
        if name == "check_customs_calendar":
            try:
                validate_bearer(authorization, ["calendar:read"])
            except AuthError as e:
                raise HTTPException(status_code=403, detail=structured_error(e.code, e.message)) from e

        return handle_tool(name, arguments)

    print(f"HTTP MCP teaching server on http://{host}:{port}")
    print(f"Use Authorization: Bearer {auth_status().get('demo_token_env')} value (default: see auth.py)")
    uvicorn.run(app, host=host, port=port)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--http", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--dump-schemas", action="store_true")
    args = parser.parse_args()
    if args.dump_schemas:
        print(json.dumps({"tools": TOOL_SCHEMAS, "resources": RESOURCES, "auth": auth_status()}, indent=2))
        return
    if args.http:
        run_http(args.host, args.port)
    else:
        run_stdio()


if __name__ == "__main__":
    main()
