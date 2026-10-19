"""Folder 16 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/03_solutions.py

- Challenge 1: LRU cache eviction policy for ScopedStateManager limiting active in-memory sessions.
- Challenge 2: Automatic importance estimator scoring memory importance (1.0 to 5.0) via rule-based heuristics.
"""

import json
import re
from collections import OrderedDict
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: LRU Session Cache for ScopedStateManager
# =====================================================================
class LRUSessionStateManager:
    """Scoped state manager with bounded in-memory session capacity using LRU eviction."""

    def __init__(self, max_sessions: int = 3) -> None:
        self.max_sessions = max_sessions
        # OrderedDict maintains insertion/access order: oldest at front, newest at end
        self._sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.eviction_count = 0

    def set_session_value(self, session_id: str, key: str, value: Any) -> None:
        if session_id in self._sessions:
            self._sessions.move_to_end(session_id)
        else:
            if len(self._sessions) >= self.max_sessions:
                # Evict least recently used (first item)
                evicted_id, _ = self._sessions.popitem(last=False)
                self.eviction_count += 1
            self._sessions[session_id] = {}

        self._sessions[session_id][key] = value

    def get_session_value(self, session_id: str, key: str) -> Any:
        if session_id not in self._sessions:
            return None
        # Mark as recently used
        self._sessions.move_to_end(session_id)
        return self._sessions[session_id].get(key)

    def active_session_count(self) -> int:
        return len(self._sessions)


# =====================================================================
# Challenge 2: Automatic Memory Importance Estimator
# =====================================================================
class MemoryImportanceEstimator:
    """Scores conversational or operational facts on a 1.0 to 5.0 importance scale."""

    SEVERITY_PATTERNS = [
        (re.compile(r"\b(outage|data loss|security breach|cve|vulnerability|leak|incident)\b", re.I), 5.0),
        (re.compile(r"\b(refund|billing dispute|overcharge|sla credit|sla breach|failover)\b", re.I), 4.0),
        (re.compile(r"\b(warning|degradation|latency spike|throttl|high cpu|hotspot)\b", re.I), 3.0),
        (re.compile(r"\b(preference|timezone|email|slack notification|contact info)\b", re.I), 2.0),
    ]

    @classmethod
    def estimate(cls, text: str) -> float:
        for pattern, score in cls.SEVERITY_PATTERNS:
            if pattern.search(text):
                return score
        # Default baseline importance for informational chit-chat
        return 1.0


def main() -> None:
    print("Testing Challenge 1: LRU Session Cache...")
    lru_mgr = LRUSessionStateManager(max_sessions=3)

    # Insert 3 sessions
    lru_mgr.set_session_value("sess-1", "order_id", "ORD-101")
    lru_mgr.set_session_value("sess-2", "order_id", "ORD-102")
    lru_mgr.set_session_value("sess-3", "order_id", "ORD-103")
    assert lru_mgr.active_session_count() == 3

    # Access sess-1 so it becomes recently used (order now: sess-2, sess-3, sess-1)
    val = lru_mgr.get_session_value("sess-1", "order_id")
    assert val == "ORD-101"

    # Insert 4th session: should evict sess-2 (least recently used)
    lru_mgr.set_session_value("sess-4", "order_id", "ORD-104")
    assert lru_mgr.active_session_count() == 3
    assert lru_mgr.eviction_count == 1
    assert lru_mgr.get_session_value("sess-2", "order_id") is None, "sess-2 should have been evicted!"
    assert lru_mgr.get_session_value("sess-1", "order_id") == "ORD-101", "sess-1 should be retained!"
    print("✅ Challenge 1 Passed: LRU correctly preserved active sessions and evicted least recently used.")

    print("Testing Challenge 2: Memory Importance Estimator...")
    score_p0 = MemoryImportanceEstimator.estimate("Customer experienced major database outage and data loss.")
    score_sla = MemoryImportanceEstimator.estimate("Customer requested an SLA credit for a late shipment.")
    score_warn = MemoryImportanceEstimator.estimate("High CPU utilization and latency spike observed on worker nodes.")
    score_pref = MemoryImportanceEstimator.estimate("User prefers email notifications over Slack alerts.")
    score_misc = MemoryImportanceEstimator.estimate("Nice weather today in California.")

    assert score_p0 == 5.0
    assert score_sla == 4.0
    assert score_warn == 3.0
    assert score_pref == 2.0
    assert score_misc == 1.0

    print(f"✅ Challenge 2 Passed: Importance scored accurately: P0={score_p0}, SLA={score_sla}, Misc={score_misc}")
    print(json.dumps({"challenge_1": "PASS", "challenge_2": "PASS"}, indent=2))


if __name__ == "__main__":
    main()
