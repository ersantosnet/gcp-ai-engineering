"""Folder 06 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/06_solutions.py

- Challenge 1 — Exact Parameter Count Reproduction across 7 Hugging Face Model Families:
  instantiate real Hugging Face configurations on PyTorch's `meta` device (zero VRAM overhead) and reproduce
  exact parameter counts for BERT (109M), GPT-2 (124M), T5-Small (60M), SmolLM2-135M (134M), Qwen2.5-0.5B (494M),
  Qwen3-30B-A3B (30.5B total / 3.35B active), and DeepSeek-V3 (671B total / 37.6B active).
- Challenge 2 — Mixture-of-Experts Top-k Routing & Switch Load-Balancing:
  implement a top-k MoE router with Switch-style auxiliary loss (α · E · Σ f_i · P_i), proving that the auxiliary
  loss prevents router collapse by keeping the max-to-mean expert load ratio < 2.0, whereas removing it causes
  severe collapse with max-to-mean ratio > 2.0.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoModel, AutoModelForCausalLM, AutoModelForSeq2SeqLM

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Meta-Device Parameter Counting for Major Model Families
# ---------------------------------------------------------------------------------------------------------------------
def challenge_1() -> None:
    """Verify exact parameter counts on PyTorch meta-device for 7 model families."""
    print("--- Challenge 1: Meta-Device Parameter Counting ---")

    configs = [
        ("google-bert/bert-base-uncased", AutoModel, 109_482_240, "Encoder-only (bidirectional BERT)"),
        ("openai-community/gpt2", AutoModelForCausalLM, 124_439_808, "Decoder-only (causal GPT-2)"),
        ("google-t5/t5-small", AutoModelForSeq2SeqLM, 60_506_624, "Encoder-Decoder (T5)"),
        ("HuggingFaceTB/SmolLM2-135M", AutoModelForCausalLM, 134_515_008, "Modern Llama-style Decoder"),
        ("Qwen/Qwen2.5-0.5B", AutoModelForCausalLM, 494_032_768, "Dense Qwen2.5 with QKV Bias"),
        ("Qwen/Qwen3-30B-A3B", AutoModelForCausalLM, 30_532_122_624, "MoE: 128 experts, top-8 routed"),
        ("deepseek-ai/DeepSeek-V3", AutoModelForCausalLM, 671_026_404_352, "MoE: 256 routed experts + MLA"),
    ]

    for repo_name, model_cls, expected_total, desc in configs:
        cfg = learnkit.data.load_hf_config(repo_name)
        with torch.device("meta"):
            model = model_cls.from_config(cfg)
        actual_total = sum(p.numel() for p in model.parameters())

        print(f"[{repo_name}] ({desc}):")
        print(f"  Exact params: {actual_total:,} (expected {expected_total:,})")
        learnkit.check(actual_total == expected_total, f"{repo_name} params ({actual_total:,}) must equal {expected_total:,}")

        # For MoE models, audit active parameters
        if "A3B" in repo_name or "DeepSeek" in repo_name:
            # Expert parameters in transformers 5.x are fused 3D tensors containing ".experts."
            expert_params = sum(p.numel() for name, p in model.named_parameters() if ".experts." in name)
            non_expert_params = actual_total - expert_params

            if "A3B" in repo_name:
                num_experts, top_k = 128, 8
            else:
                num_experts, top_k = 256, 8

            active_expert_params = int(expert_params * (top_k / num_experts))
            total_active = non_expert_params + active_expert_params
            active_pct = (total_active / actual_total) * 100.0
            print(f"  MoE Breakdown: Total={actual_total / 1e9:.2f}B | Active={total_active / 1e9:.2f}B ({active_pct:.1f}%)")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Top-k Mixture-of-Experts Router & Switch Load-Balancing Loss
# ---------------------------------------------------------------------------------------------------------------------
def run_moe_experiment(use_aux_loss: bool, steps: int = 50) -> tuple[float, list[float]]:
    """Train an MoE router with or without Switch auxiliary load-balancing loss."""
    learnkit.seed_everything(42)
    b, t, d_model = 16, 32, 32
    num_tokens = b * t
    num_experts = 8
    top_k = 2

    router = nn.Linear(d_model, num_experts, bias=True)
    # Give initial slight quality advantage to experts 0 and 1 to simulate rich-get-richer dynamics
    expert_quality = torch.tensor([2.0, 1.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

    optimizer = torch.optim.Adam(router.parameters(), lr=0.05)

    for _ in range(steps):
        x = torch.randn(num_tokens, d_model)
        logits = router(x)
        probs = F.softmax(logits, dim=-1)
        topk_probs, topk_idx = torch.topk(probs, top_k, dim=-1)

        # Task loss: higher reward for selecting higher-quality experts
        reward = expert_quality[topk_idx]
        task_loss = -(topk_probs * reward).mean()

        # Switch-style auxiliary load balancing loss:
        # f_i: fraction of token dispatches sent to expert i
        dispatch_mask = F.one_hot(topk_idx, num_experts).float()
        f = dispatch_mask.sum(dim=(0, 1)) / (num_tokens * top_k)
        # P_i: average router probability allocated to expert i
        p_mean = probs.mean(dim=0)
        aux_loss = num_experts * (f * p_mean).sum()

        loss = task_loss + (1.5 * aux_loss if use_aux_loss else 0.0)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

    # Evaluate dispatch distribution on held-out tokens
    x_test = torch.randn(1000, d_model)
    with torch.no_grad():
        probs_test = F.softmax(router(x_test), dim=-1)
        _, topk_idx_test = torch.topk(probs_test, top_k, dim=-1)
        counts = torch.bincount(topk_idx_test.view(-1), minlength=num_experts).float()
        mean_load = counts.mean().item()
        max_load = counts.max().item()
        ratio = max_load / mean_load
        return ratio, counts.tolist()


def challenge_2() -> None:
    """Verify router collapse prevention via Switch load-balancing loss."""
    print("\n--- Challenge 2: MoE Router Collapse & Auxiliary Loss ---")
    ratio_no_aux, counts_no_aux = run_moe_experiment(use_aux_loss=False)
    ratio_aux, counts_aux = run_moe_experiment(use_aux_loss=True)

    print(f"Without Auxiliary Loss (collapse): Max/Mean Ratio = {ratio_no_aux:.2f}")
    print(f"  Token counts per expert: {[int(c) for c in counts_no_aux]}")

    print(f"With Auxiliary Loss (balanced):    Max/Mean Ratio = {ratio_aux:.2f}")
    print(f"  Token counts per expert: {[int(c) for c in counts_aux]}")

    # Assertions
    # Without aux loss, router collapse occurs (ratio > 2.0)
    learnkit.check(ratio_no_aux > 2.0, f"Unbalanced router max/mean ratio ({ratio_no_aux:.2f}) must exceed 2.0")
    # With aux loss, router balances dispatch load (ratio < 2.0)
    learnkit.check(ratio_aux < 2.0, f"Balanced router max/mean ratio ({ratio_aux:.2f}) must remain below 2.0")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 06 challenge solutions passed")
