"""Automated Unit & Integration Tests for the Google ADK Tool Types Showcase."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict
import pytest

from tools_showcase_agent.agent import (
    order_toolset,
    policy_agent_tool,
    policy_specialist_agent,
    root_agent,
)
from tools_showcase_agent.synthetic_data import ORDERS, PRODUCTS, reset_synthetic_data
from tools_showcase_agent.tools import (
    dispatch_warehouse_replacement,
    issue_order_refund,
    lookup_policy_rules,
    manage_session_cart,
    needs_manager_approval,
    product_search_tool,
    refund_confirmation_tool,
    search_product_catalog,
    warehouse_long_running_tool,
)
from tools_showcase_agent.toolsets import (
    OrderManagementToolset,
    apply_promo_code,
    get_order_status,
)


@dataclass
class DummyToolContext:
    state: Dict[str, Any] = field(default_factory=dict)


@pytest.fixture(autouse=True)
def _clean_synthetic_state() -> None:
    """Resets synthetic products and orders before every test."""
    reset_synthetic_data()


def test_tool_type_1_simple_function_tool() -> None:
    """Verifies `FunctionTool` wrapping and stateless catalog search."""
    assert product_search_tool.name == "search_product_catalog"
    res = search_product_catalog(query="OLED", category="electronics")
    assert res["status"] == "SUCCESS"
    assert res["match_count"] == 2
    skus = {p["sku"] for p in res["products"]}
    assert skus == {"SKU-LAPTOP-PRO", "SKU-MONITOR-4K"}


def test_tool_type_2_stateful_tool_context_cart() -> None:
    """Verifies `ToolContext` mutates session cart state and handles out-of-stock SKUs."""
    ctx = DummyToolContext()

    # Add 2 headphones ($249 each)
    add_res = manage_session_cart("add", "SKU-HEADPHONES-ANC", 2, ctx)  # type: ignore[arg-type]
    assert add_res["status"] == "SUCCESS"
    assert ctx.state["cart_total_usd"] == 498.00
    assert len(ctx.state["tool_audit_log"]) == 1

    # Attempt to add out-of-stock USB dock
    oos_res = manage_session_cart("add", "SKU-USB-DOCK", 1, ctx)  # type: ignore[arg-type]
    assert oos_res["status"] == "OUT_OF_STOCK"

    # Remove headphones
    rem_res = manage_session_cart("remove", "SKU-HEADPHONES-ANC", 1, ctx)  # type: ignore[arg-type]
    assert rem_res["cart_total_usd"] == 0.0
    assert ctx.state["cart"] == {}


def test_tool_type_3_agent_tool_specialist() -> None:
    """Verifies `AgentTool` wraps `policy_specialist_agent` and evaluates return policy rules."""
    assert policy_agent_tool.name == "return_policy_specialist"
    assert policy_specialist_agent.name == "return_policy_specialist"

    # ORD-9003 is 45 days post-delivery (> 30d cash window, <= 365d warranty window)
    eval_9003 = lookup_policy_rules("ORD-9003")
    assert eval_9003["evaluation"]["within_30_day_cash_refund_window"] is False
    assert eval_9003["evaluation"]["within_defect_warranty_replacement_window"] is True
    assert (
        eval_9003["evaluation"]["recommended_resolution"]
        == "WARRANTY_REPLACEMENT_ONLY"
    )


def test_tool_type_4_confirmation_and_long_running_tools() -> None:
    """Verifies conditional `require_confirmation` threshold (> $500) and `LongRunningFunctionTool`."""
    assert needs_manager_approval("ORD-9001", 249.00, "Changed mind") is False
    assert needs_manager_approval("ORD-9002", 1299.00, "Defective") is True
    assert refund_confirmation_tool.name == "issue_order_refund"
    assert warehouse_long_running_tool.name == "dispatch_warehouse_replacement"

    refund_res = issue_order_refund("ORD-9001", 249.00, "Changed mind")
    assert refund_res["status"] == "REFUND_COMMITTED"
    assert ORDERS["ORD-9001"]["status"] == "REFUNDED"

    job_res = dispatch_warehouse_replacement(
        "ORD-9003", "SKU-MONITOR-4K", "Panel flickering"
    )
    assert job_res["status"] == "PENDING_WAREHOUSE_FULFILLMENT"
    assert job_res["job_id"] == "WH-JOB-9003-4K"
    assert ORDERS["ORD-9003"]["status"] == "REPLACEMENT_DISPATCHED"


@pytest.mark.asyncio
async def test_tool_type_5_dynamic_base_toolset() -> None:
    """Verifies `OrderManagementToolset` dynamically supplies tools and applies promo codes."""
    full_tools = await order_toolset.get_tools()
    assert [t.name for t in full_tools] == ["get_order_status", "apply_promo_code"]

    readonly_toolset = OrderManagementToolset(include_promo_tools=False)
    readonly_tools = await readonly_toolset.get_tools()
    assert [t.name for t in readonly_tools] == ["get_order_status"]

    promo_res = apply_promo_code("ORD-9004", "VIP20")
    assert promo_res["status"] == "PROMO_APPLIED"
    assert promo_res["original_amount_usd"] == 149.00
    assert promo_res["new_amount_usd"] == 119.20
    assert get_order_status("ORD-9004")["order"]["promo_applied"] == "VIP20"


def test_root_agent_registers_all_five_tool_paradigms() -> None:
    """Verifies `root_agent` is configured with all 6 tool instances across the 5 paradigms."""
    assert root_agent.name == "ecommerce_concierge_agent"
    assert len(root_agent.tools) == 6
    assert len(PRODUCTS) == 5
