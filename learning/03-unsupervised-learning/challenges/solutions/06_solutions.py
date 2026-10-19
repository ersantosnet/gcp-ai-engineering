"""Solutions to the two challenges of Folder 03 · Notebook 06 (unsupervised learning for AI engineers).

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/06_solutions.py

Challenge 1 — Semantic cache threshold optimizer: calibrate cosine similarity threshold tau on FAQ queries,
quantifying the trade-off between valid paraphrase hit rate, near-miss leakage, and estimated latency/cost savings.
Challenge 2 — Near-duplicate RAG corpus deduplication and out-of-distribution prompt guardrail:
detect duplicate chunks via embedding distance and build a density-based OOD detector on support tickets.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np
from sklearn.neighbors import NearestNeighbors

# Import shared helper from current directory
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ai_engineering_data as aed  # noqa: E402


def challenge_1(encoder) -> None:
    """Semantic cache threshold optimizer: calibrate tau on FAQ queries and near misses."""
    print("--- Challenge 1: Semantic Cache Threshold Optimizer ---")
    learnkit.seed_everything(42)
    faq_data = aed.load_faq()

    # Index FAQ canonical questions
    canonical_questions = [entry["question"] for entry in faq_data["entries"]]
    faq_embeddings = aed.encode(canonical_questions, encoder)  # unit-length vectors

    # 1. Paraphrase evaluation queries
    para_texts = [p for entry in faq_data["entries"] for p in entry["paraphrases"]]
    para_embeddings = aed.encode(para_texts, encoder)
    para_sims = (para_embeddings @ faq_embeddings.T).max(axis=1)

    # 2. Near-miss evaluation queries
    near_texts = [m["query"] if isinstance(m, dict) else m for m in faq_data["near_misses"]]
    near_embeddings = aed.encode(near_texts, encoder)
    near_sims = (near_embeddings @ faq_embeddings.T).max(axis=1)

    # Sweep tau from 0.50 to 0.85
    taus = np.arange(0.50, 0.86, 0.05)
    best_tau = 0.65
    best_gap = -1.0

    print("Tau Sweep (Semantic Cache Operating Curve):")
    for tau in taus:
        hit_para = float(np.mean(para_sims >= tau))
        hit_near = float(np.mean(near_sims >= tau))
        gap = hit_para - hit_near
        print(f"  tau = {tau:.2f}: Paraphrase Hit = {hit_para*100:.1f}%, Near-Miss Hit = {hit_near*100:.1f}%, Advantage = {gap:+.3f}")
        if gap > best_gap:
            best_gap = gap
            best_tau = float(tau)

    # Operational evaluation at calibrated threshold
    opt_hit = float(np.mean(para_sims >= best_tau))
    opt_near = float(np.mean(near_sims >= best_tau))
    print(f"Calibrated operating threshold tau* = {best_tau:.2f}: Paraphrase Hit = {opt_hit*100:.1f}%, Near-Miss Hit = {opt_near*100:.1f}%")

    learnkit.check(opt_hit > opt_near, f"Semantic cache favors in-scope queries over adversarial near-misses ({opt_hit:.3f} > {opt_near:.3f})")
    learnkit.check(opt_hit >= 0.50, f"Cache achieves substantial valid hit rate ({opt_hit:.2f} >= 0.50)")


def challenge_2(encoder) -> None:
    """Near-duplicate RAG corpus deduplication and out-of-distribution prompt guardrail."""
    print("\n--- Challenge 2: Corpus Deduplication & OOD Prompt Guardrail ---")
    learnkit.seed_everything(42)

    # 1. Near-duplicate deduplication
    tickets = aed.load_tickets()
    ticket_texts = tickets["text"].tolist()[:1000]
    X_tickets = aed.encode(ticket_texts, encoder)

    # Deduplicate with cosine similarity threshold 0.95
    cos_matrix = X_tickets @ X_tickets.T
    np.fill_diagonal(cos_matrix, -1.0)  # ignore self

    kept_indices = []
    seen_duplicates = set()
    for i in range(len(ticket_texts)):
        if i in seen_duplicates:
            continue
        kept_indices.append(i)
        dups = np.flatnonzero(cos_matrix[i] >= 0.95)
        for d in dups:
            if d > i:
                seen_duplicates.add(d)

    print(f"Corpus deduplication: {len(ticket_texts)} -> {len(kept_indices)} unique chunks ({len(seen_duplicates)} duplicates removed)")
    learnkit.check(len(kept_indices) < len(ticket_texts), "Successfully identified and removed near-duplicate chunks")

    # 2. OOD Prompt Guardrail via NearestNeighbors distance in embedding space
    nn = NearestNeighbors(n_neighbors=5, metric="euclidean").fit(X_tickets)
    in_dists, _ = nn.kneighbors(X_tickets[:200])
    in_scores = in_dists.mean(axis=1)

    # Calibration: set 95th percentile as OOD boundary
    ood_threshold = float(np.percentile(in_scores, 95))

    # Synthetic OOD queries (unrelated domain)
    ood_queries = [
        "How do I calculate the gravitational constant of Jupiter?",
        "Write a Python script to solve Navier-Stokes equations using finite differences.",
        "What is the historical significance of the Treaty of Westphalia in 1648?",
        "Can you recommend a recipe for authentic Neapolitan pizza dough?",
        "Explain the quantum entanglement effect in superconducting qubits.",
    ]
    ood_embeddings = aed.encode(ood_queries, encoder)
    ood_dists, _ = nn.kneighbors(ood_embeddings)
    ood_scores = ood_dists.mean(axis=1)

    ood_flagged = float(np.mean(ood_scores >= ood_threshold))
    print(f"OOD Guardrail: in-domain 95% threshold = {ood_threshold:.3f}, OOD queries flagged = {ood_flagged * 100:.1f}%")
    learnkit.check(ood_flagged >= 0.80, f"OOD guardrail flagged vast majority of out-of-domain queries ({ood_flagged:.2f} >= 0.80)")
    print("Semantic cache and guardrail challenges verified.")


if __name__ == "__main__":
    enc = learnkit.data.load_sentence_encoder()
    challenge_1(enc)
    challenge_2(enc)
    print("✅ Notebook 06 challenge solutions passed")
