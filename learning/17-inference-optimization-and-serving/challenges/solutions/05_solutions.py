"""Folder 17 · Notebook 05 — Reference solutions to Challenges 1 and 2.

Run from `learning/`:
    uv run python 17-inference-optimization-and-serving/challenges/solutions/05_solutions.py

- Challenge 1: Dynamic Priority Queueing with SLA-Tier Admission Control:
  Implement a priority-aware request queue (PriorityQueue) where Enterprise tier requests
  preempt Free tier requests, ensuring strict latency SLAs under traffic surges.
- Challenge 2: Prefix-Aware KV Cache Routing (Radix Tree Router):
  Build a prefix-aware load balancing router that simulates Radix Tree routing across multiple
  backend worker replicas to maximize cache hit rates.
"""

from __future__ import annotations

import heapq
import os
from dataclasses import dataclass, field
from pathlib import Path

# Ensure headless matplotlib
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".cache" / "matplotlib"))
import matplotlib

matplotlib.use("Agg")

# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Dynamic Priority Queueing with SLA-Tier Admission Control
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(order=True)
class PrioritizedRequest:
    priority_level: int  # 0 = Enterprise (highest), 1 = Pro, 2 = Free (lowest)
    arrival_time: float
    request_id: str = field(compare=False)
    client_tier: str = field(compare=False)
    max_tokens: int = field(compare=False, default=16)


class PriorityAdmissionEngine:
    """Multi-tier request scheduler with priority preemption and shedding."""

    def __init__(self, max_queue_depth: int = 10) -> None:
        self.max_queue_depth = max_queue_depth
        self.heap: list[PrioritizedRequest] = []
        self.tier_priorities = {"enterprise": 0, "pro": 1, "free": 2}
        self.shed_counts: dict[str, int] = {"enterprise": 0, "pro": 0, "free": 0}

    def submit(self, request_id: str, client_tier: str, arrival_time: float) -> bool:
        """Submits a request with priority admission control."""
        prio = self.tier_priorities.get(client_tier.lower(), 2)
        req = PrioritizedRequest(
            priority_level=prio,
            arrival_time=arrival_time,
            request_id=request_id,
            client_tier=client_tier,
        )

        if len(self.heap) < self.max_queue_depth:
            heapq.heappush(self.heap, req)
            return True

        # Queue full: check if we can shed a lower priority request
        # In min-heap, largest priority_level integer represents lowest priority
        worst_item = max(self.heap, key=lambda x: (x.priority_level, -x.arrival_time))
        if worst_item.priority_level > req.priority_level:
            # Shed the lower priority item
            self.heap.remove(worst_item)
            heapq.heapify(self.heap)
            self.shed_counts[worst_item.client_tier.lower()] += 1

            # Insert incoming higher-priority item
            heapq.heappush(self.heap, req)
            return True

        # Incoming request cannot preempt anything in queue; shed it
        self.shed_counts[client_tier.lower()] += 1
        return False

    def pop_next(self) -> PrioritizedRequest | None:
        return heapq.heappop(self.heap) if self.heap else None


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Prefix-Aware KV Cache Routing (Radix Tree Router)
# ---------------------------------------------------------------------------------------------------------------------

class RadixTreeNode:
    def __init__(self) -> None:
        self.children: dict[str, RadixTreeNode] = {}
        self.cached_replica_ids: set[str] = set()


class PrefixAwareKvRouter:
    """Simulates SGLang-style prefix-aware load balancing across backend serving replicas."""

    def __init__(self, replica_ids: list[str]) -> None:
        self.replica_ids = replica_ids
        self.root = RadixTreeNode()
        self.replica_load: dict[str, int] = {r: 0 for r in replica_ids}

    def register_cache_prefix(self, tokens: list[str], replica_id: str) -> None:
        """Registers that a replica has cached the given token prefix."""
        curr = self.root
        for tok in tokens:
            if tok not in curr.children:
                curr.children[tok] = RadixTreeNode()
            curr = curr.children[tok]
            curr.cached_replica_ids.add(replica_id)

    def route_request(self, prompt_tokens: list[str]) -> tuple[str, int]:
        """Routes to replica with the longest matching cached prefix and lowest load."""
        curr = self.root
        matched_tokens = 0
        best_replicas = set(self.replica_ids)

        for tok in prompt_tokens:
            if tok in curr.children:
                curr = curr.children[tok]
                matched_tokens += 1
                best_replicas = curr.cached_replica_ids
            else:
                break

        # Pick the least loaded replica among those with maximum prefix match
        selected = min(best_replicas, key=lambda r: self.replica_load[r])
        self.replica_load[selected] += 1
        return selected, matched_tokens


# ---------------------------------------------------------------------------------------------------------------------
# Validation & Test Suite
# ---------------------------------------------------------------------------------------------------------------------

def main() -> None:
    print("Testing Challenge 1: Dynamic Priority Queueing...")
    engine = PriorityAdmissionEngine(max_queue_depth=4)

    # Fill queue with 4 Free requests
    for i in range(4):
        ok = engine.submit(f"free_{i}", "free", arrival_time=float(i))
        assert ok, f"Initial free request {i} should be admitted"

    # Submit an Enterprise request: should preempt one Free request
    preempted = engine.submit("ent_0", "enterprise", arrival_time=5.0)
    assert preempted, "Enterprise request must preempt a lower tier"
    assert engine.shed_counts["free"] == 1, "One free request must have been shed"

    # Verify that the first popped request is Enterprise
    top = engine.pop_next()
    assert top is not None and top.client_tier == "enterprise", f"Expected enterprise top, got {top}"
    print(f"✅ Challenge 1 passed: Enterprise priority preemption verified (Free shed: {engine.shed_counts['free']})")

    print("\nTesting Challenge 2: Prefix-Aware KV Cache Routing...")
    router = PrefixAwareKvRouter(["replica-1", "replica-2", "replica-3"])

    # Register shared system instructions on replica-1 and replica-2
    system_prompt = ["You", "are", "a", "helpful", "code", "assistant"]
    router.register_cache_prefix(system_prompt, "replica-1")
    router.register_cache_prefix(system_prompt, "replica-2")

    # Route request with identical system prompt
    user_query = ["You", "are", "a", "helpful", "code", "assistant", "Explain", "vLLM"]
    target_replica, match_len = router.route_request(user_query)

    assert target_replica in ("replica-1", "replica-2"), f"Expected replica-1 or replica-2, got {target_replica}"
    assert match_len == len(system_prompt), f"Expected {len(system_prompt)} prefix match, got {match_len}"
    print(f"✅ Challenge 2 passed: Routed to '{target_replica}' with {match_len}-token KV cache prefix match.")


if __name__ == "__main__":
    main()
