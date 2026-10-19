"""Folder 17 · Notebook 03 — Reference solutions to challenges.

Run from `learning/`: uv run python 17-inference-optimization-and-serving/challenges/solutions/03_solutions.py

- Challenge 1: LRU Block Eviction and Swapping to Host RAM when GPU physical blocks are exhausted.
- Challenge 2: Chunked Prefill Scheduler bounding iteration latency under 35 ms.
"""

import learnkit  # noqa: I001 (deliberately first)

from collections import OrderedDict
import matplotlib
import pandas as pd

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: LRU Block Eviction and Host RAM Swapping
# ---------------------------------------------------------------------------------------------------------------------
class PagedCacheWithSwapping:
    """Manages GPU physical blocks with LRU eviction and swapping to CPU host RAM."""

    def __init__(self, num_gpu_blocks: int = 4, block_size: int = 16) -> None:
        self.num_gpu_blocks = num_gpu_blocks
        self.block_size = block_size
        self.free_gpu_blocks: list[int] = list(reversed(range(num_gpu_blocks)))
        self.gpu_lru: OrderedDict[int, str] = OrderedDict()  # block_id -> req_id
        self.host_ram_store: dict[str, list[int]] = {}  # req_id -> list of evicted block data
        self.swap_out_events = 0
        self.swap_in_events = 0

    def allocate_block(self, req_id: str) -> int:
        """Allocates a GPU block; if full, evicts least recently used request block to host RAM."""
        if self.free_gpu_blocks:
            b_id = self.free_gpu_blocks.pop()
            self.gpu_lru[b_id] = req_id
            return b_id

        # GPU blocks exhausted: evict oldest block in LRU
        oldest_b_id, evicted_req = self.gpu_lru.popitem(last=False)
        self.swap_out_events += 1
        if evicted_req not in self.host_ram_store:
            self.host_ram_store[evicted_req] = []
        self.host_ram_store[evicted_req].append(oldest_b_id)

        # Reassign block to requesting sequence
        self.gpu_lru[oldest_b_id] = req_id
        return oldest_b_id

    def touch_block(self, b_id: int) -> None:
        """Marks block as recently used."""
        if b_id in self.gpu_lru:
            self.gpu_lru.move_to_end(b_id)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Chunked Prefill Scheduler Bounding Latency Under 35 ms
# ---------------------------------------------------------------------------------------------------------------------
class ChunkedPrefillScheduler:
    """Chunks incoming long prompts into sub-batches bounded by the 35 ms iteration SLO."""

    def __init__(
        self,
        max_chunk_tokens: int = 128,
        base_step_overhead_ms: float = 5.0,
        ms_per_token: float = 0.20,
    ) -> None:
        self.max_chunk_tokens = max_chunk_tokens
        self.base_step_overhead_ms = base_step_overhead_ms
        self.ms_per_token = ms_per_token

    def schedule_prompt(self, total_prompt_tokens: int) -> pd.DataFrame:
        """Splits prompt into bounded chunks and computes estimated iteration execution times."""
        remaining = total_prompt_tokens
        chunks = []
        step_idx = 0

        while remaining > 0:
            chunk = min(remaining, self.max_chunk_tokens)
            remaining -= chunk
            # Estimated iteration time: overhead + tokens * compute_rate
            step_latency_ms = self.base_step_overhead_ms + chunk * self.ms_per_token
            chunks.append({
                "iteration": step_idx,
                "chunk_tokens": chunk,
                "remaining_tokens": remaining,
                "step_latency_ms": step_latency_ms,
                "within_slo": step_latency_ms <= 35.0,
            })
            step_idx += 1

        return pd.DataFrame(chunks)


def main() -> None:
    print("=== Challenge 1: LRU Block Eviction and Host RAM Swapping ===")
    manager = PagedCacheWithSwapping(num_gpu_blocks=3, block_size=16)

    # Allocate blocks for Request 1, 2, 3
    b1 = manager.allocate_block("req_1")
    b2 = manager.allocate_block("req_2")
    b3 = manager.allocate_block("req_3")
    print(f"Allocated initial GPU blocks: {[b1, b2, b3]}")
    assert manager.swap_out_events == 0

    # Touch req_1 so req_2 becomes the oldest
    manager.touch_block(b1)

    # Request 4 arrives when pool is full -> triggers LRU swap
    b4 = manager.allocate_block("req_4")
    print(f"Swapped out oldest block to host RAM; assigned GPU block {b4} to req_4")
    print(f"Total swap-out events: {manager.swap_out_events}")
    assert manager.swap_out_events == 1
    assert "req_2" in manager.host_ram_store, "req_2's block should have been evicted to host RAM!"
    print("✅ LRU swapping verified!")

    print("\n=== Challenge 2: Chunked Prefill Scheduler ===")
    scheduler = ChunkedPrefillScheduler(max_chunk_tokens=128)
    long_prompt_len = 1024
    df_schedule = scheduler.schedule_prompt(long_prompt_len)

    print(f"Scheduling {long_prompt_len}-token prompt:")
    print(df_schedule.to_string(index=False))

    max_iter_ms = df_schedule["step_latency_ms"].max()
    print(f"\nMax iteration latency: {max_iter_ms:.1f} ms (SLO target: 35.0 ms)")
    assert all(df_schedule["within_slo"]), f"All iterations must stay under 35 ms SLO, observed max {max_iter_ms:.1f} ms!"
    print("✅ Chunked prefill scheduling verified!")


if __name__ == "__main__":
    main()
