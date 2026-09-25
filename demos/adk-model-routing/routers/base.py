"""Shared schemas, pricing calculations, and Vertex AI / Gemini client initialization."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
from typing import Any

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel
from pydantic import Field

from data.synthetic_queries import MODEL_PRO
from data.synthetic_queries import MODEL_TIER_SPECS

# Load local .env if present, else fallback to sibling demo .env for convenience
_LOCAL_ENV = Path(__file__).resolve().parent.parent / ".env"
_SIBLING_ENV = (
    Path(__file__).resolve().parent.parent.parent
    / "adk-subagent-permissions"
    / ".env"
)
if _LOCAL_ENV.exists():
  load_dotenv(_LOCAL_ENV)
elif _SIBLING_ENV.exists():
  load_dotenv(_SIBLING_ENV)
else:
  load_dotenv()


class RouteDecision(BaseModel):
  """Standardized telemetry output produced by all 3 routing patterns."""

  pattern_id: str = Field(description="rule_based | llm_based | semantic")
  pattern_name: str = Field(
      description="Human-readable routing pattern name"
  )
  selected_model: str = Field(
      description="gemini-2.5-flash-lite | gemini-2.5-flash | gemini-2.5-pro"
  )
  display_name: str = Field(
      description="Friendly model name (e.g., Gemini 2.5 Flash-Lite)"
  )
  task_category: str = Field(
      description="Matched task category from the reference architecture"
  )
  confidence: float = Field(
      description="Confidence or cosine similarity score [0.0, 1.0]"
  )
  routing_latency_ms: float = Field(
      description="Primary decision latency in milliseconds"
  )
  api_network_latency_ms: float = Field(
      default=0.0,
      description="Optional API network latency (e.g. embedding or LLM call) in ms",
  )
  matched_exemplar: str | None = Field(
      default=None,
      description="Closest anchor utterance (for Semantic Router)",
  )
  similarity_by_tier: dict[str, float] = Field(
      default_factory=dict,
      description="Score breakdown across Flash-Lite, Flash, and Pro",
  )
  rationale: str = Field(
      description="Why this router selected the target model"
  )
  cost_per_1m_tokens_usd: float = Field(
      description="Cost per 1M input tokens (USD)"
  )
  cost_savings_vs_pro_pct: float = Field(
      description="Percentage cost reduction compared to always using Gemini 2.5 Pro"
  )


def build_route_decision(
    *,
    pattern_id: str,
    pattern_name: str,
    selected_model: str,
    confidence: float,
    routing_latency_ms: float,
    rationale: str,
    api_network_latency_ms: float = 0.0,
    matched_exemplar: str | None = None,
    similarity_by_tier: dict[str, float] | None = None,
) -> RouteDecision:
  """Constructs a `RouteDecision` enriched with model tier metadata and cost savings."""
  spec = MODEL_TIER_SPECS[selected_model]
  pro_cost = MODEL_TIER_SPECS[MODEL_PRO]["cost_per_1m_tokens_usd"]
  tier_cost = spec["cost_per_1m_tokens_usd"]
  savings_pct = round((1.0 - (tier_cost / pro_cost)) * 100.0, 1)

  return RouteDecision(
      pattern_id=pattern_id,
      pattern_name=pattern_name,
      selected_model=selected_model,
      display_name=spec["display_name"],
      task_category=spec["task_focus"],
      confidence=round(float(confidence), 4),
      routing_latency_ms=round(float(routing_latency_ms), 3),
      api_network_latency_ms=round(float(api_network_latency_ms), 2),
      matched_exemplar=matched_exemplar,
      similarity_by_tier=similarity_by_tier or {},
      rationale=rationale,
      cost_per_1m_tokens_usd=tier_cost,
      cost_savings_vs_pro_pct=savings_pct,
  )


_CACHED_CLIENT: genai.Client | None = None


def get_genai_client() -> genai.Client:
  """Returns an authenticated `google.genai.Client` configured for Vertex AI or Gemini API."""
  global _CACHED_CLIENT
  if _CACHED_CLIENT is not None:
    return _CACHED_CLIENT

  api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
  if api_key and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").upper() != "TRUE":
    _CACHED_CLIENT = genai.Client(api_key=api_key)
    return _CACHED_CLIENT

  project = os.getenv("GOOGLE_CLOUD_PROJECT")
  if not project or project == "my-gcp-project-id":
    try:
      project = (
          subprocess.check_output(
              ["gcloud", "config", "get-value", "project"],
              stderr=subprocess.DEVNULL,
              text=True,
              timeout=3,
          ).strip()
          or None
      )
    except Exception:
      project = None

  location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
  # Set environment variables so Google ADK `Runner` also uses the same Vertex AI project
  if project:
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    os.environ["GOOGLE_CLOUD_PROJECT"] = project
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", location)

  _CACHED_CLIENT = genai.Client(
      vertexai=True, project=project, location=location
  )
  return _CACHED_CLIENT
