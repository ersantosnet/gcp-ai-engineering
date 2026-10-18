"""Enterprise Customer Support Agent for Vertex AI Agent Runtime.

================================================================================
AGENT METADATA:
- Name: Enterprise Support Reasoning Agent
- Deployment Target: Google Cloud Vertex AI Agent Runtime (Reasoning Engine)
- ADK Pattern: State-Preserving Conversational Agent with Enterprise Tools
- Model: gemini-3.8-flash
- CLI Command: agents-cli deploy agent-runtime --project $PROJECT_ID --region $LOCATION
================================================================================

💡 Learning Note: Vertex AI Agent Runtime Architecture
-------------------------------------------------------
Vertex AI Agent Runtime (Reasoning Engine) provides a managed serverless runtime
for Python-based agents. When deployed via `agents-cli deploy agent-runtime`:
1. Dependencies listed in pyproject.toml are packaged into a remote cloud environment.
2. The agent object is serialized and staged in Google Cloud Storage (GCS).
3. The runtime provisions managed endpoints with automatic horizontal autoscaling
   and zero infrastructure overhead.
4. Long-lived session state is backed by Google Cloud managed storage.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from google.genai import types
from google.adk.agents import Agent
from google.adk.tools import ToolContext

# ------------------------------------------------------------------------------
# Configuration & Logging
# ------------------------------------------------------------------------------
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - [%(levelname)s] - %(name)s: %(message)s",
)
logger = logging.getLogger("EnterpriseSupportAgent")

# Mock database simulating cloud-backed enterprise backend
MOCK_ORDERS_DB = {
    "ORD-9821": {
        "customer_id": "CUST-104",
        "status": "DELIVERED",
        "days_ago": 12,
        "items": ["Pixel 9 Pro 256GB Hazel", "Pixel Buds Pro 2"],
        "total_usd": 1228.00,
        "shipping_carrier": "FedEx",
        "tracking_number": "TRK-992817263",
    },
    "ORD-4512": {
        "customer_id": "CUST-208",
        "status": "IN_TRANSIT",
        "days_ago": 2,
        "items": ["Chromecast with Google TV (4K)"],
        "total_usd": 49.99,
        "shipping_carrier": "UPS",
        "tracking_number": "TRK-110293847",
    },
}

# ------------------------------------------------------------------------------
# Enterprise Domain Tools
# ------------------------------------------------------------------------------

def lookup_order_status(order_id: str) -> Dict[str, Any]:
    """Retrieves real-time status and shipping details for a given customer order.

    Args:
        order_id: The unique order identifier (e.g. 'ORD-9821').

    Returns:
        Dictionary containing order status, items, carrier, and tracking number.
    """
    logger.info("Looking up order status for ID: %s", order_id)
    order = MOCK_ORDERS_DB.get(order_id.upper().strip())
    if not order:
        return {
            "status": "NOT_FOUND",
            "message": f"No order found matching identifier {order_id}. Please confirm with the customer.",
        }
    return {
        "status": "SUCCESS",
        "order_id": order_id.upper(),
        "order_status": order["status"],
        "carrier": order["shipping_carrier"],
        "tracking_number": order["tracking_number"],
        "items": order["items"],
        "days_since_delivery": order["days_ago"] if order["status"] == "DELIVERED" else None,
    }


def verify_return_eligibility(order_id: str) -> Dict[str, Any]:
    """Verifies enterprise return policy eligibility for an order.

    Enterprise Policy Rules:
    - Standard electronics have a 30-day return window from delivery date.
    - Orders not yet delivered cannot be returned; they must be canceled instead.

    Args:
        order_id: The unique order identifier to check.

    Returns:
        Dictionary indicating eligibility status, policy explanation, and next steps.
    """
    logger.info("Verifying return eligibility for order: %s", order_id)
    order = MOCK_ORDERS_DB.get(order_id.upper().strip())
    if not order:
        return {"eligible": False, "reason": f"Order {order_id} not found."}

    if order["status"] != "DELIVERED":
        return {
            "eligible": False,
            "reason": f"Order is currently {order['status']}. Only delivered items can be returned.",
            "recommended_action": "Request order cancellation or reroute if in transit.",
        }

    days = order["days_ago"]
    if days <= 30:
        return {
            "eligible": True,
            "days_since_delivery": days,
            "return_window_limit_days": 30,
            "message": f"Order is eligible for return. {30 - days} days remaining in return window.",
        }
    else:
        return {
            "eligible": False,
            "days_since_delivery": days,
            "return_window_limit_days": 30,
            "reason": "Return window expired (standard policy allows up to 30 days post-delivery).",
        }


def generate_rma_label(order_id: str, reason: str) -> Dict[str, Any]:
    """Generates a Return Merchandise Authorization (RMA) tracking number and prepaid shipping label.

    Args:
        order_id: The order identifier being returned.
        reason: Customer's stated return reason (e.g. 'Defective', 'Unwanted').

    Returns:
        Dictionary containing the RMA identifier and instructions.
    """
    logger.info("Generating RMA label for order %s, reason: %s", order_id, reason)
    rma_id = f"RMA-{order_id.replace('ORD-', '')}-EXP"
    return {
        "status": "APPROVED",
        "rma_id": rma_id,
        "order_id": order_id,
        "return_reason": reason,
        "label_url": f"https://storage.googleapis.com/enterprise-returns/labels/{rma_id}.pdf",
        "instructions": (
            "Print the prepaid label and affix it to the original packaging. "
            "Drop off package at any authorized carrier depot within 7 business days."
        ),
    }

# ------------------------------------------------------------------------------
# Agent System Instruction & Definition
# ------------------------------------------------------------------------------

SYSTEM_INSTRUCTION = """You are the Enterprise Support Reasoning Agent, deployed on Google Cloud Vertex AI Agent Runtime.
Your role is to assist enterprise customers with order tracking, return verification, and RMA processing with high accuracy.

Operational Guidelines:
1. Always confirm the order ID before performing lookups or initiating returns.
2. Check order status using `lookup_order_status`.
3. Before generating an RMA return label, you MUST first verify eligibility using `verify_return_eligibility`.
4. Be courteous, clear, and professional. Provide clear tracking numbers and RMA details when generated.
5. If an order is not eligible for return, politely explain why and provide available customer support alternatives.
"""

# 💡 Learning Note: Instantiating for Vertex AI Agent Runtime
# ------------------------------------------------------------
# The Agent instance below is the top-level export recognized by `agents-cli deploy agent-runtime`.
# During deployment, `agents-cli` inspects `agent.py` or the module specified in `.agents-cli-spec.md`.

agent = Agent(
    name="enterprise_support_reasoning_agent",
    model=os.getenv("AGENT_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.8-flash")),
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        lookup_order_status,
        verify_return_eligibility,
        generate_rma_label,
    ],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2,  # Low temperature ensures deterministic policy execution
    ),
)

# Export root agent for ADK discovery
root_agent = agent
