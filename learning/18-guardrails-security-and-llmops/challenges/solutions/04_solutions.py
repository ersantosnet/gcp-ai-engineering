"""Folder 18 · Notebook 04 — Reference solutions to the two challenges.

Run from `learning/`:
    uv run python 18-guardrails-security-and-llmops/challenges/solutions/04_solutions.py

- Challenge 1: Latency-budget SpanProcessor that attaches a warning event when a tool consumes >50% of parent duration.
- Challenge 2: Asynchronous BatchSpanExporter queue with backpressure shedding to protect application throughput.
"""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Shared Primitives
# =====================================================================
class SpanStatusCode(Enum):
    UNSET = "UNSET"
    OK = "OK"
    ERROR = "ERROR"


@dataclass
class SpanEvent:
    name: str
    timestamp_ns: int
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Span:
    name: str
    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    start_time_ns: int = field(default_factory=time.time_ns)
    end_time_ns: int | None = None
    status: SpanStatusCode = SpanStatusCode.UNSET
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[SpanEvent] = field(default_factory=list)

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        self.events.append(
            SpanEvent(
                name=name,
                timestamp_ns=time.time_ns(),
                attributes=attributes or {},
            )
        )

    def end(self) -> None:
        if self.end_time_ns is None:
            self.end_time_ns = time.time_ns()

    @property
    def duration_ms(self) -> float:
        if self.end_time_ns is None:
            return 0.0
        return (self.end_time_ns - self.start_time_ns) / 1_000_000.0


# =====================================================================
# Challenge 1: Latency-Budget SpanProcessor
# =====================================================================
class LatencyBudgetSpanProcessor:
    """Detects tool spans that monopolize parent agent latency budget (> 50%)."""

    def __init__(self, budget_ratio_threshold: float = 0.50) -> None:
        self.budget_ratio_threshold = budget_ratio_threshold
        self.warning_events_count = 0

    def evaluate_spans(self, root_span: Span, child_spans: list[Span]) -> None:
        root_duration = root_span.duration_ms
        if root_duration <= 0:
            return

        for child in child_spans:
            if child.attributes.get("gen_ai.operation.name") == "execute_tool":
                ratio = child.duration_ms / root_duration
                if ratio > self.budget_ratio_threshold:
                    child.add_event(
                        name="latency_budget_exceeded",
                        attributes={
                            "tool_duration_ms": child.duration_ms,
                            "parent_duration_ms": root_duration,
                            "ratio": ratio,
                            "threshold": self.budget_ratio_threshold,
                        },
                    )
                    self.warning_events_count += 1


# =====================================================================
# Challenge 2: Asynchronous BatchSpanExporter with Backpressure Shedding
# =====================================================================
class BatchSpanExporter:
    """Thread-safe batch span exporter with bounded buffer and drop-tail shedding."""

    def __init__(self, max_buffer_size: int = 10, batch_size: int = 4) -> None:
        self.max_buffer_size = max_buffer_size
        self.batch_size = batch_size
        self.queue: queue.Queue[Span] = queue.Queue(maxsize=max_buffer_size)
        self.dropped_spans_count: int = 0
        self.exported_batches: list[list[Span]] = []
        self._lock = threading.Lock()

    def export(self, span: Span) -> bool:
        """Enqueue span; shed (drop) span if queue buffer is saturated to preserve agent latency."""
        try:
            self.queue.put_nowait(span)
            return True
        except queue.Full:
            with self._lock:
                self.dropped_spans_count += 1
            return False

    def flush_batch(self) -> list[Span]:
        """Drain up to batch_size spans from the buffer."""
        batch: list[Span] = []
        while len(batch) < self.batch_size and not self.queue.empty():
            try:
                batch.append(self.queue.get_nowait())
            except queue.Empty:
                break

        if batch:
            with self._lock:
                self.exported_batches.append(batch)
        return batch


# =====================================================================
# Verification Routine
# =====================================================================
def main() -> None:
    print("Running Challenge 1: Latency-Budget SpanProcessor verification...")
    # Setup test trace with 1 root and 2 children (1 fast, 1 straggler tool)
    t0 = time.time_ns()
    root = Span(name="agent_root", trace_id="trace_1", span_id="span_root", start_time_ns=t0)
    root.end_time_ns = t0 + 100_000_000  # 100ms total duration

    fast_tool = Span(
        name="tool_fast",
        trace_id="trace_1",
        span_id="span_fast",
        parent_span_id="span_root",
        start_time_ns=t0,
        end_time_ns=t0 + 20_000_000,  # 20ms (20% of root)
        attributes={"gen_ai.operation.name": "execute_tool"},
    )

    straggler_tool = Span(
        name="tool_slow",
        trace_id="trace_1",
        span_id="span_slow",
        parent_span_id="span_root",
        start_time_ns=t0 + 25_000_000,
        end_time_ns=t0 + 90_000_000,  # 65ms (65% of root -> breaches 50%)
        attributes={"gen_ai.operation.name": "execute_tool"},
    )

    processor = LatencyBudgetSpanProcessor(budget_ratio_threshold=0.50)
    processor.evaluate_spans(root, [fast_tool, straggler_tool])

    assert len(fast_tool.events) == 0, "Fast tool should not have budget warning events"
    assert len(straggler_tool.events) == 1, "Straggler tool must have 1 budget warning event"
    assert straggler_tool.events[0].name == "latency_budget_exceeded"
    print(f"✅ Challenge 1 passed: Intercepted {processor.warning_events_count} latency budget violations.")

    print("\nRunning Challenge 2: BatchSpanExporter with backpressure shedding...")
    exporter = BatchSpanExporter(max_buffer_size=5, batch_size=3)

    # Attempt to enqueue 8 spans into a buffer of size 5
    enqueued = 0
    for i in range(8):
        s = Span(name=f"span_{i}", trace_id="trace_2", span_id=f"id_{i}")
        if exporter.export(s):
            enqueued += 1

    assert enqueued == 5, f"Expected 5 enqueued spans, got {enqueued}"
    assert exporter.dropped_spans_count == 3, f"Expected 3 dropped spans, got {exporter.dropped_spans_count}"

    # Flush batch 1 (size 3)
    b1 = exporter.flush_batch()
    assert len(b1) == 3, f"Expected batch size 3, got {len(b1)}"

    # Flush batch 2 (remaining 2)
    b2 = exporter.flush_batch()
    assert len(b2) == 2, f"Expected batch size 2, got {len(b2)}"
    assert len(exporter.exported_batches) == 2
    print(f"✅ Challenge 2 passed: Successfully shed {exporter.dropped_spans_count} spans under backpressure.")


if __name__ == "__main__":
    main()
