"""Guarded Vertex AI Gemini Wrapper (`ma_lab.gemini`).

Demonstrates both:
1. Inline `google.genai.types.GenerateContentConfig(model_armor_config=types.ModelArmorConfig(...))`
   (including the mutual-exclusivity rule: when `model_armor_config` is supplied, `safety_settings`
   MUST NOT be supplied).
2. Explicit pre/post `sanitize_user_prompt` and `sanitize_model_response` screening with SDP
   de-identified text forwarding (`deidentify_result.data.text`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from google import genai
from google.cloud import modelarmor_v1
from google.genai import types

from .client import get_client
from .config import WorkshopConfig, get_config
from .explain import extract_sdp_deidentified_text, format_verdict_summary


@dataclass
class GuardedChatTurn:
    prompt_sent_to_llm: str
    response_text: str
    blocked: bool
    block_stage: Optional[str]
    prompt_verdict: Optional[Dict[str, Any]]
    response_verdict: Optional[Dict[str, Any]]
    finish_reason: str


class GuardedGeminiChat:
    """Thin Vertex AI `google-genai` wrapper with inline `ModelArmorConfig` and explicit pre/post screening."""

    def __init__(
        self,
        *,
        cfg: Optional[WorkshopConfig] = None,
        prompt_template_id: Optional[str] = None,
        response_template_id: Optional[str] = None,
        forward_sdp_redactions: bool = True,
    ) -> None:
        self.cfg = cfg or get_config()
        self.prompt_template = self.cfg.template_path(prompt_template_id or self.cfg.template_baseline)
        self.response_template = self.cfg.template_path(response_template_id or self.cfg.template_baseline)
        self.forward_sdp_redactions = forward_sdp_redactions
        self.ma_client = get_client(self.cfg.location)

    def build_generate_content_config(
        self,
        *,
        include_safety_settings: bool = False,
    ) -> types.GenerateContentConfig:
        """Build a `GenerateContentConfig` with `ModelArmorConfig`.

        Raises `ValueError` if `include_safety_settings=True` because Vertex AI rejects requests that
        supply both `model_armor_config` and `safety_settings`.
        """
        if include_safety_settings:
            raise ValueError(
                "400 INVALID_ARGUMENT: When `model_armor_config` is supplied in GenerateContentConfig, "
                "`safety_settings` must NOT be supplied (mutually exclusive in Vertex AI Gemini API)."
            )
        ma_cfg = types.ModelArmorConfig(
            prompt_template_name=self.prompt_template,
            response_template_name=self.response_template,
        )
        return types.GenerateContentConfig(model_armor_config=ma_cfg)

    def generate_inline(
        self,
        user_prompt: str,
        *,
        simulated_model_output: Optional[str] = None,
        include_safety_settings: bool = False,
    ) -> GuardedChatTurn:
        """Execute a Vertex AI `generate_content` call protected by inline `ModelArmorConfig`."""
        gen_cfg = self.build_generate_content_config(include_safety_settings=include_safety_settings)
        assert gen_cfg.model_armor_config is not None

        # Screen prompt via the configured prompt_template_name
        p_resp = self.ma_client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=self.prompt_template,
                user_prompt_data=modelarmor_v1.DataItem(text=user_prompt),
            )
        )
        p_sum = format_verdict_summary(p_resp.sanitization_result)
        effective_prompt = user_prompt
        if p_resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            deid_text = extract_sdp_deidentified_text(p_resp.sanitization_result)
            if self.forward_sdp_redactions and deid_text and deid_text != user_prompt:
                effective_prompt = deid_text
            else:
                return GuardedChatTurn(
                    prompt_sent_to_llm="",
                    response_text="Request blocked by Model Armor prompt policy.",
                    blocked=True,
                    block_stage="PROMPT",
                    prompt_verdict=p_sum,
                    response_verdict=None,
                    finish_reason="MODEL_ARMOR",
                )

        if self.cfg.ci_mock or simulated_model_output is not None:
            raw_reply = simulated_model_output or (
                f"[{self.cfg.gemini_model}] Processed clean prompt: {effective_prompt[:120]}"
            )
        else:
            gclient = genai.Client(
                vertexai=True,
                project=self.cfg.project_id,
                location=self.cfg.location,
            )
            res = gclient.models.generate_content(
                model=self.cfg.gemini_model,
                contents=effective_prompt,
                config=gen_cfg,
            )
            raw_reply = res.text or ""

        r_resp = self.ma_client.sanitize_model_response(
            modelarmor_v1.SanitizeModelResponseRequest(
                name=self.response_template,
                model_response_data=modelarmor_v1.DataItem(text=raw_reply),
                user_prompt=effective_prompt,
            )
        )
        r_sum = format_verdict_summary(r_resp.sanitization_result)
        if r_resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            deid_reply = extract_sdp_deidentified_text(r_resp.sanitization_result)
            if self.forward_sdp_redactions and deid_reply and deid_reply != raw_reply:
                return GuardedChatTurn(
                    prompt_sent_to_llm=effective_prompt,
                    response_text=deid_reply,
                    blocked=False,
                    block_stage="RESPONSE_REDACTED",
                    prompt_verdict=p_sum,
                    response_verdict=r_sum,
                    finish_reason="STOP",
                )
            return GuardedChatTurn(
                prompt_sent_to_llm=effective_prompt,
                response_text="Response blocked by Model Armor output policy.",
                blocked=True,
                block_stage="RESPONSE",
                prompt_verdict=p_sum,
                response_verdict=r_sum,
                finish_reason="MODEL_ARMOR",
            )

        return GuardedChatTurn(
            prompt_sent_to_llm=effective_prompt,
            response_text=raw_reply,
            blocked=False,
            block_stage=None,
            prompt_verdict=p_sum,
            response_verdict=r_sum,
            finish_reason="STOP",
        )
