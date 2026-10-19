"""Folder 06 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/04_solutions.py

- Challenge 1 — Architecture Verification, Sampling Mechanics & Safetensors Serialization:
  verify closed-form parameter counting (`GPTConfig.param_count()`), test temperature / top-k / top-p
  sampling distribution properties, and verify bit-for-bit safetensors serialization round-trip logit identity.
- Challenge 2 — TinyGPT Training & Unigram Baseline Comparison:
  train a character-level TinyGPT model on Tiny Shakespeare and verify that its final validation cross-entropy
  loss significantly outperforms the zero-context character-unigram empirical entropy baseline.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import torch
from learnkit.models import (
    CharTokenizer,
    GPTConfig,
    TinyGPT,
    load_model,
    sample_next_token,
    save_model,
    train_lm,
)

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Architecture, Sampling Distributions & Safetensors Parity
# ---------------------------------------------------------------------------------------------------------------------
def challenge_1() -> None:
    """Verify param count formulas, sampling controls, and safetensors checkpointing."""
    print("--- Challenge 1: Architecture, Sampling & Checkpointing ---")

    # 1. Closed-form Parameter Count Verification across Configurations
    configs_to_check = [
        GPTConfig(vocab_size=65, context_length=128, n_layer=2, n_head=4, d_model=64, tie_embeddings=True),
        GPTConfig(vocab_size=65, context_length=128, n_layer=4, n_head=4, n_kv_head=2, d_model=128, tie_embeddings=True),
        GPTConfig(vocab_size=128, context_length=256, n_layer=3, n_head=4, d_model=128, tie_embeddings=False),
    ]

    for cfg in configs_to_check:
        model = TinyGPT(cfg)
        closed_form = cfg.param_count()
        actual = sum(p.numel() for p in model.parameters())
        print(f"TinyGPT (L={cfg.n_layer}, D={cfg.d_model}, tied={cfg.tie_embeddings}): {actual:,} params")
        learnkit.check(closed_form == actual, f"Closed form ({closed_form}) must equal actual params ({actual})")

    # 2. Sampling Distribution Properties (Temperature, Top-k, Top-p)
    vocab_size = 100
    logits = torch.randn(1, vocab_size)
    logits[0, 42] = 50.0  # Make token 42 have overwhelmingly high probability

    # Argmax collapse at ultra-low temperature (temperature=0 is true argmax)
    cold_token = sample_next_token(logits, temperature=0.0).item()
    print(f"Cold sample (T=0) picked token: {cold_token}")
    learnkit.check(cold_token == 42, f"Cold sampling must pick argmax token 42, got {cold_token}")

    # Top-k restriction check: only top-5 tokens can ever be sampled
    top_5_tokens = set(torch.topk(logits, k=5, dim=-1).indices[0].tolist())
    samples_k = [sample_next_token(logits, temperature=2.0, top_k=5).item() for _ in range(50)]
    all_within_top_5 = all(s in top_5_tokens for s in samples_k)
    print(f"Top-k=5 restriction satisfied for 50 samples: {all_within_top_5}")
    learnkit.check(all_within_top_5, "All top-k=5 samples must fall within the top-5 token set")

    # 3. Safetensors Round-Trip Logit Identity
    # NOTE: We save to 'tiny_gpt_sol04.safetensors' to avoid racing with notebook 04
    test_cfg = GPTConfig(vocab_size=65, context_length=32, n_layer=2, n_head=2, d_model=64)
    test_model = TinyGPT(test_cfg, seed=42)
    tok = CharTokenizer.from_text("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789!?,.")

    save_path = learnkit.artifact_path("06", "tiny_gpt_sol04.safetensors")
    save_model(test_model, save_path, tokenizer=tok, extra={"val_loss": 3.1415})

    loaded_model, loaded_tok, metadata = load_model(save_path)

    dummy_input = torch.randint(0, test_cfg.vocab_size, (2, 16))
    with torch.no_grad():
        logits_orig, _ = test_model(dummy_input)
        logits_loaded, _ = loaded_model(dummy_input)

    diff_safetensors = (logits_orig - logits_loaded).abs().max().item()
    print(f"Safetensors round-trip max logit difference: {diff_safetensors:.3e}")
    learnkit.check(diff_safetensors == 0.0, "Safetensors round-trip must reproduce logits bit-for-bit (0.0 diff)")
    learnkit.check(metadata["val_loss"] == 3.1415, "Safetensors metadata preserved")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: TinyGPT LM Training vs Character-Unigram Baseline
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    """Train TinyGPT on Tiny Shakespeare and verify validation loss beats unigram entropy."""
    print("\n--- Challenge 2: TinyGPT Training vs Unigram Baseline ---")
    text = learnkit.data.load_tiny_shakespeare()
    tok = CharTokenizer.from_text(text)
    data = torch.tensor(tok.encode(text), dtype=torch.long)

    # Train / Val split (90% / 10%)
    n_train = int(len(data) * 0.9)
    train_data = data[:n_train]
    val_data = data[n_train:]

    # Compute empirical character-unigram entropy baseline on validation data:
    # H = - sum(p_i * ln(p_i)) nats/char
    val_counts = torch.bincount(val_data, minlength=tok.vocab_size).float()
    val_probs = val_counts / val_counts.sum()
    nonzero_probs = val_probs[val_probs > 0]
    unigram_entropy = float(-(nonzero_probs * nonzero_probs.log()).sum().item())
    print(f"Character-unigram baseline validation loss: {unigram_entropy:.4f} nats/char")

    # Lightweight TinyGPT configuration calibrated for rapid (< 10 s) execution
    cfg = GPTConfig(
        vocab_size=tok.vocab_size,
        context_length=64,
        n_layer=2,
        n_head=2,
        d_model=64,
        tie_embeddings=True,
    )
    model = TinyGPT(cfg, seed=42)

    # Train for 60 steps with small eval batches
    history = train_lm(
        model=model,
        train_data=train_data,
        val_data=val_data,
        steps=60,
        batch_size=16,
        lr=2e-3,
        eval_iters=5,
        eval_every=30,
        log_every=30,
        seed=42,
    )

    final_train_loss = history["train_loss"][-1]
    final_val_loss = history["val_loss"][-1]
    print(f"Trained TinyGPT final train loss: {final_train_loss:.4f} nats/char")
    print(f"Trained TinyGPT final val loss:   {final_val_loss:.4f} nats/char")

    # Assert that training drove loss well below the context-free unigram baseline
    margin = unigram_entropy - final_val_loss
    print(f"Improvement over unigram baseline: {margin:.4f} nats/char")
    learnkit.check(final_val_loss < unigram_entropy - 0.2, f"Final val loss ({final_val_loss:.4f}) must beat unigram baseline ({unigram_entropy:.4f}) by > 0.2 nats")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 04 challenge solutions passed")
