"""Week 3/4 OTel → Langfuse wiring (shared import for deploy + demos)."""

from __future__ import annotations

import os
from typing import Any


def setup_otel(service_name: str = "shipment-triage") -> Any:
    """Configure TracerProvider with console + optional OTLP (Langfuse)."""
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    except ImportError:
        return None

    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        except Exception as exc:  # noqa: BLE001
            print(f"[otel] OTLP unavailable: {exc}")

    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)
