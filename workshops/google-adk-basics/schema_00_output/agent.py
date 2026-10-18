"""Lesson: Structured JSON Generation with Output Schemas.

Demonstrates using Pydantic models with `output_schema` to force Gemini to produce
guaranteed, schema-validated JSON structures instead of unstructured freeform text.
Also demonstrates `output_key` to automatically store the parsed output in `session.state`.

Usage:
  - Interactive UI: `adk web`
  - Standalone CLI: `uv run python agent_noweb.py`
"""
import os

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Structured Output Schema (Pydantic Contract)
# -----------------------------------------------------------------------------
# Under the hood, ADK translates this Pydantic class into an OpenAPI JSON Schema
# passed to Gemini's `response_schema`, enforcing constrained decoding at sampling time.
class Capital(BaseModel):
    capital: str = Field(
        ...,
        description="The recognized capital city of the requested country.",
    )
    country: str = Field(
        ...,
        description="The standard full country name.",
    )
    confidence_score: float = Field(
        default=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )


# -----------------------------------------------------------------------------
# Declarative Agent Definition
# -----------------------------------------------------------------------------
root_agent = LlmAgent(
    name="capital_lookup_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A geographic assistant providing structured country capital information.",
    instruction=(
        "You are an authoritative geographic assistant. When asked about a country, "
        "identify its capital and return the structured Capital schema."
    ),
    # [output_schema] Guarantees that the response conforms exactly to the Pydantic model:
    output_schema=Capital,
    # [output_key] Automatically writes the resulting Pydantic dictionary into
    # `session.state["found_capital"]`, making it immediately accessible to downstream agents:
    output_key="found_capital",
    # -------------------------------------------------------------------------
    # 💡 Learning Note: Combining Tools and Output Schemas:
    # -------------------------------------------------------------------------
    # - In Gemini 2.5 and earlier, an LLM cannot execute tools AND enforce a structured
    #   output schema in the same single invocation turn.
    # - To combine tools + structured outputs, use the Sub-Agent / Pipeline Pattern:
    #     Agent A (with tools) retrieves raw data -> transfers to Agent B (with output_schema)
    #     to format the structured JSON contract.
)