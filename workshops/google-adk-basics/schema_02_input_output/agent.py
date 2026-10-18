"""Module: schema_02_input_output / agent.py

Demonstrates combining typed Pydantic contracts for both input validation
(`input_schema`) and output enforcement (`output_schema`), along with automatic
session state persistence (`output_key`).

Concepts Covered:
  - Full-duplex schema contract: Rigid inbound and outbound typed interfaces.
  - Pydantic BaseModel: Type safety, documentation field strings, and schema generation.
  - `output_key`: Writing structured outputs directly into `session.state` for downstream pipelines.
  - Dual-entry execution: Run via `adk web` or offline via `uv run python agent_noweb.py`.

💡 Real-World Use Case:
  In enterprise multi-agent workflows (like ADK 2.0 `Workflow`, or legacy `@deprecated` `SequentialAgent` / `LoopAgent`), an agent
  must safely consume structured parameters produced by an upstream agent and
  emit a clean, validated JSON object that subsequent agents or external systems can consume.
"""
import os

from google.adk.agents import LlmAgent  # LlmAgent is the primary building block for Gemini-powered agents
from pydantic import BaseModel, Field


# =====================================================================
# 1. Inbound Schema Contract (Input Validation)
# =====================================================================
class Country(BaseModel):
  """Defines expected inbound payload structure passed into this agent."""
  country: str = Field(
      ...,
      description=(
          "The name of the country for which to identify the capital city."
          " Examples: 'France', 'Brazil', 'Japan'."
      ),
  )


# =====================================================================
# 2. Outbound Schema Contract (Output Enforcement)
# =====================================================================
class Capital(BaseModel):
  """Defines the rigid JSON output format guaranteed from the LLM."""
  capital: str = Field(
      ...,
      description="The official capital city of the requested country.",
  )


# =====================================================================
# 3. Agent Definition with Dual Schema Enforcement
# =====================================================================
# When both input_schema and output_schema are defined:
# 1. input_schema instructs ADK how to parse and validate user/caller parameters.
# 2. output_schema forces Gemini to produce JSON conforming to Capital schema.
# 3. output_key automatically saves the parsed Capital object into session.state['found_capital'].
root_agent = LlmAgent(
    name="capital_lookup_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A typed agent that receives Country JSON and returns Capital JSON.",
    instruction=(
        "You are a specialized geographical assistant. "
        "Your sole task is to determine the capital city of the given country. "
        "Always conform strictly to the output schema. Do not include extra conversational text."
    ),
    # Inbound validation schema:
    input_schema=Country,
    # Outbound output schema (Gemini response_schema):
    output_schema=Capital,
    # Session state key where the parsed result is stored:
    output_key="found_capital",
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - generate_content_config: Configure generation parameters (e.g. temperature=0.0 for deterministic factual answers).
    # - tools: Note: When output_schema is specified, function calling tools are typically disabled or constrained,
    #   as structured output mode focuses model generation entirely on JSON synthesis.
    # - sub_agents: List child agents if this agent acts as an orchestrator.
)