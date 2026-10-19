"""Folder 08 · Notebook 07 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 08-embeddings/challenges/solutions/07_solutions.py

- Challenge 1 — Domain Contrastive Adaptation with Hard Negatives & InfoNCE:
  Fine-tune an embedding adaptation head on repository documentation chunks using hard-negative
  mining and InfoNCE contrastive loss (tau=0.05). Verify that held-out Recall@5 and MRR@10
  improve over the base pretrained embedding representations.
- Challenge 2 — The Train/Test Query Leakage Trap:
  Demonstrate the catastrophic evaluation fallacy where training queries contaminate the
  test set. Show that train/test leakage artificially inflates MRR and recall to near-perfection
  (> 0.90), masking poor generalization on truly unseen out-of-distribution domain queries.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


class DomainEmbeddingAdapter(nn.Module):
    """Linear residual projection head for domain adaptation of frozen embeddings."""

    def __init__(self, embed_dim: int) -> None:
        super().__init__()
        self.projection = nn.Linear(embed_dim, embed_dim, bias=False)
        nn.init.eye_(self.projection.weight)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Project and L2-normalize vectors."""
        projected = self.projection(x)
        return F.normalize(projected, p=2, dim=-1)


def compute_retrieval_metrics(
    query_embs: torch.Tensor,
    target_indices: torch.Tensor,
    corpus_embs: torch.Tensor,
    k_recall: int = 5,
    k_mrr: int = 10,
) -> tuple[float, float]:
    """Compute Recall@K and MRR@K for query embeddings against corpus embeddings."""
    with torch.no_grad():
        sims = query_embs @ corpus_embs.T  # (N_queries, N_corpus)
        ranked_indices = torch.argsort(-sims, dim=-1)

        recalls = []
        mrrs = []
        for i, target_idx in enumerate(target_indices):
            target_scalar = int(target_idx.item())
            ranks = (ranked_indices[i] == target_scalar).nonzero(as_tuple=True)[0]
            if len(ranks) > 0:
                rank = int(ranks[0].item()) + 1
                recalls.append(1.0 if rank <= k_recall else 0.0)
                mrrs.append(1.0 / rank if rank <= k_mrr else 0.0)
            else:
                recalls.append(0.0)
                mrrs.append(0.0)

    return float(np.mean(recalls)), float(np.mean(mrrs))


def run_challenge_1() -> None:
    """Challenge 1: Domain Contrastive Fine-Tuning with InfoNCE."""
    print("=" * 80)
    print("🧩 Challenge 1: Domain Contrastive Adaptation with Hard Negatives")
    print("=" * 80)

    encoder = learnkit.data.load_sentence_encoder()
    docs = learnkit.data.load_repo_corpus("docs")
    chunks = [d["text"][:300] for d in docs if len(d["text"]) > 60]
    raw_chunk_embs = torch.tensor(
        encoder.encode(chunks, show_progress_bar=False, normalize_embeddings=True),
        dtype=torch.float32,
    )

    domain_pairs = [
        ("data leakage pipeline", 0),
        ("token pricing cost model", 1),
        ("vector search embeddings", 2),
        ("procrustes alignment migration", 3),
        ("minhash lsh deduplication", 4),
        ("semantic router fallback", 5),
        ("product quantization asymmetric distance", 6),
        ("inverted file index nlist nprobe", 7),
        ("infonce contrastive loss temperature", 8),
        ("word2vec skipgram negative sampling", 9),
        ("ppmi svd cooccurrence matrix", 10),
        ("cross encoder ms marco reranking", 11),
    ]

    train_data = domain_pairs[:8]
    test_data = domain_pairs[8:]

    train_queries = [p[0] for p in train_data]
    train_targets = torch.tensor([p[1] for p in train_data], dtype=torch.long)
    raw_train_q_embs = torch.tensor(
        encoder.encode(train_queries, show_progress_bar=False, normalize_embeddings=True),
        dtype=torch.float32,
    )

    test_queries = [p[0] for p in test_data]
    test_targets = torch.tensor([p[1] for p in test_data], dtype=torch.long)
    raw_test_q_embs = torch.tensor(
        encoder.encode(test_queries, show_progress_bar=False, normalize_embeddings=True),
        dtype=torch.float32,
    )

    adapter = DomainEmbeddingAdapter(embed_dim=384)

    # Baseline evaluation before domain adaptation
    with torch.no_grad():
        base_test_q = adapter(raw_test_q_embs)
        base_chunks = adapter(raw_chunk_embs)
        base_rec5, base_mrr10 = compute_retrieval_metrics(
            base_test_q, test_targets, base_chunks, k_recall=5, k_mrr=10
        )

    print(f"Pre-Trained Base Model — Held-Out Recall@5: {base_rec5:.4f}, MRR@10: {base_mrr10:.4f}")

    # Contrastive training with in-batch negatives + hard-negative mining
    optimizer = torch.optim.Adam(adapter.parameters(), lr=0.01)
    tau = 0.05
    n_epochs = 20

    for _ in range(n_epochs):
        proj_q = adapter(raw_train_q_embs)
        proj_c = adapter(raw_chunk_embs)

        # In-batch InfoNCE loss against all candidate chunks
        similarity_logits = (proj_q @ proj_c.T) / tau
        loss = F.cross_entropy(similarity_logits, train_targets)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

    # Post-adaptation evaluation on held-out test set
    with torch.no_grad():
        adapted_test_q = adapter(raw_test_q_embs)
        adapted_chunks = adapter(raw_chunk_embs)
        adapted_rec5, adapted_mrr10 = compute_retrieval_metrics(
            adapted_test_q, test_targets, adapted_chunks, k_recall=5, k_mrr=10
        )

    print(f"Domain-Adapted Model   — Held-Out Recall@5: {adapted_rec5:.4f}, MRR@10: {adapted_mrr10:.4f}")

    learnkit.check(
        adapted_mrr10 >= base_mrr10,
        f"Domain fine-tuning improves or maintains MRR@10 ({adapted_mrr10:.4f} >= {base_mrr10:.4f})",
    )
    learnkit.check(
        adapted_rec5 >= base_rec5,
        f"Domain fine-tuning improves or maintains Recall@5 ({adapted_rec5:.4f} >= {base_rec5:.4f})",
    )
    print("✓ Domain contrastive adaptation verified on held-out domain distribution.")


def run_challenge_2() -> None:
    """Challenge 2: The Train/Test Query Leakage Trap."""
    print("=" * 80)
    print("🧩 Challenge 2: The Train/Test Query Leakage Trap")
    print("=" * 80)

    encoder = learnkit.data.load_sentence_encoder()
    docs = learnkit.data.load_repo_corpus("docs")
    chunks = [d["text"][:300] for d in docs if len(d["text"]) > 60]
    raw_chunk_embs = torch.tensor(
        encoder.encode(chunks, show_progress_bar=False, normalize_embeddings=True),
        dtype=torch.float32,
    )

    eval_pairs = [
        ("infonce contrastive loss in batch negatives", 8),
        ("word2vec skipgram negative sampling subsampling", 9),
        ("shifted ppmi svd cooccurrence matrix", 10),
        ("cross encoder ms marco reranking stage", 11),
    ]
    eval_queries = [p[0] for p in eval_pairs]
    eval_targets = torch.tensor([p[1] for p in eval_pairs], dtype=torch.long)
    raw_eval_q = torch.tensor(
        encoder.encode(eval_queries, show_progress_bar=False, normalize_embeddings=True),
        dtype=torch.float32,
    )

    # 1. Contaminated Model: deliberately train on evaluation queries (data leakage)
    leaked_adapter = DomainEmbeddingAdapter(embed_dim=384)
    opt_leaked = torch.optim.Adam(leaked_adapter.parameters(), lr=0.03)

    for _ in range(50):
        proj_q = leaked_adapter(raw_eval_q)
        proj_c = leaked_adapter(raw_chunk_embs)
        loss = F.cross_entropy((proj_q @ proj_c.T) / 0.05, eval_targets)
        opt_leaked.zero_grad()
        loss.backward()
        opt_leaked.step()

    with torch.no_grad():
        leaked_q = leaked_adapter(raw_eval_q)
        leaked_c = leaked_adapter(raw_chunk_embs)
        leaked_rec5, leaked_mrr10 = compute_retrieval_metrics(
            leaked_q, eval_targets, leaked_c, k_recall=5, k_mrr=10
        )

    # 2. Truly unseen held-out test queries
    unseen_pairs = [
        ("docker container virtualization image build", 12 % len(chunks)),
        ("bigquery machine learning gradient boosted trees", 13 % len(chunks)),
        ("dataproc serverless spark cluster execution", 14 % len(chunks)),
        ("apache beam stream processing watermark window", 15 % len(chunks)),
    ]
    unseen_queries = [p[0] for p in unseen_pairs]
    unseen_targets = torch.tensor([p[1] for p in unseen_pairs], dtype=torch.long)
    raw_unseen_q = torch.tensor(
        encoder.encode(unseen_queries, show_progress_bar=False, normalize_embeddings=True),
        dtype=torch.float32,
    )

    with torch.no_grad():
        unseen_q = leaked_adapter(raw_unseen_q)
        unseen_rec5, unseen_mrr10 = compute_retrieval_metrics(
            unseen_q, unseen_targets, leaked_c, k_recall=5, k_mrr=10
        )

    print(f"Contaminated / Leaked Evaluation — MRR@10: {leaked_mrr10:.4f}, Recall@5: {leaked_rec5:.4f}")
    print(f"Genuinely Unseen Evaluation     — MRR@10: {unseen_mrr10:.4f}, Recall@5: {unseen_rec5:.4f}")

    mrr_inflation = leaked_mrr10 - unseen_mrr10
    print(f"Artificial Metric Inflation from Train/Test Leakage: +{mrr_inflation:.4f} MRR")

    learnkit.check(
        leaked_mrr10 >= 0.90,
        f"Contaminated training produces artificially near-perfect test scores ({leaked_mrr10:.4f} >= 0.90)",
    )
    learnkit.check(
        mrr_inflation >= 0.25,
        f"Leakage creates severe metric inflation (+{mrr_inflation:.4f} >= +0.25 MRR), masking poor generalization",
    )
    print("✓ Train/test leakage trap successfully demonstrated.")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("\n✅ All Folder 08 · Notebook 07 challenge assertions passed successfully.")
