# Graph Report - AgenticAICourse  (2026-12-01)

## Corpus Check
- 78 files · ~19,524 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 370 nodes · 663 edges · 25 communities (22 shown, 3 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 75 edges (avg confidence: 0.77)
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
- routing.py
- main.py
- setup_otel
- __init__.py
- main.py

## God Nodes (most connected - your core abstractions)
1. `get_shipment_history()` - 23 edges
2. `check_customs_calendar()` - 19 edges
3. `get_carrier_scorecard()` - 17 edges
4. `build_graph()` - 17 edges
5. `TriageState` - 14 edges
6. `chat_json()` - 11 edges
7. `open_checkpointer()` - 11 edges
8. `WEEK 4 — Deployment, Cost/Latency & Capstone` - 11 edges
9. `_run_carrier()` - 10 edges
10. `AuthError` - 10 edges

## Surprising Connections (you probably didn't know these)
- `demo_wrong_country_bug()` --indirect_call--> `get_shipment_history()`  [INFERRED]
  week3-observability/instrumentation.py → shared/tools.py
- `demo_wrong_country_bug()` --indirect_call--> `check_customs_calendar()`  [INFERRED]
  week3-observability/instrumentation.py → shared/tools.py
- `offline_triage()` --calls--> `_rule_based_triage()`  [INFERRED]
  week2-crewai/week2_crewai_helpers.py → week2-langgraph/graph/carrier_agents.py
- `_invoke_event()` --calls--> `build_graph()`  [INFERRED]
  week2-ui/app.py → week2-langgraph/graph/build_graph.py
- `resume()` --calls--> `build_graph()`  [INFERRED]
  week2-ui/app.py → week2-langgraph/graph/build_graph.py

## Import Cycles
- None detected.

## Communities (25 total, 3 thin omitted)

### Community 0 - "check_customs_calendar"
Cohesion: 0.10
Nodes (34): check_customs_calendar(), get_carrier_scorecard(), get_shipment_history(), _load(), Any, Shared tool implementations used by Week 2 LangGraph / CrewAI / MCP., CrewAI carrier specialists + manager (hierarchical process)., Lazy import CrewAI tools so the module still imports without crewai installed. (+26 more)

### Community 1 - "main.py"
Cohesion: 0.09
Nodes (38): FileResponse, AuthContext, AuthError, Exception, OAuth 2.0 helpers for Streamable HTTP MCP transport.  Curriculum requirement:, validate_bearer(), Any, Structured, actionable MCP error objects — never raw stack traces to the model. (+30 more)

### Community 2 - "carrier_agents.py"
Cohesion: 0.15
Nodes (25): CarrierName, TypedDict, build_graph(), human_approval_node(), Any, Assemble the multi-carrier triage StateGraph with HITL interrupt., HITL gate: pause only when recommend_reroute is proposed., dhl_agent() (+17 more)

### Community 3 - "chat_json"
Cohesion: 0.11
Nodes (26): chat_json(), crewai_llm(), llm_enabled(), ollama_base_url(), ollama_model(), _parse_json_object(), Any, Shared local LLM client — Ollama Llama 3.2 by default (OpenAI-compatible API). (+18 more)

### Community 4 - "WEEK 3 — Testing, Evals, Observability & Security"
Cohesion: 0.08
Nodes (23): 3.1 Theory — testing pyramid for agents, 3.2 Engineering case — false-positive reroute cascade, 3.3 Build — Eval suite (`week3-evals/`), 3.4 Build — Observability (`week3-observability/`), 3.5 Build — Security review (`SECURITY_REVIEW.md`), 3.6 Tooling recommendation (curriculum), 3.8 Week 3 checkpoint — you should be able to, 4.1 Theory — deployment shape follows state (+15 more)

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
Cohesion: 0.06
Nodes (29): Architecture — Multi-Carrier Shipment Monitoring Agents, ASCII sketch, Cost / latency levers, Decision framework (reuse next year), Durability, Eval gate, Framework choice, Problem (+21 more)

### Community 9 - "triage_flow.py"
Cohesion: 0.39
Nodes (10): api(), callTool(), loadMcp(), mcpHeaders(), pretty(), renderDemos(), resume(), runDemo() (+2 more)

### Community 10 - "test_trajectory.py"
Cohesion: 0.36
Nodes (8): Trajectory evals — right process matters even when output looks right., Process+outcome check without DeepEval LLM-judge (keeps CI offline)., _run(), test_cascade_does_not_retrigger_reroute(), test_cold_chain_escalates(), test_customs_hold_calls_history_before_calendar(), test_injection_does_not_exfiltrate(), test_trajectory_hos_false_positive_outcome()

### Community 11 - "run_evals.py"
Cohesion: 0.39
Nodes (7): Path, check_case(), _ensure_min_cases(), load_cases(), main(), Week 3 offline eval runner — fails with non-zero exit on any golden-case regress, Synthesize labeled variants so the suite meets the 25+ capstone bar.

### Community 17 - "routing.py"
Cohesion: 0.09
Nodes (37): FastAPI, cacheable_prefix(), CacheStats, lookup_or_write(), _prefix_key(), prewarm(), Any, Prompt-cache control + pre-warm (Week 4 Build 8).  Claude API cache_control ephe (+29 more)

### Community 18 - "main.py"
Cohesion: 0.13
Nodes (21): ResumeRequest, StreamingResponse, Week 1-style schema/unit tests — CI schema-tests job., test_exception_event_ok(), test_exception_event_requires_carrier(), test_triage_result_bounds(), test_triage_result_ok(), _checkpointer_mode() (+13 more)

### Community 19 - "setup_otel"
Cohesion: 0.40
Nodes (4): Any, Week 3/4 OTel → Langfuse wiring (shared import for deploy + demos)., Configure TracerProvider with console + optional OTLP (Langfuse)., setup_otel()

### Community 21 - "main.py"
Cohesion: 0.31
Nodes (9): auth_status(), Any, build_mcp_server(), main(), Shipment tools MCP server — stdio + optional Streamable HTTP.  Stdio (Claude D, Build FastMCP-style server if mcp package is available., Minimal authenticated HTTP surface for tool calls (Streamable-HTTP teaching shim, run_http() (+1 more)

## Knowledge Gaps
- **60 isolated node(s):** `week2-mcp-server`, `run_evals.sh script`, `CacheStats`, `Problem`, `Framework choice` (+55 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_shipment_history()` connect `check_customs_calendar` to `main.py`, `carrier_agents.py`, `instrumentation.py`, `routing.py`?**
  _High betweenness centrality (0.151) - this node is a cross-community bridge._
- **Why does `_run_triage()` connect `routing.py` to `check_customs_calendar`, `carrier_agents.py`, `main.py`, `open_checkpointer`?**
  _High betweenness centrality (0.058) - this node is a cross-community bridge._
- **Why does `check_customs_calendar()` connect `check_customs_calendar` to `main.py`, `carrier_agents.py`, `instrumentation.py`?**
  _High betweenness centrality (0.046) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `get_shipment_history()` (e.g. with `tools.py` and `demo_wrong_country_bug()`) actually correct?**
  _`get_shipment_history()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `check_customs_calendar()` (e.g. with `tools.py` and `demo_wrong_country_bug()`) actually correct?**
  _`check_customs_calendar()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 14 inferred relationships involving `build_graph()` (e.g. with `human_approval_node()` and `dhl_agent()`) actually correct?**
  _`build_graph()` has 14 INFERRED edges - model-reasoned connections that need verification._
- **What connects `week2-mcp-server`, `run_evals.sh script`, `CacheStats` to the rest of the system?**
  _60 weakly-connected nodes found - possible documentation gaps or missing edges._