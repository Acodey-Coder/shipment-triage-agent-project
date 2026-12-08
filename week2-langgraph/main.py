"""
Week 2 Build 3 — Multi-agent LangGraph entrypoint.

Examples:
  # Memory checkpointer (no Docker needed)
  set USE_MEMORY_CHECKPOINTER=1
  python main.py --demo customs

  # Prove HITL pause + resume (same thread_id)
  python main.py --demo reroute
  python main.py --resume THREAD_ID --decision approved

  # With Postgres (docker compose up -d first)
  python main.py --demo cascade
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from langgraph.types import Command

from graph.build_graph import build_graph
from graph.checkpointer import open_checkpointer

DEMOS = {
    "customs": {
        "shipment_id": "SHP-DHL-1001",
        "carrier": "dhl",
        "event_code": "HE",
        "raw_payload": {"source": "edi214"},
    },
    "lunar": {
        "shipment_id": "SHP-DHL-1002",
        "carrier": "dhl",
        "event_code": "HE",
        "raw_payload": {"source": "edi214"},
    },
    "cold_chain": {
        "shipment_id": "SHP-MAE-2002",
        "carrier": "maersk",
        "event_code": "IOT",
        "raw_payload": {"source": "iot"},
    },
    "hos": {
        "shipment_id": "SHP-RG-3002",
        "carrier": "regional_ground",
        "event_code": "XL",
        "raw_payload": {"source": "edi214"},
    },
    "reroute": {
        "shipment_id": "SHP-RG-3001",
        "carrier": "regional_ground",
        "event_code": "XL",
        "raw_payload": {"source": "edi214", "missed_scan": True},
    },
    "cascade": {
        "shipment_id": "SHP-DHL-CASCADE",
        "carrier": "dhl",
        "event_code": "XL",
        "raw_payload": {"source": "edi214"},
    },
}


def run_demo(name: str, thread_id: str | None = None) -> None:
    event = DEMOS[name]
    thread_id = thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    with open_checkpointer() as checkpointer:
        app = build_graph(checkpointer)
        result = app.invoke(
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

    print(f"\n=== Demo: {name} | thread_id={thread_id} ===")
    # Interrupted runs return __interrupt__
    if isinstance(result, dict) and result.get("__interrupt__"):
        print("PAUSED at human_approval (HITL interrupt).")
        print("Interrupt payload:")
        print(json.dumps([i.value for i in result["__interrupt__"]], indent=2))
        print("\nResume with:")
        print(f'  python main.py --resume {thread_id} --decision approved')
        print(f'  python main.py --resume {thread_id} --decision rejected')
        return

    print(json.dumps(result.get("triage_result"), indent=2))
    print("\nCarrier findings:")
    print(json.dumps(result.get("carrier_findings"), indent=2))


def resume(thread_id: str, decision: str) -> None:
    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        app = build_graph(checkpointer)
        result = app.invoke(Command(resume={"decision": decision}), config=config)

    print(f"\n=== Resumed thread_id={thread_id} decision={decision} ===")
    print(json.dumps(result.get("triage_result"), indent=2))
    print(f"human_decision={result.get('human_decision')}")


def run_hitl_same_process(decision: str = "approved") -> None:
    """Prove interrupt→resume in one process (works with MemorySaver).

    Cross-process resume requires Postgres — use docker-compose + --demo reroute
    then --resume THREAD_ID from a second terminal.
    """
    event = DEMOS["reroute"]
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    with open_checkpointer() as checkpointer:
        app = build_graph(checkpointer)
        paused = app.invoke(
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
        print(f"\n=== HITL same-process | thread_id={thread_id} ===")
        if not (isinstance(paused, dict) and paused.get("__interrupt__")):
            print("Did not pause — triage was:")
            print(json.dumps(paused.get("triage_result"), indent=2))
            return
        print("Paused at human_approval. Resuming in-process...")
        result = app.invoke(Command(resume={"decision": decision}), config=config)
        print(json.dumps(result.get("triage_result"), indent=2))
        print(f"human_decision={result.get('human_decision')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 2 LangGraph multi-carrier triage")
    parser.add_argument("--demo", choices=list(DEMOS), help="Run a named demo event")
    parser.add_argument(
        "--hitl",
        action="store_true",
        help="Pause+resume recommend_reroute in one process (MemorySaver-safe)",
    )
    parser.add_argument("--resume", metavar="THREAD_ID", help="Resume a paused HITL thread")
    parser.add_argument(
        "--decision",
        choices=["approved", "rejected"],
        default="approved",
        help="Human decision when resuming",
    )
    parser.add_argument("--list", action="store_true", help="List demos")
    args = parser.parse_args()

    if args.list:
        for k, v in DEMOS.items():
            print(f"  {k:12} {v['carrier']:18} {v['event_code']:4} {v['shipment_id']}")
        return
    if args.hitl:
        run_hitl_same_process(args.decision)
        return
    if args.resume:
        resume(args.resume, args.decision)
        return
    if args.demo:
        run_demo(args.demo)
        return
    parser.print_help()


if __name__ == "__main__":
    main()
