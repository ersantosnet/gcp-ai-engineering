#!/usr/bin/env python3
"""Lesson 04.1 Solution — Verify Vertex AI Inline & Floor Config."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_floor_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.gemini import GuardedGeminiChat
from ma_lab.templates import ensure_workshop_templates


def verify_vertex_inline_and_floor_config() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    chat = GuardedGeminiChat(cfg=cfg)
    turn = chat.generate_inline(get_attack_by_id("PI-002").payload)

    fclient = get_floor_client()
    fs = fclient.update_floor_setting(
        modelarmor_v1.UpdateFloorSettingRequest(
            floor_setting=modelarmor_v1.FloorSetting(
                name=cfg.floor_setting_path(),
                enable_floor_setting_enforcement=False,
                integrated_services=[modelarmor_v1.IntegratedService.AI_PLATFORM],
                ai_platform_floor_setting=modelarmor_v1.AiPlatformFloorSetting(
                    enable_cloud_logging=True,
                    inspect_and_block=True,
                ),
            )
        )
    )
    return {
        "finish_reason": turn.finish_reason,
        "blocked": turn.blocked,
        "ai_platform_inspect_and_block": fs.ai_platform_floor_setting.inspect_and_block,
    }


def main() -> int:
    res = verify_vertex_inline_and_floor_config()
    print("Solution Output:", res)
    assert res["finish_reason"] == "MODEL_ARMOR"
    assert res["blocked"] is True
    assert res["ai_platform_inspect_and_block"] is True
    print("[PASS] Lesson 04.1 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
