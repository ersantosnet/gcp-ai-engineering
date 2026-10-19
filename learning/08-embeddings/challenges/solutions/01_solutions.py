"""Folder 08 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 08-embeddings/challenges/solutions/01_solutions.py

- Challenge 1 — Co-Occurrence, Shifted PPMI, SVD & Metric Parity Proof:
  Construct co-occurrence matrix C, derive shifted Positive Pointwise Mutual Information
  (SPPMI_k = max(PMI - log(k), 0)), fit TruncatedSVD embeddings, and mathematically +
  empirically prove that nearest neighbor ranking under Euclidean distance on L2-normalized
  vectors is strictly identical to cosine similarity ranking (d_E^2 = 2 - 2 * cos_sim).
- Challenge 2 — Raw-Count Stop-Word Dominance Break-It:
  Demonstrate how raw co-occurrence counts cause high-frequency uninformative stop-words
  ("the", "and", "of", "in") to dominate nearest neighbors across vocabulary, and show how
  marginal-discounting in shifted PPMI eliminates stop-word dominance and surfaces true
  semantic topical neighbors.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import numpy as np
from sklearn.decomposition import TruncatedSVD

matplotlib.use("Agg")
learnkit.seed_everything(42)

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "has", "he", "in", "is", "it", "its", "of", "on", "that", "the",
    "to", "was", "were", "will", "with",
}


def build_cooccurrence_matrix(
    corpus: list[str], window_size: int = 4
) -> tuple[np.ndarray, list[str], dict[str, int]]:
    """Build word co-occurrence matrix within a symmetric sliding window.

    Args:
        corpus: List of sentence strings.
        window_size: Symmetric context window half-width.

    Returns:
        Tuple of (cooccurrence matrix C, vocabulary list, word-to-index dict).
    """
    tokenized = [doc.lower().split() for doc in corpus]
    vocab = sorted(list({token for doc in tokenized for token in doc}))
    w2i = {token: idx for idx, token in enumerate(vocab)}
    vocab_size = len(vocab)
    c_matrix = np.zeros((vocab_size, vocab_size), dtype=np.float64)

    for doc in tokenized:
        n_tokens = len(doc)
        for i, word in enumerate(doc):
            w_idx = w2i[word]
            left = max(0, i - window_size)
            right = min(n_tokens, i + window_size + 1)
            for j in range(left, right):
                if i != j:
                    c_matrix[w_idx, w2i[doc[j]]] += 1.0

    return c_matrix, vocab, w2i


def compute_shifted_ppmi(c_matrix: np.ndarray, k_shift: float = 1.0) -> np.ndarray:
    """Compute shifted Positive Pointwise Mutual Information (SPPMI_k).

    Formula:
        PMI(w, c) = log( P(w, c) / (P(w) * P(c)) )
                  = log( C(w, c) * N / (C(w, ·) * C(·, c)) )
        SPPMI_k(w, c) = max( PMI(w, c) - log(k), 0 )

    Args:
        c_matrix: Non-negative co-occurrence matrix of shape (V, V).
        k_shift: Negative sampling shift parameter k (default 1.0).

    Returns:
        Shifted PPMI matrix of shape (V, V).
    """
    total_count = np.sum(c_matrix)
    if total_count == 0:
        return np.zeros_like(c_matrix)

    row_sums = np.sum(c_matrix, axis=1, keepdims=True)
    col_sums = np.sum(c_matrix, axis=0, keepdims=True)

    expected = (row_sums @ col_sums) / total_count
    with np.errstate(divide="ignore", invalid="ignore"):
        pmi = np.log(np.where(c_matrix > 0, c_matrix / expected, 1.0))
        sppmi = np.maximum(pmi - np.log(k_shift), 0.0)
    sppmi[~np.isfinite(sppmi)] = 0.0
    return sppmi


def run_challenge_1() -> None:
    """Challenge 1: Co-occurrence, Shifted PPMI, SVD & Metric Parity Proof."""
    print("=" * 80)
    print("🧩 Challenge 1: Shifted PPMI, TruncatedSVD & Metric Parity Proof")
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

    c_matrix, vocab, w2i = build_cooccurrence_matrix(corpus, window_size=3)
    sppmi = compute_shifted_ppmi(c_matrix, k_shift=1.0)

    svd = TruncatedSVD(n_components=16, random_state=42)
    embeddings = svd.fit_transform(sppmi)

    # L2-normalize embeddings
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    embeddings_norm = embeddings / norms

    # Verify L2-normalization property: ||u - v||^2 = ||u||^2 + ||v||^2 - 2 * u^T v = 2 - 2 * cos(u, v)
    test_words = ["france", "germany", "policy", "king", "vector"]
    for word in test_words:
        w_idx = w2i[word]
        target_vec = embeddings_norm[w_idx]

        cos_sim = embeddings_norm @ target_vec
        euc_dist = np.linalg.norm(embeddings_norm - target_vec, axis=1)

        # Theoretical identity check
        expected_dist_sq = 2.0 - 2.0 * cos_sim
        learnkit.assert_close(
            euc_dist**2,
            expected_dist_sq,
            atol=1e-10,
            name=f"Euclidean distance squared parity for '{word}'",
        )

        # Monotonic rank order equivalence check
        cos_ranking = np.argsort(-cos_sim)
        euc_ranking = np.argsort(euc_dist)

        learnkit.check(
            bool(np.array_equal(cos_ranking, euc_ranking)),
            f"Strict rank equality (Euclidean vs Cosine) for '{word}'",
        )

    print("✓ Metric parity mathematically and empirically verified: d_E^2 == 2 - 2*cos_sim.")


def run_challenge_2() -> None:
    """Challenge 2: Raw-Count Stop-Word Dominance Break-It."""
    print("=" * 80)
    print("🧩 Challenge 2: Raw-Count Stop-Word Dominance Break-It")
    print("=" * 80)

    corpus = [
        "the government announced a comprehensive fiscal policy for the economy",
        "economic growth depends heavily on fiscal policy and public infrastructure investments",
        "ministers debated the tax policy and the national economic budget in parliament",
        "the prime minister stressed that fiscal stability is the priority for the nation",
        "economic reforms aim to boost productivity and reduce inflation across the nation",
        "the king and queen attended the royal banquet at the ancient castle",
        "the prince visited the northern kingdom to inspect the castle defenses",
        "royal guards protected the queen during the official ceremony at the palace",
        "the parliament passed the new economic reforms and fiscal legislation yesterday",
        "the treasury managed the fiscal deficit and published the economic statistics",
    ] * 30

    c_matrix, vocab, w2i = build_cooccurrence_matrix(corpus, window_size=4)
    sppmi = compute_shifted_ppmi(c_matrix, k_shift=1.0)

    query_word = "fiscal"
    q_idx = w2i[query_word]

    # Raw co-occurrence count rankings
    raw_scores = c_matrix[q_idx].copy()
    raw_scores[q_idx] = -1.0  # exclude self
    raw_top10_idx = np.argsort(-raw_scores)[:10]
    raw_top10 = [vocab[idx] for idx in raw_top10_idx]

    # SPPMI association rankings
    sppmi_scores = sppmi[q_idx].copy()
    sppmi_scores[q_idx] = -1.0  # exclude self
    sppmi_top10_idx = np.argsort(-sppmi_scores)[:10]
    sppmi_top10 = [vocab[idx] for idx in sppmi_top10_idx]

    raw_stop_count = sum(1 for w in raw_top10 if w in STOP_WORDS)
    sppmi_stop_count = sum(1 for w in sppmi_top10 if w in STOP_WORDS)

    raw_stop_ratio = raw_stop_count / len(raw_top10)
    sppmi_stop_ratio = sppmi_stop_count / len(sppmi_top10)

    print(f"Query: '{query_word}'")
    print(f"  Raw co-occurrence top 10: {raw_top10}")
    print(f"  Raw stop-word proportion: {raw_stop_ratio:.1%}")
    print(f"  Shifted PPMI top 10:     {sppmi_top10}")
    print(f"  SPPMI stop-word proportion: {sppmi_stop_ratio:.1%}")

    learnkit.check(
        raw_stop_ratio >= 0.20,
        "Raw co-occurrence top neighbors contain uninformative stop words (>= 20%)",
    )
    learnkit.check(
        sppmi_stop_ratio <= 0.05,
        "Shifted PPMI suppresses uninformative stop words (<= 5%)",
    )
    learnkit.check(
        any(term in sppmi_top10[:5] for term in ["economy", "government", "growth", "legislation", "treasury"]),
        "Shifted PPMI surfaces key semantic domain terms",
    )
    print("✓ Stop-word dominance break-it successfully demonstrated.")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("\n✅ All Folder 08 · Notebook 01 challenge assertions passed successfully.")
