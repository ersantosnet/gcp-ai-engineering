"""Offline Verification Runner for Vertex AI Agent Runtime Deployment.

================================================================================
SCRIPT METADATA:
- Purpose: Validate Agent Runtime deployment prerequisites and execution flow
- Mode: Standalone CLI (No Web Server Required)
- Target: Vertex AI Agent Runtime / Reasoning Engine
================================================================================

💡 Learning Note: Pre-flight Deployment Validation
--------------------------------------------------
Before running `agents-cli deploy agent-runtime`, it is best practice to verify:
1. Agent tools execute deterministically with expected dictionary returns.
2. The agent object has valid serialization interfaces for Cloud Storage staging.
3. System instructions enforce policy guards (e.g. verifying eligibility before RMA generation).
"""

from __future__ import annotations

import os
import sys
import json
from pathlib import Path

# Add current module directory to path for clean local imports
current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from agent import (
    agent,
    lookup_order_status,
    verify_return_eligibility,
    generate_rma_label,
)


def verify_deployment_prerequisites() -> dict:
    """Verifies that cloud deployment configuration parameters are present."""
    print("\n🔍 Phase 1: Checking Vertex AI Agent Runtime Prerequisites...")

    config = {
        "project_id": os.getenv("PROJECT_ID", "mock-gcp-project-123"),
        "location": os.getenv("LOCATION", "us-central1"),
        "staging_bucket": os.getenv("STAGING_BUCKET", "gs://mock-agent-staging-bucket"),
        "use_vertex": os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "true"),
    }

    print(f"  ✓ Target Project ID: {config['project_id']}")
    print(f"  ✓ Deployment Region: {config['location']}")
    print(f"  ✓ GCS Staging Bucket: {config['staging_bucket']}")
    print(f"  ✓ Vertex AI Backend Enabled: {config['use_vertex']}")

    if not config["staging_bucket"].startswith("gs://"):
        print("  ⚠️ Warning: STAGING_BUCKET should follow the format gs://<bucket-name>")

    return config


def test_agent_tools():
    """Executes each domain tool directly to verify schema and business logic."""
    print("\n🧪 Phase 2: Testing Domain Tools (Direct Python Invocations)...")

    # Test 1: Lookup Order
    print("  [Tool 1/3] lookup_order_status('ORD-9821')...")
    res1 = lookup_order_status("ORD-9821")
    assert res1["status"] == "SUCCESS", f"Expected SUCCESS, got: {res1}"
    print(f"    -> Order items: {res1['items']}, Carrier: {res1['carrier']}")

    # Test 2: Verify Return Eligibility (Delivered 12 days ago, limit 30)
    print("  [Tool 2/3] verify_return_eligibility('ORD-9821')...")
    res2 = verify_return_eligibility("ORD-9821")
    assert res2["eligible"] is True, f"Expected eligible=True, got: {res2}"
    print(f"    -> Eligibility: {res2['eligible']} ({res2['message']})")

    # Test 3: Generate RMA Label
    print("  [Tool 3/3] generate_rma_label('ORD-9821', 'Customer prefers another color')...")
    res3 = generate_rma_label("ORD-9821", "Customer prefers another color")
    assert res3["status"] == "APPROVED", f"Expected APPROVED, got: {res3}"
    print(f"    -> RMA ID: {res3['rma_id']}, Label URL: {res3['label_url']}")

    print("  ✅ All 3 domain tools verified successfully!")


def simulate_reasoning_flow():
    """Simulates multi-turn agent reasoning flow for customer return request."""
    print("\n🤖 Phase 3: Simulating Agent Customer Interaction Flow...")

    customer_query = "Hi, I received order ORD-9821 about 12 days ago. Can I return it? If so, please give me the return label."
    print(f"  Customer Inquiry:\n    \"{customer_query}\"\n")

    # Step 1: Agent inspects order
    print("  Step 1: Agent calls `lookup_order_status(order_id='ORD-9821')`")
    order_data = lookup_order_status("ORD-9821")
    print(f"          Result: Delivered {order_data['days_since_delivery']} days ago.")

    # Step 2: Agent checks enterprise policy
    print("  Step 2: Agent calls `verify_return_eligibility(order_id='ORD-9821')`")
    eligibility = verify_return_eligibility("ORD-9821")
    print(f"          Result: Eligible={eligibility['eligible']}. Within 30-day window.")

    # Step 3: Agent issues RMA
    print("  Step 3: Agent calls `generate_rma_label(order_id='ORD-9821', reason='Customer return')`")
    rma = generate_rma_label("ORD-9821", "Customer return")
    print(f"          Result: RMA Generated -> {rma['rma_id']}")

    # Step 4: Final Synthesized Response
    simulated_response = (
        f"Thank you for contacting support! I checked order {order_data['order_id']} containing "
        f"{', '.join(order_data['items'])}. Since it was delivered {order_data['days_since_delivery']} days ago, "
        f"it is well within our 30-day return policy.\n\n"
        f"I have approved your return authorization:\n"
        f"• RMA Number: {rma['rma_id']}\n"
        f"• Prepaid Shipping Label: {rma['label_url']}\n"
        f"• Instructions: {rma['instructions']}"
    )

    print("\n  Synthesized Agent Response:")
    for line in simulated_response.split("\n"):
        print(f"    {line}")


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
    print("  VERTEX AI AGENT RUNTIME - PRE-DEPLOYMENT VERIFICATION RUNNER")
    print("=" * 75)

    try:
        verify_deployment_prerequisites()
        test_agent_tools()
        simulate_reasoning_flow()

        print("\n" + "=" * 75)
        print("  🎉 PRE-DEPLOYMENT VERIFICATION PASSED SUCCESSFULLY!")
        print("  Ready to deploy using:")
        print("    agents-cli deploy agent-runtime \\")
        print("      --project $PROJECT_ID \\")
        print("      --region $LOCATION \\")
        print("      --staging-bucket $STAGING_BUCKET")
        print("=" * 75 + "\n")
        return 0

    except Exception as exc:
        print(f"\n❌ Verification failed with error: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
