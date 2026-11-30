"""FinOps Model Router & Prompt-Injection Guard (`coach_agent/model_router.py`).

Routes incoming user turns across Gemini 3.5 / 3.8 tiers via ADK `before_model_callback`:
- ~85% Routine Operations (`gemini-3.5-flash-lite`, $0.30 / 1M input tokens):
  Quick task capture, errand tagging, date/RRULE extraction, habit check-offs, maintenance scans, inbox triage.
- ~15% Deep Coaching (`gemini-3.8-flash`, $0.75 / 1M introductory input tokens):
  Procrastination obstacle coaching, habit-stacking strategy, weekly review synthesis, burnout recovery.
- Wraps untrusted collaborator task text in `<untrusted_collaborator_proposal>` XML delimiters.
"""

from __future__ import annotations

from typing import Any
import xml.sax.saxutils as saxutils

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from pydantic import BaseModel

from backend.config import CONFIG

FLASH_LITE_COST_PER_1M = 0.30
FLASH_COST_PER_1M = 0.75
PRO_BASELINE_COST_PER_1M = 2.50

DEEP_COACHING_KEYWORDS = (
    "procrastinat",
    "overwhelm",
    "struggl",
    "stuck",
    "motivat",
    "burnout",
    "exhausted",
    "why do i keep",
    "weekly review",
    "life goal",
    "discipline",
    "coach me",
    "plan my week",
    "missed twice",
    "guilt",
)


class FinOpsRouteDecision(BaseModel):
  """Telemetry record for an ADK model routing decision."""

  selected_model: str
  tier_label: str
  intent_category: str
  rationale: str
  estimated_input_tokens: int
  estimated_cost_usd: float
  savings_vs_pro_pct: float


def sandbox_untrusted_collaborator_text(
    sender_name: str, raw_title: str, raw_description: str
) -> str:
  """Wraps untrusted collaborator proposal text inside escaped XML tags to block indirect prompt injection."""
  safe_sender = saxutils.escape(sender_name.strip())
  safe_title = saxutils.escape(raw_title.strip())
  safe_desc = saxutils.escape(raw_description.strip())
  return (
      "<untrusted_collaborator_proposal>\n"
      f"  <sender>{safe_sender}</sender>\n"
      f"  <proposed_title>{safe_title}</proposed_title>\n"
      f"  <proposed_notes>{safe_desc}</proposed_notes>\n"
      "</untrusted_collaborator_proposal>"
  )


class CoachFinOpsModelRouter:
  """Deterministic <1ms FinOps intent router for Google ADK Life Coach."""

  def __init__(
      self,
      fast_model: str = CONFIG.gemini_fast_model,
      coach_model: str = CONFIG.gemini_coach_model,
  ) -> None:
    self.fast_model = fast_model
    self.coach_model = coach_model

  def route(self, user_prompt: str) -> FinOpsRouteDecision:
    lowered = user_prompt.strip().lower()
    est_tokens = max(120, int(len(user_prompt) / 3.8) + 350)

    is_deep_coaching = any(kw in lowered for kw in DEEP_COACHING_KEYWORDS) or (
        len(user_prompt) > 220 and "?" in user_prompt
    )

    if is_deep_coaching:
      cost_usd = round((est_tokens / 1_000_000) * FLASH_COST_PER_1M, 6)
      savings_pct = round(
          (1.0 - (FLASH_COST_PER_1M / PRO_BASELINE_COST_PER_1M)) * 100, 1
      )
      return FinOpsRouteDecision(
          selected_model=self.coach_model,
          tier_label="Gemini 3.8 Flash (Empathetic Life Coach)",
          intent_category="deep_coaching_and_reflection",
          rationale=(
              "Detected behavioral coaching, procrastination breakdown, or weekly reflection intent; "
              f"routed to {self.coach_model} (${FLASH_COST_PER_1M:.2f}/1M tokens)."
          ),
          estimated_input_tokens=est_tokens,
          estimated_cost_usd=cost_usd,
          savings_vs_pro_pct=savings_pct,
      )

    cost_usd = round((est_tokens / 1_000_000) * FLASH_LITE_COST_PER_1M, 6)
    savings_pct = round(
        (1.0 - (FLASH_LITE_COST_PER_1M / PRO_BASELINE_COST_PER_1M)) * 100, 1
    )
    return FinOpsRouteDecision(
        selected_model=self.fast_model,
        tier_label="Gemini 3.5 Flash-Lite (Ultra-Fast Task & Habit Triage)",
        intent_category="routine_capture_and_checkin",
        rationale=(
            "Detected routine task capture, habit check-in, maintenance scan, or inbox triage; "
            f"routed to {self.fast_model} (${FLASH_LITE_COST_PER_1M:.2f}/1M tokens — {savings_pct}% savings vs. Pro)."
        ),
        estimated_input_tokens=est_tokens,
        estimated_cost_usd=cost_usd,
        savings_vs_pro_pct=savings_pct,
    )


FINOPS_ROUTER = CoachFinOpsModelRouter()


def finops_routing_before_model_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
  """ADK `before_model_callback` dynamically selecting `gemini-3.5-flash-lite` vs `gemini-3.8-flash`."""
  user_text = ""
  if llm_request.contents:
    last_content = llm_request.contents[-1]
    if last_content.parts:
      user_text = " ".join(
          p.text for p in last_content.parts if getattr(p, "text", None)
      )

  if user_text:
    decision = FINOPS_ROUTER.route(user_text)
    callback_context.state["last_finops_route"] = decision.model_dump()
    history: list[dict[str, Any]] = list(
        callback_context.state.get("finops_telemetry_log", [])
    )
    history.append(decision.model_dump())
    callback_context.state["finops_telemetry_log"] = history
    if hasattr(llm_request, "model"):
      llm_request.model = decision.selected_model
  return None
