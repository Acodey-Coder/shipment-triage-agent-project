"""CrewAI carrier specialists + manager (hierarchical process)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from shared.tools import (  # noqa: E402
    check_customs_calendar,
    get_carrier_scorecard,
    get_shipment_history,
)


def _tool_wrappers():
    """Lazy import CrewAI tools so the module still imports without crewai installed."""
    from crewai.tools import tool

    @tool("get_shipment_history")
    def tool_history(shipment_id: str) -> str:
        """Fetch scan history and metadata for a shipment by ID."""
        import json

        return json.dumps(get_shipment_history(shipment_id))

    @tool("check_customs_calendar")
    def tool_calendar(country_code: str, date: str) -> str:
        """Check whether a country/date is a customs holiday or delay window."""
        import json

        return json.dumps(check_customs_calendar(country_code, date))

    @tool("get_carrier_scorecard")
    def tool_scorecard(carrier: str) -> str:
        """Fetch carrier reliability / false-positive notes."""
        import json

        return json.dumps(get_carrier_scorecard(carrier))

    return [tool_history, tool_calendar, tool_scorecard]


def build_agents():
    from crewai import Agent

    from shared.llm import crewai_llm

    tools = _tool_wrappers()
    llm = crewai_llm()

    dhl_specialist = Agent(
        role="DHL Shipment Specialist",
        goal="Triage DHL exception events using DHL-specific carrier knowledge",
        backstory=(
            "You know DHL's event-code quirks, including Lunar New Year and "
            "US federal-holiday HE false positives."
        ),
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
    maersk_specialist = Agent(
        role="Maersk Shipment Specialist",
        goal="Triage Maersk ocean exception events, especially cold-chain breaches",
        backstory=(
            "You know Maersk ocean congestion patterns and treat reefer temp "
            "breaches as escalate_carrier."
        ),
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
    regional_specialist = Agent(
        role="Regional Ground Specialist",
        goal="Triage regional ground exceptions, filtering HOS false positives",
        backstory=(
            "You know that XL with HOS/rest-break notes is almost always a false positive."
        ),
        tools=tools,
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
    manager_agent = Agent(
        role="Exception Triage Manager",
        goal="Route each exception to the correct carrier specialist and collect a structured triage",
        backstory="You supervise multi-carrier monitoring and never recommend_reroute without flagging human approval.",
        llm=llm,
        verbose=True,
        allow_delegation=True,
    )
    return {
        "dhl": dhl_specialist,
        "maersk": maersk_specialist,
        "regional_ground": regional_specialist,
        "manager": manager_agent,
    }
