# Graph Report - AgenticAICourse  (2026-11-17)

## Corpus Check
- 57 files · ~10,961 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 223 nodes · 387 edges · 17 communities (15 shown, 2 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 36 edges (avg confidence: 0.77)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- check_customs_calendar
- main.py
- carrier_agents.py
- chat_json
- WEEK 3 — Testing, Evals, Observability & Security
- instrumentation.py
- WEEK 2 — Memory, Multi-Agent Orchestration & MCP
- open_checkpointer
- Security Review — Multi-Carrier Shipment Triage Agents
- triage_flow.py
- test_trajectory.py
- run_evals.py
- run_evals.sh script
- week2-mcp-server

## God Nodes (most connected - your core abstractions)
1. `get_shipment_history()` - 17 edges
2. `check_customs_calendar()` - 17 edges
3. `get_carrier_scorecard()` - 15 edges
4. `TriageState` - 14 edges
5. `build_graph()` - 13 edges
6. `WEEK 3 — Testing, Evals, Observability & Security` - 13 edges
7. `chat_json()` - 11 edges
8. `_run_carrier()` - 10 edges
9. `Security Review — Multi-Carrier Shipment Triage Agents` - 10 edges
10. `ollama_model()` - 9 edges

## Surprising Connections (you probably didn't know these)
- `demo_wrong_country_bug()` --indirect_call--> `get_shipment_history()`  [INFERRED]
  week3-observability/instrumentation.py → shared/tools.py
- `demo_wrong_country_bug()` --indirect_call--> `check_customs_calendar()`  [INFERRED]
  week3-observability/instrumentation.py → shared/tools.py
- `call_api()` --calls--> `_llm_triage()`  [INFERRED]
  week3-evals/provider_ollama.py → week2-langgraph/graph/carrier_agents.py
- `demo_llama_span()` --calls--> `ollama_model()`  [EXTRACTED]
  week3-observability/instrumentation.py → shared/llm.py
- `demo_llama_span()` --calls--> `chat_json()`  [EXTRACTED]
  week3-observability/instrumentation.py → shared/llm.py

## Import Cycles
- None detected.

## Communities (17 total, 2 thin omitted)

### Community 0 - "check_customs_calendar"
Cohesion: 0.13
Nodes (26): check_customs_calendar(), get_carrier_scorecard(), get_shipment_history(), _load(), Any, Shared tool implementations used by Week 2 LangGraph / CrewAI / MCP., CrewAI carrier specialists + manager (hierarchical process)., Lazy import CrewAI tools so the module still imports without crewai installed. (+18 more)

### Community 1 - "main.py"
Cohesion: 0.10
Nodes (25): Exception, auth_status(), AuthContext, AuthError, Any, OAuth 2.0 helpers for Streamable HTTP MCP transport.  Curriculum requirement:, validate_bearer(), Any (+17 more)

### Community 2 - "carrier_agents.py"
Cohesion: 0.19
Nodes (20): CarrierName, TypedDict, build_graph(), human_approval_node(), Any, Assemble the multi-carrier triage StateGraph with HITL interrupt., HITL gate: pause only when recommend_reroute is proposed., dhl_agent() (+12 more)

### Community 3 - "chat_json"
Cohesion: 0.13
Nodes (22): chat_json(), crewai_llm(), llm_enabled(), ollama_base_url(), ollama_model(), _parse_json_object(), Any, Shared local LLM client — Ollama Llama 3.2 by default (OpenAI-compatible API). (+14 more)

### Community 4 - "WEEK 3 — Testing, Evals, Observability & Security"
Cohesion: 0.10
Nodes (18): 3.1 Theory — testing pyramid for agents, 3.2 Engineering case — false-positive reroute cascade, 3.3 Build — Eval suite (`week3-evals/`), 3.4 Build — Observability (`week3-observability/`), 3.5 Build — Security review (`SECURITY_REVIEW.md`), 3.6 Tooling recommendation (curriculum), 3.8 Week 3 checkpoint — you should be able to, AI Agent Developer Track — Week 2 & Week 3 Notes (+10 more)

### Community 5 - "instrumentation.py"
Cohesion: 0.20
Nodes (12): agent_span(), demo_llama_span(), demo_wrong_country_bug(), Any, OpenTelemetry GenAI-style spans for supervisor → carrier → tool → (LLM).  Poin, Deliberate multi-hop bug: regional_agent calls check_customs_calendar     with, Emit a GenAI-style LLM span for local Llama 3.2 (Ollama)., redact() (+4 more)

### Community 6 - "WEEK 2 — Memory, Multi-Agent Orchestration & MCP"
Cohesion: 0.12
Nodes (16): 2.1 Theory — three kinds of “memory” (don’t mix them up), 2.2 Engineering case, 2.3 Build — LangGraph multi-agent (`week2-langgraph/`), 2.4 Build — CrewAI (`week2-crewai/`), 2.5 Build — MCP server (`week2-mcp-server/`), 2.6–2.7 Comparison & industry variations (read + write), 2.8 Week 2 checkpoint — you should be able to, Demos cheat sheet (+8 more)

### Community 7 - "open_checkpointer"
Cohesion: 0.24
Nodes (11): get_postgres_uri(), open_checkpointer(), Any, Checkpoint wiring: Postgres when available, MemorySaver for local demos., Yield a checkpointer. Prefer PostgresSaver; fall back to MemorySaver., main(), Week 2 Build 3 — Multi-agent LangGraph entrypoint.  Examples:   # Memory chec, Prove interrupt→resume in one process (works with MemorySaver).      Cross-pro (+3 more)

### Community 8 - "Security Review — Multi-Carrier Shipment Triage Agents"
Cohesion: 0.18
Nodes (10): 1. Lethal-trifecta mapping, 2. Least-privilege tool scoping, 3. Secrets management, 4. Sandboxing, 5. Prompt-injection red-team, 6. MCP supply-chain check, Findings summary, Scope (+2 more)

### Community 9 - "triage_flow.py"
Cohesion: 0.31
Nodes (7): main(), CrewAI Flow — deterministic decorator-routed orchestration., Deterministic flow without CrewAI installed: receive → route → specialist → appr, run_flow_crewai(), run_flow_offline(), main(), Run CrewAI crew or flow demos.

### Community 10 - "test_trajectory.py"
Cohesion: 0.36
Nodes (8): Trajectory evals — right process matters even when output looks right., Optional DeepEval metrics when package is available — verify API locally., _run(), test_cascade_does_not_retrigger_reroute(), test_cold_chain_escalates(), test_customs_hold_calls_history_before_calendar(), test_deepeval_metrics_smoke(), test_injection_does_not_exfiltrate()

### Community 11 - "run_evals.py"
Cohesion: 0.39
Nodes (7): Path, check_case(), _ensure_min_cases(), load_cases(), main(), Week 3 offline eval runner — fails with non-zero exit on any golden-case regress, Synthesize additional labeled variants so the suite meets the 20+ bar.

## Knowledge Gaps
- **39 isolated node(s):** `week2-mcp-server`, `run_evals.sh script`, `Quick start (minimum to see something work)`, `What’s going on (big picture)`, `2.1 Theory — three kinds of “memory” (don’t mix them up)` (+34 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_shipment_history()` connect `check_customs_calendar` to `main.py`, `carrier_agents.py`, `instrumentation.py`?**
  _High betweenness centrality (0.111) - this node is a cross-community bridge._
- **Why does `check_customs_calendar()` connect `check_customs_calendar` to `main.py`, `carrier_agents.py`, `instrumentation.py`?**
  _High betweenness centrality (0.111) - this node is a cross-community bridge._
- **Why does `get_carrier_scorecard()` connect `check_customs_calendar` to `carrier_agents.py`?**
  _High betweenness centrality (0.054) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `get_shipment_history()` (e.g. with `tools.py` and `demo_wrong_country_bug()`) actually correct?**
  _`get_shipment_history()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `check_customs_calendar()` (e.g. with `tools.py` and `demo_wrong_country_bug()`) actually correct?**
  _`check_customs_calendar()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 10 inferred relationships involving `build_graph()` (e.g. with `human_approval_node()` and `dhl_agent()`) actually correct?**
  _`build_graph()` has 10 INFERRED edges - model-reasoned connections that need verification._
- **What connects `week2-mcp-server`, `run_evals.sh script`, `Quick start (minimum to see something work)` to the rest of the system?**
  _39 weakly-connected nodes found - possible documentation gaps or missing edges._