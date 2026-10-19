"""Folder 16 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/01_solutions.py

- Challenge 1: Exponential backoff retry mechanism inside ToolRegistry for transient failures.
- Challenge 2: Dynamic tool-pruning middleware when token budget reaches critical threshold.
"""

import json
import time
from collections.abc import Callable
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Resilient ToolRegistry with Internal Transient Retries
# =====================================================================
class TransientToolError(Exception):
    """Simulates a temporary network or API glitch."""


class ResilientToolRegistry:
    """Tool registry that retries transient exceptions internally without advancing the agent step count."""

    def __init__(self, max_retries: int = 3, base_backoff_s: float = 0.01) -> None:
        self._tools: dict[str, Callable[..., Any]] = {}
        self.max_retries = max_retries
        self.base_backoff_s = base_backoff_s
        self.retry_counts: dict[str, int] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn
        self.retry_counts[name] = 0

    def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        fn = self._tools.get(name)
        if not fn:
            return {"error": f"Tool '{name}' not found"}

        attempts = 0
        while True:
            try:
                result = fn(**args)
                return {"result": result, "attempts_used": attempts + 1}
            except TransientToolError as e:
                attempts += 1
                self.retry_counts[name] += 1
                if attempts > self.max_retries:
                    return {"error": f"Tool '{name}' failed after {attempts} transient retries: {e}"}
                time.sleep(self.base_backoff_s * (2 ** (attempts - 1)))
            except Exception as e:
                return {"error": f"Fatal tool error: {e}"}


# =====================================================================
# Challenge 2: Dynamic Tool-Pruning Token Budget Middleware
# =====================================================================
class DynamicToolPruner:
    """Prunes expensive or non-critical tools when the remaining token budget drops below a threshold."""

    def __init__(self, full_tools: list[str], expensive_tools: list[str], prune_threshold_pct: float = 0.20) -> None:
        self.full_tools = list(full_tools)
        self.expensive_tools = set(expensive_tools)
        self.prune_threshold_pct = prune_threshold_pct

    def get_available_tools(self, current_tokens: int, max_tokens: int) -> list[str]:
        remaining = max_tokens - current_tokens
        remaining_pct = max(0.0, remaining / max_tokens)
        if remaining_pct < self.prune_threshold_pct:
            # Prune expensive tools to preserve budget for final answer synthesis
            return [t for t in self.full_tools if t not in self.expensive_tools]
        return list(self.full_tools)


def main() -> None:
    print("Testing Challenge 1: ResilientToolRegistry with transient retries...")
    registry = ResilientToolRegistry(max_retries=2, base_backoff_s=0.005)

    flaky_state = {"call_count": 0}

    def flaky_inventory(item_id: str) -> dict[str, Any]:
        flaky_state["call_count"] += 1
        if flaky_state["call_count"] < 3:
            raise TransientToolError(f"HTTP 503 from warehouse backend (attempt {flaky_state['call_count']})")
        return {"item_id": item_id, "in_stock": True}

    registry.register("lookup_inventory", flaky_inventory)
    res = registry.execute("lookup_inventory", {"item_id": "TPU-V5E"})

    assert "result" in res, f"Expected successful retry result, got: {res}"
    assert res["attempts_used"] == 3, f"Expected 3 attempts, got {res['attempts_used']}"
    assert flaky_state["call_count"] == 3
    print(f"✅ Challenge 1 Passed: Tool succeeded on attempt {res['attempts_used']}.")

    print("Testing Challenge 2: DynamicToolPruner token guard...")
    pruner = DynamicToolPruner(
        full_tools=["lookup_order", "search_kb", "deep_web_research", "calculate_sla_credit"],
        expensive_tools=["deep_web_research"],
        prune_threshold_pct=0.20,
    )

    tools_normal = pruner.get_available_tools(current_tokens=1000, max_tokens=3000)  # 66% remaining
    assert "deep_web_research" in tools_normal

    tools_pruned = pruner.get_available_tools(current_tokens=2600, max_tokens=3000)  # 13% remaining (< 20%)
    assert "deep_web_research" not in tools_pruned
    assert "lookup_order" in tools_pruned
    print(f"✅ Challenge 2 Passed: Expensive tools pruned when budget is low ({len(tools_pruned)} tools left).")
    print(json.dumps({"challenge_1": "PASS", "challenge_2": "PASS"}, indent=2))


if __name__ == "__main__":
    main()
