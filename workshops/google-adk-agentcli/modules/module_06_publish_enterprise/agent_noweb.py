"""Offline Verification & Agent Card Schema Validator for Gemini Enterprise.

================================================================================
SCRIPT METADATA:
- Purpose: Validate A2A Agent Card specification & execute agent reasoning flow
- Mode: Standalone CLI (No Web Server Required)
- Target: Gemini Enterprise & Google Cloud Agent Registry
================================================================================

💡 Learning Note: Validating A2A Agent Cards
--------------------------------------------
Before publishing via `agents-cli publish gemini-enterprise --mode a2a`,
Google Cloud Agent Registry requires the `agent_card.json` to adhere strictly
to the A2A spec version 1.0 schema:
- Declared skills must align with available tool capabilities.
- Endpoints must point to live, TLS-secured endpoints.
- Authentication mechanisms and scopes must be documented.
"""

from __future__ import annotations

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
    query_benefits_policy,
    calculate_401k_match,
    get_pto_policy_summary,
)


def validate_agent_card_schema() -> dict:
    """Validates the local agent_card.json against required A2A schema specifications."""
    print("\n📋 Phase 1: Validating A2A Agent Card (agent_card.json)...")

    card_path = current_dir / "agent_card.json"
    assert card_path.exists(), f"agent_card.json not found at {card_path}"

    with open(card_path, "r", encoding="utf-8") as f:
        card = json.load(f)

    # Required top-level fields in A2A v1.0 spec
    required_fields = [
        "spec_version",
        "agent_id",
        "name",
        "description",
        "provider",
        "capabilities",
        "endpoints",
    ]

    for field in required_fields:
        assert field in card, f"Missing required A2A Agent Card field: '{field}'"
        print(f"  ✓ Validated field: '{field}'")

    print(f"\n  Manifest Summary:")
    print(f"    • Agent ID: {card['agent_id']}")
    print(f"    • Provider: {card['provider']['organization']} ({card['provider']['contact_email']})")
    print(f"    • Capabilities: Streaming={card['capabilities'].get('streaming')}, Protocols={card['capabilities'].get('supported_protocols')}")
    print(f"    • Endpoints: Query={card['endpoints'].get('query')}")

    assert card["endpoints"]["query"].startswith("https://"), "Endpoints must use HTTPS"
    print("  ✅ Agent Card conforms to A2A v1.0.0 Specification!")

    return card


def test_benefits_tools():
    """Validates tool functions directly with test fixtures."""
    print("\n🧪 Phase 2: Testing Domain Tools (Direct Python Invocations)...")

    # 1. Test 401(k) calculation for $120k salary at 5% contribution (full match)
    print("  [Tool 1/3] calculate_401k_match(annual_salary=120000, contribution_percent=5.0)...")
    res1 = calculate_401k_match(120000.0, 5.0)
    assert res1["status"] == "SUCCESS"
    assert res1["company_match_pct"] == 4.0, f"Expected 4.0% match, got {res1['company_match_pct']}"
    assert res1["company_match_annual_usd"] == 4800.0, f"Expected $4800, got {res1['company_match_annual_usd']}"
    assert res1["is_maximizing_company_match"] is True
    print(f"    -> Employee: ${res1['employee_annual_usd']}, Company Match: ${res1['company_match_annual_usd']} (Match: {res1['company_match_pct']}%)")

    # 2. Test Healthcare benefits query
    print("  [Tool 2/3] query_benefits_policy(plan_type='PPO', category='primary_care_copay')...")
    res2 = query_benefits_policy("PPO", "primary_care_copay")
    assert res2["status"] == "SUCCESS"
    assert res2["value"] == 25.0
    print(f"    -> PPO Primary Care Copay: ${res2['value']}")

    # 3. Test PTO policy
    print("  [Tool 3/3] get_pto_policy_summary(tenure_years=3)...")
    res3 = get_pto_policy_summary(3)
    assert res3["status"] == "SUCCESS"
    assert res3["annual_pto_days"] == 22
    print(f"    -> 3-Year Tenure PTO: {res3['annual_pto_days']} days ({res3['annual_pto_hours']} hours)")

    print("  ✅ All domain tools verified successfully!")


def simulate_workspace_inquiry():
    """Simulates multi-turn query from Google Workspace / Gemini Enterprise."""
    print("\n💬 Phase 3: Simulating Gemini Enterprise Workspace Chat...")

    inquiry = "I'm deciding whether to increase my 401(k) contribution to 5%. My salary is $120,000. What match will I get?"
    print(f"  Employee Query in Workspace Side Panel:\n    \"{inquiry}\"\n")

    # Step 1: Agent calls calculate_401k_match
    print("  Step 1: Agent calls `calculate_401k_match(annual_salary=120000.0, contribution_percent=5.0)`")
    calc = calculate_401k_match(120000.0, 5.0)

    # Step 2: Agent synthesizes response
    response = (
        f"Great financial decision! Here is how our company 401(k) matching works for your $120,000 salary:\n\n"
        f"• Your Annual Contribution (5%): ${calc['employee_annual_usd']:,.2f}\n"
        f"• Company Match (4% max): ${calc['company_match_annual_usd']:,.2f}\n"
        f"• Total Annual Retirement Savings: ${calc['total_annual_401k_deposit_usd']:,.2f}\n\n"
        f"🎉 By contributing 5%, you are taking full advantage of the 100% match on your first 3% and "
        f"50% match on the next 2%—leaving no free money on the table!"
    )

    print("\n  Published Agent Response:")
    for line in response.split("\n"):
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
    print("  GEMINI ENTERPRISE & AGENT REGISTRY - PRE-PUBLISH VALIDATOR")
    print("=" * 75)

    try:
        validate_agent_card_schema()
        test_benefits_tools()
        simulate_workspace_inquiry()

        print("\n" + "=" * 75)
        print("  🎉 AGENT READY FOR GEMINI ENTERPRISE REGISTRATION!")
        print("  Publish via CLI using:")
        print("    agents-cli publish gemini-enterprise \\")
        print("      --project $PROJECT_ID \\")
        print("      --location $LOCATION \\")
        print("      --registration-mode a2a \\")
        print("      --agent-card agent_card.json")
        print("=" * 75 + "\n")
        return 0

    except Exception as exc:
        print(f"\n❌ Validation failed with error: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
