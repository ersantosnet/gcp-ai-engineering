"""Offline Verification Runner for Cloud Run Event-Driven Deployment.

================================================================================
SCRIPT METADATA:
- Purpose: Validate Cloud Run container readiness, event unpacking, and tool logic
- Mode: Standalone CLI (No Live Cloud Run or Web Server Required)
- Target: Google Cloud Run (Containerized Microservice)
================================================================================

💡 Learning Note: Validating Event-Driven Webhooks Offline
---------------------------------------------------------
Cloud Run services responding to Pub/Sub push subscriptions expect a specific
JSON schema with a base64-encoded `message.data` field.
This script tests:
1. Decoding the Pub/Sub envelope offline.
2. Direct execution of inventory and notification tools.
3. End-to-end processing pipeline matching the Cloud Run container handler.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

# Add current module directory to path for clean local imports
current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from agent import (
    agent,
    check_warehouse_stock,
    trigger_restock_order,
    dispatch_ops_notification,
)


def test_domain_tools():
    """Validates individual domain tools with assertions."""
    print("\n🧪 Phase 1: Testing Domain Tools (Direct Python Invocations)...")

    # 1. Stock check on item needing restock (Pixel 9 stock=4, threshold=15)
    print("  [Tool 1/3] check_warehouse_stock('SKU-PIXEL-9')...")
    res1 = check_warehouse_stock("SKU-PIXEL-9")
    assert res1["status"] == "SUCCESS"
    assert res1["needs_restock"] is True, f"Expected needs_restock=True, got: {res1}"
    print(f"    -> Stock: {res1['current_stock']}/{res1['safety_threshold']} (Needs restock: {res1['needs_restock']})")

    # 2. Stock check on item with ample stock
    print("  [Tool 2/3] check_warehouse_stock('SKU-BUDS-PRO')...")
    res2 = check_warehouse_stock("SKU-BUDS-PRO")
    assert res2["needs_restock"] is False
    print(f"    -> Stock: {res2['current_stock']}/{res2['safety_threshold']} (Needs restock: {res2['needs_restock']})")

    # 3. Trigger restock order
    print("  [Tool 3/3] trigger_restock_order('SKU-PIXEL-9', 30, 'SUP-101')...")
    res3 = trigger_restock_order("SKU-PIXEL-9", 30, "SUP-101")
    assert res3["status"] == "CONFIRMED"
    print(f"    -> PO Number: {res3['purchase_order']}, Units: {res3['ordered_units']}")

    print("  ✅ All domain tools verified successfully!")


def simulate_pubsub_event():
    """Simulates receipt and processing of a Cloud Pub/Sub push subscription message."""
    print("\n📨 Phase 2: Simulating Cloud Run Pub/Sub Push Subscription Ingestion...")

    # Step 1: Create sample event payload
    event_payload = {
        "event_type": "LOW_INVENTORY_TRIGGER",
        "sku": "SKU-PIXEL-9",
        "warehouse_id": "WH-CENTRAL-01",
        "detected_at": "2026-09-13T15:05:00Z",
    }
    raw_json = json.dumps(event_payload)
    encoded_data = base64.b64encode(raw_json.encode("utf-8")).decode("utf-8")

    # Step 2: Build official Pub/Sub push envelope
    pubsub_envelope = {
        "message": {
            "data": encoded_data,
            "messageId": "msg-9988221100",
            "publishTime": "2026-09-13T15:05:01Z",
            "attributes": {
                "source": "erp-inventory-monitor",
                "priority": "high",
            },
        },
        "subscription": "projects/my-demo-gcp-project/subscriptions/inventory-alerts-sub",
    }

    print(f"  Received Pub/Sub Envelope:")
    print(f"    Message ID: {pubsub_envelope['message']['messageId']}")
    print(f"    Subscription: {pubsub_envelope['subscription']}")
    print(f"    Encoded Data: {pubsub_envelope['message']['data'][:35]}...")

    # Step 3: Decode and process through event pipeline
    decoded_raw = base64.b64decode(pubsub_envelope["message"]["data"]).decode("utf-8")
    parsed_event = json.loads(decoded_raw)
    print(f"  ✓ Decoded Event Payload: {parsed_event}")

    sku = parsed_event["sku"]
    stock_info = check_warehouse_stock(sku)

    if stock_info["needs_restock"]:
        print(f"  ⚠️ Low stock detected for {stock_info['item_name']} (Remaining: {stock_info['current_stock']})")
        reorder_units = stock_info["safety_threshold"] * 2
        po = trigger_restock_order(sku, reorder_units, stock_info["default_supplier"])
        notif = dispatch_ops_notification(
            channel="#warehouse-ops",
            message=f"CRITICAL: Restock ordered for {stock_info['item_name']}. PO: {po['purchase_order']}",
            urgency="HIGH",
        )
        print(f"  ✓ Purchase Order Issued: {po['purchase_order']} ({po['ordered_units']} units)")
        print(f"  ✓ Alert Sent: {notif['channel']} [{notif['urgency']}] -> \"{notif['message']}\"")

    print("  ✅ Pub/Sub event successfully ingested and executed!")


def verify_cloud_run_configuration():
    """Checks Cloud Run configuration variables."""
    print("\n⚙️ Phase 3: Validating Cloud Run Configuration & Container Blueprint...")

    service_name = os.getenv("SERVICE_NAME", "inventory-event-agent")
    port = os.getenv("PORT", "8080")
    project_id = os.getenv("PROJECT_ID", "my-demo-gcp-project")
    region = os.getenv("LOCATION", "us-central1")

    print(f"  ✓ Cloud Run Service: {service_name}")
    print(f"  ✓ Target Port: {port}")
    print(f"  ✓ Target GCP Project: {project_id}")
    print(f"  ✓ Target GCP Region: {region}")

    dockerfile_path = current_dir / "Dockerfile"
    assert dockerfile_path.exists(), "Dockerfile must exist in module root!"
    print(f"  ✓ Container Dockerfile Verified ({dockerfile_path.name})")


def main():
    import sys as _sys
    from pathlib import Path as _Path
    from agent import root_agent as _root_agent
    _LESSON_DIR = _Path(__file__).resolve().parent
    _SHARED_DIR = _LESSON_DIR.parent.parent.parent / "google-adk-shared"
    if str(_SHARED_DIR) not in _sys.path:
      _sys.path.insert(0, str(_SHARED_DIR))
    from offline_llm import configure_adk_execution as _configure_adk_execution
    _configure_adk_execution(_root_agent, _LESSON_DIR)
    print("=" * 75)
    print("  CLOUD RUN EVENT AGENT - PRE-DEPLOYMENT VERIFICATION RUNNER")
    print("=" * 75)

    try:
        test_domain_tools()
        simulate_pubsub_event()
        verify_cloud_run_configuration()

        print("\n" + "=" * 75)
        print("  🎉 CLOUD RUN VERIFICATION PASSED SUCCESSFULLY!")
        print("  Ready to deploy using:")
        print("    agents-cli deploy cloudrun \\")
        print("      --project $PROJECT_ID \\")
        print("      --region $LOCATION \\")
        print("      --service-name $SERVICE_NAME")
        print("=" * 75 + "\n")
        return 0

    except Exception as exc:
        print(f"\n❌ Verification failed with error: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
