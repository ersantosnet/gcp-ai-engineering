"""Unit tests for EnterpriseConsumptionRouter."""

import pytest
from consumption_client import ConsumptionTier, VertexConsumptionClient
from consumption_router import (
    EnterpriseConsumptionRouter,
    LatencyTolerance,
    WorkloadCriticality,
    WorkloadMetadata,
)


def test_router_batch_workload():
    """Verify high-volume async tasks route to Batch Inference."""
    router = EnterpriseConsumptionRouter(client=VertexConsumptionClient(mock_mode=True))
    workload = WorkloadMetadata(
        task_name="Daily Catalog ETL",
        criticality=WorkloadCriticality.LOW,
        latency_tolerance=LatencyTolerance.ASYNC,
        item_count=500,
    )
    decision = router.route(workload)
    assert decision.selected_tier == ConsumptionTier.BATCH_INFERENCE


def test_router_flex_workload():
    """Verify latency-tolerant tasks route to Flex PayGo."""
    router = EnterpriseConsumptionRouter(client=VertexConsumptionClient(mock_mode=True))
    workload = WorkloadMetadata(
        task_name="Document Translation",
        criticality=WorkloadCriticality.NORMAL,
        latency_tolerance=LatencyTolerance.RELAXED,
    )
    decision = router.route(workload)
    assert decision.selected_tier == ConsumptionTier.FLEX_PAYGO


def test_router_pt_workload():
    """Verify active PT reservation routes to Provisioned Throughput."""
    router = EnterpriseConsumptionRouter(client=VertexConsumptionClient(mock_mode=True))
    workload = WorkloadMetadata(
        task_name="Core Checkout Agent",
        criticality=WorkloadCriticality.CRITICAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
        has_pt_reservation=True,
    )
    decision = router.route(workload)
    assert decision.selected_tier == ConsumptionTier.PROVISIONED_THROUGHPUT


def test_router_priority_workload():
    """Verify critical interactive tasks without PT route to Priority PayGo."""
    router = EnterpriseConsumptionRouter(client=VertexConsumptionClient(mock_mode=True))
    workload = WorkloadMetadata(
        task_name="Fraud Detection Interceptor",
        criticality=WorkloadCriticality.CRITICAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
        has_pt_reservation=False,
    )
    decision = router.route(workload)
    assert decision.selected_tier == ConsumptionTier.PRIORITY_PAYGO


def test_router_standard_workload():
    """Verify general interactive queries route to Standard PayGo."""
    router = EnterpriseConsumptionRouter(client=VertexConsumptionClient(mock_mode=True))
    workload = WorkloadMetadata(
        task_name="General FAQ Assistant",
        criticality=WorkloadCriticality.NORMAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
    )
    decision = router.route(workload)
    assert decision.selected_tier == ConsumptionTier.STANDARD_PAYGO


def test_router_429_escalation():
    """Verify simulated 429 on Standard PayGo escalates to Priority PayGo."""
    router = EnterpriseConsumptionRouter(client=VertexConsumptionClient(mock_mode=True))
    workload = WorkloadMetadata(
        task_name="Spiking Traffic Request",
        criticality=WorkloadCriticality.NORMAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
    )
    res = router.execute(
        prompt="Execute urgent query",
        workload=workload,
        simulate_rate_limit=True,
    )
    assert res.tier_requested == ConsumptionTier.PRIORITY_PAYGO
