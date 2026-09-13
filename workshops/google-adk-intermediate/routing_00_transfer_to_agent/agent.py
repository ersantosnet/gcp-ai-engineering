"""Lesson: LLM-Driven Dynamic Sub-Agent Routing (transfer_to_agent).

Demonstrates how passing `sub_agents` to an `LlmAgent` automatically equips the
coordinator with `transfer_to_agent`. The model uses each sub-agent's description
to autonomously route user requests to the best specialist.
"""

from google.adk.agents import LlmAgent

# Specialist 1: Billing and Account Specialist
billing_agent = LlmAgent(
    name="BillingSpecialist",
    model="gemini-2.5-flash",
    description="Handles questions regarding payments, invoices, refunds, and subscription plans.",
    instruction=(
        "You are a billing specialist. Assist the user with invoices, payment methods, and charges. "
        "Be professional, clear, and reassuring."
    ),
)

# Specialist 2: Technical Support Specialist
tech_agent = LlmAgent(
    name="TechSupportSpecialist",
    model="gemini-2.5-flash",
    description="Handles technical software issues, bug reports, system errors, and API integration questions.",
    instruction=(
        "You are a technical support engineer. Help the user diagnose errors, fix bugs, and debug API calls. "
        "Provide clear step-by-step troubleshooting instructions."
    ),
)

# Root Coordinator Agent
# Providing `sub_agents` automatically gives this agent the `transfer_to_agent` tool!
root_agent = LlmAgent(
    name="CustomerSupportCoordinator",
    model="gemini-2.5-flash",
    description="Main triage desk that routes customers to the appropriate department.",
    instruction=(
        "You are the front-desk coordinator for customer support. "
        "Greet the user and analyze their request. Route billing questions to BillingSpecialist, "
        "and technical problems to TechSupportSpecialist using transfer_to_agent."
    ),
    sub_agents=[billing_agent, tech_agent],
)
