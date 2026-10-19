"""Folder 14 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/06_solutions.py

- Challenge 1 — Density-Based Loss Discovery with Outlier / Noise Rejection:
  Implement density-based failure clustering using DBSCAN / HDBSCAN semantics to discover systematic
  failure modes while explicitly separating anecdotal one-off noise (outliers labeled -1).
  Verify that genuine systematic clusters (share > 10%) are discovered while isolated one-off anomalies
  are quarantined into the noise partition.

- Challenge 2 — Automated Loss Fix Regression Verifier:
  Build a verification harness that accepts a candidate prompt patch targeted at a specific loss cluster
  (e.g., `wrong_tool_choice`). Verify that:
  1) The targeted loss cluster exhibits an error reduction >= 80%, AND
  2) Non-targeted loss clusters experience zero statistically significant regression (verified via McNemar's test).
"""

from __future__ import annotations

from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.cluster import DBSCAN

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Density-Based Outlier & Noise Rejection in Error Analysis
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class DensityClusteringResult:
    """Clustering output with explicit noise/outlier quarantine."""
    n_clusters: int
    n_noise_points: int
    noise_share: float
    cluster_sizes: dict[int, int]
    labels: np.ndarray


def discover_loss_clusters_with_outlier_rejection(
    embeddings: np.ndarray,
    eps: float = 0.35,
    min_samples: int = 5,
) -> DensityClusteringResult:
    """Run density-based clustering (DBSCAN) to identify core error modes while isolating noise."""
    db = DBSCAN(eps=eps, min_samples=min_samples, metric="cosine")
    labels = db.fit_predict(embeddings)

    unique_labels = set(labels)
    n_clusters = len(unique_labels - {-1})
    n_noise = int(np.sum(labels == -1))
    noise_share = float(n_noise / len(embeddings))

    cluster_sizes: dict[int, int] = {}
    for lbl in unique_labels:
        if lbl != -1:
            cluster_sizes[lbl] = int(np.sum(labels == lbl))

    return DensityClusteringResult(
        n_clusters=n_clusters,
        n_noise_points=n_noise,
        noise_share=noise_share,
        cluster_sizes=cluster_sizes,
        labels=labels,
    )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Targeted Loss Fix Regression Verifier
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class FixVerificationReport:
    """Verification results evaluating targeted lift vs collateral regression."""
    targeted_mode: str
    target_error_drop_pct: float
    collateral_regression_detected: bool
    unaffected_modes_p_values: dict[str, float]
    approved_for_release: bool


def verify_targeted_loss_fix(
    baseline_outcomes: dict[str, list[bool]],
    candidate_outcomes: dict[str, list[bool]],
    targeted_mode: str,
    min_target_drop_pct: float = 0.80,
    alpha: float = 0.05,
) -> FixVerificationReport:
    """Verify that a prompt patch resolves target errors without regressing other clusters.

    Outcomes dictionary: category -> list of booleans (True = passed, False = failed).
    """
    # 1. Evaluate target category reduction
    base_fails = sum(1 for p in baseline_outcomes[targeted_mode] if not p)
    cand_fails = sum(1 for p in candidate_outcomes[targeted_mode] if not p)
    drop_pct = (base_fails - cand_fails) / base_fails if base_fails > 0 else 0.0

    # 2. Evaluate collateral regression on non-targeted categories via McNemar test
    collateral_reg = False
    p_values: dict[str, float] = {}

    for cat, base_list in baseline_outcomes.items():
        if cat == targeted_mode:
            continue
        cand_list = candidate_outcomes[cat]
        # b = base passed, cand failed (candidate regression)
        b = sum(1 for bp, cp in zip(base_list, cand_list, strict=False) if bp and not cp)
        # c = base failed, cand passed (candidate improvement)
        c = sum(1 for bp, cp in zip(base_list, cand_list, strict=False) if not bp and cp)

        discordant = b + c
        if discordant == 0:
            p_val = 1.0
        else:
            # One-sided test testing if b > c significantly
            p_val = 1.0 if b <= c else (0.5 ** discordant)

        p_values[cat] = p_val
        if b > c and p_val < alpha:
            collateral_reg = True

    approved = (drop_pct >= min_target_drop_pct) and not collateral_reg
    return FixVerificationReport(
        targeted_mode=targeted_mode,
        target_error_drop_pct=drop_pct,
        collateral_regression_detected=collateral_reg,
        unaffected_modes_p_values=p_values,
        approved_for_release=approved,
    )


# ---------------------------------------------------------------------------------------------------------------------
# Main Execution & Verification
# ---------------------------------------------------------------------------------------------------------------------
def main() -> None:
    print("=== FOLDER 14 · CHALLENGE SOLUTIONS: 06_ERROR_ANALYSIS_AND_LOSS_CLUSTERS ===\n")

    # 1. Challenge 1: Density-Based Outlier Rejection
    print("--- Challenge 1: Density-Based Loss Discovery with Outlier Rejection ---")
    encoder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", local_files_only=True)

    # Synthesize 60 failure traces: 25 tool errors, 25 constraint errors, and 10 random anecdotal outliers
    traces: list[str] = []
    # Core cluster 1: tool execution
    for i in range(25):
        traces.append(f"Tool selection error: invoked wrong endpoint #{i%3}. Invalid API called.")
    # Core cluster 2: negative constraint
    for i in range(25):
        traces.append(f"Negative constraint violation error: formatting rule violated #{i%3}. Word limit broken.")
    # 10 random isolated anecdotal noise complaints
    anecdotal_noise = [
        "The bot used archaic Shakespearean English.",
        "Response included an unnecessary emoji of a dolphin.",
        "Query was about 19th century stamp collecting.",
        "User complained that font size felt emotionally cold.",
        "Bot refused query because it was midnight in New Zealand.",
        "Assistant suggested taking a walk outside.",
        "Customer disliked the use of the word 'certainly'.",
        "The response was formatted in iambic pentameter.",
        "User wanted answer translated to Esperanto.",
        "Bot mentioned high barometric pressure.",
    ]
    traces.extend(anecdotal_noise)

    embs = encoder.encode(traces, normalize_embeddings=True)
    result = discover_loss_clusters_with_outlier_rejection(embs, eps=0.25, min_samples=4)

    print(f"Discovered Core Systematic Clusters : {result.n_clusters}")
    print(f"Quarantined Noise / Outlier Points   : {result.n_noise_points} ({result.noise_share:.1%})")
    print(f"Core Cluster Sizes                   : {result.cluster_sizes}")

    assert result.n_clusters >= 2, f"Expected at least 2 core clusters, found {result.n_clusters}"
    assert result.n_noise_points >= 5, f"Expected at least 5 isolated noise points, found {result.n_noise_points}"
    print("✅ Challenge 1 passed: Density-based clustering discovered systematic modes and quarantined noise!\n")

    # 2. Challenge 2: Targeted Loss Fix Regression Verifier
    print("--- Challenge 2: Targeted Loss Fix Regression Verifier ---")
    # Simulate baseline outcomes: 50 items in wrong_tool_choice (10 pass, 40 fail)
    # and 50 items in missed_constraint (40 pass, 10 fail)
    base_outcomes = {
        "wrong_tool_choice": [True] * 10 + [False] * 40,
        "missed_constraint": [True] * 40 + [False] * 10,
    }

    # Good patch: Fixes 35/40 wrong_tool_choice failures (87.5% drop), leaves missed_constraint unchanged
    cand_good_outcomes = {
        "wrong_tool_choice": [True] * 45 + [False] * 5,  # 35 fixed
        "missed_constraint": [True] * 40 + [False] * 10,  # identical
    }
    report_good = verify_targeted_loss_fix(base_outcomes, cand_good_outcomes, targeted_mode="wrong_tool_choice")
    print(f"Good Patch Verification : Approved = {report_good.approved_for_release}, Target Error Drop = {report_good.target_error_drop_pct:.1%}")
    assert report_good.approved_for_release, "Expected good targeted patch to be approved"
    assert report_good.target_error_drop_pct >= 0.80

    # Regressive patch: Fixes wrong_tool_choice, but silently breaks missed_constraint (15 new failures)
    cand_regressive_outcomes = {
        "wrong_tool_choice": [True] * 46 + [False] * 4,
        "missed_constraint": [True] * 25 + [False] * 25,  # 15 regressed!
    }
    report_bad = verify_targeted_loss_fix(base_outcomes, cand_regressive_outcomes, targeted_mode="wrong_tool_choice")
    print(f"Bad Patch Verification  : Approved = {report_bad.approved_for_release}, Collateral Regression = {report_bad.collateral_regression_detected}")
    assert not report_bad.approved_for_release, "Expected regressive patch to be REJECTED"
    assert report_bad.collateral_regression_detected, "Expected collateral regression to be flagged"
    print("✅ Challenge 2 passed: Targeted fix verifier confirmed defect reduction and blocked collateral regression!\n")
    print("All Challenge 06 reference solutions executed successfully!")


if __name__ == "__main__":
    main()
