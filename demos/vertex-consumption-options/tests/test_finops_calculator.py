"""Unit tests for FinOps Cost & Break-Even Calculator."""

import pytest
from finops_calculator import (
    calculate_request_cost,
    compare_all_tiers_for_request,
    calculate_monthly_finops,
    calculate_pt_break_even,
    TIER_MULTIPLIERS,
)
from consumption_client import ConsumptionTier


def test_tier_multipliers():
    """Verify tier multipliers against official specs."""
    assert TIER_MULTIPLIERS["standard_paygo"] == 1.0
    assert TIER_MULTIPLIERS["priority_paygo"] == 1.8
    assert TIER_MULTIPLIERS["flex_paygo"] == 0.5
    assert TIER_MULTIPLIERS["batch_inference"] == 0.5
    assert TIER_MULTIPLIERS["provisioned_throughput"] == 0.0


def test_calculate_request_cost():
    """Verify single request cost calculation."""
    # 10,000 prompt tokens, 1,000 candidate tokens on gemini-2.5-flash
    # Base: $0.075 / 1M input, $0.300 / 1M output
    # Input cost = 10,000 / 1M * 0.075 = $0.00075
    # Output cost = 1,000 / 1M * 0.300 = $0.00030
    # Total standard = $0.00105
    std_cost = calculate_request_cost("gemini-2.5-flash", ConsumptionTier.STANDARD_PAYGO, 10_000, 1_000)
    assert pytest.approx(std_cost, abs=1e-6) == 0.00105

    # Priority PayGo: 1.8x
    prio_cost = calculate_request_cost("gemini-2.5-flash", ConsumptionTier.PRIORITY_PAYGO, 10_000, 1_000)
    assert pytest.approx(prio_cost, abs=1e-6) == 0.00105 * 1.8

    # Flex PayGo: 0.5x
    flex_cost = calculate_request_cost("gemini-2.5-flash", ConsumptionTier.FLEX_PAYGO, 10_000, 1_000)
    assert pytest.approx(flex_cost, abs=1e-6) == 0.00105 * 0.5


def test_compare_all_tiers():
    """Verify comparison across all 5 tiers."""
    comp = compare_all_tiers_for_request("gemini-2.5-flash", 100_000, 20_000)
    assert "standard_paygo" in comp
    assert "priority_paygo" in comp
    assert "flex_paygo" in comp
    assert "batch_inference" in comp
    assert "provisioned_throughput" in comp
    assert comp["priority_paygo"]["delta_vs_standard_pct"] == 80.0
    assert comp["flex_paygo"]["delta_vs_standard_pct"] == -50.0


def test_calculate_monthly_finops():
    """Verify monthly savings projection."""
    res = calculate_monthly_finops(
        model="gemini-2.5-flash",
        monthly_tokens_millions=100.0,
        offline_ratio=0.40,
        priority_ratio=0.10,
    )
    assert res["monthly_savings_usd"] > 0
    assert res["savings_percentage"] > 0


def test_pt_break_even():
    """Verify Provisioned Throughput break-even calculation."""
    res = calculate_pt_break_even(model="gemini-2.5-pro", term="1-year", gsus_needed=1)
    assert res["monthly_fixed_commitment_usd"] > 0
    assert res["break_even_monthly_tokens_millions"] > 0
    assert "recommendation" in res
