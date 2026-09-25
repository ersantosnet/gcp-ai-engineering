"""FinOps Cost, Throughput & Break-Even Calculator for Vertex AI Consumption Options.

Models precise pricing and discounts across:
- Standard PayGo (1.0x baseline)
- Priority PayGo (1.8x premium for high availability & lower 429 risk)
- Flex PayGo (0.5x / 50% discount for latency-tolerant offline processing)
- Batch Inference (0.5x / 50% discount for asynchronous processing)
- Provisioned Throughput (fixed GSU term commitment subscription)
"""

from __future__ import annotations

from typing import Any, Dict


# Official Vertex AI Base Rates per 1,000,000 tokens (Standard PayGo, prompts <= 200k)
BASE_RATES: Dict[str, Dict[str, float]] = {
    "gemini-2.5-flash": {
        "input_per_million": 0.075,
        "output_per_million": 0.300,
    },
    "gemini-2.5-pro": {
        "input_per_million": 1.250,
        "output_per_million": 5.000,
    },
    "gemini-2.5-flash-lite": {
        "input_per_million": 0.0375,
        "output_per_million": 0.150,
    },
}

# Multipliers verified against NotebookLM (P1: 52c2b8dc-d9f0-430a-8db2-00cf11c6a825)
TIER_MULTIPLIERS: Dict[str, float] = {
    "standard_paygo": 1.0,
    "priority_paygo": 1.8,
    "flex_paygo": 0.5,
    "batch_inference": 0.5,
    "provisioned_throughput": 0.0,  # Zero marginal token fee up to reserved GSU capacity
}

# GSU Hourly Rates for Provisioned Throughput Commitments (Global)
GSU_HOURLY_RATES: Dict[str, float] = {
    "1-week": 7.14,
    "1-month": 5.71,
    "3-month": 4.29,
    "1-year": 2.74,
}


def get_model_base_rates(model: str) -> Dict[str, float]:
    """Returns baseline per-million token rates for a model, defaulting to gemini-2.5-flash."""
    clean_model = model.lower()
    for key, rates in BASE_RATES.items():
        if key in clean_model:
            return rates
    return BASE_RATES["gemini-2.5-flash"]


def calculate_request_cost(
    model: str,
    tier: Any,
    prompt_tokens: int,
    candidate_tokens: int,
) -> float:
    """Calculates the estimated cost in USD for a single request."""
    tier_str = tier.value if hasattr(tier, "value") else str(tier)
    multiplier = TIER_MULTIPLIERS.get(tier_str, 1.0)
    rates = get_model_base_rates(model)

    input_cost = (prompt_tokens / 1_000_000.0) * rates["input_per_million"] * multiplier
    output_cost = (candidate_tokens / 1_000_000.0) * rates["output_per_million"] * multiplier
    return round(input_cost + output_cost, 7)


def compare_all_tiers_for_request(
    model: str,
    prompt_tokens: int,
    candidate_tokens: int,
) -> Dict[str, Dict[str, Any]]:
    """Compares the exact cost and savings of a request across all 5 tiers."""
    rates = get_model_base_rates(model)
    std_input = (prompt_tokens / 1_000_000.0) * rates["input_per_million"]
    std_output = (candidate_tokens / 1_000_000.0) * rates["output_per_million"]
    standard_cost = std_input + std_output

    comparison = {}
    for tier_key, mult in TIER_MULTIPLIERS.items():
        if tier_key == "provisioned_throughput":
            cost = 0.0
            description = "Covered under fixed GSU subscription (0 marginal token cost)"
            delta_pct = -100.0
        else:
            cost = standard_cost * mult
            pct = (mult - 1.0) * 100.0
            delta_pct = round(pct, 1)
            if mult > 1.0:
                description = f"+{delta_pct}% Premium (High availability, lower 429 throttling)"
            elif mult < 1.0:
                description = f"{delta_pct}% Discount (Latency-tolerant or asynchronous)"
            else:
                description = "Baseline on-demand standard pricing"

        comparison[tier_key] = {
            "tier": tier_key,
            "multiplier": mult,
            "cost_usd": round(cost, 7),
            "delta_vs_standard_pct": delta_pct,
            "description": description,
        }
    return comparison


def calculate_monthly_finops(
    model: str,
    monthly_tokens_millions: float,
    offline_ratio: float = 0.30,
    priority_ratio: float = 0.15,
) -> Dict[str, Any]:
    """Calculates monthly FinOps projection and savings from adopting a tiered strategy.
    
    Args:
        model: Target Gemini model ID.
        monthly_tokens_millions: Total token volume in millions per month.
        offline_ratio: Fraction of traffic that can be routed to Flex / Batch (0.0 to 1.0).
        priority_ratio: Fraction of traffic needing Priority PayGo (0.0 to 1.0).
    """
    rates = get_model_base_rates(model)
    # Assume 75% input, 25% output blend
    blended_base_rate_per_m = (rates["input_per_million"] * 0.75) + (rates["output_per_million"] * 0.25)

    # 1. 100% Standard PayGo Baseline
    baseline_monthly_spend = monthly_tokens_millions * blended_base_rate_per_m

    # 2. Optimized Tiered Strategy:
    # - offline_ratio routed to Flex / Batch (0.5x)
    # - priority_ratio routed to Priority (1.8x)
    # - remaining routed to Standard (1.0x)
    standard_ratio = max(0.0, 1.0 - offline_ratio - priority_ratio)
    
    offline_tokens = monthly_tokens_millions * offline_ratio
    priority_tokens = monthly_tokens_millions * priority_ratio
    standard_tokens = monthly_tokens_millions * standard_ratio

    offline_spend = offline_tokens * blended_base_rate_per_m * 0.5
    priority_spend = priority_tokens * blended_base_rate_per_m * 1.8
    standard_spend = standard_tokens * blended_base_rate_per_m * 1.0

    optimized_monthly_spend = offline_spend + priority_spend + standard_spend
    monthly_savings = baseline_monthly_spend - optimized_monthly_spend
    savings_pct = (monthly_savings / baseline_monthly_spend * 100.0) if baseline_monthly_spend > 0 else 0.0

    return {
        "model": model,
        "monthly_tokens_millions": monthly_tokens_millions,
        "baseline_monthly_spend_usd": round(baseline_monthly_spend, 2),
        "optimized_monthly_spend_usd": round(optimized_monthly_spend, 2),
        "monthly_savings_usd": round(monthly_savings, 2),
        "savings_percentage": round(savings_pct, 1),
        "breakdown": {
            "standard": {
                "volume_millions": round(standard_tokens, 2),
                "spend_usd": round(standard_spend, 2),
            },
            "priority": {
                "volume_millions": round(priority_tokens, 2),
                "spend_usd": round(priority_spend, 2),
            },
            "offline_flex_or_batch": {
                "volume_millions": round(offline_tokens, 2),
                "spend_usd": round(offline_spend, 2),
            },
        },
    }


def calculate_pt_break_even(
    model: str = "gemini-2.5-pro",
    term: str = "1-year",
    gsus_needed: int = 1,
) -> Dict[str, Any]:
    """Calculates the token volume where Provisioned Throughput becomes cheaper than Standard PayGo.
    
    1 GSU provides continuous dedicated throughput (roughly 1,500 input tokens/sec for Pro).
    Hours per month = 730.
    """
    hourly_rate = GSU_HOURLY_RATES.get(term, 2.74)
    monthly_pt_cost = hourly_rate * 730 * gsus_needed

    rates = get_model_base_rates(model)
    blended_base_rate_per_m = (rates["input_per_million"] * 0.75) + (rates["output_per_million"] * 0.25)

    break_even_tokens_millions = monthly_pt_cost / blended_base_rate_per_m

    return {
        "model": model,
        "term": term,
        "gsus": gsus_needed,
        "hourly_gsu_rate_usd": hourly_rate,
        "monthly_fixed_commitment_usd": round(monthly_pt_cost, 2),
        "break_even_monthly_tokens_millions": round(break_even_tokens_millions, 2),
        "recommendation": (
            f"If your monthly volume on {model} exceeds {round(break_even_tokens_millions, 1)}M tokens "
            f"with consistent baseload demand, committing to {gsus_needed} GSU ({term}) provides "
            f"guaranteed SLA and lower total cost than PayGo."
        ),
    }
