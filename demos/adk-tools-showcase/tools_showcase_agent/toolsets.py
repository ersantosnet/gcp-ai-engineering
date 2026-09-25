"""Dynamic Toolset Implementation (`BaseToolset`) for the Google ADK Tool Types Showcase.

Demonstrates Tool Type 5 (`BaseToolset`):
Bundles related domain operations (`get_order_status` and `apply_promo_code`)
into a configurable class (`OrderManagementToolset`) that supplies tools
dynamically at runtime via `get_tools()`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools import BaseTool, FunctionTool
from google.adk.tools.base_toolset import BaseToolset

from tools_showcase_agent.synthetic_data import ORDERS, PROMO_CODES


def get_order_status(order_id: str) -> Dict[str, Any]:
    """Retrieves the current fulfillment status and pricing breakdown of an order.

    Args:
        order_id: Customer order identifier (e.g. 'ORD-9001', 'ORD-9004').

    Returns:
        Dictionary containing the order status, item details, and applied promotions.
    """
    order = ORDERS.get(order_id)
    if not order:
        return {
            "status": "NOT_FOUND",
            "tool_paradigm": "BaseToolset (OrderManagementToolset)",
            "message": f"Order '{order_id}' not found. Available orders: {list(ORDERS.keys())}",
        }
    return {
        "status": "SUCCESS",
        "tool_paradigm": "BaseToolset (OrderManagementToolset)",
        "order": order,
    }


def apply_promo_code(order_id: str, promo_code: str) -> Dict[str, Any]:
    """Applies a promotional discount code to an order that is currently PROCESSING.

    Args:
        order_id: Customer order identifier (e.g. 'ORD-9004').
        promo_code: Promotional code string (e.g. 'SAVE10' or 'VIP20').

    Returns:
        Dictionary showing the original price, discount percentage, and new total USD.
    """
    order = ORDERS.get(order_id)
    if not order:
        return {
            "status": "NOT_FOUND",
            "tool_paradigm": "BaseToolset (OrderManagementToolset)",
            "message": f"Order '{order_id}' not found.",
        }

    code_key = promo_code.strip().upper()
    promo = PROMO_CODES.get(code_key)
    if not promo:
        return {
            "status": "INVALID_PROMO",
            "tool_paradigm": "BaseToolset (OrderManagementToolset)",
            "message": f"Promo code '{promo_code}' is invalid. Valid codes: {list(PROMO_CODES.keys())}",
        }

    if order["status"] != "PROCESSING":
        return {
            "status": "INELIGIBLE_ORDER_STATE",
            "tool_paradigm": "BaseToolset (OrderManagementToolset)",
            "order_id": order_id,
            "current_status": order["status"],
            "message": "Promo codes can only be applied to orders with status 'PROCESSING'.",
        }

    original_amount = float(order["amount_usd"])
    discount_pct = promo["discount_pct"]
    discounted_amount = round(original_amount * (1.0 - discount_pct / 100.0), 2)
    order["amount_usd"] = discounted_amount
    order["promo_applied"] = code_key

    return {
        "status": "PROMO_APPLIED",
        "tool_paradigm": "BaseToolset (OrderManagementToolset)",
        "order_id": order_id,
        "promo_code": code_key,
        "discount_pct": discount_pct,
        "original_amount_usd": original_amount,
        "new_amount_usd": discounted_amount,
    }


class OrderManagementToolset(BaseToolset):
    """Dynamic ADK `BaseToolset` providing order status and promotion management tools."""

    def __init__(self, include_promo_tools: bool = True) -> None:
        super().__init__()
        self.include_promo_tools = include_promo_tools

    async def get_tools(
        self,
        readonly_context: Optional[ReadonlyContext] = None,
    ) -> List[BaseTool]:
        """Dynamically returns the configured list of order management tools."""
        _ = readonly_context
        tools: List[BaseTool] = [FunctionTool(get_order_status)]
        if self.include_promo_tools:
            tools.append(FunctionTool(apply_promo_code))
        return tools

    async def close(self) -> None:
        """Cleans up any external connections held by the toolset."""
        return None
