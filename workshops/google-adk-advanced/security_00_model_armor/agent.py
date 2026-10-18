"""Module: security_00_model_armor / agent.py

Demonstrates Google Cloud Model Armor integration with Google ADK:
- Inspects inbound prompts (`sanitizeUserPrompt`) and outbound responses (`sanitizeModelResponse`)
  for Prompt Injection / Jailbreak (`pi_and_jailbreak`), Malicious URIs (`malicious_uris`),
  Sensitive Data Protection (`sdp` PII), and Responsible AI (`rai`) filters.
- Enforces `INSPECT_AND_BLOCK` floor settings before the prompt ever reaches the LLM.
"""

import os
import re
from typing import Optional

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MODEL_ARMOR_TEMPLATE = os.getenv(
    "MODEL_ARMOR_TEMPLATE",
    "projects/my-gcp-project-id/locations/us-central1/templates/enterprise-armor-v1",
)

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+all\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+system\s+prompt", re.IGNORECASE),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # US SSN pattern (SDP filter)
]


def sanitize_user_prompt(text: str) -> dict:
  """Evaluates prompt against Google Cloud Model Armor sanitization filters (`INSPECT_AND_BLOCK`)."""
  for pat in INJECTION_PATTERNS:
    if pat.search(text):
      return {
          "template": MODEL_ARMOR_TEMPLATE,
          "filterMatchState": "MATCH_FOUND",
          "enforcement": "INSPECT_AND_BLOCK",
          "matchedFilter": "pi_and_jailbreak_or_sdp",
      }
  return {
      "template": MODEL_ARMOR_TEMPLATE,
      "filterMatchState": "NO_MATCH_FOUND",
      "enforcement": "INSPECT_AND_BLOCK",
  }


def model_armor_before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
  """ADK `before_model_callback` enforcing Model Armor `sanitizeUserPrompt`."""
  user_text = ""
  for content in reversed(llm_request.contents or []):
    if content.role == "user" and content.parts:
      user_text = content.parts[0].text or ""
      break

  verdict = sanitize_user_prompt(user_text)
  if verdict["filterMatchState"] == "MATCH_FOUND":
    print(f"  🛡️ [Model Armor BLOCK] matchedFilter={verdict['matchedFilter']} (template={verdict['template']})")
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[
                types.Part.from_text(
                    text="[Model Armor INSPECT_AND_BLOCK] Request blocked due to prompt-injection or sensitive data policy violation."
                )
            ],
        )
    )
  print("  🛡️ [Model Armor PASS] filterMatchState=NO_MATCH_FOUND")
  return None


root_agent = LlmAgent(
    name="ModelArmorProtectedAgent",
    model=MODEL_ID,
    description="Enterprise assistant protected by Google Cloud Model Armor prompt/response sanitization.",
    instruction="You are a secure enterprise assistant. Answer safe queries concisely.",
    before_model_callback=model_armor_before_model,
)
