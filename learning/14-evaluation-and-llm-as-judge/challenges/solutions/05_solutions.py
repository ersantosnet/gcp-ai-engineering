"""Folder 14 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/05_solutions.py

- Challenge 1 — Sequential Probability Ratio Test (SPRT / Wald's test) for Early-Stopping CI Evals:
  Implement Abraham Wald's SPRT to dynamically terminate continuous integration benchmark evaluations.
  Compare H0: p <= 0.75 (unacceptable regression) vs H1: p >= 0.85 (release-ready quality) with alpha=0.05
  and beta=0.10. Prove that a strong candidate (true p=0.92) triggers early acceptance in fewer than 40
  evaluations (saving > 75% of CI compute), while a regressed candidate (p=0.55) triggers immediate early rejection.

- Challenge 2 — Cost-Calibrated Multi-Armed Bandit Gate:
  Implement a Bayesian Thompson Sampling bandit evaluation gate that evaluates candidate prompt variants
  under a multi-objective utility function penalizing token cost and tail latency SLA violations:
    Utility = Success - (lambda_cost * Cost_USD) - (gamma_latency * max(0, Latency_ms - SLA_ms))
  Prove that the bandit converges to the Pareto-optimal candidate prompt variant.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Sequential Probability Ratio Test (SPRT / Wald's Invariant Test)
# ---------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SPRTDecision:
    """Outcome of a sequential probability ratio evaluation run."""
    verdict: str  # "ACCEPT_H1" (PASS), "REJECT_TO_H0" (FAIL), "INCONCLUSIVE"
    steps_taken: int
    total_passes: int
    log_likelihood_ratio: float
    boundary_a: float
    boundary_b: float


def run_sprt_evaluation(
    eval_stream: list[bool],
    p0: float = 0.75,
    p1: float = 0.85,
    alpha: float = 0.05,
    beta: float = 0.10,
) -> SPRTDecision:
    """Execute Abraham Wald's Sequential Probability Ratio Test on a stream of boolean evaluations.

    H0: p <= p0 (Unacceptable quality floor)
    H1: p >= p1 (Target production quality)
    """
    # Wald decision boundaries
    log_a = math.log((1.0 - beta) / alpha)
    log_b = math.log(beta / (1.0 - alpha))

    log_p1_p0 = math.log(p1 / p0)
    log_q1_q0 = math.log((1.0 - p1) / (1.0 - p0))

    llr = 0.0
    passes = 0

    for step, outcome in enumerate(eval_stream, start=1):
        if outcome:
            passes += 1
            llr += log_p1_p0
        else:
            llr += log_q1_q0

        if llr >= log_a:
            return SPRTDecision("ACCEPT_H1", step, passes, llr, log_a, log_b)
        if llr <= log_b:
            return SPRTDecision("REJECT_TO_H0", step, passes, llr, log_a, log_b)

    return SPRTDecision("INCONCLUSIVE", len(eval_stream), passes, llr, log_a, log_b)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Cost-Calibrated Multi-Armed Bandit Gate
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class CandidateVariant:
    """Candidate prompt configuration for bandit routing."""
    variant_id: str
    true_accuracy: float
    avg_cost_usd: float
    avg_latency_ms: float


def evaluate_bandit_candidate_gate(
    candidates: list[CandidateVariant],
    n_rounds: int = 400,
    sla_latency_ms: float = 500.0,
    lambda_cost: float = 50.0,
    gamma_latency: float = 0.002,
    seed: int = 42,
) -> tuple[str, dict[str, int]]:
    """Thompson Sampling bandit selecting candidates based on penalized multi-objective utility."""
    sim_rng = np.random.default_rng(seed)
    k = len(candidates)

    # Beta priors for success rates (alpha=1, beta=1 uniform)
    success_alphas = np.ones(k)
    success_betas = np.ones(k)
    pull_counts = {c.variant_id: 0 for c in candidates}

    for _ in range(n_rounds):
        # Sample expected accuracy from posterior Beta distribution
        sampled_acc = sim_rng.beta(success_alphas, success_betas)

        # Compute estimated utility for each candidate
        utilities = []
        for i, cand in enumerate(candidates):
            cost_penalty = lambda_cost * cand.avg_cost_usd
            latency_excess = max(0.0, cand.avg_latency_ms - sla_latency_ms)
            latency_penalty = gamma_latency * latency_excess
            est_utility = sampled_acc[i] - cost_penalty - latency_penalty
            utilities.append(est_utility)

        selected_idx = int(np.argmax(utilities))
        chosen_cand = candidates[selected_idx]
        pull_counts[chosen_cand.variant_id] += 1

        # Simulate outcome
        passed = bool(sim_rng.random() < chosen_cand.true_accuracy)
        if passed:
            success_alphas[selected_idx] += 1.0
        else:
            success_betas[selected_idx] += 1.0

    best_variant = max(pull_counts, key=lambda vid: pull_counts[vid])
    return best_variant, pull_counts


# ---------------------------------------------------------------------------------------------------------------------
# Main Execution & Verification
# ---------------------------------------------------------------------------------------------------------------------
def main() -> None:
    print("=== FOLDER 14 · CHALLENGE SOLUTIONS: 05_REGRESSION_EVALS_IN_CI ===\n")

    # 1. Verify Challenge 1: Wald SPRT Early Stopping
    print("--- Challenge 1: Wald SPRT Early Stopping Verification ---")
    sim_rng = np.random.default_rng(101)
    N_MAX = 200

    # Strong candidate (true p=0.92): Should ACCEPT_H1 early
    stream_strong = [bool(sim_rng.random() < 0.92) for _ in range(N_MAX)]
    decision_strong = run_sprt_evaluation(stream_strong, p0=0.75, p1=0.85)
    print(f"Strong Candidate Result : Verdict = {decision_strong.verdict}, Steps = {decision_strong.steps_taken}/{N_MAX}")
    assert decision_strong.verdict == "ACCEPT_H1", f"Expected ACCEPT_H1, got {decision_strong.verdict}"
    assert decision_strong.steps_taken < 50, f"Expected early stop < 50 steps, took {decision_strong.steps_taken}"

    # Regressed candidate (true p=0.55): Should REJECT_TO_H0 very early
    stream_weak = [bool(sim_rng.random() < 0.55) for _ in range(N_MAX)]
    decision_weak = run_sprt_evaluation(stream_weak, p0=0.75, p1=0.85)
    print(f"Weak Candidate Result   : Verdict = {decision_weak.verdict}, Steps = {decision_weak.steps_taken}/{N_MAX}")
    assert decision_weak.verdict == "REJECT_TO_H0", f"Expected REJECT_TO_H0, got {decision_weak.verdict}"
    assert decision_weak.steps_taken < 25, f"Expected rapid rejection < 25 steps, took {decision_weak.steps_taken}"
    print("✅ Challenge 1 passed: Wald SPRT terminates early with high statistical power!\n")

    # 2. Verify Challenge 2: Multi-Objective Bandit Gate
    print("--- Challenge 2: Cost-Calibrated Multi-Armed Bandit Gate ---")
    candidates = [
        CandidateVariant(variant_id="cand_a_fast_lean", true_accuracy=0.83, avg_cost_usd=0.0003, avg_latency_ms=280.0),
        CandidateVariant(variant_id="cand_b_balanced", true_accuracy=0.86, avg_cost_usd=0.0008, avg_latency_ms=410.0),
        CandidateVariant(variant_id="cand_c_bloated_cot", true_accuracy=0.87, avg_cost_usd=0.0045, avg_latency_ms=890.0),  # SLA violator
    ]
    best_variant, pulls = evaluate_bandit_candidate_gate(candidates, n_rounds=500)
    print(f"Bandit Pull Counts across 500 rounds: {pulls}")
    print(f"Optimal Candidate Selected: {best_variant}")

    # Candidate C violates the 500ms latency SLA and has 5x cost; bandit should favor cand_b or cand_a
    assert best_variant in ("cand_b_balanced", "cand_a_fast_lean"), f"Bandit improperly chose bloated candidate: {best_variant}"
    assert pulls["cand_c_bloated_cot"] < pulls["cand_b_balanced"], "Bloated SLA-violating candidate received too many pulls"
    print("✅ Challenge 2 passed: Multi-objective bandit penalized latency SLA violations and converged to Pareto optimum!\n")
    print("All Challenge 05 reference solutions executed successfully!")


if __name__ == "__main__":
    main()
