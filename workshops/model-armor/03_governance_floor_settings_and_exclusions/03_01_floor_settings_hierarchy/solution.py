#!/usr/bin/env python3
"""Lesson 03.1 Solution — Enforce and Verify Project Floor Setting."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import InvalidArgument
from google.cloud import modelarmor_v1
from ma_lab.client import get_client, get_floor_client
from ma_lab.config import get_config


def enforce_and_verify_project_floor_setting() -> Dict[str, object]:
    cfg = get_config()
    floor_client = get_floor_client()
    reg_client = get_client(cfg.location)
    floor_name = cfg.floor_setting_path()

    fs = floor_client.update_floor_setting(
        modelarmor_v1.UpdateFloorSettingRequest(
            floor_setting=modelarmor_v1.FloorSetting(
                name=floor_name,
                enable_floor_setting_enforcement=True,
                filter_config=modelarmor_v1.FilterConfig(
                    pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                        filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.ENABLED,
                        confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                    )
                ),
            )
        )
    )
    weaker_rejected = False
    try:
        reg_client.create_template(
            modelarmor_v1.CreateTemplateRequest(
                parent=cfg.parent_path(),
                template_id="ma-ws-invalid-weak",
                template=modelarmor_v1.Template(
                    filter_config=modelarmor_v1.FilterConfig(
                        pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                            filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.DISABLED
                        )
                    )
                ),
            )
        )
    except InvalidArgument:
        weaker_rejected = True
    finally:
        fs.enable_floor_setting_enforcement = False
        floor_client.update_floor_setting(modelarmor_v1.UpdateFloorSettingRequest(floor_setting=fs))

    return {
        "floor_name": fs.name,
        "weaker_template_rejected": weaker_rejected,
    }


def main() -> int:
    res = enforce_and_verify_project_floor_setting()
    print("Solution Output:", res)
    assert res["weaker_template_rejected"] is True
    print("[PASS] Lesson 03.1 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
