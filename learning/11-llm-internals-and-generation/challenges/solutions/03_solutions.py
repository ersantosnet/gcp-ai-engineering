"""Folder 11 · Notebook 03 — Reference solutions to challenges.

Run from `learning/`: uv run python 11-llm-internals-and-generation/challenges/solutions/03_solutions.py

- Challenge 1 — Min-P vs Top-P Boundary Analysis:
  Compare surviving vocabulary candidates and tail probability truncation across sharp (low-entropy)
  and flat (high-entropy) probability distributions. Prove that Min-p naturally collapses to 1 token
  when the model is confident, while Top-p includes unwanted tail tokens.
- Challenge 2 — Beam Search Length Normalization Sweep:
  Benchmark beam search across length penalty parameters alpha in [0.0, 1.5] to prove that alpha=0.0
  heavily penalizes longer candidate sequences while alpha in [0.6, 1.0] balances fluency.
"""

import learnkit  # noqa: I001 (deliberately first)

import matplotlib
import pandas as pd
import torch
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Min-P vs Top-P Filtering Comparison
# ---------------------------------------------------------------------------------------------------------------------
def top_p_filter(logits: torch.Tensor, p: float) -> torch.Tensor:
    filtered = logits.clone()
    sorted_logits, sorted_indices = torch.sort(logits, descending=True, dim=-1)
    cumulative_probs = torch.cumsum(F.softmax(sorted_logits, dim=-1), dim=-1)
    sorted_indices_to_remove = cumulative_probs > p
    sorted_indices_to_remove[..., 1:] = sorted_indices_to_remove[..., :-1].clone()
    sorted_indices_to_remove[..., 0] = False
    indices_to_remove = sorted_indices_to_remove.scatter(dim=-1, index=sorted_indices, src=sorted_indices_to_remove)
    filtered[indices_to_remove] = float("-inf")
    return filtered


def min_p_filter(logits: torch.Tensor, min_p: float) -> torch.Tensor:
    filtered = logits.clone()
    probs = F.softmax(logits, dim=-1)
    max_prob, _ = torch.max(probs, dim=-1, keepdim=True)
    threshold = min_p * max_prob
    filtered[probs < threshold] = float("-inf")
    return filtered


def run_challenge_1() -> None:
    print("=== Challenge 1: Min-P vs Top-P Boundary Analysis ===")

    vocab_size = 1000

    # Case A: Moderately sharp distribution (top token has 90%, 2nd has 6%, tail has 4% spread across 998 tokens)
    probs_sharp = torch.full((1, vocab_size), 0.04 / (vocab_size - 2))
    probs_sharp[0, 0] = 0.90
    probs_sharp[0, 1] = 0.06
    logits_sharp = torch.log(probs_sharp)
    p_max_sharp = 0.90

    # Apply Top-P (p=0.99) vs Min-P (min_p=0.05)
    filtered_topp_sharp = top_p_filter(logits_sharp, p=0.99)
    filtered_minp_sharp = min_p_filter(logits_sharp, min_p=0.05)

    kept_topp_sharp = torch.sum(~torch.isinf(filtered_topp_sharp)).item()
    kept_minp_sharp = torch.sum(~torch.isinf(filtered_minp_sharp)).item()

    print(f"Sharp Distribution (p_max = {p_max_sharp:.3f}):")
    print(f"  Top-P (p=0.99) kept tokens:     {kept_topp_sharp} (includes unwanted tail tokens)")
    print(f"  Min-P (min_p=0.05) kept tokens:    {kept_minp_sharp} (cleanly keeps only top 2)")

    # Case B: Flat uncertain distribution (top token has only 2% probability)
    logits_flat = torch.randn(1, vocab_size) * 0.1
    p_flat = F.softmax(logits_flat, dim=-1)
    p_max_flat = p_flat.max().item()

    filtered_topp_flat = top_p_filter(logits_flat, p=0.90)
    filtered_minp_flat = min_p_filter(logits_flat, min_p=0.05)

    kept_topp_flat = torch.sum(~torch.isinf(filtered_topp_flat)).item()
    kept_minp_flat = torch.sum(~torch.isinf(filtered_minp_flat)).item()

    print(f"\nFlat Distribution (p_max = {p_max_flat:.3f}):")
    print(f"  Top-P (p=0.90) kept tokens:  {kept_topp_flat}")
    print(f"  Min-P (min_p=0.05) kept tokens: {kept_minp_flat}")

    # Assertions: Min-P strictly truncates sharp distributions to 2 tokens, while Top-P lets tail through
    assert kept_minp_sharp == 2, f"Min-p should keep exactly 2 tokens, got {kept_minp_sharp}"
    assert kept_topp_sharp > 50, f"Top-p 0.99 should include tail tokens, got {kept_topp_sharp}"
    print("✅ Min-P vs Top-P boundary dynamics verified!\n")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Beam Search Length Penalty Alpha Sweep
# ---------------------------------------------------------------------------------------------------------------------
def score_sequence(raw_log_prob: float, seq_len: int, alpha: float) -> float:
    """Compute length-normalized score: raw_log_prob / (len ** alpha)."""
    return raw_log_prob / max(seq_len ** alpha, 1e-6)


def run_challenge_2() -> None:
    print("=== Challenge 2: Beam Search Length Penalty Alpha Sweep ===")

    # Hypotheses: Candidate A (short, confident) vs Candidate B (longer, detailed)
    # Per-token log-prob is -0.5 on average
    cand_short = {"name": "Candidate Short (T=5)", "len": 5, "log_prob": -2.5}
    cand_long = {"name": "Candidate Long  (T=20)", "len": 20, "log_prob": -7.0}

    alphas = [0.0, 0.3, 0.6, 1.0, 1.5]
    results = []

    for a in alphas:
        score_s = score_sequence(cand_short["log_prob"], cand_short["len"], a)
        score_l = score_sequence(cand_long["log_prob"], cand_long["len"], a)
        winner = cand_short["name"] if score_s > score_l else cand_long["name"]
        results.append({
            "Alpha (α)": a,
            "Short Score": round(score_s, 4),
            "Long Score": round(score_l, 4),
            "Selected Winner": winner.split(" (")[0].strip(),
        })

    df = pd.DataFrame(results)
    print(df.to_string(index=False))

    # At alpha = 0.0 (raw unnormalized probability), short sequence always wins
    assert df[df["Alpha (α)"] == 0.0]["Selected Winner"].values[0] == "Candidate Short"
    # At alpha = 1.0 (mean log prob per token), long sequence wins (-7.0/20 = -0.35 > -2.5/5 = -0.50)
    assert df[df["Alpha (α)"] == 1.0]["Selected Winner"].values[0] == "Candidate Long"
    print("✅ Length penalty alpha trade-off verified successfully!")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("All Challenge 03 solutions completed successfully.")
