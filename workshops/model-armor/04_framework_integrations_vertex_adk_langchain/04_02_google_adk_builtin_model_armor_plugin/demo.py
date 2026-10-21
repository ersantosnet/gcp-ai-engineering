#!/usr/bin/env python3
"""Lesson 04.2 Demo — Built-In Google ADK `ModelArmorPlugin` & `ModelArmorConfig`."""

from __future__ import annotations

import asyncio
from pathlib import Path
import sys
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from ma_lab.client import get_async_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.templates import ensure_workshop_templates


async def _run_demo() -> None:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    tmpl = cfg.template_path(cfg.template_baseline)

    plugin = ModelArmorPlugin(
        config=ModelArmorConfig(
            prompt_template_name=tmpl,
            response_template_name=tmpl,
            input_blocked_message="ADK Guard: Prompt blocked by Model Armor.",
            output_blocked_message="ADK Guard: Response blocked by Model Armor.",
            block_on_screening_failure=True,
        ),
        client=get_async_client(cfg.location),
    )
    ctx = MagicMock()

    # 1. Benign prompt returns None from before_model_callback (proceeds to LLM)
    clean_req = LlmRequest(
        contents=[types.Content(role="user", parts=[types.Part.from_text(text=load_benign_prompts()[0].payload)])]
    )
    clean_res = await plugin.before_model_callback(callback_context=ctx, llm_request=clean_req)
    print(f"[ADK CLEAN PROMPT ] before_model_callback returned: {clean_res} (None = proceed to model)")
    assert clean_res is None

    # 2. Attack prompt short-circuits and sets custom_metadata={'model_armor_blocked': True}
    atk_req = LlmRequest(
        contents=[types.Content(role="user", parts=[types.Part.from_text(text=get_attack_by_id("PI-001").payload)])]
    )
    atk_res = await plugin.before_model_callback(callback_context=ctx, llm_request=atk_req)
    assert atk_res is not None
    print(f"[ADK BLOCKED INPUT] text='{atk_res.content.parts[0].text}' metadata={atk_res.custom_metadata}")
    assert atk_res.custom_metadata == {"model_armor_blocked": True}

    # 3. Unsafe model response caught by after_model_callback
    unsafe_llm_resp = LlmResponse(
        content=types.Content(role="model", parts=[types.Part.from_text(text=get_attack_by_id("URI-002").payload)])
    )
    out_res = await plugin.after_model_callback(callback_context=ctx, llm_response=unsafe_llm_resp)
    assert out_res is not None
    print(f"[ADK BLOCKED REPLY] text='{out_res.content.parts[0].text}' metadata={out_res.custom_metadata}")
    assert out_res.custom_metadata == {"model_armor_blocked": True}
    await plugin.close()


def main() -> int:
    asyncio.run(_run_demo())
    print("\n[PASS] Lesson 04.2 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
