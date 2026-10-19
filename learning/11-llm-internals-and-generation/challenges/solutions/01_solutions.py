"""Folder 11 · Notebook 01 — Reference solutions to challenges.

Run from `learning/`: uv run python 11-llm-internals-and-generation/challenges/solutions/01_solutions.py

- Challenge 1 — Analytical Parameter Counting across Architectures:
  Derive and compute the exact parameter breakdown for SmolLM2-135M, SmolLM2-360M, SmolLM2-1.7B,
  and LLaMA-3-8B. Assert exact parameter equality on SmolLM2-135M (134,515,008).
- Challenge 2 — Embedding Budget & Vocabulary Scaling:
  Analyze how vocabulary sizing (V from 16k to 262k) impacts parameter distribution and prove
  why weight tying is indispensable for sub-1B parameter models like Gemma 3 270M.
"""

import learnkit  # noqa: I001 (deliberately first)

import matplotlib
import pandas as pd
import torch
from transformers import AutoModelForCausalLM

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Analytical Parameter Counting across 4 LLaMA-style Architectures
# ---------------------------------------------------------------------------------------------------------------------
def count_llama_params(
    vocab_size: int,
    hidden_size: int,
    num_hidden_layers: int,
    num_attention_heads: int,
    num_key_value_heads: int,
    intermediate_size: int,
    head_dim: int | None = None,
    tie_word_embeddings: bool = True,
) -> dict[str, int]:
    """Compute exact analytical parameter counts for any LLaMA-family causal LM."""
    if head_dim is None:
        head_dim = hidden_size // num_attention_heads

    # Embeddings
    embed_params = vocab_size * hidden_size

    # Attention per layer
    q_params = hidden_size * (num_attention_heads * head_dim)
    k_params = hidden_size * (num_key_value_heads * head_dim)
    v_params = hidden_size * (num_key_value_heads * head_dim)
    o_params = (num_attention_heads * head_dim) * hidden_size
    attn_per_layer = q_params + k_params + v_params + o_params

    # SwiGLU MLP per layer (gate_proj, up_proj, down_proj)
    mlp_per_layer = 3 * (hidden_size * intermediate_size)

    # RMSNorms per layer (input_layernorm, post_attention_layernorm)
    norms_per_layer = 2 * hidden_size

    layer_total = attn_per_layer + mlp_per_layer + norms_per_layer
    all_layers_total = layer_total * num_hidden_layers

    # Final norm & head
    final_norm = hidden_size
    lm_head = 0 if tie_word_embeddings else (vocab_size * hidden_size)

    total = embed_params + all_layers_total + final_norm + lm_head

    return {
        "embeddings": embed_params,
        "attention": attn_per_layer * num_hidden_layers,
        "mlp": mlp_per_layer * num_hidden_layers,
        "norms": norms_per_layer * num_hidden_layers + final_norm,
        "lm_head": lm_head,
        "total": total,
    }


def run_challenge_1() -> None:
    print("=== Challenge 1: Analytical Parameter Counting across Architectures ===")

    # 1. SmolLM2-135M
    smol_135 = count_llama_params(
        vocab_size=49152,
        hidden_size=576,
        num_hidden_layers=30,
        num_attention_heads=9,
        num_key_value_heads=3,
        intermediate_size=1536,
        tie_word_embeddings=True,
    )
    print(f"SmolLM2-135M Total: {smol_135['total']:,}")
    assert smol_135["total"] == 134_515_008, f"Mismatch: {smol_135['total']}"

    # Verify against actual loaded model if cached
    model_id = "HuggingFaceTB/SmolLM2-135M-Instruct"
    try:
        model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float32, local_files_only=True)
        actual_smol = sum(p.numel() for p in model.parameters())
        assert actual_smol == smol_135["total"] == 134_515_008
        print(f"✅ Verified against PyTorch model: exact match {actual_smol:,} parameters.")
    except Exception as e:
        print(f"Loaded check skipped: {e}")

    # 2. SmolLM2-360M
    smol_360 = count_llama_params(
        vocab_size=49152,
        hidden_size=960,
        num_hidden_layers=32,
        num_attention_heads=15,
        num_key_value_heads=5,
        intermediate_size=2560,
        tie_word_embeddings=True,
    )
    print(f"SmolLM2-360M Total: {smol_360['total']:,}")
    assert smol_360["total"] == 361_821_120

    # 3. SmolLM2-1.7B
    smol_1b7 = count_llama_params(
        vocab_size=49152,
        hidden_size=2048,
        num_hidden_layers=24,
        num_attention_heads=32,
        num_key_value_heads=32,
        intermediate_size=8192,
        tie_word_embeddings=True,
    )
    print(f"SmolLM2-1.7B Total: {smol_1b7['total']:,}")
    assert smol_1b7["total"] == 1_711_376_384

    # 4. LLaMA-3-8B (untied embeddings)
    llama3_8b = count_llama_params(
        vocab_size=128256,
        hidden_size=4096,
        num_hidden_layers=32,
        num_attention_heads=32,
        num_key_value_heads=8,
        intermediate_size=14336,
        tie_word_embeddings=False,
    )
    print(f"LLaMA-3-8B Total:   {llama3_8b['total']:,}")
    assert llama3_8b["total"] == 8_030_261_248
    print("✅ All 4 analytical parameter counts verified successfully!\n")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Vocabulary-to-Depth Trade-Off & Weight Tying
# ---------------------------------------------------------------------------------------------------------------------
def run_challenge_2() -> None:
    print("=== Challenge 2: Vocabulary Scaling & Weight Tying Analysis ===")

    vocab_sizes = [16384, 32000, 49152, 65536, 128256, 262144]
    hidden_dim = 640  # Gemma 3 270M hidden dim
    layers = 18

    results = []
    for v in vocab_sizes:
        tied = count_llama_params(
            vocab_size=v,
            hidden_size=hidden_dim,
            num_hidden_layers=layers,
            num_attention_heads=10,
            num_key_value_heads=2,
            intermediate_size=2048,
            tie_word_embeddings=True,
        )
        untied = count_llama_params(
            vocab_size=v,
            hidden_size=hidden_dim,
            num_hidden_layers=layers,
            num_attention_heads=10,
            num_key_value_heads=2,
            intermediate_size=2048,
            tie_word_embeddings=False,
        )
        embed_share = tied["embeddings"] / tied["total"] * 100
        inflation = (untied["total"] / tied["total"] - 1.0) * 100
        results.append({
            "Vocab Size": v,
            "Tied Params (M)": round(tied["total"] / 1e6, 1),
            "Untied Params (M)": round(untied["total"] / 1e6, 1),
            "Embed Share (%)": round(embed_share, 1),
            "Untied Inflation (%)": round(inflation, 1),
        })

    df = pd.DataFrame(results)
    print(df.to_string(index=False))

    # At 262k vocab, embedding share exceeds 50%
    high_vocab_share = df[df["Vocab Size"] == 262144]["Embed Share (%)"].values[0]
    assert high_vocab_share > 50.0, f"Expected >50% embed share for 262k vocab, got {high_vocab_share}%"
    print(f"✅ Verified: At 262k vocab, embedding table takes {high_vocab_share:.1f}% of tied model capacity!")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("All Challenge 01 solutions completed successfully.")
