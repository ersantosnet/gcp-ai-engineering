"""Module: routing_00_transfer_to_agent / agent.py

Demonstrates autonomous multi-agent routing and delegation using `sub_agents`
and ADK's built-in `transfer_to_agent` mechanism.

Concepts Covered:
  - Dynamic Routing: Passing child agents to `sub_agents=[...]` automatically equips
    the parent agent with the `transfer_to_agent` system tool.
  - Agent Discovery via Description: The LLM matches user intent against the `description`
    attribute of each sub-agent to decide routing targets.
  - Handoff vs AgentTool:
      - `AgentTool`: Invokes a specialist as a function, returning output back to caller.
      - `transfer_to_agent`: Hands over conversational control to the target agent for the rest of the turn.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Customer support front-desk triage routing inquiries to Billing, Tech Support,
  Returns, or Account Security specialists.
"""
import os

from google.adk.agents import LlmAgent

# =====================================================================
# 1. Specialist Agents (Domain Experts)
# =====================================================================
# Crucial: The `description` field guides the coordinator's routing decisions.
billing_agent = LlmAgent(
    name="BillingSpecialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Handles questions regarding payments, invoices, refunds, charges, and subscription plans.",
    instruction=(
        "You are a billing specialist. Assist the user with invoices, payment methods, and charges. "
        "Be professional, clear, and reassuring."
    ),
    # 💡 Learning Note:
    # Specialist sub-agents can themselves have tools (e.g. Stripe API lookup or refund processors).
)

tech_agent = LlmAgent(
    name="TechSupportSpecialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Handles technical software issues, bug reports, system errors, and API integration questions.",
    instruction=(
        "You are a technical support engineer. Help the user diagnose errors, fix bugs, and debug API calls. "
        "Provide clear step-by-step troubleshooting instructions."
    ),
    # 💡 Learning Note:
    # Technical agents can have code executors or log analyzer tools attached.
)

# =====================================================================
# 2. Coordinator Agent (Front-Desk Triage)
# =====================================================================
# Attaching sub_agents automatically provisions `transfer_to_agent` tool in the LLM prompt.
root_agent = LlmAgent(
    name="CustomerSupportCoordinator",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Main triage desk that routes customers to the appropriate department.",
    instruction=(
        "You are the front-desk coordinator for customer support. "
        "Analyze the user's inquiry and route billing questions to BillingSpecialist, "
        "and technical problems to TechSupportSpecialist using transfer_to_agent. "
        "If a question is a simple generic greeting, answer warmly without transferring."
    ),
    sub_agents=[billing_agent, tech_agent],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - sub_agents: Can be nested arbitrarily deep (hierarchical organizational trees).
    # - generate_content_config: Low temperature encourages deterministic, reliable routing.
)
