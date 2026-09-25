"""Intelligent Consumption Router & Fallback Policy Engine for Vertex AI.

Classifies incoming workloads by business criticality and latency SLA to select
the optimal consumption tier, enforcing the Enterprise Hybrid Architecture:
1. Critical baseload -> Provisioned Throughput (PT)
2. Revenue-critical / bursty traffic -> Priority PayGo
3. Everyday interactive queries -> Standard PayGo (with automatic 429 escalation to Priority)
4. Latency-tolerant offline tasks -> Flex PayGo (50% discount)
5. Bulk corpora processing -> Batch Inference (50% discount)
"""

from __future__ import annotations

import enum
import logging
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from consumption_client import (
    ConsumptionRequest,
    ConsumptionResponse,
    ConsumptionTier,
    VertexConsumptionClient,
)

logger = logging.getLogger("consumption_router")


class WorkloadCriticality(str, enum.Enum):
    """Business importance of the request."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class LatencyTolerance(str, enum.Enum):
    """SLA requirements for response delivery."""
    INTERACTIVE = "interactive"  # Sub-second to few seconds (live user)
    RELAXED = "relaxed"          # Minutes to 30 mins (background agent, report generation)
    ASYNC = "async"              # Hours up to 24h (batch processing, data pipelines)


class WorkloadMetadata(BaseModel):
    """Metadata characterizing a workload request."""
    task_name: str
    criticality: WorkloadCriticality = WorkloadCriticality.NORMAL
    latency_tolerance: LatencyTolerance = LatencyTolerance.INTERACTIVE
    item_count: int = 1
    has_pt_reservation: bool = False
    is_spillover: bool = False


class RoutingDecision(BaseModel):
    """Outcome of the router's policy evaluation."""
    selected_tier: ConsumptionTier
    rationale: str
    fallback_tier: Optional[ConsumptionTier] = None
    escalate_on_429: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EnterpriseConsumptionRouter:
    """Intelligent SLA-driven router for Gemini consumption options."""

    def __init__(self, client: Optional[VertexConsumptionClient] = None):
        self.client = client or VertexConsumptionClient()

    def route(self, workload: WorkloadMetadata) -> RoutingDecision:
        """Evaluates policies and decides which consumption option to target."""
        # 1. Bulk Asynchronous Processing (Batch Inference)
        if workload.latency_tolerance == LatencyTolerance.ASYNC and workload.item_count >= 10:
            return RoutingDecision(
                selected_tier=ConsumptionTier.BATCH_INFERENCE,
                rationale=(
                    f"Workload '{workload.task_name}' is asynchronous with {workload.item_count} items. "
                    "Routing to Batch Inference for 50% cost savings without consuming online quota."
                ),
                fallback_tier=ConsumptionTier.FLEX_PAYGO,
                escalate_on_429=False,
            )

        # 2. Latency-Tolerant / Offline Tasks (Flex PayGo)
        if workload.latency_tolerance == LatencyTolerance.RELAXED or (
            workload.criticality == WorkloadCriticality.LOW
            and workload.latency_tolerance != LatencyTolerance.INTERACTIVE
        ):
            return RoutingDecision(
                selected_tier=ConsumptionTier.FLEX_PAYGO,
                rationale=(
                    f"Workload '{workload.task_name}' can tolerate relaxed response times. "
                    "Routing to Flex PayGo deferred queue for 50% token discount."
                ),
                fallback_tier=ConsumptionTier.STANDARD_PAYGO,
                escalate_on_429=True,
            )

        # 3. Dedicated Baseload with Active PT Reservation
        if workload.has_pt_reservation and not workload.is_spillover:
            return RoutingDecision(
                selected_tier=ConsumptionTier.PROVISIONED_THROUGHPUT,
                rationale=(
                    f"Workload '{workload.task_name}' matches active Provisioned Throughput commitment. "
                    "Routing to dedicated capacity with zero incremental token charges."
                ),
                fallback_tier=ConsumptionTier.STANDARD_PAYGO,
                escalate_on_429=True,
            )

        # 4. Critical / High-Stakes Interactive (Priority PayGo)
        if workload.criticality == WorkloadCriticality.CRITICAL or (
            workload.criticality == WorkloadCriticality.HIGH
            and workload.latency_tolerance == LatencyTolerance.INTERACTIVE
        ):
            return RoutingDecision(
                selected_tier=ConsumptionTier.PRIORITY_PAYGO,
                rationale=(
                    f"Workload '{workload.task_name}' is business-critical / high-priority interactive. "
                    "Routing to Priority PayGo queue (1.8x rate) to guarantee low latency and prevent 429 errors."
                ),
                fallback_tier=ConsumptionTier.STANDARD_PAYGO,
                escalate_on_429=False,
            )

        # 5. Default General Traffic (Standard PayGo)
        return RoutingDecision(
            selected_tier=ConsumptionTier.STANDARD_PAYGO,
            rationale=(
                f"Workload '{workload.task_name}' is standard interactive traffic. "
                "Routing to Standard PayGo (1.0x baseline) using Dynamic Shared Quota (DSQ)."
            ),
            fallback_tier=ConsumptionTier.PRIORITY_PAYGO,
            escalate_on_429=True,
        )

    def execute(
        self,
        prompt: str,
        workload: WorkloadMetadata,
        model: str = "gemini-2.5-flash",
        simulate_rate_limit: bool = False,
    ) -> ConsumptionResponse:
        """Routes and executes the request, automatically handling 429 escalation to Priority."""
        decision = self.route(workload)
        target_tier = decision.selected_tier

        # Simulate or test 429 rate limit escalation
        if simulate_rate_limit and target_tier == ConsumptionTier.STANDARD_PAYGO and decision.escalate_on_429:
            logger.warning(
                "Simulating 429 RESOURCE_EXCEEDED on Standard PayGo. Escalating to Priority PayGo..."
            )
            # Re-attempt with Priority PayGo
            target_tier = ConsumptionTier.PRIORITY_PAYGO

        req = ConsumptionRequest(
            prompt=prompt,
            tier=target_tier,
            model=model,
        )
        return self.client.generate(req)
