"""Pattern 1: Rule-Based Router (`routers/rule_based_router.py`).

Reference Slide Characteristics:
  - Speed: < 1ms
  - Quality: Low
  - Mechanism: Hard-coded if/else logic using keywords, regex, or prompt length.
    Fast and predictable, but brittle with nuanced language. Best for simple,
    well-defined task categories.
"""

from __future__ import annotations

import re
import time

from data.synthetic_queries import MODEL_FLASH
from data.synthetic_queries import MODEL_FLASH_LITE
from data.synthetic_queries import MODEL_PRO
from routers.base import RouteDecision
from routers.base import build_route_decision

# Hard-coded regex triggers for Gemini Pro (Complex reasoning, code gen, deep analysis)
_PRO_REGEX = re.compile(
    r"\b(architect|architecture|prove|proof|refactor|algorithm|debug|python|pytorch|"
    r"code|async|ring buffer|lock-free|thread-safe|deadlock)\b",
    re.IGNORECASE,
)

# Hard-coded regex triggers for Gemini Flash-Lite (Classification, extraction, translation)
_LITE_REGEX = re.compile(
    r"\b(translate|translation|extract|classify|classification|sentiment|json|tag|categorize)\b",
    re.IGNORECASE,
)

# Hard-coded regex triggers for Gemini Flash (General conversation, writing, summarisation)
_FLASH_REGEX = re.compile(
    r"\b(summarize|summary|email|draft|write|rewrite|bullet points|blog|welcome)\b",
    re.IGNORECASE,
)


class RuleBasedRouter:
  """Implements Pattern 1: Deterministic keyword, regex, and length-based routing (< 1ms)."""

  pattern_id = "rule_based"
  pattern_name = "Rule-Based Router (Regex + Keyword + Length)"

  def route(self, query: str) -> RouteDecision:
    t0 = time.perf_counter()
    text = query.strip()

    pro_matches = _PRO_REGEX.findall(text)
    lite_matches = _LITE_REGEX.findall(text)
    flash_matches = _FLASH_REGEX.findall(text)

    # 1. Hard-coded priority if/else rules
    if pro_matches:
      selected = MODEL_PRO
      confidence = 0.85
      rationale = (
          f"Matched hard-coded PRO regex keyword(s): {list(dict.fromkeys(m.lower() for m in pro_matches))}. "
          "(Note: Brittle if a simple classification query happens to quote technical words like 'Python' or 'code'!)"
      )
      scores = {MODEL_PRO: 0.85, MODEL_FLASH: 0.10, MODEL_FLASH_LITE: 0.05}
    elif lite_matches:
      selected = MODEL_FLASH_LITE
      confidence = 0.88
      rationale = (
          f"Matched hard-coded FLASH-LITE regex keyword(s): {list(dict.fromkeys(m.lower() for m in lite_matches))}."
      )
      scores = {MODEL_FLASH_LITE: 0.88, MODEL_FLASH: 0.08, MODEL_PRO: 0.04}
    elif flash_matches:
      selected = MODEL_FLASH
      confidence = 0.82
      rationale = (
          f"Matched hard-coded FLASH regex keyword(s): {list(dict.fromkeys(m.lower() for m in flash_matches))}."
      )
      scores = {MODEL_FLASH: 0.82, MODEL_FLASH_LITE: 0.12, MODEL_PRO: 0.06}
    else:
      # 2. Fallback to naive character length heuristic
      char_len = len(text)
      if char_len < 120:
        selected = MODEL_FLASH_LITE
        confidence = 0.52
        rationale = (
            f"No regex keyword matched; fell back to prompt length rule (`len={char_len} < 120 chars`) "
            "-> Routed to Flash-Lite. (Brittle on short but mathematically complex prompts!)"
        )
        scores = {MODEL_FLASH_LITE: 0.52, MODEL_FLASH: 0.30, MODEL_PRO: 0.18}
      elif char_len > 320:
        selected = MODEL_PRO
        confidence = 0.55
        rationale = (
            f"No regex keyword matched; fell back to prompt length rule (`len={char_len} > 320 chars`) -> Routed to Pro."
        )
        scores = {MODEL_PRO: 0.55, MODEL_FLASH: 0.30, MODEL_FLASH_LITE: 0.15}
      else:
        selected = MODEL_FLASH
        confidence = 0.55
        rationale = (
            f"No regex keyword matched; fell back to medium length rule (`len={char_len} chars`) -> Routed to Flash."
        )
        scores = {MODEL_FLASH: 0.55, MODEL_FLASH_LITE: 0.25, MODEL_PRO: 0.20}

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return build_route_decision(
        pattern_id=self.pattern_id,
        pattern_name=self.pattern_name,
        selected_model=selected,
        confidence=confidence,
        routing_latency_ms=max(elapsed_ms, 0.015),
        api_network_latency_ms=0.0,
        similarity_by_tier=scores,
        rationale=rationale,
    )
