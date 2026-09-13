from google.adk.agents import LlmAgent
from google.adk.tools import load_artifacts

# load_artifacts equips the agent with dynamic document retrieval.
# The agent inspects available session artifacts and retrieves file contents
# only when necessary to answer user questions, saving prompt tokens.
root_agent = LlmAgent(
    name="artifact_reader_agent",
    model="gemini-2.5-flash",
    description="An agent that inspects and answers questions about session artifacts and uploaded documents.",
    instruction=(
        "You are an analytical assistant with access to session artifacts. "
        "When the user asks questions about documents or files, ALWAYS use the `load_artifacts` "
        "tool to inspect the relevant artifact and base your response on its exact contents."
    ),
    tools=[load_artifacts],
)
