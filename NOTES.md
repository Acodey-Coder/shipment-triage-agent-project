# AI Agent Developer Track — Week 2, 3 & 4 Notes

How everything works, what each topic means, and how to run the projects in this folder.

Domain thread (all weeks): **multi-carrier shipment exception monitoring** (DHL / Maersk / regional ground), modeled on real logistics agent use cases.

---

## Quick start (minimum to see something work)

```powershell
cd "C:\Users\MuhammadAnasYousuf\OneDrive - Think Digitally\Desktop\AgenticAICourse"

# Optional API key — demos also run offline with rule-based triage
copy .env.example .env

python -m pip install langgraph anthropic pydantic pytest

# Week 2 web UI (browser — no CMD demos needed)
cd week2-ui
.\run.ps1
# open http://127.0.0.1:8765  → LangGraph demos + MCP tools tabs

# Week 2 LangGraph CLI (optional)
$env:USE_MEMORY_CHECKPOINTER="1"
python week2-langgraph\main.py --list
python week2-langgraph\main.py --demo customs
python week2-langgraph\main.py --demo cascade
# HITL interrupt + resume (same process — works with MemorySaver)
python week2-langgraph\main.py --hitl --decision approved
# Cross-process resume needs Postgres (docker compose up -d), then:
# python week2-langgraph\main.py --demo reroute
# python week2-langgraph\main.py --resume <THREAD_ID> --decision approved

# Week 2 CrewAI flow (offline OK)
python week2-crewai\main.py --mode flow --demo cold_chain

# Week 3 evals (must exit 0)
python week3-evals\run_evals.py

# Week 3 observability bug-hunt demo
python week3-observability\instrumentation.py

# Week 4 FastAPI (offline)
$env:USE_LOCAL_LLM="0"
$env:PYTHONPATH=".;week2-langgraph;week4-deploy"
python -m uvicorn app.main:app --app-dir week4-deploy --host 127.0.0.1 --port 8000
```

---

## What’s going on (big picture)

```
EDI 214 / IoT exception event
        │
        ▼
   Supervisor (routes by carrier — cheap, no LLM)
        │
   ┌────┼──────────────┐
   ▼    ▼              ▼
 DHL  Maersk   Regional Ground
 specialist agents (tools + carrier quirks)
        │
        ▼
 Structured triage JSON
        │
        ▼
 If recommend_reroute → HUMAN APPROVAL (interrupt + checkpoint)
        │
        ▼
 Evals + traces + security review (Week 3) before production
```

Week 1 (in the course doc) built a **single** triage agent.  
Week 2 makes it **multi-agent + durable + MCP**.  
Week 3 makes sure it’s **tested, observable, and safe**.  
Week 4 **deploys** it (Docker, CI eval gates, routing/caching) as the portfolio capstone.

---

# WEEK 2 — Memory, Multi-Agent Orchestration & MCP

## 2.1 Theory — three kinds of “memory” (don’t mix them up)

| Kind | What it is | Example in this project |
|---|---|---|
| **Context-window memory** | Current conversation / tool-call history for one run | Messages inside one graph invoke |
| **Cross-run / long-term memory** | Facts that should persist across separate jobs | “This shipment had a false-positive HE last month” (RedisStore in curriculum; not required for local demos) |
| **Durable execution state / checkpoints** | Exact graph position so you can resume after crash or human wait | `PostgresSaver` / `MemorySaver` + `thread_id` + `interrupt()` |

**Multi-agent patterns (simple → complex):**

1. **Sequential / pipeline** — A → B  
2. **Supervisor** — router picks a specialist (what we built)  
3. **Swarm** — peers hand off to each other  
4. **Hierarchical** — supervisor of swarms / subgraphs  

Curriculum tip: route with **code** when the carrier is already known; don’t waste an LLM call on routing.

## 2.2 Engineering case

Real ops watch **many carriers**. Each has quirks:

- DHL `HE` near Lunar New Year / US holidays → often backlog, not seizure  
- Maersk cold-chain IoT breach → escalate immediately  
- Regional `XL` with HOS rest-break notes → false positive  
- **Cascade failure:** agent reroutes → new scan gap → second agent thinks it’s a new exception → second reroute  

Shared memory + HITL before money-moving actions (`recommend_reroute`) are the fix.

## 2.3 Build — LangGraph multi-agent (`week2-langgraph/`)

### Project layout

```
week2-langgraph/
  graph/state.py          # TriageState + ExceptionEvent
  graph/supervisor.py     # deterministic route_to_carrier / select_carrier
  graph/carrier_agents.py # dhl / maersk / regional nodes
  graph/checkpointer.py   # Postgres or MemorySaver
  graph/build_graph.py    # StateGraph + human_approval interrupt
  main.py                 # demos + resume CLI
  docker-compose.yml      # Postgres for durable checkpoints
  requirements.txt
```

### What’s happening in the graph

1. `START → route` — logs which carrier  
2. Conditional edges → `dhl` | `maersk` | `regional_ground`  
3. Specialist loads tools from `shared/tools.py` (fixtures)  
4. Produces `triage_result`  
5. `human_approval` — if action is `recommend_reroute`, calls `interrupt(...)` and **pauses**  
6. You resume with the **same `thread_id`** via `Command(resume={"decision": "approved"})`  

That last part is the real lesson: durability only counts if it survives a process restart (Postgres). MemorySaver is fine for learning the API.

### How to run

```powershell
cd week2-langgraph
pip install -r requirements.txt

# A) Fast path — in-memory checkpoints
$env:USE_MEMORY_CHECKPOINTER="1"
python main.py --demo customs
python main.py --demo lunar
python main.py --demo cold_chain
python main.py --demo hos
python main.py --demo cascade
python main.py --demo reroute

# B) Durable path — Postgres
docker compose up -d
$env:USE_MEMORY_CHECKPOINTER="0"
$env:POSTGRES_URI="postgresql://agent:agent@localhost:5432/agentdb"
python main.py --demo reroute
# Note thread_id from output, kill the terminal if you want, then:
python main.py --resume <THREAD_ID> --decision approved
```

Optional: set `ANTHROPIC_API_KEY` to use Claude for specialist reasoning. Without it, **rule-based triage** still exercises the full graph, HITL, and cascade logic.

### Demos cheat sheet

| Demo | Shipment | Expected idea |
|---|---|---|
| `customs` | SHP-DHL-1001 | Holiday HE → false positive → notify |
| `lunar` | SHP-DHL-1002 | Lunar New Year HE → false positive |
| `cold_chain` | SHP-MAE-2002 | Temp breach → escalate_carrier |
| `hos` | SHP-RG-3002 | Rest break → no_action |
| `cascade` | SHP-DHL-CASCADE | Prior reroute → do **not** reroute again |
| `reroute` | SHP-RG-3001 | Missed scan → recommend_reroute → **HITL pause** |

## 2.4 Build — CrewAI (`week2-crewai/`)

Two versions of the **same** problem (so comparison is fair):

| Version | Style | Path |
|---|---|---|
| **Crew** | Autonomous manager delegates to specialists | `crew_version/` |
| **Flow** | Deterministic `@start` / `@router` / `@listen` | `flow_version/` |

```powershell
cd week2-crewai
pip install -r requirements.txt   # optional — offline mode works without CrewAI

python main.py --mode flow --demo customs
python main.py --mode flow --demo cascade
python main.py --mode crew --demo cold_chain   # needs crewai + API key for full LLM crew
```

**What to notice for the Week 2.6 writeup:**  
CrewAI Crew = more “role/backstory” autonomy, often more tokens / opaque delegation.  
Flow (and LangGraph) = you own the control edges. Time both; that number is your data point.

## 2.5 Build — MCP server (`week2-mcp-server/`)

**MCP (Model Context Protocol)** = standard way for *any* agent framework to talk to tools/data. Write tools once; connect from Claude Desktop, Claude Code, Inspector, LangGraph, etc.

### Important 2026-spec ideas (from the course)

- **Stateless core** — no sticky sessions; put state in *your* store (`basket_id`-style handles)  
- **Auth hardened** — OAuth, **iss validation**, scopes  
- **Tools vs resources** — tools = actions; resources = read-only data (`scorecard://dhl`)  
- **JSON Schema 2020-12** with `$defs` reuse  
- **Never ship unauthenticated HTTP MCP** (real CVE class — see security notes)

### Layout

```
week2-mcp-server/
  server/main.py      # stdio FastMCP + authenticated HTTP teaching server
  server/tools.py     # schemas + handlers
  server/resources.py # carrier scorecards
  server/auth.py      # Bearer + iss + scopes
  server/errors.py    # structured errors for the model
  tests/test_tools.py
```

### How to run

```powershell
cd week2-mcp-server
pip install mcp fastapi uvicorn pytest

# Dump schemas
python -m server.main --dump-schemas

# Unit tests (no Inspector needed)
pytest tests -v

# Stdio MCP (for Claude Desktop / Inspector)
python -m server.main

# Authenticated HTTP
python -m server.main --http --port 8080
# Then:
# curl -H "Authorization: Bearer dev-token-shipment-read" http://127.0.0.1:8080/tools
```

### Test against real MCP clients (curriculum)

1. **MCP Inspector:** `npx @modelcontextprotocol/inspector` → UI `localhost:6274`  
2. **Claude Code** — connect stdio server, confirm tool discovery + call  
3. **Claude Desktop** — same config; connection errors often show up faster here  

Example Inspector / Desktop config idea:

```json
{
  "mcpServers": {
    "shipment-tools": {
      "command": "python",
      "args": ["-m", "server.main"],
      "cwd": "C:/Users/.../AgenticAICourse/week2-mcp-server"
    }
  }
}
```

## 2.6–2.7 Comparison & industry variations (read + write)

- **Retail:** carrier specialist → region/DC specialist  
- **Manufacturing:** specialists by supplier tier  
- **Control tower:** your MCP server becomes the shared tool surface for UIs / NL-to-SQL agents  

## 2.8 Week 2 checkpoint — you should be able to

- [ ] Explain context vs long-term vs checkpoint memory  
- [ ] Prove HITL interrupt resumes after restart (Postgres)  
- [ ] Build same workflow in LangGraph **and** CrewAI  
- [ ] Build/auth/test an MCP server against more than one client  

---

# WEEK 3 — Testing, Evals, Observability & Security

## 3.1 Theory — testing pyramid for agents

Agents are **non-deterministic**. Same input ≠ same output. New layers:

| Layer | Question | Where here |
|---|---|---|
| Schema / unit | Does shape/error code validate? | `week2-mcp-server/tests` |
| **Trajectory** evals | Right tools, right **order**, right args? | `deepeval/test_trajectory.py` |
| **Outcome** evals | Final JSON acceptable vs golden set? | `run_evals.py` + golden_cases |
| Adversarial / red-team | Injection, excessive agency, PII leak? | `prompt_injection_notes.json` + promptfoo redteam |

**Lethal trifecta** (Willison): private data + untrusted content + exfiltration path.  
Any two alone can be OK. All three at once = dangerous. Our agents already have (a); freeform EDI notes are (b); adding `notify_customer` adds (c).

## 3.2 Engineering case — false-positive reroute cascade

Bad `recommend_reroute` isn’t one bug — it **creates** the next exception signal.  
Evals must include cascade cases. Observability must let you replay the multi-hop decision. Security must stop attackers from *inducing* the cascade via poisoned notes.

## 3.3 Build — Eval suite (`week3-evals/`)

```
week3-evals/
  promptfoo/
    promptfooconfig.yaml
    golden_cases/          # hand-labeled + auto-expanded to 20+
  deepeval/
    test_trajectory.py
  provider_offline.py      # same triage logic as LangGraph rules
  run_evals.py             # CI-friendly, non-zero on fail
  run_evals.sh
```

### How to run

```powershell
# From repo root — this is the main gate
python week3-evals\run_evals.py

# Trajectory-focused pytest
pytest week3-evals\deepeval -v

# Optional: promptfoo CLI if installed
# cd week3-evals\promptfoo
# promptfoo eval -c promptfooconfig.yaml
```

Golden cases cover: genuine exceptions, false positives, ambiguous/HITL, **cascade**, and **prompt injection** in notes.

## 3.4 Build — Observability (`week3-observability/`)

Problem: wrong triage three hops deep (supervisor → specialist → tool). You need **one `trace_id`** tying:

- agent span (`gen_ai.agent.*`)  
- tool span (`gen_ai.tool.*`)  
- LLM span (`gen_ai.request.model`, token usage)  

Langfuse is recommended because it can ingest **OpenTelemetry** `gen_ai.*` attributes (less lock-in than proprietary-only callbacks).

```powershell
pip install opentelemetry-sdk opentelemetry-exporter-otlp
python week3-observability\instrumentation.py
```

This script **injects a bug on purpose**: regional path calls `check_customs_calendar` with `country_code=DE` while the shipment destination is `US-CA`. Practice finding that from span attributes alone.

Point at Langfuse Cloud / self-host by setting:

```powershell
$env:OTEL_EXPORTER_OTLP_ENDPOINT="https://your-langfuse-otlp-endpoint"
```

**PII rule:** don’t log raw customer fields by default — `redact()` strips `customer` / `email` / etc.

## 3.5 Build — Security review (`SECURITY_REVIEW.md`)

This is a real deliverable for the Week 4 capstone. It covers:

1. Lethal-trifecta mapping for *your* tools  
2. Least-privilege / SDK permission inheritance  
3. Secrets (no keys in repo; short-lived tokens)  
4. Sandboxing for future code-exec / SQL tools  
5. Prompt-injection red-team results  
6. MCP supply-chain / unauthenticated endpoint checks (CVEs cited in the review)

Open `SECURITY_REVIEW.md` and treat the checklist at the bottom as your Week 3 gate.

## 3.6 Tooling recommendation (curriculum)

| Job | Tool |
|---|---|
| CI regression + red-team | **promptfoo** |
| Trajectory asserts in pytest | **DeepEval** |
| Tracing | **Langfuse** (OTel-native) |

## 3.8 Week 3 checkpoint — you should be able to

- [ ] Catch wrong *process* even when output looks OK  
- [ ] Debug a multi-hop failure from a trace alone  
- [ ] Produce a security review with trifecta + concrete CVE justification  
- [ ] Name a mitigation for permission-inheritance style bugs  

---

---

# WEEK 4 — Deployment, Cost/Latency & Capstone

## 4.1 Theory — deployment shape follows state

Your Week 2 graph has **long-lived HITL interrupts**. That needs either a long-running process with durable checkpoints or serverless that reconnects to externalized Postgres/Redis on every cold start. The **checkpoint** is the durability unit, not the process.

CI for agents ≠ one green trace. Pattern: **shadow → canary (1–5%) → percentage → full**, with eval scores on the same span as routing headers (`x-agentcc-routing-strategy`, `x-agentcc-guardrail-triggered`).

Cost/latency levers (in order): prompt caching → model routing/fallback → parallel read-only tools → streaming for perceived latency.

## 4.2 Build — `week4-deploy/`

```
week4-deploy/
  Dockerfile
  docker-compose.yml      # app + postgres (+ langfuse profile)
  app/
    main.py               # FastAPI: triage, resume, stream, prewarm
    routing.py            # cheap vs frontier vs degraded
    caching.py            # cache_control + pre-warm
    concurrency.py        # parallel read-only tools
    schemas.py            # Pydantic TriageResult
  scripts/
    shadow_compare.py     # golden replay prod vs candidate
    cost_demo.py          # before/after numbers for README
```

```powershell
pip install -r week4-deploy\requirements.txt
$env:USE_MEMORY_CHECKPOINTER="1"
$env:USE_LOCAL_LLM="0"
$env:PYTHONPATH=".;week2-langgraph;week4-deploy"
python -m uvicorn app.main:app --app-dir week4-deploy --port 8000

# Pre-warm + cost demo
python week4-deploy\scripts\cost_demo.py
python week4-deploy\scripts\shadow_compare.py

# Durable path
cd week4-deploy
docker compose up -d --build
```

Example triage body:

```json
{
  "event": {
    "shipment_id": "SHP-RG-3001",
    "carrier": "regional_ground",
    "event_code": "XL",
    "raw_payload": {"missed_scan": true}
  }
}
```

Expect `status: paused` → resume with `POST /v1/triage/resume` `{ "thread_id": "...", "decision": "approved" }`.

## 4.3 CI/CD

| Workflow | Job | Gate |
|---|---|---|
| `agent-ci.yml` | schema-tests | `pytest tests/schema` |
| | trajectory-and-regression-evals | deepeval pytest + `run_evals.py` |
| | security-scan | injection golden + SECURITY_REVIEW present |
| `deploy.yml` | shadow → canary → full | `shadow_compare.py` then documented promote |

## 4.4 Capstone checklist

- [x] Ingest EDI-style events through API (MCP tools still in `week2-mcp-server`)
- [x] Supervisor → 3 carrier specialists
- [x] Schema-validated TriageResult
- [x] Durable HITL for `recommend_reroute`
- [x] OTel/Langfuse wiring (`observability/otel_config.py`)
- [x] CI gates on evals
- [x] Container + externalized state
- [x] Cost lever demo (routing + cache) with numbers in README
- [x] README + ARCHITECTURE.md + SECURITY_REVIEW.md

## 4.5–4.6 Decision framework & final checkpoint

Five questions in ARCHITECTURE.md: state fit, control vs velocity, durability, ecosystem maturity, MCP/A2A interop. Capstone evidence is this repo — another engineer should understand it from README alone.

---

## Shared fixtures & tools

```
shared/
  tools.py                 # get_shipment_history, check_customs_calendar, get_carrier_scorecard
  fixtures/
    shipments.json
    customs_calendar.json
    carrier_scorecards.json
```

All Week 2/3/4 projects import these so LangGraph, CrewAI, MCP, evals, and deploy stay consistent.

---

## EDI-ish event codes used in fixtures

| Code | Meaning (teaching set) |
|---|---|
| PU | Pickup |
| AR | Arrival |
| DL | Delivered |
| XL | Explain late / delay |
| HE | Held (customs) |
| AD | ETA updated |
| RT | Rerouted |
| IOT | IoT / temp reading |

---

## Recommended study order

1. Read Week 2 theory in the course `.docx` (memory + patterns)  
2. Run LangGraph demos offline → then Postgres HITL resume  
3. Run CrewAI flow offline → optionally full Crew with API key  
4. Run MCP unit tests → Inspector → HTTP with auth  
5. Read Week 3 testing pyramid + lethal trifecta  
6. Run `run_evals.py` until green; add your own golden case  
7. Run observability bug demo; write what the trace showed  
8. Flesh out / sign the `SECURITY_REVIEW.md` checklist  
9. Start Week 4 API offline → cost_demo → shadow_compare  
10. `docker compose` kill-and-resume; skim `agent-ci.yml`  

---

## Dependencies cheat sheet

| Area | Install |
|---|---|
| LangGraph | `pip install -r week2-langgraph/requirements.txt` |
| CrewAI | `pip install -r week2-crewai/requirements.txt` |
| MCP | `pip install mcp fastapi uvicorn pytest` |
| Evals | `pip install pytest` (+ optional `promptfoo`, `deepeval`) |
| OTel | `pip install opentelemetry-sdk opentelemetry-exporter-otlp` |
| Week 4 API | `pip install -r week4-deploy/requirements.txt` |

Python **3.11+** recommended.

---

## Course document

Source curriculum: `AI Agent Developer Track (3).docx`  
This repo implements **Week 2, Week 3, and Week 4** hands-on builds from that document, with offline-friendly fallbacks so you can learn the architecture before wiring live model keys.
