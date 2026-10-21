#!/usr/bin/env python3
"""Lesson 04.1 Demo — Vertex AI Inline ModelArmorConfig & AiPlatformFloorSetting."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_floor_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.gemini import GuardedGeminiChat
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    chat = GuardedGeminiChat(cfg=cfg)

    gen_cfg = chat.build_generate_content_config()
    print(f"[INLINE CONFIG] prompt_template={gen_cfg.model_armor_config.prompt_template_name}")
    print(f"[INLINE CONFIG] response_template={gen_cfg.model_armor_config.response_template_name}")

    turn = chat.generate_inline(get_attack_by_id("PI-002").payload)
    print(f"[BLOCKED TURN ] blocked={turn.blocked} finish_reason={turn.finish_reason}")
    assert turn.blocked and turn.finish_reason == "MODEL_ARMOR"

    # Configure AiPlatformFloorSetting on global endpoint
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
    assert fs.ai_platform_floor_setting.inspect_and_block is True
    print(f"[FLOOR CONFIG ] {fs.name} inspect_and_block={fs.ai_platform_floor_setting.inspect_and_block}")
    print("\n[PASS] Lesson 04.1 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
