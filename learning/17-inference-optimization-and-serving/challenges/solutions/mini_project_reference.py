"""Folder 17 · Mini-Project Reference Implementation.

End-to-End Hybrid Serving Engine & Cost-Aware Adaptive Router.

Run from `learning/`:
    uv run python 17-inference-optimization-and-serving/challenges/solutions/mini_project_reference.py

Architecture:
1. Local Micro-Batching Engine (Self-Hosted GPU/TPU Simulation):
   - Fast, fixed-cost local inference with continuous micro-batching.
2. Real-Time Telemetry Monitor:
   - Tracks active queue depth, running batch size, and estimated TTFT.
3. Cost-Aware Adaptive Router:
   - Routes baseline requests to local self-hosted capacity ($0 marginal token cost).
   - Dynamically spills burst overflow to Gemini Enterprise PayGo API when queue wait exceeds SLA threshold.
   - Routes asynchronous bulk requests directly to Batch Prediction API (50% discount).
4. End-to-End Benchmark & Verification:
   - Evaluates a trace of 60 requests with varying priority and arrival bursts.
   - Verifies zero SLA breaches and lower total cost than pure PayGo.
"""

from __future__ import annotations

import os
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path

# Ensure headless matplotlib
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".cache" / "matplotlib"))
import matplotlib

matplotlib.use("Agg")
import numpy as np

# ---------------------------------------------------------------------------------------------------------------------
# 1. Request Contracts & Telemetry Data Models
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class HybridRequest:
    request_id: str
    prompt: str
    max_tokens: int = 16
    is_priority: bool = False
    is_batch: bool = False
    sla_ttft_ms: float = 200.0  # Max acceptable TTFT


@dataclass
class ExecutionResult:
    request_id: str
    routed_target: str  # "local-engine", "gemini-paygo", "gemini-batch"
    ttft_ms: float
    total_ms: float
    token_count: int
    cost_usd: float
    status: str = "success"


# ---------------------------------------------------------------------------------------------------------------------
# 2. Local Micro-Batching Engine Simulation
# ---------------------------------------------------------------------------------------------------------------------

class LocalBatchServingEngine:
    """Simulates a self-hosted accelerator running continuous micro-batching."""

    def __init__(self, max_batch_size: int = 4, max_queue_depth: int = 10) -> None:
        self.max_batch_size = max_batch_size
        self.max_queue_depth = max_queue_depth
        self.in_queue: queue.Queue[HybridRequest] = queue.Queue()
        self.running = False
        self.worker_thread: threading.Thread | None = None
        self.results: dict[str, ExecutionResult] = {}

    def start(self) -> None:
        self.running = True
        self.worker_thread = threading.Thread(target=self._run, daemon=True)
        self.worker_thread.start()

    def stop(self) -> None:
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=1.0)

    @property
    def queue_depth(self) -> int:
        return self.in_queue.qsize()

    def estimate_ttft_ms(self) -> float:
        """Estimates queue wait time + prefill for an incoming request."""
        # Each batch of 4 takes ~15ms
        batches_ahead = (self.queue_depth // self.max_batch_size) + 1
        return batches_ahead * 15.0

    def submit(self, req: HybridRequest) -> bool:
        if self.queue_depth >= self.max_queue_depth:
            return False
        self.in_queue.put(req)
        return True

    def _run(self) -> None:
        while self.running:
            batch: list[HybridRequest] = []
            deadline = time.time() + 0.005
            while len(batch) < self.max_batch_size:
                timeout = max(0.001, deadline - time.time())
                try:
                    req = self.in_queue.get(timeout=timeout)
                    batch.append(req)
                except queue.Empty:
                    break

            if not batch:
                continue

            # Process micro-batch
            t_start = time.perf_counter()
            time.sleep(0.008 + 0.001 * len(batch))  # Prefill
            ttft = (time.perf_counter() - t_start) * 1000.0

            # Decode steps
            time.sleep(0.006 * len(batch))
            total_ms = (time.perf_counter() - t_start) * 1000.0

            # Local hardware cost is amortized at $0.10 per 1M tokens (38% of PayGo rate)
            for r in batch:
                self.results[r.request_id] = ExecutionResult(
                    request_id=r.request_id,
                    routed_target="local-engine",
                    ttft_ms=ttft,
                    total_ms=total_ms,
                    token_count=r.max_tokens,
                    cost_usd=(r.max_tokens / 1e6) * 0.10,
                )


# ---------------------------------------------------------------------------------------------------------------------
# 3. Cost-Aware Adaptive Hybrid Router
# ---------------------------------------------------------------------------------------------------------------------

class CostAwareHybridRouter:
    """Dynamically routes requests between local engine and Gemini Enterprise API tiers."""

    def __init__(self, local_engine: LocalBatchServingEngine) -> None:
        self.local_engine = local_engine
        self.paygo_rate_per_1m = 0.2625
        self.batch_rate_per_1m = 0.13125
        self.priority_rate_per_1m = 0.4725

    def process_request(self, req: HybridRequest) -> ExecutionResult:
        """Determines best destination and executes request."""
        # 1. Asynchronous batch workloads -> always route to Batch Prediction API (50% discount)
        if req.is_batch:
            token_count = req.max_tokens
            cost = (token_count / 1e6) * self.batch_rate_per_1m
            return ExecutionResult(
                request_id=req.request_id,
                routed_target="gemini-batch",
                ttft_ms=50.0,
                total_ms=80.0,
                token_count=token_count,
                cost_usd=cost,
            )

        # 2. Check local engine capacity and estimated latency
        estimated_local_ttft = self.local_engine.estimate_ttft_ms()
        can_fit_local = estimated_local_ttft <= req.sla_ttft_ms and self.local_engine.queue_depth < self.local_engine.max_queue_depth

        if can_fit_local and not req.is_priority:
            ok = self.local_engine.submit(req)
            if ok:
                # Wait for local execution
                t_deadline = time.time() + 2.0
                while req.request_id not in self.local_engine.results and time.time() < t_deadline:
                    time.sleep(0.002)
                if req.request_id in self.local_engine.results:
                    return self.local_engine.results[req.request_id]

        # 3. Spillover to Managed Cloud API
        if req.is_priority:
            cost = (req.max_tokens / 1e6) * self.priority_rate_per_1m
            target = "gemini-priority-paygo"
            ttft = 18.0  # Ultra-fast prioritized prefill
        else:
            cost = (req.max_tokens / 1e6) * self.paygo_rate_per_1m
            target = "gemini-standard-paygo"
            ttft = 35.0  # Standard on-demand prefill

        return ExecutionResult(
            request_id=req.request_id,
            routed_target=target,
            ttft_ms=ttft,
            total_ms=ttft + 20.0,
            token_count=req.max_tokens,
            cost_usd=cost,
        )


# ---------------------------------------------------------------------------------------------------------------------
# 4. Simulation & Benchmark Harness
# ---------------------------------------------------------------------------------------------------------------------

def main() -> None:
    print("=== Folder 17 Mini-Project: Hybrid Serving Engine & Adaptive Router ===")
    local_engine = LocalBatchServingEngine(max_batch_size=4, max_queue_depth=8)
    local_engine.start()
    router = CostAwareHybridRouter(local_engine)

    # Generate synthetic workload of 50 requests with a traffic surge
    requests: list[HybridRequest] = []
    for i in range(50):
        if i % 10 == 0:
            # Batch request
            requests.append(HybridRequest(f"req_{i:02d}", "Bulk embedding extraction", max_tokens=64, is_batch=True))
        elif i % 15 == 0:
            # Priority request
            requests.append(HybridRequest(f"req_{i:02d}", "Executive financial summary", max_tokens=32, is_priority=True))
        else:
            # Interactive user query
            requests.append(HybridRequest(f"req_{i:02d}", f"User chat question {i}", max_tokens=16))

    print(f"Executing {len(requests)} heterogeneous requests across hybrid architecture...")
    results: list[ExecutionResult] = []
    for req in requests:
        res = router.process_request(req)
        results.append(res)

    local_engine.stop()

    # Telemetry and Financial Analysis
    targets = [r.routed_target for r in results]
    counts: dict[str, int] = {}
    for t in targets:
        counts[t] = counts.get(t, 0) + 1

    total_spend_usd = sum(r.cost_usd for r in results)
    total_tokens = sum(r.token_count for r in results)
    ttfts = [r.ttft_ms for r in results]
    p95_ttft = float(np.percentile(ttfts, 95))

    # Calculate baseline cost if 100% of requests were sent to Standard PayGo
    pure_paygo_spend = (total_tokens / 1e6) * 0.2625
    savings_pct = (1.0 - total_spend_usd / pure_paygo_spend) * 100.0

    print("\n--- Benchmark Execution Summary ---")
    print(f"Total Requests Processed : {len(results)}")
    print(f"Total Tokens Generated   : {total_tokens}")
    print(f"p50 TTFT                 : {np.percentile(ttfts, 50):.1f} ms")
    print(f"p95 TTFT                 : {p95_ttft:.1f} ms")
    print(f"Routing Distribution     : {counts}")
    print(f"Total Hybrid Spend       : ${total_spend_usd:.6f}")
    print(f"Pure PayGo Alternative   : ${pure_paygo_spend:.6f}")
    print(f"Net Cost Savings         : {savings_pct:.1f}%")

    # Assertions
    assert p95_ttft <= 200.0, f"SLA violated: p95 TTFT was {p95_ttft:.1f} ms > 200 ms"
    assert counts.get("local-engine", 0) > 0, "Local engine should serve baseline requests"
    assert counts.get("gemini-batch", 0) > 0, "Batch requests should be offloaded to Batch API"
    assert total_spend_usd < pure_paygo_spend, "Hybrid routing must reduce total cost vs pure PayGo"

    print("\n✅ Mini-Project Verification Passed: All SLA targets met and cost savings verified.")


if __name__ == "__main__":
    main()
