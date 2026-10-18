"""Lesson: Hello World Agent with Declarative Definition.

Demonstrates creating the most minimal, foundational agent in Google ADK using
`LlmAgent` (or `Agent`). This agent defines its identity, model backend, and system
instructions to handle user interactions.

Usage:
  - Interactive UI: `adk web` (discovers `root_agent` automatically)
  - Standalone CLI: `uv run python agent_noweb.py`
"""
import os

from google.adk.agents import LlmAgent  # Note: `from google.adk.agents import Agent` is also an alias

# -----------------------------------------------------------------------------
# Declarative Root Agent Definition
# -----------------------------------------------------------------------------
# ADK conventions require exporting an agent named `root_agent` at module level
# so that development servers (`adk web`) and runners can discover the entry point.
root_agent = LlmAgent(
    # [Required] Unique name for the agent within multi-agent networks and trace logs.
    name="simple_agent",
    # [Required] Gemini model identifier. Common choices:
    #   - 'gemini-3.8-flash': Optimized for low latency, high throughput, and cost efficiency.
    #   - 'gemini-4-argon':   Optimized for complex reasoning, mathematical problem-solving, and coding.
    #   - Custom Gemini(...): Allows configuring client credentials, enterprise endpoints, and speech.
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    # [Recommended] Natural language description. Used by coordinator/router agents
    # in multi-agent systems to determine *when* to delegate tasks to this agent.
    description="A foundational general-purpose assistant that responds to user inquiries.",
    # [Recommended] System instructions defining persona, constraints, style, and tone.
    instruction="You are a helpful, concise, and friendly AI assistant.",
    # -------------------------------------------------------------------------
    # 💡 Learning Note: Other Popular & Useful Parameters to Explore:
    # -------------------------------------------------------------------------
    # generate_content_config=types.GenerateContentConfig(
    #     temperature=0.7,        # 0.0 for strict determinism; 1.0 for creative exploration
    #     top_p=0.95,             # Nucleus sampling threshold
    #     max_output_tokens=1000, # Hard limit on response length
    # ),
    # tools=[],                   # List of Python functions or Toolsets the agent can execute
    # sub_agents=[],              # Child agents this agent can transfer turns to
    # mode="chat",                # 'chat' for open conversational routing, 'task' for strict Pydantic schemas
)