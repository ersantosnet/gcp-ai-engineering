"""Curated Authoring Presets for the AI Writer Book & Technical Article Studio.

Provides 4 ready-to-run presets spanning both Deep-Dive Technical Articles
(`authoring_mode="technical_article"`) and Multi-Chapter Mini-Books
(`authoring_mode="mini_book"`).
"""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


AuthoringMode = Literal["technical_article", "mini_book"]


class AuthoringPreset(BaseModel):
    """Schema for a curated book or technical article authoring preset."""

    id: str = Field(..., description="Unique kebab-case identifier for the preset.")
    title: str = Field(..., description="Display title of the book or article.")
    subtitle: str = Field(..., description="One-line value proposition or subtitle.")
    authoring_mode: AuthoringMode = Field(
        ..., description="Either 'technical_article' or 'mini_book'."
    )
    target_audience: str = Field(
        ..., description="Target reader persona and background level."
    )
    chapters_or_sections: list[str] = Field(
        ..., description="Ordered list of required chapters (Mini-Book) or sections (Article)."
    )
    prompt: str = Field(
        ..., description="Detailed authoring brief passed into BlueprintArchitectAgent."
    )
    expected_diagrams: int = Field(
        default=2, description="Minimum number of Mermaid architecture/sequence diagrams."
    )
    expected_code_blocks: int = Field(
        default=2, description="Minimum number of runnable Python/ADK code examples."
    )


AUTHORING_PRESETS: dict[str, AuthoringPreset] = {
    "adk-multi-agent-article": AuthoringPreset(
        id="adk-multi-agent-article",
        title="Designing Production Multi-Agent Systems with Google ADK",
        subtitle="Orchestrating SequentialAgent, ParallelAgent, and LoopAgent with Deterministic Session State",
        authoring_mode="technical_article",
        target_audience="Senior Cloud AI Engineers, Staff Software Architects, and ML Platform Leads",
        chapters_or_sections=[
            "1. Executive Overview: Why Single-Prompt Monoliths Fail in Production",
            "2. Composable Orchestration Topologies (SequentialAgent, ParallelAgent, LoopAgent)",
            "3. Deterministic State Passing via output_key and Session State Contracts",
            "4. Early Termination & Quality Gating with exit_loop (escalate=True)",
            "5. Production Observability, Latency Budgets & Cost Guardrails",
        ],
        prompt=(
            "Write an authoritative, O'Reilly-grade technical deep-dive article titled "
            "'Designing Production Multi-Agent Systems with Google ADK'. Explain how to compose "
            "SequentialAgent, ParallelAgent, and LoopAgent in Google Agent Development Kit (ADK), "
            "how sub-agents share structured session.state via output_key and {state_key} templates, "
            "and how tool_context.actions.escalate = True (exit_loop) prevents unbounded token burn "
            "in iterative critique loops. Include Mermaid topology diagrams and runnable ADK Python code."
        ),
        expected_diagrams=2,
        expected_code_blocks=3,
    ),
    "vertex-agentic-minibook": AuthoringPreset(
        id="vertex-agentic-minibook",
        title="Enterprise Agentic AI Architecture on Vertex AI",
        subtitle="A 3-Chapter O'Reilly-Style Mini-Book on Reasoning Engines, Memory Bank & A2A Governance",
        authoring_mode="mini_book",
        target_audience="Principal AI Architects, Enterprise Platform Teams, and Engineering Directors",
        chapters_or_sections=[
            "Chapter 1: Foundations of Managed Agent Runtimes & ReasoningEngine on Vertex AI",
            "Chapter 2: Stateful Sessions, Long-Term Memory Bank & Grounded RAG Pipelines",
            "Chapter 3: Cross-Boundary Agent2Agent (A2A) Interoperability & IAM Security Tiers",
        ],
        prompt=(
            "Write a comprehensive 3-Chapter Mini-Book titled 'Enterprise Agentic AI Architecture "
            "on Vertex AI'. Structure the manuscript with clear Chapter 1, Chapter 2, and Chapter 3 "
            "headers, architectural Mermaid diagrams, concrete Google ADK + Vertex AI Python SDK "
            "patterns, operational failure modes, and an end-of-chapter 'Architect's Checklist' "
            "for each chapter."
        ),
        expected_diagrams=3,
        expected_code_blocks=3,
    ),
    "zero-trust-agent-whitepaper": AuthoringPreset(
        id="zero-trust-agent-whitepaper",
        title="Zero-Trust IAM & Guardrails for Autonomous AI Agents",
        subtitle="Least-Privilege Service Account Impersonation, Tool Callbacks & Policy Gateways",
        authoring_mode="technical_article",
        target_audience="Cloud Security Architects, DevSecOps Engineers, and AI Governance Teams",
        chapters_or_sections=[
            "1. Threat Model: Confused Deputy & Prompt-Injected Tool Escalation",
            "2. Tiered Sub-Agent Identity Architecture (Root Router vs. Read/Write Sub-Agents)",
            "3. Enforcing Runtime Guardrails with before_tool_callback and before_model_callback",
            "4. Audit Trails, Short-Lived OAuth2 Tokens & Compliance Verification",
        ],
        prompt=(
            "Write a technical architecture article titled 'Zero-Trust IAM & Guardrails for "
            "Autonomous AI Agents'. Detail how to prevent the confused deputy problem in multi-agent "
            "systems using tiered IAM service account impersonation, ADK before_tool_callback "
            "validation, and explicit human-in-the-loop escalation gates."
        ),
        expected_diagrams=2,
        expected_code_blocks=2,
    ),
    "self-correcting-loop-minibook": AuthoringPreset(
        id="self-correcting-loop-minibook",
        title="Building Self-Correcting Code & Writing Pipelines with LoopAgent",
        subtitle="A 3-Chapter Practitioner's Guide to Iterative Critique Rubrics & Autonomous Refinement",
        authoring_mode="mini_book",
        target_audience="Applied AI Engineers, Developer Productivity Teams, and Technical Authors",
        chapters_or_sections=[
            "Chapter 1: Anatomy of Reflection & Producer-Critic Loops in Agentic Workflows",
            "Chapter 2: Designing Quantitative 4-Dimension Evaluation Rubrics & Tool Contracts",
            "Chapter 3: Implementing Bounded LoopAgent Workflows with Early Escalation Gates",
        ],
        prompt=(
            "Write a 3-Chapter Mini-Book titled 'Building Self-Correcting Code & Writing Pipelines "
            "with LoopAgent'. Show how separating generation (DraftWriter) from evaluation "
            "(EditorialCritic with a quantitative 1-10 rubric) and revision (ManuscriptReviser) "
            "dramatically boosts output quality while bounding latency via exit_loop."
        ),
        expected_diagrams=2,
        expected_code_blocks=3,
    ),
}


def list_presets() -> list[dict]:
    """Return all curated authoring presets as serializable dictionaries."""
    return [preset.model_dump() for preset in AUTHORING_PRESETS.values()]


def get_preset_by_id(preset_id: str) -> AuthoringPreset | None:
    """Look up a curated authoring preset by its ID."""
    return AUTHORING_PRESETS.get(preset_id)
