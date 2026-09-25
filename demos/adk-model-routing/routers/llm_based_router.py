"""Pattern 2: LLM-Based Router (`routers/llm_based_router.py`).

Reference Slide Characteristics:
  - Speed: 500ms+
  - Quality: High
  - Mechanism: A dedicated router LLM classifies each query into categories.
    Handles ambiguity and multi-intent queries, but adds the latency and cost
    of an extra inference call.
"""

from __future__ import annotations

import json
import os
import time
from typing import Literal

from google.genai import types
from pydantic import BaseModel
from pydantic import Field

from data.synthetic_queries import MODEL_FLASH
from data.synthetic_queries import MODEL_FLASH_LITE
from data.synthetic_queries import MODEL_PRO
from routers.base import RouteDecision
from routers.base import build_route_decision
from routers.base import get_genai_client

ROUTER_CLASSIFIER_MODEL = os.getenv("MODEL_FLASH_LITE", MODEL_FLASH_LITE)

ROUTER_SYSTEM_PROMPT = """You are an expert Model Routing Classifier for Google ADK.
Classify the user's incoming query into the SMALLEST Gemini model tier that can handle it with high quality:

1. `gemini-2.5-flash-lite`:
   - Tasks: Classification, sentiment labeling, entity/JSON extraction, tagging, or direct language translation.
   - IMPORTANT: Even if the text being classified or translated mentions technical words (like 'Python' or 'code'), if the task itself is simple sentiment labeling, extraction, or translation, choose `gemini-2.5-flash-lite`.

2. `gemini-2.5-flash`:
   - Tasks: General conversation, drafting emails/announcements, rewriting prose, brainstorming, or summarizing meeting notes/transcripts/articles.

3. `gemini-2.5-pro`:
   - Tasks: Complex multi-step mathematical/game-theoretic proofs (e.g., Nash equilibrium, Paxos/Raft livelock analysis, CAP theorem), production algorithm/concurrency code generation, root-cause financial variance analysis, or deep systems architecture.
"""


class LLMRouterClassificationSchema(BaseModel):
  selected_model: Literal[
      "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"
  ] = Field(description="Selected target Gemini model ID")
  confidence: float = Field(
      description="Classification confidence between 0.0 and 1.0"
  )
  reasoning: str = Field(
      description="Concise 1-sentence explanation of why this tier fits the query's true cognitive complexity"
  )


class LLMBasedRouter:
  """Implements Pattern 2: Dedicated Router LLM classification call (500ms+ latency, High Quality)."""

  pattern_id = "llm_based"
  pattern_name = "LLM-Based Router (Dedicated Classifier LLM Call)"

  def route(self, query: str) -> RouteDecision:
    t0 = time.perf_counter()
    client = get_genai_client()

    response = client.models.generate_content(
        model=ROUTER_CLASSIFIER_MODEL,
        contents=f"Classify the following incoming user query:\n\n{query}",
        config=types.GenerateContentConfig(
            system_instruction=ROUTER_SYSTEM_PROMPT,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=LLMRouterClassificationSchema,
        ),
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    parsed = json.loads(response.text or "{}")
    selected = parsed.get("selected_model", MODEL_FLASH)
    if selected not in (MODEL_FLASH_LITE, MODEL_FLASH, MODEL_PRO):
      selected = MODEL_FLASH
    conf = float(parsed.get("confidence", 0.94))
    reasoning = parsed.get(
        "reasoning", "Classified by dedicated router LLM inference."
    )

    rem = round((1.0 - conf) / 2.0, 4)
    scores = {
        m: (round(conf, 4) if m == selected else rem)
        for m in (MODEL_FLASH_LITE, MODEL_FLASH, MODEL_PRO)
    }

    return build_route_decision(
        pattern_id=self.pattern_id,
        pattern_name=self.pattern_name,
        selected_model=selected,
        confidence=conf,
        routing_latency_ms=elapsed_ms,
        api_network_latency_ms=elapsed_ms,
        similarity_by_tier=scores,
        rationale=(
            f"[Router LLM `{ROUTER_CLASSIFIER_MODEL}` in {elapsed_ms:.0f}ms]: {reasoning}"
        ),
    )
