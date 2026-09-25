"""Unit tests for VertexConsumptionClient and header generation."""

import pytest
from consumption_client import (
    ConsumptionRequest,
    ConsumptionTier,
    TrafficTypeEnum,
    VertexConsumptionClient,
    build_consumption_headers,
    get_tier_endpoint,
)


def test_build_consumption_headers():
    """Verify exact header values for all tiers."""
    prio_h = build_consumption_headers(ConsumptionTier.PRIORITY_PAYGO)
    assert prio_h["X-Vertex-AI-LLM-Shared-Request-Type"] == "priority"
    assert prio_h["X-Vertex-AI-LLM-Request-Type"] == "shared"

    flex_h = build_consumption_headers(ConsumptionTier.FLEX_PAYGO)
    assert flex_h["X-Vertex-AI-LLM-Shared-Request-Type"] == "flex"
    assert flex_h["X-Server-Timeout"] == "600"

    pt_h = build_consumption_headers(ConsumptionTier.PROVISIONED_THROUGHPUT)
    assert pt_h["X-Vertex-AI-LLM-Shared-Request-Type"] == "dedicated"
    assert pt_h["X-Vertex-AI-LLM-Request-Type"] == "dedicated"

    std_h = build_consumption_headers(ConsumptionTier.STANDARD_PAYGO)
    assert std_h["X-Vertex-AI-LLM-Shared-Request-Type"] == "shared"


def test_get_tier_endpoint():
    """Verify endpoint routing rules."""
    assert get_tier_endpoint(ConsumptionTier.PRIORITY_PAYGO, "us-central1") == "global"
    assert get_tier_endpoint(ConsumptionTier.FLEX_PAYGO, "us-central1") == "global"
    assert get_tier_endpoint(ConsumptionTier.STANDARD_PAYGO, "us-central1") == "us-central1"


def test_mock_generation_all_tiers():
    """Verify mock execution across all online tiers."""
    client = VertexConsumptionClient(mock_mode=True)

    for tier, expected_traffic in [
        (ConsumptionTier.STANDARD_PAYGO, TrafficTypeEnum.ON_DEMAND.value),
        (ConsumptionTier.PRIORITY_PAYGO, TrafficTypeEnum.ON_DEMAND_PRIORITY.value),
        (ConsumptionTier.FLEX_PAYGO, TrafficTypeEnum.ON_DEMAND_FLEX.value),
        (ConsumptionTier.PROVISIONED_THROUGHPUT, TrafficTypeEnum.PROVISIONED_THROUGHPUT.value),
    ]:
        req = ConsumptionRequest(
            prompt="Analyze cloud infrastructure trends",
            tier=tier,
            model="gemini-2.5-flash",
        )
        res = client.generate(req)
        assert res.tier_requested == tier
        assert res.traffic_type == expected_traffic
        assert res.prompt_tokens > 0
        assert res.candidate_tokens > 0
        assert res.latency_ms > 0.0
        assert res.is_mock is True


def test_batch_job_submission():
    """Verify batch job creation and tracking."""
    client = VertexConsumptionClient(mock_mode=True)
    prompts = [f"Summarize document {i}" for i in range(5)]
    job = client.submit_batch_job(prompts, model="gemini-2.5-flash")

    assert job.job_id.startswith("batch-")
    assert job.status == "SUCCEEDED"
    assert job.total_requests == 5
    assert len(job.items) == 5

    retrieved = client.get_batch_job(job.job_id)
    assert retrieved is not None
    assert retrieved.job_id == job.job_id
