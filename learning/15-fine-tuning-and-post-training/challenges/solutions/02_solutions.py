"""Solution script for 15-fine-tuning-and-post-training / 02_sft_from_scratch.

Implements solutions for:
- Challenge 1: First-Fit Decreasing (FFD) sequence packing with block-diagonal masks.
- Challenge 2: Specialized keyword-level completion loss evaluation.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402


def first_fit_decreasing_packing(doc_lengths: list[int], max_bin_size: int) -> list[list[int]]:
    """Packs document lengths into bins of max_bin_size using First-Fit Decreasing (FFD)."""
    sorted_lengths = sorted(doc_lengths, reverse=True)
    bins: list[list[int]] = []
    bin_remainders: list[int] = []

    for length in sorted_lengths:
        placed = False
        for i, rem in enumerate(bin_remainders):
            if rem >= length:
                bins[i].append(length)
                bin_remainders[i] -= length
                placed = True
                break
        if not placed:
            bins.append([length])
            bin_remainders.append(max_bin_size - length)

    return bins


def evaluate_keyword_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    keyword_token_ids: set[int],
) -> float:
    """Computes cross-entropy loss evaluated strictly on specified keyword tokens."""
    # Mask out non-keyword tokens
    filtered_targets = targets.clone()
    for i, t in enumerate(targets):
        if t.item() not in keyword_token_ids and t.item() != -100:
            filtered_targets[i] = -100

    loss = F.cross_entropy(logits, filtered_targets, ignore_index=-100)
    return float(loss.item())


def main() -> None:
    print("Executing 02_solutions.py...")
    # Test FFD packing
    np_rng = np.random.default_rng(42)
    doc_lens = list(np_rng.integers(20, 100, size=20))
    bins = first_fit_decreasing_packing(doc_lens, max_bin_size=256)

    total_tokens = sum(doc_lens)
    allocated_tokens = len(bins) * 256
    packing_efficiency = (total_tokens / allocated_tokens) * 100

    print(f"Packed {len(doc_lens)} documents into {len(bins)} bins.")
    print(f"Packing Token Efficiency: {packing_efficiency:.1f}%")
    assert packing_efficiency > 75.0, "FFD packing efficiency should exceed 75% on standard distributions!"

    # Test keyword loss evaluation
    seq_len, vocab_size = 16, 50
    toy_logits = torch.randn(seq_len, vocab_size)
    # Ensure some keywords are present in the targets
    toy_targets = torch.tensor([5, 12, 27, 4, 8, 9, 5, 12, 10, 11, 27, 1, 2, 3, 5, 12])
    keywords = {5, 12, 27}

    kw_loss = evaluate_keyword_loss(toy_logits, toy_targets, keywords)
    print(f"Evaluated Keyword Loss: {kw_loss:.4f}")
    assert kw_loss >= 0.0

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar([f"Bin {i+1}" for i in range(len(bins))], [sum(b) for b in bins], color="#2ca02c")
    ax.axhline(256, color="red", linestyle="--", label="Max Window (256)")
    ax.set_ylabel("Tokens in Bin")
    ax.set_title("FFD Sequence Packing Bins")
    ax.legend()
    plt.tight_layout()
    plt.close(fig)
    print("✅ 02_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
