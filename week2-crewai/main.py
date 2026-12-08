"""Run CrewAI crew or flow demos."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from week2_crewai_helpers import DEMOS
from crew_version.crew import run_crew
from flow_version.triage_flow import run_flow_offline


def main() -> None:
    parser = argparse.ArgumentParser(description="Week 2 CrewAI builds")
    parser.add_argument("--mode", choices=["crew", "flow"], default="flow")
    parser.add_argument("--demo", choices=list(DEMOS), default="customs")
    args = parser.parse_args()
    event = DEMOS[args.demo]
    if args.mode == "crew":
        print(run_crew(event))
    else:
        print(json.dumps(run_flow_offline(event), indent=2))


if __name__ == "__main__":
    main()
