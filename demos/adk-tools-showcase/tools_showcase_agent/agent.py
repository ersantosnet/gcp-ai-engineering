"""Google ADK Agent Definitions for the Tool Types Showcase (`tools_showcase_agent`).

Defines:
1. `policy_specialist_agent`: A specialist `LlmAgent` wrapped in `AgentTool`
   (`policy_agent_tool`) that evaluates return windows and hardware warranty
   coverage while returning control to the parent agent.
2. `root_agent` (`ecommerce_concierge_agent`): The primary orchestrator agent
   equipped with all 5 Google ADK tool paradigms:
   - Tool Type 1: Simple `FunctionTool` (`product_search_tool`)
   - Tool Type 2: Stateful `ToolContext` Tool (`cart_context_tool`)
   - Tool Type 3: `AgentTool` (`policy_agent_tool`)
   - Tool Type 4: Confirmation `FunctionTool` (`refund_confirmation_tool`) &
     `LongRunningFunctionTool` (`warehouse_long_running_tool`)
   - Tool Type 5: Dynamic `BaseToolset` (`order_toolset`)
"""

from __future__ import annotations

import os
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.tools import AgentTool

from tools_showcase_agent.tools import (
    cart_context_tool,
    lookup_policy_rules,
    product_search_tool,
    refund_confirmation_tool,
    warehouse_long_running_tool,
)
from tools_showcase_agent.toolsets import OrderManagementToolset

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# ==============================================================================
# 3. SUB-AGENT WRAPPED AS A TOOL (`AgentTool`)
# ==============================================================================
policy_specialist_agent = Agent(
    name="return_policy_specialist",
    model=DEFAULT_MODEL,
    description=(
        "Specialist policy agent that evaluates whether an order qualifies for a "
        "30-day cash refund or a hardware defect warranty replacement."
    ),
    instruction="""You are the E-Commerce Return & Warranty Policy Specialist.
Always call `lookup_policy_rules(order_id)` to inspect the order's delivery age,
amount, and SKU warranty period before providing your policy ruling.
Summarize clearly:
1. Whether the order is within the 30-day cash refund window.
2. Whether a cash refund requires manager confirmation (> $500.00).
3. If past 30 days, whether it qualifies for a free hardware warranty replacement.
""",
    tools=[lookup_policy_rules],
)

policy_agent_tool = AgentTool(agent=policy_specialist_agent)

# ==============================================================================
# 5. DYNAMIC TOOLSET INSTANCE (`BaseToolset`)
# ==============================================================================
order_toolset = OrderManagementToolset(include_promo_tools=True)

# ==============================================================================
# ROOT ORCHESTRATOR AGENT (`ecommerce_concierge_agent`)
# ==============================================================================
root_agent = Agent(
    name="ecommerce_concierge_agent",
    model=DEFAULT_MODEL,
    description=(
        "E-Commerce Order & Support Concierge showcasing Google ADK's 5 core tool "
        "types: FunctionTool, ToolContext, AgentTool, Confirmation/LongRunningFunctionTool, "
        "and BaseToolset."
    ),
    instruction="""You are the E-Commerce Order & Support Concierge Agent.
You have 5 specialized categories of tools at your disposal:
1. `search_product_catalog` (Simple FunctionTool): Search available products by keyword and category.
2. `manage_session_cart` (Stateful ToolContext Tool): Add, remove, view, or clear items in the user's session shopping cart.
3. `return_policy_specialist` (AgentTool): Consult the Return & Warranty Policy Specialist sub-agent for return eligibility questions.
4. `issue_order_refund` (Conditional Confirmation FunctionTool) & `dispatch_warehouse_replacement` (LongRunningFunctionTool): Issue cash refunds (refunds > $500 trigger manager confirmation) or dispatch warehouse warranty replacements.
5. `get_order_status` & `apply_promo_code` (OrderManagementToolset / BaseToolset): Inspect order status and apply promo codes ('SAVE10', 'VIP20') to PROCESSING orders.

Always choose the appropriate tool, report the tool paradigm used, and give clear, concise answers.
""",
    tools=[
        product_search_tool,
        cart_context_tool,
        policy_agent_tool,
        refund_confirmation_tool,
        warehouse_long_running_tool,
        order_toolset,
    ],
)
