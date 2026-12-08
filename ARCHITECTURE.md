# Architecture — Multi-Carrier Shipment Monitoring Agents

## Problem

Logistics ops monitor EDI-214 / IoT exception events across **DHL, Maersk, and regional ground**. False positives (holiday customs HE, HOS rest breaks, port congestion) are common; a bad `recommend_reroute` creates a **cascade** (reroute → scan gap → second agent re-triggers). The system must triage with carrier specialists, require **human approval** before money-moving actions, and survive process restarts.

## Framework choice

| Option | Fit for this system | Decision |
|---|---|---|
| Raw ReAct loop | Fine for single-turn triage; weak on durable HITL | Used in Week 1 learning only |
| Claude Agent SDK | Fast tool loop; session durability needs SessionStore | Good for thin agents |
| **LangGraph** | Explicit graph, Postgres checkpoints, `interrupt()` | **Selected for production path** |
| CrewAI Crew | Fast to prototype; less deterministic routing | Kept as comparison (`week2-crewai`) |
| CrewAI Flow | Deterministic edges; similar control to LangGraph | Viable alternative |

**Why LangGraph for the capstone:** we need cycles/branches, a durable human-approval interrupt that survives container kill/restart, and deterministic supervisor routing (carrier is already known — no LLM for routing). Week 2 comparison: Flow/LangGraph own the control edges; Crew costs more tokens with opaque delegation.

## ASCII sketch

```
EDI 214 / IoT exception
        │
        ▼
   FastAPI /v1/triage   (week4-deploy)
        │  routing.py → cheap|frontier|rules
        │  caching.py → ephemeral prefix + prewarm
        ▼
   Supervisor (code router — no LLM)
        │
   ┌────┼──────────────┐
   ▼    ▼              ▼
 DHL  Maersk   Regional Ground
   │    │              │
   └────┴──────┬───────┘
               ▼
        TriageResult (Pydantic)
               │
               ▼
   recommend_reroute? ──yes──► interrupt() + Postgres checkpoint
               │                         │
               no                        ▼
               ▼                  HITL /v1/triage/resume
           complete                      │
               │                         ▼
               └──────────► OTel/Langfuse trace (one trace_id)
```

## Repo map (this course folder = capstone)

| Path | Role |
|---|---|
| `week2-langgraph/` | Supervisor + specialists + HITL graph |
| `week2-mcp-server/` | Authenticated MCP tools/resources |
| `week2-crewai/` | Comparison implementation |
| `week3-evals/` | Golden cases, trajectory tests, promptfoo |
| `week3-observability/` | OTel GenAI spans + bug-hunt demo |
| `week4-deploy/` | FastAPI, Docker, routing/caching/concurrency |
| `.github/workflows/` | Eval-gated CI + shadow/canary deploy |
| `SECURITY_REVIEW.md` | Lethal-trifecta + MCP CVE review |
| `shared/` | Fixtures + tools shared across weeks |

## Durability

- Checkpoints: `PostgresSaver` (compose) or `MemorySaver` (local demos).
- Kill-and-resume: start triage → pause on reroute → `docker compose restart app` → `/v1/triage/resume` with same `thread_id`.
- Containers: CPU/mem limits, `tmpfs` for `/tmp/agent`, no secrets in image.

## Cost / latency levers

1. **Prompt caching** — stable system+tools marked `cache_control: ephemeral`; pre-warm on deploy.
2. **Model routing** — routine HE/HOS/congestion → cheap; reroute/cold-chain/uncertain → frontier; explicit `rule_based` degraded fallback.
3. **Concurrency** — read-only tool fan-out; writes sequential.
4. **Streaming** — `/v1/triage/stream` SSE for perceived latency in HITL UI.

## Decision framework (reuse next year)

1. **State model fit** — cycles/HITL → graph; shallow tool loop → thin SDK  
2. **Control vs velocity** — Crews prototype faster; graphs buy reproducibility  
3. **Durability** — multi-hour human wait? Verify checkpoint round-trip  
4. **Ecosystem maturity** — semver, issue velocity, production support story  
5. **Protocol interop** — MCP/A2A native vs proprietary tool lock-in  

## Eval gate

CI runs schema tests → trajectory pytest → `run_evals.py` (25+ golden cases) → injection security check. Deploy workflow shadows golden set (prod vs candidate) before canary/full.
