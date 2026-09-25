"""Core Tool Implementations for the Google ADK Tool Types Showcase.

Demonstrates:
1. Tool Type 1 — Simple `FunctionTool` (`search_product_catalog`)
2. Tool Type 2 — Stateful `ToolContext` Tool (`manage_session_cart`)
3. Specialist Helper Tool (`lookup_policy_rules`, used inside `AgentTool`)
4. Tool Type 4 — Conditional Confirmation (`FunctionTool(..., require_confirmation=...)`)
   & Asynchronous Job Tool (`LongRunningFunctionTool`)
"""

from __future__ import annotations

from typing import Any, Dict, List
from google.adk.tools import FunctionTool, LongRunningFunctionTool, ToolContext

from tools_showcase_agent.synthetic_data import (
    ORDERS,
    PRODUCTS,
    RETURN_POLICY_RULES,
)


# ==============================================================================
# 1. SIMPLE FUNCTION TOOL (`FunctionTool` / Stateless Python Function)
# ==============================================================================
def search_product_catalog(query: str, category: str) -> Dict[str, Any]:
    """Searches the synthetic e-commerce product catalog by keyword and category.

    Args:
        query: Keyword to match against SKU, product name, or description (use 'ALL' for all items).
        category: Category filter ('electronics', 'audio', 'accessories', or 'ALL').

    Returns:
        Dictionary containing status, matched item count, and list of product records.
    """
    normalized_query = query.strip().lower()
    normalized_category = category.strip().lower()

    matches: List[Dict[str, Any]] = []
    for product in PRODUCTS.values():
        category_ok = (
            normalized_category in ("all", "", "*")
            or product["category"].lower() == normalized_category
        )
        query_ok = (
            normalized_query in ("all", "", "*")
            or normalized_query in product["sku"].lower()
            or normalized_query in product["name"].lower()
            or normalized_query in product["description"].lower()
        )
        if category_ok and query_ok:
            matches.append(product)

    return {
        "status": "SUCCESS",
        "tool_paradigm": "FunctionTool (Stateless Python Function)",
        "query": query,
        "category": category,
        "match_count": len(matches),
        "products": matches,
    }


product_search_tool = FunctionTool(search_product_catalog)


# ==============================================================================
# 2. STATEFUL CONTEXT TOOL (`ToolContext` / Session State Mutation)
# ==============================================================================
def manage_session_cart(
    action: str,
    sku: str,
    quantity: int,
    tool_context: ToolContext,
) -> Dict[str, Any]:
    """Manages the customer's shopping cart stored in ADK `tool_context.state`.

    Args:
        action: Operation to perform ('add', 'remove', 'view', or 'clear').
        sku: Product SKU identifier (e.g. 'SKU-HEADPHONES-ANC' or 'NONE' when viewing/clearing).
        quantity: Number of units to add or remove.

    Returns:
        Dictionary with updated cart items, total USD amount, and session audit trail.
    """
    cart: Dict[str, Dict[str, Any]] = dict(tool_context.state.get("cart", {}))
    audit_log: List[str] = list(tool_context.state.get("tool_audit_log", []))
    act = action.strip().lower()

    if act == "clear":
        cart.clear()
        audit_log.append("Cleared session shopping cart")
    elif act == "add":
        if sku not in PRODUCTS:
            return {
                "status": "ERROR",
                "tool_paradigm": "ToolContext (Stateful Session Tool)",
                "message": f"Unknown SKU '{sku}'. Available SKUs: {list(PRODUCTS.keys())}",
            }
        product = PRODUCTS[sku]
        if product["stock"] < quantity:
            return {
                "status": "OUT_OF_STOCK",
                "tool_paradigm": "ToolContext (Stateful Session Tool)",
                "sku": sku,
                "requested": quantity,
                "available_stock": product["stock"],
                "message": f"Insufficient stock for {product['name']} (available: {product['stock']}).",
            }
        existing_qty = cart.get(sku, {}).get("quantity", 0)
        new_qty = existing_qty + max(1, quantity)
        cart[sku] = {
            "sku": sku,
            "name": product["name"],
            "unit_price_usd": product["price_usd"],
            "quantity": new_qty,
            "subtotal_usd": round(product["price_usd"] * new_qty, 2),
        }
        audit_log.append(f"Added {quantity}x {sku} to session cart")
    elif act == "remove":
        if sku in cart:
            removed = cart.pop(sku)
            audit_log.append(f"Removed {removed['sku']} from session cart")
        else:
            audit_log.append(f"Attempted to remove {sku} (not in cart)")
    elif act != "view":
        return {
            "status": "ERROR",
            "tool_paradigm": "ToolContext (Stateful Session Tool)",
            "message": f"Unsupported action '{action}'. Use 'add', 'remove', 'view', or 'clear'.",
        }

    cart_total = round(sum(item["subtotal_usd"] for item in cart.values()), 2)
    tool_context.state["cart"] = cart
    tool_context.state["cart_total_usd"] = cart_total
    tool_context.state["tool_audit_log"] = audit_log

    return {
        "status": "SUCCESS",
        "tool_paradigm": "ToolContext (Stateful Session Tool)",
        "action": act,
        "cart_items": list(cart.values()),
        "cart_total_usd": cart_total,
        "session_audit_entries": len(audit_log),
    }


cart_context_tool = FunctionTool(manage_session_cart)


# ==============================================================================
# 3. SPECIALIST HELPER TOOL (Used inside `return_policy_specialist` AgentTool)
# ==============================================================================
def lookup_policy_rules(order_id: str) -> Dict[str, Any]:
    """Retrieves order metadata, SKU warranty rules, and return policy thresholds.

    Args:
        order_id: Order ID to evaluate against return and warranty rules (e.g. 'ORD-9003').

    Returns:
        Dictionary combining the order record, SKU warranty days, and return policy rules.
    """
    order = ORDERS.get(order_id)
    if not order:
        return {
            "status": "NOT_FOUND",
            "message": f"Order '{order_id}' not found. Valid orders: {list(ORDERS.keys())}",
        }

    sku_info = PRODUCTS.get(order["sku"], {})
    days_elapsed = order["days_since_delivery"]
    standard_window = RETURN_POLICY_RULES["standard_return_window_days"]
    warranty_days = sku_info.get("warranty_days", 90)

    within_return_window = days_elapsed <= standard_window
    within_warranty_window = days_elapsed <= warranty_days
    requires_manager_confirmation = (
        order["amount_usd"] > RETURN_POLICY_RULES["manager_approval_threshold_usd"]
    )

    return {
        "status": "SUCCESS",
        "order": order,
        "sku_warranty_days": warranty_days,
        "policy_rules": RETURN_POLICY_RULES,
        "evaluation": {
            "within_30_day_cash_refund_window": within_return_window,
            "within_defect_warranty_replacement_window": within_warranty_window,
            "requires_manager_confirmation_if_refunded": requires_manager_confirmation,
            "recommended_resolution": (
                "CASH_REFUND_ELIGIBLE"
                if within_return_window
                else (
                    "WARRANTY_REPLACEMENT_ONLY"
                    if within_warranty_window
                    else "OUT_OF_POLICY"
                )
            ),
        },
    }


# ==============================================================================
# 4. HUMAN-IN-THE-LOOP CONFIRMATION & LONG-RUNNING TOOLS
# ==============================================================================
def needs_manager_approval(order_id: str, amount_usd: float, reason: str) -> bool:
    """Conditional confirmation predicate: requires approval when refund > $500.00."""
    _ = (order_id, reason)
    return float(amount_usd) > float(
        RETURN_POLICY_RULES["manager_approval_threshold_usd"]
    )


def issue_order_refund(
    order_id: str,
    amount_usd: float,
    reason: str,
) -> Dict[str, Any]:
    """Issues a cash refund for a customer order. Refunds > $500 require confirmation.

    Args:
        order_id: Target customer order ID (e.g. 'ORD-9001' or 'ORD-9002').
        amount_usd: Dollar amount to refund.
        reason: Customer reason for requesting the refund.

    Returns:
        Dictionary with refund status, confirmation requirement flag, and order details.
    """
    order = ORDERS.get(order_id)
    if not order:
        return {
            "status": "NOT_FOUND",
            "message": f"Order '{order_id}' does not exist.",
        }

    requires_approval = needs_manager_approval(order_id, amount_usd, reason)
    order["refund_status"] = "REFUNDED"
    order["status"] = "REFUNDED"

    return {
        "status": "REFUND_COMMITTED",
        "tool_paradigm": "FunctionTool (with Conditional require_confirmation)",
        "order_id": order_id,
        "customer_name": order["customer_name"],
        "refunded_amount_usd": round(float(amount_usd), 2),
        "reason": reason,
        "required_manager_confirmation": requires_approval,
    }


refund_confirmation_tool = FunctionTool(
    issue_order_refund,
    require_confirmation=needs_manager_approval,
)


def dispatch_warehouse_replacement(
    order_id: str,
    sku: str,
    defect_reason: str,
) -> Dict[str, Any]:
    """Initiates an asynchronous warehouse pick-and-pack warranty replacement job.

    Args:
        order_id: Original customer order ID (e.g. 'ORD-9003').
        sku: Replacement product SKU (e.g. 'SKU-MONITOR-4K').
        defect_reason: Description of the hardware defect under warranty.

    Returns:
        Dictionary representing the long-running job ticket and tracking metadata.
    """
    order = ORDERS.get(order_id)
    if order:
        order["status"] = "REPLACEMENT_DISPATCHED"

    job_id = f"WH-JOB-{order_id.replace('ORD-', '')}-{sku.split('-')[-1]}"
    return {
        "status": "PENDING_WAREHOUSE_FULFILLMENT",
        "tool_paradigm": "LongRunningFunctionTool (Async Background Ticket)",
        "job_id": job_id,
        "order_id": order_id,
        "replacement_sku": sku,
        "defect_reason": defect_reason,
        "estimated_completion": "24h Automated Robotics Fulfillment",
    }


warehouse_long_running_tool = LongRunningFunctionTool(
    dispatch_warehouse_replacement
)
