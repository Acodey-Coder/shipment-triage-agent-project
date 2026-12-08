"""
OpenTelemetry GenAI-style spans for supervisor → carrier → tool → (LLM).

Point OTLP at Langfuse (self-host or cloud). Without an collector, spans print locally.
"""

from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PII_FIELDS = {"customer", "email", "phone", "address"}


def redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: ("[REDACTED]" if k.lower() in PII_FIELDS else redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(x) for x in obj]
    return obj


def setup_tracer(service_name: str = "shipment-triage"):
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    except ImportError:
        print("[otel] opentelemetry not installed — using console stub tracer")
        return _StubTracer()

    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    # Always log locally so students can debug without Langfuse up
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
            print(f"[otel] OTLP export → {endpoint}")
        except Exception as exc:  # noqa: BLE001
            print(f"[otel] OTLP exporter unavailable: {exc}")

    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


class _StubSpan:
    def __init__(self, name: str):
        self.name = name
        self.attrs: dict[str, Any] = {}

    def set_attribute(self, key: str, value: Any) -> None:
        self.attrs[key] = value

    def __enter__(self):
        print(f"[span:start] {self.name}")
        return self

    def __exit__(self, *args):
        print(f"[span:end]   {self.name} attrs={json.dumps(self.attrs, default=str)[:300]}")


class _StubTracer:
    def start_as_current_span(self, name: str):
        return _StubSpan(name)


tracer = setup_tracer()


def traced_tool_call(tool_name: str, arguments: dict, fn: Callable[..., Any]) -> Any:
    with tracer.start_as_current_span("execute_tool") as span:
        span.set_attribute("gen_ai.tool.name", tool_name)
        span.set_attribute("gen_ai.tool.call.arguments", str(redact(arguments)))
        result = fn(**arguments)
        span.set_attribute("gen_ai.tool.call.result", str(redact(result))[:2000])
        return result


@contextmanager
def agent_span(agent_id: str, agent_name: str, version: str = "0.1.0") -> Iterator[Any]:
    with tracer.start_as_current_span("agent") as span:
        span.set_attribute("gen_ai.agent.id", agent_id)
        span.set_attribute("gen_ai.agent.name", agent_name)
        span.set_attribute("gen_ai.agent.version", version)
        yield span


def demo_wrong_country_bug() -> None:
    """
    Deliberate multi-hop bug: regional_agent calls check_customs_calendar
    with wrong country code. Find this from the trace alone.
    """
    from shared.tools import check_customs_calendar, get_shipment_history

    with agent_span("supervisor-1", "supervisor"):
        with agent_span("regional-1", "regional_ground"):
            history = traced_tool_call(
                "get_shipment_history",
                {"shipment_id": "SHP-RG-3001"},
                get_shipment_history,
            )
            # BUG: destination is US-CA but we pass 'DE'
            calendar = traced_tool_call(
                "check_customs_calendar",
                {"country_code": "DE", "date": "2026-11-16"},
                check_customs_calendar,
            )
            print("\nTriage would use WRONG calendar context:")
            print(json.dumps({"history_dest": history.get("destination"), "calendar": calendar}, indent=2))
            print("\nIn a real Langfuse trace, look for gen_ai.tool.call.arguments.country_code=DE")
            print("while shipment destination is US-CA — that's the 3-hop root cause.")


def demo_llama_span() -> None:
    """Emit a GenAI-style LLM span for local Llama 3.2 (Ollama)."""
    from shared.llm import chat_json, ollama_model

    model = ollama_model()
    with tracer.start_as_current_span("chat") as span:
        span.set_attribute("gen_ai.system", "ollama")
        span.set_attribute("gen_ai.request.model", model)
        span.set_attribute("gen_ai.operation.name", "chat")
        result = chat_json(
            "You are a shipment triage assistant. Reply with JSON only.",
            'Return {"status":"ok","model":"llama3.2"} exactly.',
            max_tokens=64,
        )
        span.set_attribute("gen_ai.response.finish_reasons", "stop")
        print(json.dumps({"model": model, "llm_result": result}, indent=2))


if __name__ == "__main__":
    demo_wrong_country_bug()
    print("\n--- Llama 3.2 span demo ---")
    demo_llama_span()
