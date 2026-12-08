"""
Parallel read-only tool orchestration (Week 4 Build 8).

Read-only tools fan out; stateful/write tools stay sequential.
"""

from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from shared.tools import (
    check_customs_calendar,
    get_carrier_scorecard,
    get_shipment_history,
)

READ_ONLY = {
    "get_shipment_history",
    "check_customs_calendar",
    "get_carrier_scorecard",
}


def max_workers() -> int:
    return int(os.getenv("TOOL_PARALLELISM", "10"))


def fetch_context_parallel(
    shipment_id: str,
    carrier: str,
    *,
    country_code: str | None = None,
    date: str | None = None,
) -> dict[str, Any]:
    """
    Fan out independent fixture reads for one triage turn.

    Returns timings so students can see wall-clock vs sequential.
    """
    jobs: dict[str, Callable[[], Any]] = {
        "history": lambda: get_shipment_history(shipment_id),
        "scorecard": lambda: get_carrier_scorecard(carrier),
    }
    if country_code and date:
        jobs["calendar"] = lambda: check_customs_calendar(country_code, date)

    t0 = time.perf_counter()
    results: dict[str, Any] = {}
    errors: dict[str, str] = {}

    with ThreadPoolExecutor(max_workers=min(max_workers(), len(jobs))) as pool:
        futures = {pool.submit(fn): name for name, fn in jobs.items()}
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                results[name] = fut.result()
            except Exception as exc:  # noqa: BLE001
                errors[name] = str(exc)

    wall_ms = round((time.perf_counter() - t0) * 1000, 2)

    # Sequential baseline for the cost/latency demo
    t1 = time.perf_counter()
    _ = get_shipment_history(shipment_id)
    _ = get_carrier_scorecard(carrier)
    if country_code and date:
        _ = check_customs_calendar(country_code, date)
    seq_ms = round((time.perf_counter() - t1) * 1000, 2)

    return {
        "results": results,
        "errors": errors,
        "timing_ms": {
            "parallel_wall": wall_ms,
            "sequential_wall": seq_ms,
            "speedup_approx": round(seq_ms / wall_ms, 2) if wall_ms else None,
        },
        "parallelism": min(max_workers(), len(jobs)),
        "read_only": True,
    }


def run_write_sequential(steps: list[tuple[str, Callable[[], Any]]]) -> list[dict[str, Any]]:
    """Stateful/write steps must not fan out — run in order."""
    out: list[dict[str, Any]] = []
    for name, fn in steps:
        t0 = time.perf_counter()
        try:
            value = fn()
            out.append(
                {
                    "step": name,
                    "ok": True,
                    "value": value,
                    "ms": round((time.perf_counter() - t0) * 1000, 2),
                }
            )
        except Exception as exc:  # noqa: BLE001
            out.append(
                {
                    "step": name,
                    "ok": False,
                    "error": str(exc),
                    "ms": round((time.perf_counter() - t0) * 1000, 2),
                }
            )
            break
    return out
