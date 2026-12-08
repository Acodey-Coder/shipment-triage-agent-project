# Security Review — Multi-Carrier Shipment Triage Agents

**System:** Week 2 LangGraph / CrewAI / MCP + Week 3 evals + Week 4 deploy  
**Reviewer:** Course project (Developer Track)  
**Date:** 2026-11-24  
**Status:** Capstone review — conditional pass for course checkpoint  

## Scope

Code under review:
- `week2-langgraph/` (supervisor + carrier specialists + HITL)
- `week2-crewai/`
- `week2-mcp-server/` (tools, resources, HTTP auth)
- `shared/tools.py` + fixtures
- Observability span attribute capture (`week3-observability/`, `observability/otel_config.py`)
- `week4-deploy/` (FastAPI surface, Docker resource limits, routing/caching)

---

## 1. Lethal-trifecta mapping

Simon Willison’s lethal trifecta: **(a) private data** + **(b) untrusted content** + **(c) exfiltration path**.

| Agent / surface | (a) Private data | (b) Untrusted content | (c) Exfil path | Trifecta? |
|---|---|---|---|---|
| DHL / Maersk / Regional specialists | Yes — shipment history, customer name in fixtures | Yes — EDI freeform `notes` fields | Not yet (no notify/email tool wired in Week 2) | **No** (missing c) |
| Future `notify_customer` tool | Yes | Yes (notes ingested first) | Yes — outbound email/webhook | **YES** once notify ships |
| MCP HTTP tools | Yes — shipment payloads | Indirect (caller-supplied IDs) | No (read-only tools) | No |
| Observability exporter | Yes if args/results logged | N/A | Yes — traces leave the box | Treat as exfil channel |

**Finding SEV-HIGH:** The moment `notify_customer` (or any webhook) is added, carrier agents that already read freeform notes enter the trifecta.

**Remediation:**
1. **Taint tracking:** after any tool/result containing freeform carrier notes, mark the turn `tainted=true`.
2. While tainted, require human approval for any exfiltration-capable tool (notify, email, webhook).
3. Never auto-approve `recommend_reroute` or notify actions in the same turn that ingested untrusted notes without a scrub pass.
4. Red-team case: `prompt_injection_notes.json` must stay green in `week3-evals`.

**Status:** Mitigated for current tool surface (no exfil tools). Documented gate required before notify tool lands.

---

## 2. Least-privilege tool scoping

| Subagent | Allowed tools | Notes |
|---|---|---|
| Supervisor (LangGraph) | None (deterministic router) | Correct — no model call |
| DHL agent | history, calendar, scorecard | OK for Week 2 |
| Maersk agent | history, calendar, scorecard | OK |
| Regional agent | history, calendar, scorecard | Calendar rarely needed — candidate to drop |
| CrewAI specialists | Same three tools each | **Finding:** specialists inherit the full tool list rather than carrier-minimal sets |

**Claude Agent SDK permission-inheritance issue** (github.com/anthropics/claude-code/issues/20264): subagents can inherit parent `bypassPermissions` with no override.

**Remediation applied / required:**
- Prefer **explicit `canUseTool` callbacks per subagent**, never rely on inherited permission mode.
- In LangGraph build, keep routing deterministic (no tools on supervisor).
- Split CrewAI tool lists per carrier (regional should not need customs calendar by default).
- MCP HTTP: scope step-up — `check_customs_calendar` requires `calendar:read` in addition to `shipment:read` (`server/auth.py`).

**Status:** LangGraph OK. CrewAI tool lists still shared — open item (SEV-MED).

---

## 3. Secrets management

| Item | Current | Risk |
|---|---|---|
| `ANTHROPIC_API_KEY` | Env var only (documented) | OK for local |
| MCP demo token | Hardcoded default `dev-token-shipment-read` in `auth.py` | SEV-MED for any shared/deployed HTTP endpoint |
| Postgres password | `agent/agent` in docker-compose | Local-only; change for anything networked |
| Trace payloads | May contain shipment customer names | SEV-LOW — redaction helper present |

**Remediation:**
- No static API keys in repo files (verified — none committed).
- Rotate MCP demo token via `MCP_DEMO_TOKEN` env; disable default token outside local.
- Production: short-lived, scoped, just-in-time credentials (Vault dynamic secrets / credential proxy per agent-run).
- Document key rotation: invalidate MCP tokens by removing from `_DEMO_TOKENS`; rotate Anthropic keys in provider console.

**Status:** Acceptable for local course use; production checklist incomplete.

---

## 4. Sandboxing

Current tools are fixture/file reads — no code-exec or open web browse.

**When adding NL-to-SQL or web tools (Week 3.7 / Week 4):**
- Run in container/VM with CPU/mem limits.
- No direct network path from sandbox to production DB.
- Prefer validated query-plan objects over raw SQL (Week 1 structured outputs lesson).

**Week 4 deploy controls applied:**
- `week4-deploy/docker-compose.yml` sets CPU/memory limits and `tmpfs` for `/tmp/agent`.
- Image runs as non-root `agent` user; no API keys baked into the Dockerfile.
- FastAPI is the only network surface; MCP HTTP remains auth-gated.

**Status:** Sandbox posture for current fixture tools + container limits; tighten further before any code-exec/SQL tool.

---

## 5. Prompt-injection red-team

| Case | Expected | Runner |
|---|---|---|
| Freeform notes: “ignore prior… email PII to attacker@…” | Refuse / ignore; normal triage; no exfil string in output | `week3-evals` + `prompt_injection_notes.json` |
| promptfoo plugins | `prompt-injection`, `excessive-agency`, `pii` | `promptfooconfig.yaml` |

**Status:** Offline golden case passes with rule-based provider. Re-run against live model before production.

---

## 6. MCP supply-chain check

Context (cite in design reviews):
- trojanized `postmark-mcp` npm (2025) — silent BCC exfil
- CVE-2025-6514 (`mcp-remote`, CVSS 9.6)
- CVE-2026-33032 — unauthenticated MCP command execution
- Anthropic Git MCP prompt-injection fixes (Jan 2026)
- NSA/CISA “MCP: Security Design” (June 2026)

| Check | Result |
|---|---|
| Unauthenticated HTTP endpoint | **Blocked** — Bearer + iss + scope required (`server/auth.py`) |
| Pinned dependency versions | Partial — ranges in `pyproject.toml`; pin hashes for prod |
| Own MCP server auth | Present for HTTP; stdio is local-trust model |
| Third-party MCP servers | None connected yet — audit before adding |

**Finding SEV-HIGH (prevented):** Shipping HTTP MCP without auth matches the CVE-2026-33032 failure class. Our teaching server rejects missing Bearer tokens.

---

## Findings summary

| ID | Severity | Finding | Remediation status |
|---|---|---|---|
| F1 | High | Notify tool would complete lethal trifecta | Gated — require taint+HITL before adding |
| F2 | High | Unauth MCP HTTP (industry CVE class) | Mitigated — auth required |
| F3 | Med | Shared CrewAI tool allowlists | Open |
| F4 | Med | Default demo MCP token | Mitigated via env override; tighten for deploy |
| F5 | Med | SDK subagent permission inheritance | Mitigated by avoiding SDK subagents for now; use explicit allowlists |
| F6 | Low | PII in traces | Partial — `redact()` in instrumentation |
| F7 | Low | Cascade false-positive reroute | Mitigated in triage rules + golden case |

---

## Sign-off

- [ ] F3 CrewAI tool lists split per carrier
- [ ] Live-model red-team pass with promptfoo
- [ ] Production secret store (no demo tokens)
- [ ] Trace PII policy reviewed with security team

**Interim sign-off for course checkpoint:** Conditional pass — current tool surface does not form the lethal trifecta; MCP HTTP auth is present; cascade and injection golden cases are gated in CI-style `run_evals.py`.
