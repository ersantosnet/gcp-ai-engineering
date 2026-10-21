#!/usr/bin/env python3
"""Lesson 03.1 Demo — Hierarchical Floor Settings (Org -> Folder -> Project)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import InvalidArgument
from google.cloud import modelarmor_v1
from ma_lab.client import get_client, get_floor_client
from ma_lab.config import get_config


def main() -> int:
    cfg = get_config()
    floor_client = get_floor_client()
    reg_client = get_client(cfg.location)
    floor_name = cfg.floor_setting_path()

    # 1. Update Project FloorSetting on global endpoint
    updated_floor = floor_client.update_floor_setting(
        modelarmor_v1.UpdateFloorSettingRequest(
            floor_setting=modelarmor_v1.FloorSetting(
                name=floor_name,
                enable_floor_setting_enforcement=True,
                integrated_services=[
                    modelarmor_v1.IntegratedService.AI_PLATFORM,
                    modelarmor_v1.IntegratedService.GOOGLE_MCP_SERVER,
                ],
                filter_config=modelarmor_v1.FilterConfig(
                    pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                        filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.ENABLED,
                        confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                    )
                ),
                ai_platform_floor_setting=modelarmor_v1.AiPlatformFloorSetting(
                    enable_cloud_logging=True,
                    inspect_and_block=True,
                ),
            )
        )
    )
    print(f"[FLOOR ENABLED] {updated_floor.name} (services={[s.name for s in updated_floor.integrated_services]})")

    # 2. Attempt to create a weaker template that disables PI/JB
    try:
        reg_client.create_template(
            modelarmor_v1.CreateTemplateRequest(
                parent=cfg.parent_path(),
                template_id="ma-ws-weaker-than-floor",
                template=modelarmor_v1.Template(
                    filter_config=modelarmor_v1.FilterConfig(
                        pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                            filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.DISABLED
                        )
                    )
                ),
            )
        )
        raise AssertionError("Expected weaker template to be rejected by active FloorSetting")
    except InvalidArgument as exc:
        print(f"[VERIFIED GOVERNANCE] Weaker template blocked by FloorSetting:\n  {exc}")

    # Reset floor setting enforcement for subsequent lessons
    updated_floor.enable_floor_setting_enforcement = False
    floor_client.update_floor_setting(modelarmor_v1.UpdateFloorSettingRequest(floor_setting=updated_floor))
    print("\n[PASS] Lesson 03.1 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
