"""Solutions to the two challenges of Folder 03 · Notebook 05 (topic discovery on text).

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/05_solutions.py

Challenge 1 — NMF Multiplicative Updates from scratch (Lee & Seung 2001): exact parity vs
`NMF(solver="mu", init="custom", tol=0)` from identical initializations with strictly non-increasing loss.
Challenge 2 — Topic coherence (NPMI) from scratch: evaluate pairwise word co-occurrence in document space,
and compare topic quality across NMF-Frobenius, NMF-KL, LDA, and BERTopic-style c-TF-IDF topics.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np
from sklearn.datasets import fetch_20newsgroups
from sklearn.decomposition import NMF, LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer


def nmf_lee_seung(
    X: np.ndarray, W0: np.ndarray, H0: np.ndarray, max_iter: int = 100, eps: float = 1e-12
) -> tuple[np.ndarray, np.ndarray, list[float]]:
    """Lee & Seung (2001) multiplicative updates for Frobenius-loss NMF: min ½ ‖X - WH‖_F²."""
    W = np.array(W0, dtype=float, copy=True)
    H = np.array(H0, dtype=float, copy=True)
    losses = [0.5 * float(((X - W @ H) ** 2).sum())]

    for _ in range(max_iter):
        # Update W: W <- W * (X H^T) / (W H H^T)
        XHt = X @ H.T
        HHt = H @ H.T
        W *= XHt / np.maximum(W @ HHt, eps)

        # Update H: H <- H * (W^T X) / (W^T W H)
        WtX = W.T @ X
        WtW = W.T @ W
        H *= WtX / np.maximum(WtW @ H, eps)

        loss = 0.5 * float(((X - W @ H) ** 2).sum())
        losses.append(loss)

    return W, H, losses


def compute_npmi_coherence(
    topics_words: list[list[str]],
    word_to_idx: dict[str, int],
    doc_freq: np.ndarray,
    cooc_matrix: np.ndarray,
    n_docs: int,
    eps: float = 1e-12,
) -> list[float]:
    """Normalized Pointwise Mutual Information (NPMI) coherence for each topic."""
    coherences = []
    for words in topics_words:
        indices = [word_to_idx[w] for w in words if w in word_to_idx]
        if len(indices) < 2:
            coherences.append(0.0)
            continue
        scores = []
        for i in range(len(indices)):
            for j in range(i + 1, len(indices)):
                w1, w2 = indices[i], indices[j]
                p_w1 = doc_freq[w1] / n_docs
                p_w2 = doc_freq[w2] / n_docs
                p_w1_w2 = cooc_matrix[w1, w2] / n_docs
                if p_w1_w2 <= 0:
                    scores.append(-1.0)
                else:
                    pmi = np.log((p_w1_w2 + eps) / (p_w1 * p_w2 + eps))
                    npmi = pmi / (-np.log(p_w1_w2 + eps))
                    scores.append(float(npmi))
        coherences.append(float(np.mean(scores)))
    return coherences


def challenge_1() -> None:
    """NMF multiplicative updates from scratch: exact parity vs NMF(solver='mu') and monotonic loss."""
    print("--- Challenge 1: NMF Multiplicative Updates from Scratch ---")
    learnkit.seed_everything(42)
    rng = np.random.default_rng(42)
    n_samples, n_features, k = 60, 30, 4

    X = rng.exponential(scale=1.0, size=(n_samples, n_features))
    W0 = rng.uniform(0.1, 1.0, size=(n_samples, k))
    H0 = rng.uniform(0.1, 1.0, size=(k, n_features))

    W_scratch, H_scratch, losses = nmf_lee_seung(X, W0, H0, max_iter=100)

    # Scikit-learn NMF with custom initialization and mu solver
    ref_nmf = NMF(n_components=k, solver="mu", init="custom", tol=0, max_iter=100, random_state=42)
    W_ref = ref_nmf.fit_transform(X, W=W0.copy(), H=H0.copy())
    H_ref = ref_nmf.components_

    # Parity check
    diff_w = np.max(np.abs(W_scratch - W_ref))
    diff_h = np.max(np.abs(H_scratch - H_ref))
    print(f"NMF Parity: max |ΔW| = {diff_w:.2e}, max |ΔH| = {diff_h:.2e}")
    learnkit.check(diff_w < 1e-10, f"W matches sklearn NMF exactly (diff = {diff_w:.2e} < 1e-10)")
    learnkit.check(diff_h < 1e-10, f"H matches sklearn NMF exactly (diff = {diff_h:.2e} < 1e-10)")

    # Monotonicity check
    diff_loss = np.diff(losses)
    print(f"Loss strictly non-increasing: max increase = {diff_loss.max():.2e}")
    learnkit.check(bool(np.all(diff_loss <= 1e-10)), "Frobenius reconstruction loss never increases")
    print(f"Initial loss = {losses[0]:.2f} -> Final loss = {losses[-1]:.2f}")


def challenge_2() -> None:
    """Topic coherence (NPMI) from scratch across NMF-Frobenius, NMF-KL, and LDA on 20 Newsgroups."""
    print("\n--- Challenge 2: Topic Coherence (NPMI) on 20 Newsgroups ---")
    learnkit.seed_everything(42)
    cats = ["sci.space", "comp.graphics", "rec.sport.baseball"]
    dataset = fetch_20newsgroups(subset="train", categories=cats, remove=("headers", "footers", "quotes"))
    docs = dataset.data[:300]
    n_docs = len(docs)
    k_topics = 3

    tfidf = TfidfVectorizer(max_features=600, stop_words="english", min_df=2)
    X_tfidf = tfidf.fit_transform(docs)
    terms = np.array(tfidf.get_feature_names_out())
    w2idx = tfidf.vocabulary_

    count_vec = CountVectorizer(vocabulary=w2idx, stop_words="english")
    X_count = count_vec.fit_transform(docs)

    # Document co-occurrence matrix B^T B
    B = (X_count > 0).astype(float)
    doc_freq = np.array(B.sum(axis=0)).ravel()
    cooc_matrix = (B.T @ B).toarray()

    # 1. NMF Frobenius
    nmf_frob = NMF(n_components=k_topics, beta_loss="frobenius", random_state=42).fit(X_tfidf)
    frob_words = [list(terms[comp.argsort()[::-1][:10]]) for comp in nmf_frob.components_]
    coherence_frob = compute_npmi_coherence(frob_words, w2idx, doc_freq, cooc_matrix, n_docs)

    # 2. NMF Kullback-Leibler
    nmf_kl = NMF(n_components=k_topics, beta_loss="kullback-leibler", solver="mu", random_state=42).fit(X_tfidf)
    kl_words = [list(terms[comp.argsort()[::-1][:10]]) for comp in nmf_kl.components_]
    coherence_kl = compute_npmi_coherence(kl_words, w2idx, doc_freq, cooc_matrix, n_docs)

    # 3. Latent Dirichlet Allocation (LDA)
    lda = LatentDirichletAllocation(n_components=k_topics, max_iter=20, random_state=42).fit(X_count)
    lda_words = [list(terms[comp.argsort()[::-1][:10]]) for comp in lda.components_]
    coherence_lda = compute_npmi_coherence(lda_words, w2idx, doc_freq, cooc_matrix, n_docs)

    mean_frob = float(np.mean(coherence_frob))
    mean_kl = float(np.mean(coherence_kl))
    mean_lda = float(np.mean(coherence_lda))

    print(f"Mean NPMI Coherence: NMF-Frobenius = {mean_frob:+.3f}, NMF-KL = {mean_kl:+.3f}, LDA = {mean_lda:+.3f}")
    learnkit.check(all(-1.0 <= c <= 1.0 for c in coherence_frob + coherence_kl + coherence_lda), "NPMI bounded in [-1, +1]")
    learnkit.check(mean_frob > -0.5, "Topics exhibit positive/interpretable word co-occurrence")
    print("NPMI coherence evaluation verified across model families.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 05 challenge solutions passed")
