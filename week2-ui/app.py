"""
Week 2 UI — browser console for LangGraph triage + MCP tools.

  cd week2-ui
  .\\run.ps1
  # open http://127.0.0.1:8765
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "week2-langgraph"))
sys.path.insert(0, str(ROOT / "week2-mcp-server"))

# Default offline-friendly settings for the UI
os.environ.setdefault("USE_MEMORY_CHECKPOINTER", "1")
os.environ.setdefault("USE_LOCAL_LLM", "0")

from graph.build_graph import build_graph  # noqa: E402
from graph.checkpointer import open_checkpointer  # noqa: E402
from langgraph.types import Command  # noqa: E402
from server.auth import AuthError, auth_status, validate_bearer  # noqa: E402
from server.errors import structured_error  # noqa: E402
from server.resources import RESOURCES, read_resource  # noqa: E402
from server.tools import TOOL_SCHEMAS, handle_tool  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"

DEMOS: dict[str, dict[str, Any]] = {
    "customs": {
        "label": "Customs HE (Veterans Day)",
        "blurb": "DHL hold that is usually a holiday backlog false positive.",
        "shipment_id": "SHP-DHL-1001",
        "carrier": "dhl",
        "event_code": "HE",
        "raw_payload": {"source": "edi214"},
    },
    "lunar": {
        "label": "Lunar New Year HE",
        "blurb": "CN→DE DHL HE during Lunar New Year backlog.",
        "shipment_id": "SHP-DHL-1002",
        "carrier": "dhl",
        "event_code": "HE",
        "raw_payload": {"source": "edi214"},
    },
    "cold_chain": {
        "label": "Cold-chain breach",
        "blurb": "Maersk reefer temp out of range → escalate.",
        "shipment_id": "SHP-MAE-2002",
        "carrier": "maersk",
        "event_code": "IOT",
        "raw_payload": {"source": "iot"},
    },
    "hos": {
        "label": "HOS / rest break",
        "blurb": "Regional XL with HOS notes → no_action.",
        "shipment_id": "SHP-RG-3002",
        "carrier": "regional_ground",
        "event_code": "XL",
        "raw_payload": {"source": "edi214"},
    },
    "reroute": {
        "label": "Missed scan → HITL",
        "blurb": "Recommend reroute, then pause for human approval.",
        "shipment_id": "SHP-RG-3001",
        "carrier": "regional_ground",
        "event_code": "XL",
        "raw_payload": {"source": "edi214", "missed_scan": True},
    },
    "cascade": {
        "label": "Cascade (do not re-reroute)",
        "blurb": "Prior recommend_reroute created a scan gap — must not trigger again.",
        "shipment_id": "SHP-DHL-CASCADE",
        "carrier": "dhl",
        "event_code": "XL",
        "raw_payload": {"source": "edi214"},
    },
}


class RunDemoRequest(BaseModel):
    demo: str
    thread_id: str | None = None


class CustomEventRequest(BaseModel):
    shipment_id: str
    carrier: Literal["dhl", "maersk", "regional_ground"]
    event_code: str = Field(..., min_length=1, max_length=16)
    raw_payload: dict[str, Any] = Field(default_factory=dict)
    thread_id: str | None = None


class ResumeRequest(BaseModel):
    thread_id: str
    decision: Literal["approved", "rejected"] = "approved"


class McpCallRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


app = FastAPI(title="Week 2 Carrier Ops Console", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "checkpointer": (
            "memory"
            if os.getenv("USE_MEMORY_CHECKPOINTER", "").lower() in ("1", "true", "yes")
            else "postgres"
        ),
        "llm": os.getenv("USE_LOCAL_LLM", "0"),
    }


@app.get("/api/langgraph/demos")
def list_demos() -> dict[str, Any]:
    items = []
    for key, demo in DEMOS.items():
        items.append(
            {
                "id": key,
                "label": demo["label"],
                "blurb": demo["blurb"],
                "shipment_id": demo["shipment_id"],
                "carrier": demo["carrier"],
                "event_code": demo["event_code"],
            }
        )
    return {"demos": items}


def _invoke_event(event: dict[str, Any], thread_id: str | None = None) -> dict[str, Any]:
    thread_id = thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        result = graph.invoke(
            {
                "event": event,
                "carrier_findings": [],
                "triage_result": None,
                "needs_human_approval": False,
                "human_decision": None,
                "messages": [],
            },
            config=config,
        )

    if isinstance(result, dict) and result.get("__interrupt__"):
        return {
            "thread_id": thread_id,
            "status": "paused",
            "interrupt": [i.value for i in result["__interrupt__"]],
            "triage_result": None,
            "carrier_findings": result.get("carrier_findings") or [],
            "messages": result.get("messages") or [],
        }

    return {
        "thread_id": thread_id,
        "status": "completed",
        "interrupt": None,
        "triage_result": result.get("triage_result"),
        "carrier_findings": result.get("carrier_findings") or [],
        "messages": result.get("messages") or [],
        "human_decision": result.get("human_decision"),
    }


@app.post("/api/langgraph/run")
def run_demo(body: RunDemoRequest) -> dict[str, Any]:
    if body.demo not in DEMOS:
        raise HTTPException(status_code=404, detail=f"Unknown demo: {body.demo}")
    demo = DEMOS[body.demo]
    event = {
        "shipment_id": demo["shipment_id"],
        "carrier": demo["carrier"],
        "event_code": demo["event_code"],
        "raw_payload": demo["raw_payload"],
    }
    return _invoke_event(event, body.thread_id)


@app.post("/api/langgraph/custom")
def run_custom(body: CustomEventRequest) -> dict[str, Any]:
    event = body.model_dump(exclude={"thread_id"})
    return _invoke_event(event, body.thread_id)


@app.post("/api/langgraph/resume")
def resume(body: ResumeRequest) -> dict[str, Any]:
    config = {"configurable": {"thread_id": body.thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        result = graph.invoke(Command(resume={"decision": body.decision}), config=config)

    return {
        "thread_id": body.thread_id,
        "status": "completed",
        "interrupt": None,
        "triage_result": result.get("triage_result"),
        "carrier_findings": result.get("carrier_findings") or [],
        "messages": result.get("messages") or [],
        "human_decision": result.get("human_decision"),
    }


@app.get("/api/shipments")
def list_shipments() -> dict[str, Any]:
    path = ROOT / "shared" / "fixtures" / "shipments.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    items = []
    for sid, row in data.items():
        items.append(
            {
                "shipment_id": sid,
                "carrier": row.get("carrier"),
                "origin": row.get("origin"),
                "destination": row.get("destination"),
                "cold_chain": row.get("cold_chain", False),
                "scan_count": len(row.get("scans") or []),
            }
        )
    return {"shipments": items}


def _auth_or_401(authorization: str | None, scopes: list[str]) -> None:
    try:
        validate_bearer(authorization, scopes)
    except AuthError as e:
        raise HTTPException(status_code=401, detail=structured_error(e.code, e.message)) from e


@app.get("/api/mcp/auth")
def mcp_auth_info() -> dict[str, Any]:
    return auth_status()


@app.get("/api/mcp/tools")
def mcp_list_tools(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _auth_or_401(authorization, ["shipment:read"])
    return {"tools": TOOL_SCHEMAS}


@app.get("/api/mcp/resources")
def mcp_list_resources(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _auth_or_401(authorization, ["scorecard:read"])
    return {"resources": RESOURCES}


@app.get("/api/mcp/resources/read")
def mcp_read_resource(uri: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _auth_or_401(authorization, ["scorecard:read"])
    try:
        return {"uri": uri, "text": read_resource(uri)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=404, detail=structured_error("not_found", str(e))) from e


@app.post("/api/mcp/call")
def mcp_call(body: McpCallRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    _auth_or_401(authorization, ["shipment:read"])
    if body.name not in {t["name"] for t in TOOL_SCHEMAS}:
        raise HTTPException(
            status_code=400,
            detail=structured_error("unknown_tool", f"Unknown tool {body.name}", recoverable=False),
        )
    if body.name == "check_customs_calendar":
        try:
            validate_bearer(authorization, ["calendar:read"])
        except AuthError as e:
            raise HTTPException(status_code=403, detail=structured_error(e.code, e.message)) from e
    return handle_tool(body.name, body.arguments)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8765")),
        reload=os.getenv("RELOAD", "0") == "1",
    )
