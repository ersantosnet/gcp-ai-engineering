"""Folder 10 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 10-nlp-foundations/challenges/solutions/01_solutions.py

- Challenge 1 — Count-Based N-Gram Language Model & Add-k Smoothing:
  Build character- and word-level bigram/trigram language models from scratch.
  Implement maximum likelihood count tables, Add-k Laplace smoothing (k in [0.01, 1.0]),
  and evaluate cross-entropy perplexity on held-out text.
- Challenge 2 — Backoff & Unseen N-Gram Perplexity Collapse:
  Demonstrate that un-smoothed MLE models collapse to infinite perplexity on unseen n-grams.
  Implement Jelinek-Mercer linear interpolation backoff across trigram, bigram, and unigram
  models, proving strictly finite perplexity on arbitrary held-out corpora.
"""

from __future__ import annotations

import collections
import math
from pathlib import Path

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Count-Based N-Gram Language Model with Add-k Smoothing
# ---------------------------------------------------------------------------------------------------------------------
class NGramLanguageModel:
    """N-gram language model supporting arbitrary order n and Add-k Laplace smoothing."""

    def __init__(self, n: int = 2, k: float = 0.1) -> None:
        self.n = n
        self.k = k
        self.counts: dict[tuple[str, ...], collections.Counter[str]] = collections.defaultdict(collections.Counter)
        self.vocab: set[str] = set()

    def train(self, tokens: list[str]) -> None:
        """Fit count tables over token sequence."""
        self.vocab.update(tokens)
        pad = ["<s>"] * (self.n - 1)
        padded = pad + tokens + ["</s>"]

        for i in range(len(padded) - self.n + 1):
            context = tuple(padded[i : i + self.n - 1])
            target = padded[i + self.n - 1]
            self.counts[context][target] += 1

    def prob(self, target: str, context: tuple[str, ...]) -> float:
        """Calculate P(target | context) with Add-k Laplace smoothing."""
        ctx_counter = self.counts.get(context, collections.Counter())
        count = ctx_counter[target]
        total = sum(ctx_counter.values())
        v_size = len(self.vocab) + 1  # include </s>

        if self.k == 0.0:
            return count / total if total > 0 else 0.0

        return (count + self.k) / (total + self.k * v_size)

    def perplexity(self, tokens: list[str]) -> float:
        """Compute cross-entropy perplexity: exp(-1/N * sum(log P))."""
        pad = ["<s>"] * (self.n - 1)
        padded = pad + tokens + ["</s>"]
        log_prob_sum = 0.0
        n_eval = 0

        for i in range(len(padded) - self.n + 1):
            context = tuple(padded[i : i + self.n - 1])
            target = padded[i + self.n - 1]
            p = self.prob(target, context)
            if p <= 0.0:
                return float("inf")
            log_prob_sum += math.log(p)
            n_eval += 1

        return math.exp(-log_prob_sum / n_eval)


# Load TinyShakespeare or fallback sample
shakespeare_path = Path(".cache/downloads/text/tinyshakespeare.txt")
if shakespeare_path.exists():
    text_corpus = shakespeare_path.read_text(encoding="utf-8")[:10000]
else:
    text_corpus = "To be or not to be, that is the question: whether tis nobler in the mind to suffer." * 50

chars = list(text_corpus)
split_idx = int(len(chars) * 0.8)
train_chars, test_chars = chars[:split_idx], chars[split_idx:]

print("--- Challenge 1: N-Gram Language Model & Add-k Smoothing ---")
for k_val in [0.01, 0.1, 1.0]:
    lm = NGramLanguageModel(n=3, k=k_val)
    lm.train(train_chars)
    ppl = lm.perplexity(test_chars[:1000])
    print(f"Trigram LM (Add-k={k_val:4.2f}): Perplexity = {ppl:.2f}")
    learnkit.check(math.isfinite(ppl) and ppl < 50.0, f"Perplexity must be finite and low: {ppl}")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Jelinek-Mercer Linear Interpolation Backoff vs Unsmoothed Collapse
# ---------------------------------------------------------------------------------------------------------------------
class InterpolatedLanguageModel:
    """Trigram language model with Jelinek-Mercer linear interpolation backoff."""

    def __init__(self, lambdas: tuple[float, float, float] = (0.7, 0.2, 0.1)) -> None:
        self.lambdas = lambdas  # (trigram, bigram, unigram) weights, sum = 1.0
        assert math.isclose(sum(lambdas), 1.0), "Lambdas must sum to 1.0"
        self.uni_counts: collections.Counter[str] = collections.Counter()
        self.bi_counts: dict[tuple[str], collections.Counter[str]] = collections.defaultdict(collections.Counter)
        self.tri_counts: dict[tuple[str, str], collections.Counter[str]] = collections.defaultdict(collections.Counter)
        self.total_tokens = 0
        self.vocab: set[str] = set()

    def train(self, tokens: list[str]) -> None:
        self.vocab.update(tokens)
        self.total_tokens = len(tokens)
        self.uni_counts.update(tokens)

        padded = ["<s>", "<s>"] + tokens + ["</s>"]
        for i in range(len(padded) - 2):
            w1, w2, w3 = padded[i], padded[i + 1], padded[i + 2]
            self.bi_counts[(w1,)][w2] += 1
            self.tri_counts[(w1, w2)][w3] += 1

    def prob(self, w3: str, w1: str, w2: str) -> float:
        l3, l2, l1 = self.lambdas

        # Trigram MLE
        tri_ctx = self.tri_counts.get((w1, w2), collections.Counter())
        tri_tot = sum(tri_ctx.values())
        p3 = (tri_ctx[w3] / tri_tot) if tri_tot > 0 else 0.0

        # Bigram MLE
        bi_ctx = self.bi_counts.get((w2,), collections.Counter())
        bi_tot = sum(bi_ctx.values())
        p2 = (bi_ctx[w3] / bi_tot) if bi_tot > 0 else 0.0

        # Unigram MLE with Laplace floor
        p1 = (self.uni_counts[w3] + 1.0) / (self.total_tokens + len(self.vocab))

        return l3 * p3 + l2 * p2 + l1 * p1

    def perplexity(self, tokens: list[str]) -> float:
        padded = ["<s>", "<s>"] + tokens + ["</s>"]
        log_prob_sum = 0.0
        n_eval = 0

        for i in range(len(padded) - 2):
            w1, w2, w3 = padded[i], padded[i + 1], padded[i + 2]
            p = self.prob(w3, w1, w2)
            log_prob_sum += math.log(p)
            n_eval += 1

        return math.exp(-log_prob_sum / n_eval)


print("\n--- Challenge 2: Jelinek-Mercer Interpolation vs Unsmoothed MLE ---")
# 1. Unsmoothed trigram model
unsmoothed_lm = NGramLanguageModel(n=3, k=0.0)
unsmoothed_lm.train(train_chars[:5000])
unsmoothed_ppl = unsmoothed_lm.perplexity(test_chars[:500])
print(f"Unsmoothed Trigram Perplexity on test set: {unsmoothed_ppl} (PPL collapses to inf!)")
learnkit.check(unsmoothed_ppl == float("inf"), "Unsmoothed LM must collapse to inf on unseen n-grams")

# 2. Interpolated model
interp_lm = InterpolatedLanguageModel(lambdas=(0.6, 0.3, 0.1))
interp_lm.train(train_chars[:5000])
interp_ppl = interp_lm.perplexity(test_chars[:500])
print(f"Jelinek-Mercer Interpolated Perplexity:     {interp_ppl:.2f} (strictly finite!)")
learnkit.check(math.isfinite(interp_ppl) and interp_ppl < 50.0, "Interpolated LM must achieve finite perplexity")

print("\n✅ All Folder 10 Notebook 01 challenge solutions verified successfully!")
