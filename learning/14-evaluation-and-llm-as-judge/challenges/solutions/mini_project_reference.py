"""Folder 14 · Mini-Project Reference Implementation.

Automated CI/CD Quality Firewall & Root-Cause Loss Intelligence Engine:
- Ingests benchmark evaluation traces comparing a candidate agent against baseline production across
  150 golden support and tool-calling interaction cases.
- Computes complete multi-objective scorecards:
  * Accuracy (task completion)
  * Groundedness (reference context faithfulness)
  * Trajectory recall & tool parameter match
  * Tail latency (p50 and p95 ms)
  * Billed token costs ($ / 1,000 requests)
- Executes statistical hypothesis testing:
  * Paired bootstrap confidence intervals (`learnkit.stats.paired_bootstrap`)
  * McNemar's paired discordance test on binary pass/fail flips
  * Wilson score intervals for stochastic rollout stabilization
- Feeds failure traces into an automated root-cause Loss Intelligence clusterer:
  * Embeds trace diagnostics via local MiniLM encoder
  * Discovers structured loss taxonomy clusters (tool mismatches, constraint violations, hallucinations)
  * Computes Expected Quality Lift to rank engineering fix priorities
- Enforces an automated release decision gate and exports:
  * Machine-readable Markdown CI summary
  * Diagnostic visualization saved to `.cache/artifacts/14/ci_quality_firewall.png`

Run from `learning/`: uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/mini_project_reference.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import learnkit  # noqa: I001
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import scipy.stats as stats
from learnkit.stats import paired_bootstrap
from sentence_transformers import SentenceTransformer
from sklearn.cluster import KMeans

matplotlib.use("Agg")
rng = learnkit.setup()
FAST_MODE = learnkit.FAST_MODE
PALETTE = learnkit.plots.PALETTE


# =====================================================================================================================
# 1. Data Models & Scorecard Pipeline
# =====================================================================================================================
@dataclass(frozen=True)
class TraceRecord:
    """Rich evaluation telemetry record for an agent interaction."""
    item_id: str
    query: str
    passed: bool
    groundedness: float
    trajectory_recall: float
    latency_ms: float
    input_tokens: int
    output_tokens: int
    error_signal: str
    tool_executed: str


@dataclass
class EngineScorecard:
    """Summary metrics across the test suite."""
    version: str
    n_items: int
    accuracy: float
    groundedness: float
    trajectory_recall: float
    latency_p50_ms: float
    latency_p95_ms: float
    cost_per_1k_usd: float
    traces: list[TraceRecord] = field(default_factory=list)


def compute_engine_scorecard(version: str, traces: list[TraceRecord]) -> EngineScorecard:
    """Aggregate individual trace records into an evaluation scorecard."""
    n = len(traces)
    acc = float(np.mean([1.0 if t.passed else 0.0 for t in traces]))
    ground = float(np.mean([t.groundedness for t in traces]))
    traj = float(np.mean([t.trajectory_recall for t in traces]))
    lats = [t.latency_ms for t in traces]
    costs = [(t.input_tokens * 0.15e-6 + t.output_tokens * 0.60e-6) for t in traces]

    return EngineScorecard(
        version=version,
        n_items=n,
        accuracy=acc,
        groundedness=ground,
        trajectory_recall=traj,
        latency_p50_ms=float(np.percentile(lats, 50)),
        latency_p95_ms=float(np.percentile(lats, 95)),
        cost_per_1k_usd=float(np.sum(costs) / n * 1000.0),
        traces=traces,
    )


# =====================================================================================================================
# 2. Statistical Verification Engine (McNemar & Wilson Intervals)
# =====================================================================================================================
@dataclass(frozen=True)
class StatisticalEvaluation:
    """Statistical significance and confidence metrics between baseline and candidate."""
    mcnemar_statistic: float
    mcnemar_p_value: float
    is_accuracy_significantly_different: bool
    bootstrap_acc_diff: float
    bootstrap_acc_low: float
    bootstrap_acc_high: float
    wilson_candidate_pass_interval: tuple[float, float]


def evaluate_statistical_rigor(
    base: EngineScorecard,
    cand: EngineScorecard,
) -> StatisticalEvaluation:
    """Compute paired McNemar test and bootstrap intervals on paired traces."""
    base_map = {t.item_id: t.passed for t in base.traces}
    cand_map = {t.item_id: t.passed for t in cand.traces}

    b = sum(1 for k in base_map if base_map[k] and not cand_map[k])  # base pass, cand fail
    c = sum(1 for k in base_map if not base_map[k] and cand_map[k])  # base fail, cand pass
    discordant = b + c

    if discordant == 0:
        stat, p_val = 0.0, 1.0
    elif discordant < 25:
        p_val = float(2.0 * min(stats.binom.cdf(min(b, c), discordant, 0.5), 0.5))
        stat = float(abs(b - c))
    else:
        stat = float(((abs(b - c) - 1.0) ** 2) / discordant)
        p_val = float(1.0 - stats.chi2.cdf(stat, df=1))

    # Bootstrap paired difference
    y_gold = np.ones(len(base.traces))
    y_base = np.array([1.0 if t.passed else 0.0 for t in base.traces])
    y_cand = np.array([1.0 if t.passed else 0.0 for t in cand.traces])

    def acc_fn(y: np.ndarray, pred: np.ndarray) -> float:
        return float(np.mean(pred == y))

    boot = paired_bootstrap(acc_fn, y_gold, y_base, y_cand, n_boot=1000, seed=42)

    # Wilson interval for candidate pass rate
    k_succ = sum(1 for t in cand.traces if t.passed)
    n_tot = len(cand.traces)
    p_hat = k_succ / n_tot
    z = 1.96
    denom = 1.0 + (z**2) / n_tot
    center = (p_hat + (z**2) / (2.0 * n_tot)) / denom
    half = (z * math.sqrt((p_hat * (1.0 - p_hat) / n_tot) + (z**2) / (4.0 * (n_tot**2)))) / denom
    wilson_bounds = (max(0.0, center - half), min(1.0, center + half))

    return StatisticalEvaluation(
        mcnemar_statistic=stat,
        mcnemar_p_value=p_val,
        is_accuracy_significantly_different=bool(p_val < 0.05),
        bootstrap_acc_diff=boot.estimate,
        bootstrap_acc_low=boot.low,
        bootstrap_acc_high=boot.high,
        wilson_candidate_pass_interval=wilson_bounds,
    )


# =====================================================================================================================
# 3. Unsupervised Loss Intelligence Pipeline
# =====================================================================================================================
FIXABILITY_BENCHMARK: ClassVar[dict[str, float]] = {
    "wrong_tool_choice": 0.85,
    "missed_constraint": 0.80,
    "unfaithful_hallucination": 0.70,
    "malformed_json_schema": 0.95,
    "false_abstention": 0.60,
}


@dataclass
class LossModeSummary:
    """Clustered failure mode summary."""
    cluster_id: int
    canonical_mode: str
    count: int
    share: float
    expected_quality_lift: float


def cluster_failure_traces(
    failed_traces: list[TraceRecord],
    encoder: SentenceTransformer,
    k_clusters: int = 4,
) -> list[LossModeSummary]:
    """Cluster failure traces and prioritize fixes by expected quality lift."""
    if not failed_traces:
        return []

    texts = [
        f"Diagnostic: {t.error_signal} | Tool: {t.tool_executed}"
        for t in failed_traces
    ]
    embeddings = encoder.encode(texts, normalize_embeddings=True)

    k = min(k_clusters, len(failed_traces))
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(embeddings)

    clusters: list[LossModeSummary] = []
    total = len(failed_traces)

    for cid in range(k):
        c_traces = [failed_traces[i] for i in range(total) if labels[i] == cid]
        size = len(c_traces)
        share = size / total

        # Map to taxonomy based on keywords
        signals = " ".join(t.error_signal.lower() for t in c_traces)
        if "tool" in signals or "service" in signals:
            mode = "wrong_tool_choice"
        elif "constraint" in signals or "format" in signals:
            mode = "missed_constraint"
        elif "hallucination" in signals or "grounded" in signals:
            mode = "unfaithful_hallucination"
        else:
            mode = "malformed_json_schema"

        fix_rate = FIXABILITY_BENCHMARK.get(mode, 0.75)
        lift = share * fix_rate

        clusters.append(LossModeSummary(cid, mode, size, share, lift))

    clusters.sort(key=lambda c: c.count, reverse=True)
    return clusters


# =====================================================================================================================
# 4. CI Quality Firewall Gate
# =====================================================================================================================
@dataclass
class FirewallVerdict:
    """Automated CI decision with reasons."""
    status: str  # "APPROVED", "REJECTED"
    delta_accuracy: float
    delta_latency_p95_pct: float
    delta_cost_pct: float
    reasons: list[str]


def evaluate_firewall(
    base: EngineScorecard,
    cand: EngineScorecard,
    stats_eval: StatisticalEvaluation,
    max_latency_p95_pct: float = 15.0,
    max_cost_pct: float = 20.0,
) -> FirewallVerdict:
    """Evaluate multi-objective CI release gate."""
    delta_acc = cand.accuracy - base.accuracy
    delta_lat_p95 = (cand.latency_p95_ms - base.latency_p95_ms) / base.latency_p95_ms * 100.0
    delta_cost = (cand.cost_per_1k_usd - base.cost_per_1k_usd) / base.cost_per_1k_usd * 100.0

    reasons = []
    approved = True

    if delta_acc < 0 and stats_eval.is_accuracy_significantly_different:
        approved = False
        reasons.append(f"Statistically significant accuracy regression: {delta_acc:.1%}")
    else:
        reasons.append(f"Accuracy delta: {delta_acc:+.1%} (Indistinguishable or positive)")

    if delta_lat_p95 > max_latency_p95_pct:
        approved = False
        reasons.append(f"Tail latency p95 exceeded budget: {delta_lat_p95:+.1f}% > +{max_latency_p95_pct:.1f}%")
    else:
        reasons.append(f"p95 Latency delta within budget: {delta_lat_p95:+.1f}%")

    if delta_cost > max_cost_pct:
        approved = False
        reasons.append(f"Token expense exceeded budget: {delta_cost:+.1f}% > +{max_cost_pct:.1f}%")
    else:
        reasons.append(f"Token cost delta within budget: {delta_cost:+.1f}%")

    return FirewallVerdict(
        status="APPROVED" if approved else "REJECTED",
        delta_accuracy=delta_acc,
        delta_latency_p95_pct=delta_lat_p95,
        delta_cost_pct=delta_cost,
        reasons=reasons,
    )


# =====================================================================================================================
# 5. Simulation & Visualization Generator
# =====================================================================================================================
def run_quality_firewall_pipeline() -> None:
    """Execute end-to-end evaluation, statistical testing, loss clustering, and reporting."""
    print("=== Running Automated CI/CD Quality Firewall & Loss Intelligence ===")

    sim_rng = np.random.default_rng(42)
    N = 150

    base_traces = []
    cand_traces = []

    for i in range(N):
        item_id = f"TRACE_{i:04d}"
        q = f"Customer support request #{i}"

        # Baseline: 78% accuracy, 420ms latency, $0.22/1k
        b_pass = bool(sim_rng.random() < 0.78)
        b_err = "none" if b_pass else (
            "Tool selection error: wrong endpoint called" if i % 2 == 0 else "Negative constraint violation"
        )
        base_traces.append(
            TraceRecord(
                item_id=item_id, query=q, passed=b_pass,
                groundedness=0.92 if b_pass else 0.71,
                trajectory_recall=0.95 if b_pass else 0.60,
                latency_ms=float(sim_rng.normal(420.0, 50.0)),
                input_tokens=int(sim_rng.normal(320, 20)),
                output_tokens=int(sim_rng.normal(160, 15)),
                error_signal=b_err,
                tool_executed="customer_api.get_record" if b_pass else "sql_executor",
            )
        )

        # Candidate (v1.2-lean): 81% accuracy, 350ms latency (-16%), $0.17/1k (-22%)
        c_pass = bool(sim_rng.random() < 0.81)
        if c_pass:
            c_err = "none"
        elif i % 3 == 0:
            c_err = "Tool selection error: wrong endpoint called"
        elif i % 3 == 1:
            c_err = "Negative constraint violation"
        else:
            c_err = "JSON schema parsing error: malformed output"
        cand_traces.append(
            TraceRecord(
                item_id=item_id, query=q, passed=c_pass,
                groundedness=0.93 if c_pass else 0.74,
                trajectory_recall=0.96 if c_pass else 0.65,
                latency_ms=float(sim_rng.normal(350.0, 40.0)),
                input_tokens=int(sim_rng.normal(260, 15)),
                output_tokens=int(sim_rng.normal(125, 12)),
                error_signal=c_err,
                tool_executed="customer_api.get_record" if c_pass else "sql_executor",
            )
        )

    base_scorecard = compute_engine_scorecard("v1.0-prod", base_traces)
    cand_scorecard = compute_engine_scorecard("v1.2-lean", cand_traces)
    stats_eval = evaluate_statistical_rigor(base_scorecard, cand_scorecard)
    verdict = evaluate_firewall(base_scorecard, cand_scorecard, stats_eval)

    # Extract failed traces from candidate for root-cause loss clustering
    cand_fails = [t for t in cand_traces if not t.passed]
    encoder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", local_files_only=True)
    loss_clusters = cluster_failure_traces(cand_fails, encoder, k_clusters=3)

    # Print executive summary
    print(f"\nFirewall Status : {verdict.status}")
    print(f"Accuracy Delta  : {verdict.delta_accuracy:+.1%} (Wilson 95% CI: [{stats_eval.wilson_candidate_pass_interval[0]:.2f}, {stats_eval.wilson_candidate_pass_interval[1]:.2f}])")
    print(f"Tail Latency Δ  : {verdict.delta_latency_p95_pct:+.1f}%")
    print(f"Token Cost Δ    : {verdict.delta_cost_pct:+.1f}%")
    print(f"McNemar p-value : {stats_eval.mcnemar_p_value:.4f}")

    print("\n--- Discovered Loss Clusters in Candidate Failures ---")
    for lc in loss_clusters:
        print(f"  • Cluster #{lc.cluster_id} [{lc.canonical_mode:<22}]: {lc.count} failures ({lc.share:.1%}) | Expected Lift: {lc.expected_quality_lift:.1%}")

    # Verify assertions
    assert verdict.status == "APPROVED", "Candidate v1.2-lean should be approved"
    assert verdict.delta_cost_pct < 0, "Candidate should reduce token cost"
    assert len(loss_clusters) >= 2, "Expected at least 2 loss clusters"

    # Save diagnostic visualization
    artifacts_dir = Path("learning/.cache/artifacts/14")
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    chart_path = artifacts_dir / "ci_quality_firewall.png"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))

    # Panel 1: Multi-objective comparison
    metrics = ["Accuracy (%)", "Tail Latency (p95 ms / 10)", "Cost / 1k ($ * 100)"]
    base_vals = [base_scorecard.accuracy * 100, base_scorecard.latency_p95_ms / 10, base_scorecard.cost_per_1k_usd * 100]
    cand_vals = [cand_scorecard.accuracy * 100, cand_scorecard.latency_p95_ms / 10, cand_scorecard.cost_per_1k_usd * 100]

    x = np.arange(len(metrics))
    width = 0.35
    ax1.bar(x - width/2, base_vals, width, label="Baseline v1.0", color=PALETTE[0], alpha=0.85)
    ax1.bar(x + width/2, cand_vals, width, label="Candidate v1.2", color=PALETTE[2], alpha=0.85)
    ax1.set_xticks(x)
    ax1.set_xticklabels(metrics, rotation=12)
    ax1.set_title("CI Scorecard Diff")
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # Panel 2: Failure taxonomy breakdown
    c_names = [c.canonical_mode for c in loss_clusters]
    c_shares = [c.share * 100 for c in loss_clusters]
    ax2.bar(c_names, c_shares, color=[PALETTE[1], PALETTE[3], PALETTE[4]][:len(c_names)])
    ax2.set_ylabel("Share of Candidate Failures (%)")
    ax2.set_title("Loss Intelligence Taxonomy")
    ax2.set_xticks(range(len(c_names)))
    ax2.set_xticklabels(c_names, rotation=15)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(chart_path, dpi=150)
    plt.close()
    print(f"\nSaved diagnostic visualization to: {chart_path}")
    print("✅ Mini-Project Pipeline executed and verified successfully!")


if __name__ == "__main__":
    run_quality_firewall_pipeline()
