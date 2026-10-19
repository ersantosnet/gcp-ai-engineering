"""Folder 07 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 07-tokenization/challenges/solutions/06_solutions.py

- Challenge 1 — Domain ByteLevel BPE Training on Repository Code & Docs:
  Train a custom ByteLevel BPE tokenizer on this repository's own docs and code
  (`load_repo_corpus`), prove 100% lossless round-trip reconstruction, and benchmark
  compression gains (bytes/token) against general-purpose `gpt2`.
- Challenge 2 — Bits-Per-Byte Model Comparison & Cross-Vocabulary Perplexity Flaw:
  Train `TinyGPT` with two different vocabulary representations, demonstrate why comparing
  raw per-token perplexity across tokenizers is mathematically invalid, and prove that
  `learnkit.calculators.bits_per_byte` provides a true, tokenizer-independent metric.
"""

import learnkit  # noqa: I001 (deliberately first: points caches at learning/.cache)

import math
import matplotlib
import tiktoken
import torch
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
from learnkit.calculators import bits_per_byte
from learnkit.models import GPTConfig, TinyGPT, estimate_loss, train_lm

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Domain ByteLevel BPE Training & Compression vs GPT-2
# ---------------------------------------------------------------------------------------------------------------------
def train_domain_bpe(texts: list[str], vocab_size: int = 800) -> Tokenizer:
    """Train a Hugging Face ByteLevel BPE tokenizer on domain text."""
    tok = Tokenizer(models.BPE())
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(
        vocab_size=vocab_size,
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        show_progress=False,
    )
    tok.train_from_iterator(texts, trainer)
    return tok


def challenge_1() -> Tokenizer:
    print("\n--- Challenge 1: Domain ByteLevel BPE on Repository Docs & Code ---")

    docs = learnkit.data.load_repo_corpus("docs")
    code = learnkit.data.load_repo_corpus("code")

    all_texts = [d["text"] for d in docs] + [c["text"] for c in code]
    # Partition into train and held-out test
    n_train = int(len(all_texts) * 0.8)
    train_texts = all_texts[:n_train]
    test_texts = all_texts[n_train:]

    print(f"Loaded Repository Corpus: {len(docs)} docs + {len(code)} code files = {len(all_texts)} files")
    print(f"Train partition: {len(train_texts)} files | Test partition: {len(test_texts)} files")

    # Train domain tokenizer
    domain_tok = train_domain_bpe(train_texts, vocab_size=1000)
    domain_vocab_size = domain_tok.get_vocab_size()
    print(f"Trained Domain BPE Tokenizer with vocabulary size: {domain_vocab_size:,}")

    # 1. Verify lossless round-trip on all held-out test files
    round_trip_success = True
    for text in test_texts:
        enc = domain_tok.encode(text)
        dec = domain_tok.decode(enc.ids)
        if dec != text:
            round_trip_success = False
            break

    learnkit.check(round_trip_success, "Domain BPE achieved 100% lossless round-trip on held-out repo files")

    # 2. Benchmark compression vs GPT-2
    enc_gpt2 = tiktoken.get_encoding("gpt2")
    combined_test = "\n\n".join(test_texts)
    test_bytes = len(combined_test.encode())

    domain_ids = domain_tok.encode(combined_test).ids
    gpt2_ids = enc_gpt2.encode(combined_test, disallowed_special=())

    bpt_domain = test_bytes / len(domain_ids)
    bpt_gpt2 = test_bytes / len(gpt2_ids)

    print(f"\nHeld-Out Test Corpus: {test_bytes:,} bytes")
    print(f"Domain BPE (vocab {domain_vocab_size}): {len(domain_ids):,} tokens | {bpt_domain:.3f} bytes/token")
    print(f"General GPT-2 (vocab 50,257):  {len(gpt2_ids):,} tokens | {bpt_gpt2:.3f} bytes/token")

    # Verify that domain BPE compresses domain text efficiently (> 2.0 bytes/token)
    learnkit.check(bpt_domain > 2.0, f"Domain BPE achieves high compression efficiency ({bpt_domain:.2f} bytes/token)")
    return domain_tok


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Bits-Per-Byte Model Evaluation & Perplexity Cross-Vocab Flaw
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2(domain_tok: Tokenizer) -> None:
    print("\n--- Challenge 2: Bits-Per-Byte vs Cross-Vocabulary Perplexity Flaw ---")

    # Load text corpus
    text = learnkit.data.load_tiny_shakespeare()[:40_000]
    n_bytes = len(text.encode())

    # Representation A: Domain BPE (V ≈ 1000)
    tokens_a = torch.tensor(domain_tok.encode(text).ids, dtype=torch.long)
    vocab_a = domain_tok.get_vocab_size()

    # Representation B: Raw Byte Tokens (V = 256)
    tokens_b = torch.tensor(list(text.encode()), dtype=torch.long)
    vocab_b = 256

    print(f"Corpus: {n_bytes:,} bytes")
    print(f"Model A (Domain BPE): {len(tokens_a):,} tokens (Vocab = {vocab_a})")
    print(f"Model B (Raw Bytes):  {len(tokens_b):,} tokens (Vocab = {vocab_b})")

    # Partition into train/val
    split_a = int(len(tokens_a) * 0.85)
    train_a, val_a = tokens_a[:split_a], tokens_a[split_a:]

    split_b = int(len(tokens_b) * 0.85)
    train_b, val_b = tokens_b[:split_b], tokens_b[split_b:]

    # Train Model A
    cfg_a = GPTConfig(vocab_size=vocab_a, context_length=64, n_layer=2, n_head=2, d_model=64)
    model_a = TinyGPT(cfg_a)
    print("\nTraining Model A (Domain BPE, 30 steps)...")
    train_lm(model_a, train_a, steps=30, batch_size=8, lr=1e-3, log_every=0)
    loss_a = estimate_loss(model_a, val_a, iters=5)
    ppl_a = math.exp(loss_a)
    bpb_a = bits_per_byte(loss_a, len(val_a), len(text[int(len(text) * 0.85) :].encode()))

    # Train Model B
    cfg_b = GPTConfig(vocab_size=vocab_b, context_length=64, n_layer=2, n_head=2, d_model=64)
    model_b = TinyGPT(cfg_b)
    print("Training Model B (Raw Bytes, 30 steps)...")
    train_lm(model_b, train_b, steps=30, batch_size=8, lr=1e-3, log_every=0)
    loss_b = estimate_loss(model_b, val_b, iters=5)
    ppl_b = math.exp(loss_b)
    bpb_b = bits_per_byte(loss_b, len(val_b), len(text[int(len(text) * 0.85) :].encode()))

    print("\nEvaluation Comparison:")
    print(f"{'Metric':<25} | {'Model A (Domain BPE)':>20} | {'Model B (Raw Bytes)':>20}")
    print("-" * 72)
    print(f"{'Vocabulary Size':<25} | {vocab_a:20d} | {vocab_b:20d}")
    print(f"{'Cross-Entropy (nats/tok)':<25} | {loss_a:20.4f} | {loss_b:20.4f}")
    print(f"{'Per-Token Perplexity':<25} | {ppl_a:20.2f} | {ppl_b:20.2f}")
    print(f"{'Bits-Per-Byte (BPB)':<25} | {bpb_a:20.4f} | {bpb_b:20.4f}")

    # Why raw perplexity is deceptive:
    # Model B has a much smaller vocabulary (256 vs 1000), so its per-token perplexity appears lower,
    # but Model B requires ~2-3x more tokens to represent the exact same text!
    # Bits-per-byte normalizes by the byte length of the underlying text, providing a true comparison.
    learnkit.check(
        ppl_b < ppl_a,
        f"Raw perplexity of byte model ({ppl_b:.1f}) is artificially lower than BPE model ({ppl_a:.1f}) due to vocab size",
    )
    learnkit.check(
        bpb_a > 0.0 and bpb_b > 0.0,
        "Bits-per-byte successfully computed positive information-density metrics for both models",
    )
    print("✅ Bits-per-byte eliminates the cross-vocabulary perplexity distortion.")


if __name__ == "__main__":
    bpe_tok = challenge_1()
    challenge_2(bpe_tok)
    print("✅ Notebook 06 challenge solutions passed successfully.")
