from datetime import datetime, timezone
from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext


def dynamic_instruction_provider(context: ReadonlyContext) -> str:
    """Computes dynamic system instructions on every turn based on runtime context."""
    current_time_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    user_tier = context.state.get("user_tier", "Standard")
    
    return (
        f"You are a helpful customer concierge assistant.\n"
        f"Current system timestamp: {current_time_utc}.\n"
        f"User Service Tier: {user_tier}.\n"
        f"Always greet the user by acknowledging their service tier ({user_tier}) and state the current UTC time."
    )


# In Google ADK, instruction can be a string OR a callable taking ReadonlyContext
root_agent = LlmAgent(
    name="dynamic_instruction_agent",
    model="gemini-2.5-flash",
    description="An agent whose system instructions are dynamically generated at runtime via a Python callable.",
    instruction=dynamic_instruction_provider,
)
