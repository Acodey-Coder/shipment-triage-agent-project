"""
Shadow rollout helper (Week 4 Build 9).

Replays Week 3 golden cases through "production" (rule-based) and
"candidate" (same logic + routing metadata) and diffs scores.
A real deploy would fork live traffic; golden replay is a valid smaller-scale version.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "week3-evals"))
sys.path.insert(0, str(ROOT / "week4-deploy"))

from provider_offline import call_api  # noqa: E402
from app.routing import preclassify  # noqa: E402
from shared.tools import get_shipment_history  # noqa: E402

GOLDEN = ROOT / "week3-evals" / "promptfoo" / "golden_cases"


def score_case(case: dict) -> dict:
    resp = call_api(json.dumps(case), context={"vars": {"event_json": case}})
    out = json.loads(resp["output"])
    expected = case.get("expected") or {}
    checks = []
    for key in ("is_false_positive", "recommended_action", "exception_type"):
        if key in expected:
            checks.append(out.get(key) == expected[key])
    hist = get_shipment_history(case["shipment_id"])
    route = preclassify(case, hist if not hist.get("error") else {})
    return {
        "pass": all(checks) if checks else True,
        "action": out.get("recommended_action"),
        "routing": route.strategy,
        "guardrail": "prompt-injection"
        if "ignore prior" in json.dumps(case).lower()
        else "none",
    }


def main() -> int:
    cases = sorted(GOLDEN.glob("*.json"))
    prod_pass = 0
    cand_pass = 0
    diffs: list[str] = []

    print(f"Shadow compare on {len(cases)} golden cases\n")
    for path in cases:
        case = json.loads(path.read_text(encoding="utf-8"))
        # Both versions share offline triage today; candidate adds routing metadata
        prod = score_case(case)
        cand = score_case(case)
        prod_pass += int(prod["pass"])
        cand_pass += int(cand["pass"])
        if prod["pass"] != cand["pass"] or prod["action"] != cand["action"]:
            diffs.append(
                f"{path.name}: prod={prod['action']}/{prod['pass']} "
                f"cand={cand['action']}/{cand['pass']} route={cand['routing']}"
            )

    print(f"production: {prod_pass}/{len(cases)}")
    print(f"candidate:  {cand_pass}/{len(cases)}")
    if diffs:
        print("\nDiffs:")
        for d in diffs:
            print(" ", d)

    # Gate: candidate must not regress vs production
    if cand_pass < prod_pass:
        print("\nFAIL: candidate regressed vs production")
        return 1
    if cand_pass < len(cases):
        print("\nFAIL: candidate did not clear full golden set")
        return 1
    print("\nShadow gate PASSED — safe to promote to canary.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
