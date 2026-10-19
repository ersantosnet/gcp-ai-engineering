"""Folder 19 · Notebook 02 — Reference Solutions to Challenges.

Run from `learning/`:
    uv run python 19-dataset-engineering-and-synthetic-data/challenges/solutions/02_solutions.py

- Challenge 1 (Active Learning Uncertainty Sampler for LLM Annotation):
  Implement an active-learning query strategy using margin-sampling and entropy-based uncertainty
  on distilled classifier outputs to identify borderline documents closest to the decision
  boundary (p ≈ 0.50) for targeted LLM re-annotation.
- Challenge 2 (Multi-Task Ordinal Distillation Head):
  Build a PyTorch multi-task neural head on top of frozen sentence embeddings that concurrently
  predicts the 5 independent binary rubric criteria alongside the total continuous score.
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib
import numpy as np
import torch
import torch.nn as nn
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Active Learning Uncertainty Sampler
# ---------------------------------------------------------------------------------------------------------------------
class ActiveLearningUncertaintySampler:
    """Selects high-uncertainty documents near the decision boundary for targeted LLM annotation."""

    def __init__(self, classifier: LogisticRegression) -> None:
        self.classifier = classifier

    def query_uncertain_samples(self, X_pool: np.ndarray, doc_ids: list[str], top_k: int = 5) -> list[dict[str, float]]:
        """Return top_k documents with lowest prediction margin |p - 0.5|."""
        probs = self.classifier.predict_proba(X_pool)[:, 1]
        margins = np.abs(probs - 0.5)

        # Sort indices ascending by distance to 0.5 decision boundary
        sorted_indices = np.argsort(margins)[:top_k]

        selected: list[dict[str, float]] = []
        for idx in sorted_indices:
            p = float(probs[idx])
            # Shannon entropy H(p) = -p*log2(p) - (1-p)*log2(1-p)
            p_safe = np.clip(p, 1e-7, 1 - 1e-7)
            entropy = float(-p_safe * np.log2(p_safe) - (1 - p_safe) * np.log2(1 - p_safe))
            selected.append({
                "doc_id": doc_ids[idx],
                "pred_prob": p,
                "margin_to_boundary": float(margins[idx]),
                "shannon_entropy": entropy,
            })

        return selected


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Multi-Task Ordinal Distillation Head
# ---------------------------------------------------------------------------------------------------------------------
class MultiTaskRubricDistillationHead(nn.Module):
    """PyTorch multi-task classification head predicting 5 binary criteria and total score."""

    def __init__(self, embedding_dim: int = 384, hidden_dim: int = 128) -> None:
        super().__init__()
        self.shared_backbone = nn.Sequential(
            nn.Linear(embedding_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
        )
        # 5 separate binary logits for C1..C5
        self.criteria_heads = nn.Linear(hidden_dim, 5)
        # Continuous total score regression head
        self.score_head = nn.Linear(hidden_dim, 1)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        features = self.shared_backbone(x)
        criteria_logits = self.criteria_heads(features)
        total_score = self.score_head(features)
        return criteria_logits, total_score.squeeze(-1)

    def compute_loss(
        self,
        pred_logits: torch.Tensor,
        pred_score: torch.Tensor,
        target_criteria: torch.Tensor,
        target_score: torch.Tensor,
        alpha: float = 0.5,
    ) -> torch.Tensor:
        bce = nn.functional.binary_cross_entropy_with_logits(pred_logits, target_criteria)
        mse = nn.functional.mse_loss(pred_score, target_score)
        return alpha * bce + (1.0 - alpha) * mse


# ---------------------------------------------------------------------------------------------------------------------
# Self-Verification Test
# ---------------------------------------------------------------------------------------------------------------------
def main() -> None:
    print("Testing Challenge 1: ActiveLearningUncertaintySampler...")
    # Synthetic embeddings & binary classifier
    np_rng = np.random.default_rng(42)
    X_train = np_rng.standard_normal((100, 384))
    y_train = (X_train[:, 0] > 0).astype(int)

    clf = LogisticRegression()
    clf.fit(X_train, y_train)

    sampler = ActiveLearningUncertaintySampler(clf)
    X_unlabeled = np_rng.standard_normal((50, 384))
    doc_ids = [f"doc_{i:03d}" for i in range(50)]

    queries = sampler.query_uncertain_samples(X_unlabeled, doc_ids, top_k=5)
    assert len(queries) == 5
    # The most uncertain sample must have margin close to 0
    assert queries[0]["margin_to_boundary"] <= queries[-1]["margin_to_boundary"]
    print(f"Top uncertain query: {queries[0]['doc_id']}, margin={queries[0]['margin_to_boundary']:.4f}, entropy={queries[0]['shannon_entropy']:.3f}")

    print("\nTesting Challenge 2: MultiTaskRubricDistillationHead...")
    model = MultiTaskRubricDistillationHead(embedding_dim=384, hidden_dim=64)

    dummy_embs = torch.randn(16, 384)
    dummy_crit = torch.randint(0, 2, (16, 5)).float()
    dummy_scores = dummy_crit.sum(dim=1)

    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    model.train()
    for _ in range(5):
        optimizer.zero_grad()
        crit_logits, pred_score = model(dummy_embs)
        loss = model.compute_loss(crit_logits, pred_score, dummy_crit, dummy_scores)
        loss.backward()
        optimizer.step()

    assert not torch.isnan(loss)
    print(f"Multi-task training step passed: combined loss={loss.item():.4f}")

    # Verify sentence transformers integration
    embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", local_files_only=True)
    real_emb = embedder.encode(["Textbook explanation of calculus."], normalize_embeddings=True)
    with torch.no_grad():
        c_logits, s_pred = model(torch.tensor(real_emb, dtype=torch.float32))
    assert c_logits.shape == (1, 5)
    print(f"SentenceTransformer embedding evaluated: predicted score={s_pred.item():.2f}")

    print("\nAll Challenge solutions in 02_solutions.py passed successfully!")


if __name__ == "__main__":
    main()
