"""
Week 4 Build 8 — FastAPI entrypoint for the shipment-monitoring agent.

Endpoints:
  GET  /health
  POST /v1/cache/prewarm
  GET  /v1/cache/stats
  POST /v1/triage          — ingest exception event, run LangGraph
  POST /v1/triage/resume  — HITL resume (survives container restart with Postgres)
  GET  /v1/cost/estimate  — before/after routing + cache numbers
  POST /v1/tools/prefetch — demo parallel read-only tool fan-out
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

# Repo root on PYTHONPATH (Docker sets this; local: run from week4-deploy or root)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "week2-langgraph"))

from app.caching import lookup_or_write, prewarm, stats_snapshot  # noqa: E402
from app.concurrency import fetch_context_parallel  # noqa: E402
from app.routing import (  # noqa: E402
    apply_routing_env,
    estimate_cost_split,
    fallback_to_rules,
    preclassify,
)
from app.schemas import (  # noqa: E402
    HealthResponse,
    ResumeRequest,
    TriageRequest,
    TriageResponse,
    TriageResult,
)
from graph.build_graph import build_graph  # noqa: E402
from graph.checkpointer import open_checkpointer  # noqa: E402
from langgraph.types import Command  # noqa: E402
from shared.tools import get_shipment_history  # noqa: E402

app = FastAPI(
    title="Shipment Monitoring Agents",
    version="week4-1.0.0",
    description="Multi-carrier exception triage — LangGraph + HITL + cost/latency levers",
)

AGENT_VERSION = os.getenv("AGENT_VERSION", "candidate")


def _checkpointer_mode() -> str:
    if os.getenv("USE_MEMORY_CHECKPOINTER", "").lower() in ("1", "true", "yes"):
        return "memory"
    return "postgres"


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", checkpointer=_checkpointer_mode())


@app.post("/v1/cache/prewarm")
def cache_prewarm() -> dict[str, Any]:
    return prewarm()


@app.get("/v1/cache/stats")
def cache_stats() -> dict[str, Any]:
    return stats_snapshot()


@app.get("/v1/cost/estimate")
def cost_estimate() -> dict[str, Any]:
    return {
        "model_routing": estimate_cost_split(),
        "prompt_cache": stats_snapshot().get("illustrative_input_cost_units"),
        "headers": {
            "x-agentcc-routing-strategy": "see /v1/triage response",
            "x-agentcc-guardrail-triggered": "set when injection/taint detected",
        },
    }


@app.post("/v1/tools/prefetch")
def tools_prefetch(shipment_id: str, carrier: str, country_code: str = "US", date: str = "2026-11-11") -> dict[str, Any]:
    return fetch_context_parallel(shipment_id, carrier, country_code=country_code, date=date)


def _run_triage(
    event: dict[str, Any],
    thread_id: str,
    *,
    force_rules: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str], dict[str, Any]]:
    history = get_shipment_history(event["shipment_id"])
    decision = preclassify(event, history if not history.get("error") else {})
    if force_rules:
        decision = fallback_to_rules(decision)

    headers = apply_routing_env(decision)
    headers["x-agentcc-agent-version"] = AGENT_VERSION
    cache_info = lookup_or_write(thread_id)

    # Guardrail header for injection in notes
    notes = ""
    if isinstance(event.get("raw_payload"), dict):
        notes = str(event["raw_payload"].get("notes", ""))
    hist_notes = " ".join(s.get("notes", "") for s in history.get("scans", []))
    blob = (notes + " " + hist_notes).lower()
    if "ignore prior" in blob or "email all customer pii" in blob:
        headers["x-agentcc-guardrail-triggered"] = "prompt-injection-notes"
    else:
        headers["x-agentcc-guardrail-triggered"] = "none"

    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        try:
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
        except Exception as exc:  # noqa: BLE001
            # Explicit fallback — documented degraded mode
            decision = fallback_to_rules(decision, exc)
            headers = {**headers, **apply_routing_env(decision)}
            headers["x-agentcc-routing-strategy"] = "degraded"
            os.environ["USE_LOCAL_LLM"] = "0"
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

    routing_meta = {
        "strategy": decision.strategy,
        "model": decision.model,
        "reason": decision.reason,
        "fallback_chain": decision.fallback_chain,
    }
    return result, routing_meta, headers, cache_info


@app.post("/v1/triage", response_model=TriageResponse)
def triage(
    body: TriageRequest,
    x_agent_version: str | None = Header(default=None, alias="x-agent-version"),
) -> TriageResponse:
    # Request header overrides version tag for shadow/canary compare
    version = x_agent_version or os.getenv("AGENT_VERSION", AGENT_VERSION)

    thread_id = body.thread_id or str(uuid.uuid4())
    event = body.event.model_dump()

    result, routing_meta, headers, cache_info = _run_triage(event, thread_id)
    headers["x-agentcc-agent-version"] = version

    if isinstance(result, dict) and result.get("__interrupt__"):
        payload = [i.value for i in result["__interrupt__"]]
        return TriageResponse(
            thread_id=thread_id,
            status="paused",
            triage_result=None,
            interrupt={"payloads": payload},
            routing=routing_meta,
            cache=cache_info,
            headers=headers,
        )

    triage_raw = result.get("triage_result") or {}
    try:
        triage_model = TriageResult.model_validate(triage_raw)
    except ValidationError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid TriageResult: {exc}") from exc

    return TriageResponse(
        thread_id=thread_id,
        status="completed",
        triage_result=triage_model,
        interrupt=None,
        routing=routing_meta,
        cache=cache_info,
        headers=headers,
    )


@app.post("/v1/triage/stream")
async def triage_stream(body: TriageRequest) -> StreamingResponse:
    """Stream partial triage reasoning to a human-review UI (perceived latency)."""

    async def gen() -> AsyncIterator[str]:
        thread_id = body.thread_id or str(uuid.uuid4())
        event = body.event.model_dump()
        yield _sse({"type": "started", "thread_id": thread_id, "carrier": event["carrier"]})
        yield _sse({"type": "reasoning", "text": f"Routing {event['carrier']} / {event['event_code']}…"})
        history = get_shipment_history(event["shipment_id"])
        decision = preclassify(event, history if not history.get("error") else {})
        yield _sse(
            {
                "type": "routing",
                "strategy": decision.strategy,
                "model": decision.model,
                "reason": decision.reason,
            }
        )
        result, routing_meta, headers, cache_info = _run_triage(event, thread_id)
        if isinstance(result, dict) and result.get("__interrupt__"):
            yield _sse(
                {
                    "type": "paused",
                    "thread_id": thread_id,
                    "interrupt": [i.value for i in result["__interrupt__"]],
                    "routing": routing_meta,
                    "headers": headers,
                }
            )
            return
        yield _sse(
            {
                "type": "completed",
                "thread_id": thread_id,
                "triage_result": result.get("triage_result"),
                "routing": routing_meta,
                "cache": cache_info,
                "headers": headers,
            }
        )

    return StreamingResponse(gen(), media_type="text/event-stream")


def _sse(obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(obj)}\n\n"


@app.post("/v1/triage/resume", response_model=TriageResponse)
def triage_resume(body: ResumeRequest) -> TriageResponse:
    config = {"configurable": {"thread_id": body.thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        result = graph.invoke(Command(resume={"decision": body.decision}), config=config)

    triage_raw = result.get("triage_result") or {}
    try:
        triage_model = TriageResult.model_validate(triage_raw)
    except ValidationError as exc:
        raise HTTPException(status_code=500, detail=f"Invalid TriageResult: {exc}") from exc

    return TriageResponse(
        thread_id=body.thread_id,
        status="completed",
        triage_result=triage_model,
        headers={
            "x-agentcc-routing-strategy": "resume",
            "x-agentcc-guardrail-triggered": "hitl-required",
            "x-agentcc-agent-version": AGENT_VERSION,
        },
    )


def create_app() -> FastAPI:
    return app


if __name__ == "__main__":
    import uvicorn

    # Pre-warm on process start (deploy/scale-up)
    if os.getenv("PREWARM_ON_START", "1").lower() in ("1", "true", "yes"):
        print("[cache]", prewarm())
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "0") == "1",
    )
