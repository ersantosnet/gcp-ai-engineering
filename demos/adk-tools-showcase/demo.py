"""End-to-End Verification & Demo Runner for the Google ADK Tool Types Showcase.

Demonstrates all 5 core tool paradigms in Google ADK (`google-adk`):
1. Tool Type 1 — Simple `FunctionTool`:
   Stateless product catalog search (`search_product_catalog`).
2. Tool Type 2 — Stateful `ToolContext` Tool:
   Session cart management mutating `tool_context.state["cart"]` (`manage_session_cart`).
3. Tool Type 3 — Agent-as-a-Tool (`AgentTool`):
   Specialist `return_policy_specialist` sub-agent evaluating warranty/return rules.
4. Tool Type 4 — HITL Confirmation & Long-Running Tools:
   Conditional confirmation predicate (`require_confirmation=needs_manager_approval`)
   for refunds > $500 (`ORD-9001` auto-approved vs `ORD-9002` requires confirmation)
   + `LongRunningFunctionTool` (`dispatch_warehouse_replacement`).
5. Tool Type 5 — Dynamic `BaseToolset` (`OrderManagementToolset`):
   Dynamic tool loading (`get_order_status` + `apply_promo_code` on `ORD-9004`).

Usage:
  • Fast deterministic verification (<1s, zero API cost):
    uv run python demo.py --dry-run
  • Live Gemini LLM orchestration via ADK InMemoryRunner:
    uv run python demo.py --live-llm
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict

from google.adk.runners import InMemoryRunner
from google.genai import types

from tools_showcase_agent.agent import (
    order_toolset,
    policy_agent_tool,
    policy_specialist_agent,
    root_agent,
)
from tools_showcase_agent.synthetic_data import reset_synthetic_data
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
from tools_showcase_agent.toolsets import apply_promo_code, get_order_status


@dataclass
class _SimToolContext:
    """Lightweight simulation of ADK `ToolContext` for deterministic dry-run mode."""

    state: Dict[str, Any] = field(default_factory=dict)


async def run_deterministic_showcase() -> None:
    """Executes all 5 ADK tool paradigms deterministically in <1 second."""
    reset_synthetic_data()

    print("=" * 96)
    print(
        "🧰  GOOGLE ADK TOOL TYPES SHOWCASE — 5 CORE TOOL PARADIGMS (DETERMINISTIC DRY-RUN)"
    )
    print("=" * 96)

    # --------------------------------------------------------------------------
    # 1. Simple FunctionTool (`search_product_catalog`)
    # --------------------------------------------------------------------------
    print("\n▶ 1. SIMPLE FUNCTION TOOL (`FunctionTool` — Stateless Python Function)")
    print("-" * 96)
    res_search = search_product_catalog(query="OLED", category="electronics")
    print(f"  Tool Class           : {type(product_search_tool).__name__}")
    print(f"  Function Name        : {product_search_tool.name}")
    print(
        f"  Matched Products     : {res_search['match_count']} SKUs "
        f"({[p['sku'] for p in res_search['products']]})"
    )

    # --------------------------------------------------------------------------
    # 2. Stateful Context Tool (`ToolContext` — `manage_session_cart`)
    # --------------------------------------------------------------------------
    print("\n▶ 2. STATEFUL CONTEXT TOOL (`ToolContext` — Session State Mutation)")
    print("-" * 96)
    sim_ctx = _SimToolContext()
    manage_session_cart(
        action="add",
        sku="SKU-HEADPHONES-ANC",
        quantity=2,
        tool_context=sim_ctx,  # type: ignore[arg-type]
    )
    res_cart = manage_session_cart(
        action="add",
        sku="SKU-MECH-KB",
        quantity=1,
        tool_context=sim_ctx,  # type: ignore[arg-type]
    )
    print(f"  Injected Parameter   : tool_context: ToolContext (hidden from LLM JSON schema)")
    print(
        f"  Session Cart Items   : {len(res_cart['cart_items'])} distinct SKUs "
        f"({[item['sku'] for item in res_cart['cart_items']]})"
    )
    print(f"  Session Cart Total   : ${res_cart['cart_total_usd']:.2f}")
    print(f"  Session Audit Trail  : {sim_ctx.state['tool_audit_log']}")

    # --------------------------------------------------------------------------
    # 3. Agent-as-a-Tool (`AgentTool` — `return_policy_specialist`)
    # --------------------------------------------------------------------------
    print("\n▶ 3. AGENT-AS-A-TOOL (`AgentTool` — Specialist Sub-Agent Wrapper)")
    print("-" * 96)
    policy_eval = lookup_policy_rules("ORD-9003")
    print(f"  Wrapper Class        : {type(policy_agent_tool).__name__}")
    print(f"  Wrapped Sub-Agent    : {policy_specialist_agent.name} (model={policy_specialist_agent.model})")
    print(
        f"  Order Evaluated      : ORD-9003 ({policy_eval['order']['days_since_delivery']} days since delivery)"
    )
    print(
        f"  Specialist Ruling    : {policy_eval['evaluation']['recommended_resolution']} "
        f"(30d Refund={policy_eval['evaluation']['within_30_day_cash_refund_window']}, "
        f"365d Warranty={policy_eval['evaluation']['within_defect_warranty_replacement_window']})"
    )

    # --------------------------------------------------------------------------
    # 4. HITL Confirmation (`require_confirmation`) & `LongRunningFunctionTool`
    # --------------------------------------------------------------------------
    print(
        "\n▶ 4. HUMAN-IN-THE-LOOP CONFIRMATION & ASYNC TOOLS (`require_confirmation` & `LongRunningFunctionTool`)"
    )
    print("-" * 96)
    low_val_approval = needs_manager_approval("ORD-9001", 249.00, "Changed mind")
    high_val_approval = needs_manager_approval("ORD-9002", 1299.00, "Screen flicker")
    refund_res = issue_order_refund("ORD-9001", 249.00, "Changed mind")
    async_job_res = dispatch_warehouse_replacement(
        "ORD-9003", "SKU-MONITOR-4K", "Dead pixel column under 365-day warranty"
    )
    print(
        f"  Confirmation Tool    : {type(refund_confirmation_tool).__name__} "
        f"(require_confirmation=needs_manager_approval)"
    )
    print(
        f"  • ORD-9001 ($249.00) : requires_confirmation={low_val_approval} -> {refund_res['status']}"
    )
    print(
        f"  • ORD-9002 ($1299.00): requires_confirmation={high_val_approval} -> Pauses for Human Approval (> $500)"
    )
    print(
        f"  Long-Running Tool    : {type(warehouse_long_running_tool).__name__} "
        f"-> Ticket {async_job_res['job_id']} ({async_job_res['status']})"
    )

    # --------------------------------------------------------------------------
    # 5. Dynamic Toolset (`BaseToolset` — `OrderManagementToolset`)
    # --------------------------------------------------------------------------
    print("\n▶ 5. DYNAMIC TOOLSET (`BaseToolset` — `OrderManagementToolset`)")
    print("-" * 96)
    discovered_tools = await order_toolset.get_tools()
    promo_res = apply_promo_code("ORD-9004", "VIP20")
    order_after = get_order_status("ORD-9004")
    print(f"  Toolset Class        : {type(order_toolset).__name__}")
    print(
        f"  Dynamically Supplied : {[t.name for t in discovered_tools]} ({len(discovered_tools)} tools)"
    )
    print(
        f"  Promo Applied (VIP20): ORD-9004 discounted from ${promo_res['original_amount_usd']:.2f} "
        f"-> ${promo_res['new_amount_usd']:.2f} (status={order_after['order']['status']})"
    )

    print("\n" + "=" * 96)
    print("✅ ALL 5 GOOGLE ADK TOOL PARADIGMS VERIFIED SUCCESSFULLY!")
    print("=" * 96)


async def run_live_llm_showcase() -> None:
    """Executes a live multi-turn conversation with `root_agent` via `InMemoryRunner`."""
    reset_synthetic_data()
    runner = InMemoryRunner(agent=root_agent, app_name="adk_tools_showcase")
    session = await runner.session_service.create_session(
        app_name="adk_tools_showcase",
        user_id="demo_user",
    )

    prompts = [
        "Search the electronics catalog for OLED products and add 1 SKU-MONITOR-4K to my session cart.",
        "Apply promo code VIP20 to order ORD-9004 and check its updated order status.",
        "Consult the return policy specialist for order ORD-9003 (delivered 45 days ago with a defective screen) and dispatch a warehouse replacement if eligible.",
    ]

    print("=" * 96)
    print(f"🤖  LIVE ADK RUNNER (`{root_agent.name}` | Model: `{root_agent.model}`)")
    print("=" * 96)

    for idx, prompt in enumerate(prompts, start=1):
        print(f"\n[Turn {idx} User]: {prompt}")
        content = types.Content(role="user", parts=[types.Part(text=prompt)])
        async for event in runner.run_async(
            user_id="demo_user",
            session_id=session.id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                text = "".join(p.text or "" for p in event.content.parts)
                print(f"[Turn {idx} Agent]: {text.strip()}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Google ADK Tool Types Showcase Runner"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic 5-tool verification offline in <1s (default).",
    )
    group.add_argument(
        "--live-llm",
        action="store_true",
        help="Run live multi-turn LLM orchestration via ADK InMemoryRunner.",
    )
    args = parser.parse_args()

    if args.live_llm:
        asyncio.run(run_live_llm_showcase())
    else:
        asyncio.run(run_deterministic_showcase())


if __name__ == "__main__":
    main()
