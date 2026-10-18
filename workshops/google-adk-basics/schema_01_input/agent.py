"""Lesson: Validating Inbound Requests with Input Schemas.

Demonstrates configuring `input_schema` on an agent with a Pydantic model.
This enforces type safety and field validation on incoming user/agent requests
before the model begins generation.

Usage:
  - Interactive UI: `adk web`
  - Standalone CLI: `uv run python agent_noweb.py`
"""
import os

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Inbound Request Contract (Pydantic Schema)
# -----------------------------------------------------------------------------
class Country(BaseModel):
    country: str = Field(
        ...,
        description="The standardized name of the country (e.g., 'France', 'Brazil', 'Japan').",
        min_length=2,
    )
    language_preference: str = Field(
        default="English",
        description="Preferred language for the response name.",
    )


# -----------------------------------------------------------------------------
# Declarative Root Agent Definition
# -----------------------------------------------------------------------------
root_agent = LlmAgent(
    name="capital_input_validated_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that accepts strictly validated country input schemas and reports capitals.",
    instruction=(
        "You are an authoritative geographic assistant. When provided with a validated Country "
        "input schema, extract the country name and state its recognized capital clearly."
    ),
    # [input_schema] Validates the user input or parent agent task payload against the Pydantic schema:
    input_schema=Country,
    # -------------------------------------------------------------------------
    # 💡 Learning Note: Real-World Use Cases for Input Schemas:
    # -------------------------------------------------------------------------
    # 1. API Gateways & Webhooks: Reject malformed payloads immediately before invoking LLMs.
    # 2. Multi-Agent Delegation: Ensure parent coordinators supply required arguments (IDs, keys)
    #    to worker agents.
    # 3. Security & Prompt Injection Mitigation: Strict field typing prevents open-ended prompt injection.
)