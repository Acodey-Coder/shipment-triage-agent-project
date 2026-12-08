"""Hierarchical Crew — manager delegates to carrier specialists."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from week2_crewai_helpers import DEMOS, offline_triage  # noqa: E402

from .agents import build_agents
from .tasks import build_tasks


def run_crew(event: dict) -> str:
    """Run CrewAI hierarchical crew with local Llama 3.2; else offline."""
    from shared.llm import llm_enabled, ollama_model

    if not llm_enabled():
        result = offline_triage(event)
        result["note"] = "USE_LOCAL_LLM=0 — offline triage used"
        return json.dumps(result, indent=2)

    try:
        from crewai import Crew, Process
    except ImportError:
        result = offline_triage(event)
        result["note"] = "crewai not installed — offline triage used"
        return json.dumps(result, indent=2)

    print(f"[crew] using local LLM model={ollama_model()}")
    agents = build_agents()
    tasks = build_tasks(agents, event)
    crew = Crew(
        agents=list(agents.values()),
        tasks=tasks,
        process=Process.hierarchical,
        manager_agent=agents["manager"],
        verbose=True,
    )
    return str(crew.kickoff())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", choices=list(DEMOS), default="customs")
    args = parser.parse_args()
    print(run_crew(DEMOS[args.demo]))


if __name__ == "__main__":
    main()
