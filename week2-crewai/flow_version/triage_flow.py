"""CrewAI Flow — deterministic decorator-routed orchestration."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from week2_crewai_helpers import DEMOS, offline_triage  # noqa: E402


def run_flow_offline(event: dict) -> dict:
    """Deterministic flow without CrewAI installed: receive → route → specialist → approve gate."""
    state = {"event": event}
    carrier = event["carrier"]  # route_by_carrier
    state["route"] = carrier
    triage = offline_triage(event)
    state["triage"] = triage
    if triage.get("needs_human_approval"):
        state["status"] = "awaiting_human_approval"
        state["message"] = "recommend_reroute gated — Flow state would persist here for resume"
    else:
        state["status"] = "complete"
    return state


def run_flow_crewai(event: dict) -> dict:
    from crewai.flow.flow import Flow, listen, router, start

    class TriageFlow(Flow):
        @start()
        def receive_event(self):
            self.state["event"] = event
            return event

        @router(receive_event)
        def route_by_carrier(self):
            return self.state["event"]["carrier"]

        @listen("dhl")
        def run_dhl(self):
            self.state["triage"] = offline_triage(self.state["event"])
            return self.state["triage"]

        @listen("maersk")
        def run_maersk(self):
            self.state["triage"] = offline_triage(self.state["event"])
            return self.state["triage"]

        @listen("regional_ground")
        def run_regional(self):
            self.state["triage"] = offline_triage(self.state["event"])
            return self.state["triage"]

        @listen(run_dhl)
        @listen(run_maersk)
        @listen(run_regional)
        def human_gate(self):
            triage = self.state.get("triage") or {}
            if triage.get("recommended_action") == "recommend_reroute":
                self.state["status"] = "awaiting_human_approval"
            else:
                self.state["status"] = "complete"
            return self.state

    flow = TriageFlow()
    flow.kickoff()
    return dict(flow.state)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", choices=list(DEMOS), default="customs")
    parser.add_argument("--crewai", action="store_true", help="Use CrewAI Flow decorators")
    args = parser.parse_args()
    event = DEMOS[args.demo]
    if args.crewai:
        try:
            result = run_flow_crewai(event)
        except ImportError:
            result = run_flow_offline(event)
            result["note"] = "crewai not installed — offline flow used"
    else:
        result = run_flow_offline(event)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
