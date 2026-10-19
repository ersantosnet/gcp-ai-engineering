"""Folder 08 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 08-embeddings/challenges/solutions/02_solutions.py

- Challenge 1 — PyTorch SGNS & Levy-Goldberg (2014) Implicit Factorization:
  Implement Skip-gram with Negative Sampling (SGNS) using PyTorch nn.Embedding, a unigram^0.75
  negative sampler, and frequent-word subsampling. Train on corpus co-occurrence pairs and
  empirically verify Levy & Goldberg's theorem (NeurIPS 2014): the dot product u_w^T v_c
  correlates strongly with the shifted Positive Pointwise Mutual Information (SPPMI_k).
- Challenge 2 — Representation Collapse Proof Without Negative Sampling:
  Demonstrate what happens when negative sampling is removed (k=0, positive-only loss).
  Without the repulsive gradient pushing unobserved pairs apart, the network suffers
  complete representation collapse: all word vectors collapse into a single ray, driving
  mean pairwise cosine similarity toward 1.0 and destroying all semantic discernment.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


class SGNS(nn.Module):
    """Skip-gram with Negative Sampling (Mikolov et al., 2013)."""

    def __init__(self, vocab_size: int, embed_dim: int, tied: bool = False) -> None:
        super().__init__()
        self.u = nn.Embedding(vocab_size, embed_dim)
        self.tied = tied
        if not tied:
            self.v = nn.Embedding(vocab_size, embed_dim)
            nn.init.normal_(self.v.weight, std=0.1)
        nn.init.normal_(self.u.weight, std=0.1)

    def forward(
        self,
        target: torch.Tensor,
        context: torch.Tensor,
        negatives: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Compute SGNS binary cross-entropy loss."""
        u_w = self.u(target)  # (B, d)
        v_c = self.u(context) if self.tied else self.v(context)  # (B, d)

        # Positive pair loss: -log(sigmoid(u_w · v_c))
        pos_dot = (u_w * v_c).sum(dim=-1)
        pos_loss = -F.logsigmoid(pos_dot)

        if negatives is None:
            return pos_loss.mean()

        # Negative samples loss: -sum_k log(sigmoid(-u_w · v_neg_k))
        v_neg = self.u(negatives) if self.tied else self.v(negatives)  # (B, K, d)
        neg_dot = -(u_w.unsqueeze(1) * v_neg).sum(dim=-1)
        neg_loss = -F.logsigmoid(neg_dot).sum(dim=-1)

        return (pos_loss + neg_loss).mean()


def build_vocab_and_pairs(
    corpus: list[str],
    window_size: int = 2,
    subsample_t: float = 1e-3,
) -> tuple[list[str], dict[str, int], np.ndarray, list[tuple[int, int]], np.ndarray]:
    """Tokenize, apply frequent-word subsampling, and extract target-context pairs."""
    tokens = [w for doc in corpus for w in doc.lower().split()]
    vocab = sorted(list(set(tokens)))
    w2i = {w: i for i, w in enumerate(vocab)}
    vocab_size = len(vocab)
    n_tokens = len(tokens)

    # Word counts and unigram distribution
    counts = np.array([tokens.count(w) for w in vocab], dtype=np.float64)
    unigram_075 = counts**0.75
    unigram_075 /= unigram_075.sum()

    # Frequent-word subsampling: P(keep) = sqrt(t / f(w)) + t / f(w)
    freqs = counts / n_tokens
    keep_prob = {
        w: min(1.0, np.sqrt(subsample_t / freqs[w2i[w]]) + (subsample_t / freqs[w2i[w]]))
        for w in vocab
    }

    filtered_tokens = [w for w in tokens if np.random.rand() < keep_prob[w]]

    # Generate co-occurrence matrix and training pairs
    c_matrix = np.zeros((vocab_size, vocab_size), dtype=np.float64)
    pairs = []
    for i, w in enumerate(filtered_tokens):
        target_idx = w2i[w]
        left = max(0, i - window_size)
        right = min(len(filtered_tokens), i + window_size + 1)
        for j in range(left, right):
            if i != j:
                context_idx = w2i[filtered_tokens[j]]
                pairs.append((target_idx, context_idx))
                c_matrix[target_idx, context_idx] += 1.0

    return vocab, w2i, unigram_075, pairs, c_matrix


def run_challenge_1() -> None:
    """Challenge 1: SGNS Training and Levy & Goldberg (2014) Implicit Factorization."""
    print("=" * 80)
    print("🧩 Challenge 1: SGNS & Levy & Goldberg (2014) Implicit Factorization")
    print("=" * 80)

    corpus = [
        "the quick brown fox jumps over the lazy dog",
        "the dog barked at the cat and the fox ran away into the forest",
        "deep neural networks learn dense vector representations of language",
        "machine learning algorithms discover latent semantic representations in vector space",
        "the government announced a new fiscal policy for the domestic economy",
        "economic growth depends on sound fiscal policy and responsible government spending",
        "the king and queen ruled the ancient kingdom from the royal castle",
        "the prince and princess lived in the royal palace surrounded by guards",
        "france and germany are leading nations in the european union",
        "paris is the capital of france and berlin is the capital of germany",
        "python is a popular programming language used for machine learning and data science",
        "vector search and dense embeddings enable semantic retrieval across documents",
    ] * 25

    vocab, w2i, unigram_075, pairs, c_matrix = build_vocab_and_pairs(corpus, window_size=3)
    vocab_size = len(vocab)
    embed_dim = 32
    k_neg = 5

    # Compute theoretical SPPMI_k
    total_count = c_matrix.sum()
    row_sums = c_matrix.sum(axis=1, keepdims=True)
    col_sums = c_matrix.sum(axis=0, keepdims=True)
    expected = (row_sums @ col_sums) / total_count
    with np.errstate(divide="ignore", invalid="ignore"):
        pmi = np.log(np.where(c_matrix > 0, c_matrix / expected, 1.0))
        sppmi_k = np.maximum(pmi - np.log(float(k_neg)), 0.0)
    sppmi_k[~np.isfinite(sppmi_k)] = 0.0

    # Train SGNS model
    model = SGNS(vocab_size=vocab_size, embed_dim=embed_dim, tied=False)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.04)

    batch_size = 512
    n_steps = 350
    for _ in range(n_steps):
        batch_indices = np.random.choice(len(pairs), batch_size)
        targets = torch.tensor([pairs[idx][0] for idx in batch_indices], dtype=torch.long)
        contexts = torch.tensor([pairs[idx][1] for idx in batch_indices], dtype=torch.long)
        negatives = torch.tensor(
            np.random.choice(vocab_size, size=(batch_size, k_neg), p=unigram_075),
            dtype=torch.long,
        )

        loss = model(targets, contexts, negatives)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

    # Extract target embeddings u and context embeddings v
    u_weights = model.u.weight.detach().numpy()
    v_weights = model.v.weight.detach().numpy()

    # Compute dot products on observed pairs and correlate with SPPMI_k
    unique_pairs = list(set(pairs))
    dot_products = []
    sppmi_values = []
    for t_idx, c_idx in unique_pairs:
        dot_products.append(float(np.dot(u_weights[t_idx], v_weights[c_idx])))
        sppmi_values.append(float(sppmi_k[t_idx, c_idx]))

    correlation = float(np.corrcoef(dot_products, sppmi_values)[0, 1])
    print(f"Number of unique co-occurrence pairs evaluated: {len(unique_pairs)}")
    print(f"Levy & Goldberg correlation between u_w · v_c and SPPMI_k: {correlation:.4f}")

    learnkit.check(
        correlation > 0.40,
        f"SGNS dot products strongly correlate with SPPMI_{k_neg} (r={correlation:.4f} > 0.40)",
    )
    print("✓ Levy & Goldberg (2014) implicit factorization verified.")


def run_challenge_2() -> None:
    """Challenge 2: Representation Collapse Proof When Negative Sampling is Removed."""
    print("=" * 80)
    print("🧩 Challenge 2: Representation Collapse Proof Without Negative Sampling")
    print("=" * 80)

    corpus = [
        "deep neural networks learn dense vector representations of language",
        "machine learning algorithms discover latent semantic representations in vector space",
        "vector search and dense embeddings enable semantic retrieval across documents",
        "python is a popular programming language used for machine learning and data science",
    ] * 20

    vocab, w2i, unigram_075, pairs, _ = build_vocab_and_pairs(corpus, window_size=2)
    vocab_size = len(vocab)
    embed_dim = 16

    # 1. Model trained WITHOUT negative samples (k=0)
    model_collapsed = SGNS(vocab_size=vocab_size, embed_dim=embed_dim, tied=True)
    opt_collapsed = torch.optim.Adam(model_collapsed.parameters(), lr=0.08)

    batch_size = 256
    for _ in range(400):
        batch_indices = np.random.choice(len(pairs), batch_size)
        targets = torch.tensor([pairs[idx][0] for idx in batch_indices], dtype=torch.long)
        contexts = torch.tensor([pairs[idx][1] for idx in batch_indices], dtype=torch.long)

        loss = model_collapsed(targets, contexts, negatives=None)
        opt_collapsed.zero_grad()
        loss.backward()
        opt_collapsed.step()

    # 2. Model trained WITH negative samples (k=5)
    model_healthy = SGNS(vocab_size=vocab_size, embed_dim=embed_dim, tied=True)
    opt_healthy = torch.optim.Adam(model_healthy.parameters(), lr=0.04)

    for _ in range(400):
        batch_indices = np.random.choice(len(pairs), batch_size)
        targets = torch.tensor([pairs[idx][0] for idx in batch_indices], dtype=torch.long)
        contexts = torch.tensor([pairs[idx][1] for idx in batch_indices], dtype=torch.long)
        negatives = torch.tensor(
            np.random.choice(vocab_size, size=(batch_size, 5), p=unigram_075),
            dtype=torch.long,
        )

        loss = model_healthy(targets, contexts, negatives=negatives)
        opt_healthy.zero_grad()
        loss.backward()
        opt_healthy.step()

    # Measure pairwise cosine similarity matrix
    def compute_pairwise_cosine(weights: np.ndarray) -> tuple[float, float]:
        norms = np.linalg.norm(weights, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        normalized = weights / norms
        sims = normalized @ normalized.T
        np.fill_diagonal(sims, np.nan)
        return float(np.nanmean(sims)), float(np.nanstd(sims))

    mean_cos_collapsed, std_cos_collapsed = compute_pairwise_cosine(
        model_collapsed.u.weight.detach().numpy()
    )
    mean_cos_healthy, std_cos_healthy = compute_pairwise_cosine(
        model_healthy.u.weight.detach().numpy()
    )

    print(f"Without Negative Sampling: mean pairwise cos = {mean_cos_collapsed:.4f} (std = {std_cos_collapsed:.4f})")
    print(f"With Negative Sampling:    mean pairwise cos = {mean_cos_healthy:.4f} (std = {std_cos_healthy:.4f})")

    learnkit.check(
        mean_cos_collapsed > 0.85,
        f"Representation collapsed to a single ray without negatives (mean cos = {mean_cos_collapsed:.4f} > 0.85)",
    )
    learnkit.check(
        mean_cos_healthy < 0.60,
        f"Healthy semantic diversity preserved with negative sampling (mean cos = {mean_cos_healthy:.4f} < 0.60)",
    )
    print("✓ Representation collapse proof successfully demonstrated.")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("\n✅ All Folder 08 · Notebook 02 challenge assertions passed successfully.")
