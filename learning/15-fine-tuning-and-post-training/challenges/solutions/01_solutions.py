"""Solution script for 15-fine-tuning-and-post-training / 01_prompting_vs_rag_vs_finetuning.

Implements solutions for:
- Challenge 1: TCO break-even sensitivity analysis under API price reductions.
- Challenge 2: Dynamic prompt vs RAG vs fine-tuning architectural router.
"""

from __future__ import annotations

import dataclasses

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


@dataclasses.dataclass(frozen=True)
class ArchSpec:
    name: str
    upfront_cost_usd: float
    monthly_fixed_cost_usd: float
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    price_per_1m_input: float
    price_per_1m_cached: float
    price_per_1m_output: float
    embedding_cost_per_req: float = 0.0


def compute_req_cost(spec: ArchSpec) -> float:
    uncached = max(0, spec.input_tokens - spec.cached_tokens)
    inp = (uncached / 1e6) * spec.price_per_1m_input + (spec.cached_tokens / 1e6) * spec.price_per_1m_cached
    out = (spec.output_tokens / 1e6) * spec.price_per_1m_output
    return inp + out + spec.embedding_cost_per_req


def compute_break_even(spec_api: ArchSpec, spec_ft: ArchSpec) -> float:
    var_api = compute_req_cost(spec_api)
    var_ft = compute_req_cost(spec_ft)
    fixed_diff = (spec_ft.monthly_fixed_cost_usd + spec_ft.upfront_cost_usd / 6.0) - (
        spec_api.monthly_fixed_cost_usd + spec_api.upfront_cost_usd / 6.0
    )
    if var_api <= var_ft:
        return float("inf")
    return fixed_diff / (var_api - var_ft)


def run_challenge_1() -> tuple[float, float]:
    """Evaluates break-even shift when API input price drops by 50%."""
    ft_spec = ArchSpec(
        name="Fine-Tuned 8B",
        upfront_cost_usd=2500.0,
        monthly_fixed_cost_usd=80.0,
        input_tokens=650,
        cached_tokens=0,
        output_tokens=200,
        price_per_1m_input=0.30,
        price_per_1m_cached=0.30,
        price_per_1m_output=1.20,
    )

    baseline_api = ArchSpec(
        name="Few-Shot Cached (Baseline)",
        upfront_cost_usd=250.0,
        monthly_fixed_cost_usd=0.0,
        input_tokens=4000,
        cached_tokens=3500,
        output_tokens=200,
        price_per_1m_input=2.50,
        price_per_1m_cached=0.50,
        price_per_1m_output=10.00,
    )

    cheaper_api = ArchSpec(
        name="Few-Shot Cached (50% Price Cut)",
        upfront_cost_usd=250.0,
        monthly_fixed_cost_usd=0.0,
        input_tokens=4000,
        cached_tokens=3500,
        output_tokens=200,
        price_per_1m_input=1.25,
        price_per_1m_cached=0.25,
        price_per_1m_output=5.00,
    )

    be_baseline = compute_break_even(baseline_api, ft_spec)
    be_cheaper = compute_break_even(cheaper_api, ft_spec)
    return be_baseline, be_cheaper


def run_challenge_2(query: str, contains_recent_fact: bool, query_volume: int) -> str:
    """Automated prompt vs RAG vs fine-tuning architectural router."""
    if contains_recent_fact:
        if query_volume > 50000:
            return "Hybrid RAG + Fine-Tuned Generator"
        return "RAG + Few-Shot Prompting"
    if query_volume > 25000:
        return "Fine-Tuned Small Model"
    return "Few-Shot with Context Caching"


def main() -> None:
    print("Executing 01_solutions.py...")
    be_base, be_cheap = run_challenge_1()
    print(f"Baseline Break-Even Volume    : {int(be_base):,} req/mo")
    print(f"Post-Discount Break-Even Volume: {int(be_cheap):,} req/mo")
    assert be_cheap > be_base, "Cheaper API tokens must push the break-even volume higher!"

    decision = run_challenge_2("Today's inventory pricing", contains_recent_fact=True, query_volume=60000)
    assert decision == "Hybrid RAG + Fine-Tuned Generator"

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["Baseline API", "50% Cheaper API"], [be_base, be_cheap], color=["#1f77b4", "#ff7f0e"])
    ax.set_ylabel("Monthly Break-Even Volume")
    ax.set_title("Break-Even Shift Under Price Drops")
    plt.tight_layout()
    plt.close(fig)
    print("✅ 01_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
