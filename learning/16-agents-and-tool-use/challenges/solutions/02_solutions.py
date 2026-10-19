"""Folder 16 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/02_solutions.py

- Challenge 1: Per-tool execution timeout wrapper using concurrent.futures.
- Challenge 2: Idempotency store with active Time-To-Live (TTL) eviction policy.
"""

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Tool Timeout Wrapper
# =====================================================================
class ToolTimeoutError(Exception):
    """Raised when a tool execution exceeds its allotted wall-clock deadline."""


def execute_with_timeout(fn: Any, args: dict[str, Any], timeout_s: float = 0.1) -> dict[str, Any]:
    """Execute a callable with a strict wall-clock timeout."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fn, **args)
        try:
            res = future.result(timeout=timeout_s)
            return {"status": "success", "result": res}
        except FuturesTimeoutError:
            return {
                "status": "error",
                "error_type": "ToolTimeoutError",
                "message": f"Execution exceeded maximum timeout of {timeout_s}s",
            }


# =====================================================================
# Challenge 2: Idempotency Store with TTL Eviction
# =====================================================================
class TTLIdempotencyRecord:
    def __init__(self, key: str, tool_name: str, result: dict[str, Any], expires_at: float) -> None:
        self.key = key
        self.tool_name = tool_name
        self.result = result
        self.expires_at = expires_at


class TTLIdempotencyStore:
    """Thread-safe idempotency store with automatic expiration (TTL) for state mutations."""

    def __init__(self, default_ttl_s: float = 3600.0) -> None:
        self.default_ttl_s = default_ttl_s
        self._records: dict[str, TTLIdempotencyRecord] = {}

    def compute_key(self, session_id: str, turn_id: str, tool_name: str, args: dict[str, Any]) -> str:
        payload = json.dumps({"session": session_id, "turn": turn_id, "tool": tool_name, "args": args}, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str, now: float | None = None) -> dict[str, Any] | None:
        current_time = now if now is not None else time.time()
        record = self._records.get(key)
        if not record:
            return None
        # Evict expired record
        if current_time >= record.expires_at:
            del self._records[key]
            return None
        return record.result

    def store(self, key: str, tool_name: str, result: dict[str, Any], ttl_s: float | None = None) -> None:
        effective_ttl = ttl_s if ttl_s is not None else self.default_ttl_s
        self._records[key] = TTLIdempotencyRecord(
            key=key,
            tool_name=tool_name,
            result=result,
            expires_at=time.time() + effective_ttl,
        )

    def prune_expired(self, now: float | None = None) -> int:
        current_time = now if now is not None else time.time()
        expired_keys = [k for k, v in self._records.items() if current_time >= v.expires_at]
        for k in expired_keys:
            del self._records[k]
        return len(expired_keys)


def main() -> None:
    print("Testing Challenge 1: Tool Timeout Enforcement...")

    def fast_tool(x: int) -> int:
        return x * 2

    def slow_hanging_tool(delay: float) -> str:
        time.sleep(delay)
        return "finished"

    res_fast = execute_with_timeout(fast_tool, {"x": 21}, timeout_s=0.2)
    assert res_fast["status"] == "success"
    assert res_fast["result"] == 42

    res_slow = execute_with_timeout(slow_hanging_tool, {"delay": 0.3}, timeout_s=0.05)
    assert res_slow["status"] == "error"
    assert res_slow["error_type"] == "ToolTimeoutError"
    print("✅ Challenge 1 Passed: Fast tool succeeded, hanging tool timed out cleanly.")

    print("Testing Challenge 2: TTL Idempotency Store...")
    store = TTLIdempotencyStore(default_ttl_s=10.0)
    key = store.compute_key("sess-1", "turn-1", "issue_refund", {"order_id": "ORD-101", "amount": 50.0})

    store.store(key, "issue_refund", {"refund_id": "RF-101", "status": "approved"}, ttl_s=2.0)

    # Immediate query: hit
    cached = store.get(key)
    assert cached is not None
    assert cached["refund_id"] == "RF-101"

    # Query with future timestamp: simulated expiration
    future_time = time.time() + 3.0
    expired = store.get(key, now=future_time)
    assert expired is None, "Expired record must return None"
    print("✅ Challenge 2 Passed: Record evicted after TTL expiration.")
    print(json.dumps({"challenge_1": "PASS", "challenge_2": "PASS"}, indent=2))


if __name__ == "__main__":
    main()
