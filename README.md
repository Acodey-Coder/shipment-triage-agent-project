# Shipment Monitoring Agents — Capstone (Weeks 2–4)

Multi-carrier **shipment exception triage** (DHL / Maersk / regional ground): supervisor → specialists → schema-validated `TriageResult`, HITL before `recommend_reroute`, evals + OTel traces, Docker deploy with model routing and prompt-cache pre-warm.

## Problem (one paragraph)

Ops teams drown in EDI-214 / IoT exception noise. Holiday customs holds and HOS rest breaks look like real delays; a false `recommend_reroute` creates a cascade (reroute → scan gap → second agent re-triggers). This system routes by carrier in code, applies carrier-specific triage, blocks money-moving actions behind a durable human interrupt, and gates every PR on golden-case + trajectory + injection checks.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full sketch and framework rationale (LangGraph selected over CrewAI Crew for durable HITL + deterministic routing).

```
Event → FastAPI → router(cheap|frontier) → LangGraph supervisor → carrier agent
      → TriageResult → HITL if reroute → OTel/Langfuse → CI eval gate
```

## Layout

| Folder | Week | What |
|---|---|---|
| `week2-langgraph/` | 2 | Multi-agent graph + Postgres HITL |
| `week2-crewai/` | 2 | Same problem as Crew + Flow |
| `week2-mcp-server/` | 2 | Authenticated MCP tools/resources |
| `week2-ui/` | 2 | **Browser web UI** for LangGraph + MCP |
| `week3-evals/` | 3 | 25+ golden cases, trajectory tests |
| `week3-observability/` | 3 | OTel GenAI spans + bug-hunt |
| `week4-deploy/` | 4 | FastAPI, Docker, routing/caching/CI |
| `SECURITY_REVIEW.md` | 3–4 | Lethal trifecta + MCP CVEs |
| `NOTES.md` | — | How to run each week |

## Quick start

```powershell
cd "C:\Users\MuhammadAnasYousuf\OneDrive - Think Digitally\Desktop\AgenticAICourse"
copy .env.example .env

# Offline LangGraph demos
$env:USE_MEMORY_CHECKPOINTER="1"
$env:USE_LOCAL_LLM="0"
python week2-langgraph\main.py --demo customs
python week2-langgraph\main.py --hitl --decision approved

# Week 3 eval gate (must exit 0)
python week3-evals\run_evals.py
pytest week3-evals\deepeval -v
pytest tests\schema -v

# Week 4 API (memory checkpointer, no Docker)
pip install -r week4-deploy\requirements.txt
$env:PYTHONPATH=".;week2-langgraph;week4-deploy"
python -m uvicorn app.main:app --app-dir week4-deploy --host 127.0.0.1 --port 8000
# then: POST http://127.0.0.1:8000/v1/triage
```

### Week 4 container + kill-and-resume

```powershell
cd week4-deploy
docker compose up -d --build
# Triage a reroute event → status=paused → note thread_id
# docker compose restart app
# POST /v1/triage/resume with same thread_id
```

## Eval suite

| Layer | Command | Role |
|---|---|---|
| Schema | `pytest tests/schema -v` | Pydantic shapes |
| Trajectory | `pytest week3-evals/deepeval -v` | Tool order / process |
| Outcome | `python week3-evals/run_evals.py` | 25+ golden cases |
| Shadow | `python week4-deploy/scripts/shadow_compare.py` | Prod vs candidate |
| CI | `.github/workflows/agent-ci.yml` | Blocks merge on fail |

Current offline pass target: **100%** of golden cases + trajectory tests with `USE_LOCAL_LLM=0`.

## Cost before / after (illustrative)

```powershell
python week4-deploy\scripts\cost_demo.py
```

| Lever | Baseline | Optimized | Reduction |
|---|---|---|---|
| Model routing (80% cheap / 20% frontier) | 100k token-units | 36k | **64%** |
| Prompt cache (after pre-warm hits) | 1.0× input | ~0.1–0.3× on hits | up to **~90%** on cached prefix |

Measure with your provider in production; these numbers are the teaching demo from `routing.estimate_cost_split` + cache hit accounting.

## Security

Summary of [SECURITY_REVIEW.md](SECURITY_REVIEW.md):

- Lethal trifecta gated — no notify/exfil tool without taint+HITL  
- MCP HTTP requires Bearer + iss + scopes (CVE-2026-33032 class)  
- Injection golden case must stay green in CI  
- Containers: resource limits, ephemeral tmp, no baked secrets  

## Framework decision (portable checklist)

State fit → control vs velocity → durability proof → ecosystem maturity → MCP/A2A interop. Full write-up in ARCHITECTURE.md § Decision framework.
