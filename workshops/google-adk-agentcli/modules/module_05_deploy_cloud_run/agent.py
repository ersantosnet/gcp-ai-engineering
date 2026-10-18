"""Inventory Event Agent with Cloud Run Pub/Sub Integration.

================================================================================
AGENT METADATA:
- Name: Inventory Event Agent
- Deployment Target: Google Cloud Run (Containerized Microservice)
- ADK Pattern: Event-Driven Agent with Pub/Sub Push Triggers & HTTP Webhooks
- Model: gemini-3.8-flash
- CLI Command: agents-cli deploy cloudrun --project $PROJECT_ID --region $LOCATION
================================================================================

💡 Learning Note: Cloud Run Event-Driven Routing
------------------------------------------------
Google Cloud Run can act as an event sink for Google Cloud Pub/Sub push subscriptions.
When an event occurs (e.g. low stock alert from an ERP system):
1. Pub/Sub pushes a JSON envelope with base64-encoded `message.data` to Cloud Run.
2. The endpoint decodes the message and feeds it into the ADK Agent.
3. The Agent reasons over inventory levels, triggers restock orders if necessary,
   and dispatches operational notifications.
4. Scale-to-Zero ensures zero cost when no events are flowing.
"""

from __future__ import annotations

import base64
import json
import logging
import os
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Request, Response
from google.genai import types
from google.adk.agents import Agent

# ------------------------------------------------------------------------------
# Logging & Service Setup
# ------------------------------------------------------------------------------
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - [%(levelname)s] - %(name)s: %(message)s",
)
logger = logging.getLogger("InventoryEventAgent")

# Mock warehouse database
INVENTORY_DB = {
    "SKU-PIXEL-9": {"name": "Google Pixel 9", "stock": 4, "safety_threshold": 15, "supplier": "SUP-101"},
    "SKU-BUDS-PRO": {"name": "Pixel Buds Pro 2", "stock": 85, "safety_threshold": 20, "supplier": "SUP-102"},
    "SKU-CHROMECAST": {"name": "Chromecast 4K", "stock": 2, "safety_threshold": 10, "supplier": "SUP-103"},
}

# ------------------------------------------------------------------------------
# Domain Tools
# ------------------------------------------------------------------------------

def check_warehouse_stock(sku: str) -> Dict[str, Any]:
    """Inspects warehouse stock levels and checks against configured safety thresholds.

    Args:
        sku: Unique stock keeping unit (e.g. 'SKU-PIXEL-9').

    Returns:
        Dictionary containing stock count, status, and whether restock is required.
    """
    logger.info("Inspecting warehouse stock for SKU: %s", sku)
    item = INVENTORY_DB.get(sku.upper().strip())
    if not item:
        return {"status": "NOT_FOUND", "message": f"SKU {sku} not found in inventory catalog."}

    is_below_threshold = item["stock"] < item["safety_threshold"]
    return {
        "status": "SUCCESS",
        "sku": sku.upper(),
        "item_name": item["name"],
        "current_stock": item["stock"],
        "safety_threshold": item["safety_threshold"],
        "needs_restock": is_below_threshold,
        "default_supplier": item["supplier"],
    }


def trigger_restock_order(sku: str, units: int, supplier_id: str) -> Dict[str, Any]:
    """Issues a Purchase Order (PO) to an approved supplier for low-stock inventory.

    Args:
        sku: The product SKU to order.
        units: Number of units to order.
        supplier_id: Approved supplier ID.

    Returns:
        Dictionary containing Purchase Order confirmation details.
    """
    logger.info("Triggering restock PO for %d units of SKU %s from supplier %s", units, sku, supplier_id)
    po_number = f"PO-{sku.replace('SKU-', '')}-2026"
    return {
        "status": "CONFIRMED",
        "purchase_order": po_number,
        "sku": sku,
        "ordered_units": units,
        "supplier_id": supplier_id,
        "estimated_arrival": "3 business days",
    }


def dispatch_ops_notification(channel: str, message: str, urgency: str) -> Dict[str, Any]:
    """Sends operational alerts to internal engineering/ops notification channels.

    Args:
        channel: Target notification channel ('#warehouse-ops', '#procurement').
        message: Alert summary.
        urgency: Urgency level ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL').

    Returns:
        Dispatch receipt.
    """
    logger.info("Dispatching %s alert to %s: %s", urgency, channel, message)
    return {
        "status": "DISPATCHED",
        "channel": channel,
        "urgency": urgency.upper(),
        "message": message,
        "delivery_timestamp": "2026-09-13T15:00:00Z",
    }

# ------------------------------------------------------------------------------
# Agent System Instruction & Instance
# ------------------------------------------------------------------------------

SYSTEM_INSTRUCTION = """You are the Cloud Run Autonomous Inventory Event Agent.
You process real-time warehouse alerts, inspect inventory thresholds, trigger restock purchase orders, and alert operations.

Operational Protocol:
1. When receiving a stock inquiry or event notification, call `check_warehouse_stock`.
2. If `needs_restock` is True:
   - Calculate recommended reorder quantity (at least 2x safety threshold).
   - Call `trigger_restock_order` with the item's default supplier.
   - Dispatch an alert to `#warehouse-ops` with urgency='HIGH' using `dispatch_ops_notification`.
3. Provide a clear and concise summary of all actions taken.
"""

agent = Agent(
    name="inventory_event_agent",
    model=os.getenv("AGENT_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.8-flash")),
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        check_warehouse_stock,
        trigger_restock_order,
        dispatch_ops_notification,
    ],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
    ),
)

root_agent = agent

# ------------------------------------------------------------------------------
# FastAPI Server for Cloud Run Ingress & Event Routing
# ------------------------------------------------------------------------------

app = FastAPI(
    title="ADK Cloud Run Event Agent",
    description="Containerized ADK Agent with Pub/Sub push trigger endpoint and health check",
    version="1.0.0",
)


@app.get("/healthz")
def healthz():
    """Cloud Run liveness and readiness probe."""
    return {"status": "healthy", "service": "inventory-event-agent"}


@app.post("/apps/{app_name}/trigger/pubsub")
async def handle_pubsub_push(app_name: str, request: Request):
    """Handles Google Cloud Pub/Sub push subscription messages.

    Pub/Sub Push Message Envelope:
    {
        "message": {
            "data": "<base64-encoded string>",
            "attributes": {...},
            "messageId": "..."
        },
        "subscription": "projects/.../subscriptions/..."
    }
    """
    try:
        body = await request.json()
        message_data = body.get("message", {}).get("data")
        if not message_data:
            raise HTTPException(status_code=400, detail="Missing message.data in Pub/Sub envelope")

        # Decode base64 payload
        decoded_bytes = base64.b64decode(message_data)
        event_payload = json.loads(decoded_bytes.decode("utf-8"))
        logger.info("Received Pub/Sub event for app '%s': %s", app_name, event_payload)

        # Extract event trigger query
        sku = event_payload.get("sku", "SKU-PIXEL-9")
        stock_check = check_warehouse_stock(sku)

        actions = []
        if stock_check.get("needs_restock"):
            po = trigger_restock_order(sku, 50, stock_check["default_supplier"])
            notif = dispatch_ops_notification(
                channel="#warehouse-ops",
                message=f"Auto-restocked SKU {sku}. PO: {po['purchase_order']}",
                urgency="HIGH",
            )
            actions.extend([po, notif])

        return {
            "status": "PROCESSED",
            "app": app_name,
            "stock_check": stock_check,
            "actions_taken": actions,
        }

    except Exception as exc:
        logger.error("Error processing Pub/Sub push message: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
