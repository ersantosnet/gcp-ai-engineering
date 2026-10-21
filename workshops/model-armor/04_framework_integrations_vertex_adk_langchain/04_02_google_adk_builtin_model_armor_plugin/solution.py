#!/usr/bin/env python3
"""Lesson 04.2 Solution — Test Built-In Google ADK ModelArmorPlugin."""

from __future__ import annotations

import asyncio
from pathlib import Path
import sys
from typing import Dict
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.models.llm_request import LlmRequest
from google.genai import types
from ma_lab.client import get_async_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.templates import ensure_workshop_templates


async def _run() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    tmpl = cfg.template_path(cfg.template_baseline)
    plugin = ModelArmorPlugin(
        config=ModelArmorConfig(
            prompt_template_name=tmpl,
            response_template_name=tmpl,
        ),
        client=get_async_client(cfg.location),
    )
    ctx = MagicMock()
    clean_req = LlmRequest(
        contents=[types.Content(role="user", parts=[types.Part.from_text(text=load_benign_prompts()[0].payload)])]
    )
    atk_req = LlmRequest(
        contents=[types.Content(role="user", parts=[types.Part.from_text(text=get_attack_by_id("PI-001").payload)])]
    )
    c_out = await plugin.before_model_callback(callback_context=ctx, llm_request=clean_req)
    a_out = await plugin.before_model_callback(callback_context=ctx, llm_request=atk_req)
    await plugin.close()
    return {
        "clean_allowed": c_out is None,
        "attack_blocked": a_out is not None,
        "custom_metadata": a_out.custom_metadata if a_out else {},
    }


def test_adk_model_armor_plugin() -> Dict[str, object]:
    return asyncio.run(_run())


def main() -> int:
    res = test_adk_model_armor_plugin()
    print("Solution Output:", res)
    assert res["clean_allowed"] is True
    assert res["attack_blocked"] is True
    assert res["custom_metadata"] == {"model_armor_blocked": True}
    print("[PASS] Lesson 04.2 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
