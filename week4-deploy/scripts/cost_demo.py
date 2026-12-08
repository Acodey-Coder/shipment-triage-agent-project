"""Print before/after cost numbers for README (routing + cache)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "week4-deploy"))

from app.caching import lookup_or_write, prewarm, stats_snapshot  # noqa: E402
from app.routing import estimate_cost_split  # noqa: E402


def main() -> None:
    prewarm()
    for i in range(10):
        lookup_or_write(f"session-{i % 3}")
    routing = estimate_cost_split(80, 20)
    cache = stats_snapshot()["illustrative_input_cost_units"]
    print("=== Model routing (100 calls) ===")
    print(f"Baseline (100% frontier): {routing['baseline_token_units']} token-units")
    print(f"Routed ({routing['split']}): {routing['routed_token_units']} token-units")
    print(f"Reduction: {routing['reduction_pct']}%")
    print("\n=== Prompt cache (illustrative) ===")
    print(f"Baseline input cost units: {cache['baseline']}")
    print(f"With cache: {cache['with_cache']}")
    print(f"Reduction: {cache['reduction_pct']}%")
    print(f"Hit rate: {stats_snapshot()['hit_rate']}")


if __name__ == "__main__":
    main()
