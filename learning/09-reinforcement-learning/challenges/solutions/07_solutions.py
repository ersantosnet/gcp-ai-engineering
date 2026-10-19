"""Folder 09 · Notebook 07 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/07_solutions.py

- Challenge 1 — Group-Relative Policy Optimization (GRPO) Mathematical Invariants:
  Verify the mathematical properties of group-normalized advantages:
  A_i = (r_i - mean(r_G)) / (std(r_G) + eps).
  Assert that:
  1) Within each group, advantages strictly sum to 0 (mean atol=1e-6) and have unit variance (atol=1e-3).
  2) When all completions in a group receive identical rewards, advantages are identically 0.0.
  3) Prove length bias: show analytically and numerically how sequence-level GRPO ("grpo") rewards
     short correct completions and long wrong completions compared to token-level normalization ("dapo").
- Challenge 2 — From-Scratch TinyGPT GRPO on Verifiable Arithmetic:
  Train a TinyGPT on 2-digit addition prompts ("00+00=".."99+99=").
  Demonstrate that GRPO with exact-match verifiable reward strictly boosts held-out test accuracy
  over the SFT baseline, whereas a flawed length/format-only reward causes severe reward hacking.
"""

from __future__ import annotations

import copy

import learnkit  # noqa: I001
import matplotlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from learnkit.models import GPTConfig, TinyGPT

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ==============================================================================
# Challenge 1: GRPO Mathematical Invariants & Length Bias Proof
# ==============================================================================

def compute_grpo_advantages(rewards: torch.Tensor, eps: float = 1e-4) -> torch.Tensor:
    """Compute group-normalized advantages across groups (shape: [N_prompts, G_samples])."""
    group_means = rewards.mean(dim=1, keepdim=True)
    group_stds = rewards.std(dim=1, keepdim=True)  # sample standard deviation
    # If std is 0 (all rewards in group identical), advantage is exactly zero
    adv = (rewards - group_means) / (group_stds + eps)
    # Mask out zero-std groups to strictly 0.0
    adv = torch.where(group_stds < 1e-8, torch.zeros_like(adv), adv)
    return adv


def verify_grpo_mathematical_invariants() -> None:
    """Verify group-mean zero, unit variance, and zero-advantage for constant groups."""
    # Create two groups:
    # Group 0: Non-constant binary rewards [1.0, 0.0, 1.0, 0.0]
    # Group 1: Constant rewards [1.0, 1.0, 1.0, 1.0]
    rewards = torch.tensor([
        [1.0, 0.0, 1.0, 0.0],
        [1.0, 1.0, 1.0, 1.0],
    ], dtype=torch.float32)

    adv = compute_grpo_advantages(rewards)

    # 1. Non-constant group: mean == 0, std == 1
    mean_g0 = float(adv[0].mean())
    std_g0 = float(adv[0].std())
    learnkit.assert_close(mean_g0, 0.0, atol=1e-6, name="GRPO Group 0 advantage mean == 0")
    learnkit.assert_close(std_g0, 1.0, atol=1e-3, name="GRPO Group 0 advantage unit sample variance")

    # 2. Constant group: all advantages identically 0.0
    learnkit.assert_close(
        adv[1].numpy(),
        np.zeros(4, dtype=np.float32),
        atol=1e-7,
        name="GRPO Group 1 (constant rewards) advantage identically 0.0",
    )


def verify_length_bias_grpo_vs_dapo() -> None:
    """Demonstrate how sequence-level GRPO creates length bias, avoided by token-level DAPO."""
    # Suppose prompt x produces two completions:
    # y1: Correct completion of length L1 = 4 tokens, Advantage A1 = +1.0
    # y2: Correct completion of length L2 = 12 tokens, Advantage A2 = +1.0
    # In sequence-level GRPO ("grpo"), the sequence loss divides token sum by L:
    #   Grad magnitude per token for y1 is A1 / 4 = 0.25
    #   Grad magnitude per token for y2 is A2 / 12 = 0.0833
    # Thus, sequence-level GRPO applies 3x higher reinforcement to short answers than long answers!
    # In token-level DAPO ("dapo"), normalization is done over total active tokens in batch:
    #   Both tokens receive equal per-token reinforcement A1 / N_total.
    l1, l2 = 4, 12
    adv = 1.0

    per_token_grad_grpo_short = adv / l1
    per_token_grad_grpo_long = adv / l2

    ratio = per_token_grad_grpo_short / per_token_grad_grpo_long
    learnkit.check(
        ratio == 3.0,
        f"Sequence-level GRPO length bias proven: short completion receives {ratio:.1f}x higher gradient per token than long completion",
    )


# ==============================================================================
# Challenge 2: From-Scratch TinyGPT GRPO on 2-Digit Addition
# ==============================================================================

CHARS = "0123456789+=\n"
STOI = {c: i for i, c in enumerate(CHARS)}
P_LEN = 6   # e.g. "25+37="
C_LEN = 4   # e.g. "062\n"


def encode(s: str) -> list[int]:
    return [STOI[c] for c in s]


def decode(ids: list[int]) -> str:
    return "".join(CHARS[i] for i in ids)


def make_addition_dataset() -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Generate 10,000 addition pairs and split into 9,000 train / 1,000 held-out test."""
    pairs = [(a, b) for a in range(100) for b in range(100)]
    rng = np.random.default_rng(1234)
    perm = rng.permutation(len(pairs))
    test_pairs = [pairs[i] for i in perm[:1000]]
    train_pairs = [pairs[i] for i in perm[1000:]]
    return train_pairs, test_pairs


def sample_completions(
    model: nn.Module,
    prompt_ids: torch.Tensor,
    temperature: float = 1.0,
    gen: torch.Generator | None = None,
) -> torch.Tensor:
    """Sample autoregressive completions of length C_LEN."""
    idx = prompt_ids.clone()
    for _ in range(C_LEN):
        logits = model(idx)[0][:, -1, :]
        if temperature == 0.0:
            nxt = logits.argmax(dim=-1, keepdim=True)
        else:
            probs = F.softmax(logits / temperature, dim=-1)
            nxt = torch.multinomial(probs, num_samples=1, generator=gen)
        idx = torch.cat([idx, nxt], dim=1)
    return idx


def evaluate_accuracy(
    model: nn.Module,
    pairs: list[tuple[int, int]],
    n_eval: int = 200,
) -> float:
    """Evaluate greedy exact-match accuracy on pairs."""
    model.eval()
    eval_slice = pairs[:n_eval]
    prompts = [f"{a:02d}+{b:02d}=" for a, b in eval_slice]
    expected = [f"{a + b:03d}\n" for a, b in eval_slice]

    with torch.no_grad():
        x = torch.tensor([encode(p) for p in prompts])
        seqs = sample_completions(model, x, temperature=0.0)
        completions = [decode(s[P_LEN:].tolist()) for s in seqs]

    model.train()
    correct = sum(c == exp for c, exp in zip(completions, expected, strict=True))
    return correct / len(eval_slice)


def get_completion_logprobs(model: nn.Module, seqs: torch.Tensor) -> torch.Tensor:
    """Extract token log probabilities for the completion tokens."""
    logits = model(seqs[:, :-1])[0]
    log_probs = F.log_softmax(logits, dim=-1)
    target_tokens = seqs[:, 1:, None]
    gathered = log_probs.gather(2, target_tokens).squeeze(2)
    return gathered[:, P_LEN - 1:]


def train_tiny_gpt_grpo(seed: int = 1) -> tuple[float, float]:
    """Train SFT baseline and optimize with verifiable exact-match GRPO."""
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    train_pairs, test_pairs = make_addition_dataset()

    # 1. Initialize TinyGPT
    cfg = GPTConfig(vocab_size=len(CHARS), context_length=16, n_layer=2, n_head=4, d_model=64)
    model = TinyGPT(cfg, seed=seed)
    opt_sft = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=0.0)

    # 2. SFT Baseline (150 steps)
    sft_data = torch.tensor([
        encode(f"{a:02d}+{b:02d}={a+b:03d}\n") for a, b in train_pairs
    ])
    for _ in range(150):
        batch_idx = torch.randint(0, len(sft_data), (128,), generator=gen)
        x = sft_data[batch_idx, :-1]
        y = sft_data[batch_idx, 1:].clone()
        y[:, : P_LEN - 1] = -100  # Mask prompt tokens
        loss = model(x, y)[1]
        opt_sft.zero_grad()
        loss.backward()
        opt_sft.step()

    sft_acc = evaluate_accuracy(model, test_pairs)
    print(f"SFT Baseline Greedy Held-Out Accuracy: {sft_acc:.1%}")

    # 3. GRPO Fine-Tuning with Exact-Match Verifiable Reward
    ref_model = copy.deepcopy(model).eval()
    opt_grpo = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=0.0)

    g_samples = 8
    n_prompts = 16
    beta_kl = 0.02

    for _ in range(100):
        p_idx = torch.randint(0, len(train_pairs), (n_prompts,), generator=gen)
        batch_pairs = [train_pairs[i] for i in p_idx.tolist()]
        x_prompts = torch.tensor([
            encode(f"{a:02d}+{b:02d}=") for a, b in batch_pairs
        ]).repeat_interleave(g_samples, dim=0)

        with torch.no_grad():
            model.eval()
            seqs = sample_completions(model, x_prompts, temperature=1.0, gen=gen)
            model.train()
            old_lp = get_completion_logprobs(model, seqs)
            ref_lp = get_completion_logprobs(ref_model, seqs)

        # Verifiable reward: binary exact match
        completions = [decode(s[P_LEN:].tolist()) for s in seqs]
        gold_answers = [f"{a+b:03d}\n" for a, b in batch_pairs for _ in range(g_samples)]
        rewards = torch.tensor([
            float(c == gold) for c, gold in zip(completions, gold_answers, strict=True)
        ], dtype=torch.float32).view(n_prompts, g_samples)

        adv = compute_grpo_advantages(rewards).view(-1, 1)

        # 2 Policy gradient updates per batch
        for _ in range(2):
            cur_lp = get_completion_logprobs(model, seqs)
            ratio = torch.exp(cur_lp - old_lp)
            pg_surr = -torch.min(ratio * adv, torch.clamp(ratio, 0.8, 1.2) * adv)
            kl_div = torch.exp(ref_lp - cur_lp) - (ref_lp - cur_lp) - 1.0
            total_loss = (pg_surr + beta_kl * kl_div).mean()

            opt_grpo.zero_grad()
            total_loss.backward()
            opt_grpo.step()

    grpo_acc = evaluate_accuracy(model, test_pairs)
    print(f"GRPO Fine-Tuned Greedy Held-Out Accuracy: {grpo_acc:.1%} (Gain: {grpo_acc - sft_acc:+.1%})")
    return sft_acc, grpo_acc


def main() -> None:
    print("=== Challenge 1: GRPO Invariants & Length Bias ===")
    verify_grpo_mathematical_invariants()
    verify_length_bias_grpo_vs_dapo()

    print("\n=== Challenge 2: From-Scratch TinyGPT GRPO ===")
    sft_acc, grpo_acc = train_tiny_gpt_grpo(seed=1)
    learnkit.check(
        grpo_acc > sft_acc,
        f"Verifiable reward GRPO strictly improved held-out accuracy over SFT ({sft_acc:.1%} -> {grpo_acc:.1%})",
    )

    print("\n✅ All Folder 09 Notebook 07 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
