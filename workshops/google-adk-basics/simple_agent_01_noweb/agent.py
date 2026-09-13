from google.adk.agents import LlmAgent

# Initialize the root agent
root_agent = LlmAgent(
    name="simple_agent_01",
    model="gemini-2.5-flash",
    description="A simple agent demonstrating in-memory session execution.",
    instruction="You are a helpful and concise assistant.",
)
