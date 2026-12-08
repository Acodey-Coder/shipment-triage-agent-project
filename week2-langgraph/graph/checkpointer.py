"""Checkpoint wiring: Postgres when available, MemorySaver for local demos."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterator

# Process-lifetime MemorySaver so HITL pause/resume works across HTTP requests
# (UI opens a checkpointer per call; a fresh MemorySaver each time loses state).
_MEMORY_SAVER: Any | None = None


def get_postgres_uri() -> str:
    return os.getenv(
        "POSTGRES_URI",
        "postgresql://agent:agent@localhost:5432/agentdb",
    )


def _get_memory_saver() -> Any:
    global _MEMORY_SAVER
    if _MEMORY_SAVER is None:
        from langgraph.checkpoint.memory import MemorySaver

        _MEMORY_SAVER = MemorySaver()
    return _MEMORY_SAVER


@contextmanager
def open_checkpointer() -> Iterator[Any]:
    """Yield a checkpointer. Prefer PostgresSaver; fall back to MemorySaver."""
    use_memory = os.getenv("USE_MEMORY_CHECKPOINTER", "").lower() in ("1", "true", "yes")
    if use_memory:
        yield _get_memory_saver()
        return

    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        uri = get_postgres_uri()
        with PostgresSaver.from_conn_string(uri) as checkpointer:
            checkpointer.setup()
            yield checkpointer
    except Exception as exc:  # noqa: BLE001 — intentional fallback for student machines
        print(f"[checkpointer] Postgres unavailable ({exc}); using MemorySaver.")
        print("Set USE_MEMORY_CHECKPOINTER=1 to silence this, or start docker-compose.")
        yield _get_memory_saver()
