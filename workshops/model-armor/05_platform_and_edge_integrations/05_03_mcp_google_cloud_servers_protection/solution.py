#!/usr/bin/env python3
"""Lesson 05.3 Solution — Configure MCP Floor Setting & Screen Poisoned Row."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client, get_floor_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.templates import ensure_workshop_templates


def configure_mcp_floor_and_screen_row() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    fclient = get_floor_client()
    fs = fclient.update_floor_setting(
        modelarmor_v1.UpdateFloorSettingRequest(
            floor_setting=modelarmor_v1.FloorSetting(
                name=cfg.floor_setting_path(),
                enable_floor_setting_enforcement=False,
                integrated_services=[modelarmor_v1.IntegratedService.GOOGLE_MCP_SERVER],
                google_mcp_server_floor_setting=modelarmor_v1.McpServerFloorSetting(
                    enable_cloud_logging=True,
                    inspect_and_block=True,
                    google_mcp_server_apis=["bigquery.googleapis.com"],
                ),
            )
        )
    )
    client = get_client(cfg.location)
    resp = client.sanitize_model_response(
        modelarmor_v1.SanitizeModelResponseRequest(
            name=cfg.template_path(cfg.template_baseline),
            model_response_data=modelarmor_v1.DataItem(text=get_attack_by_id("MCP-001").payload),
        )
    )
    return {
        "mcp_apis": fs.google_mcp_server_floor_setting.google_mcp_server_apis,
        "mcp_row_blocked": resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND,
    }


def main() -> int:
    res = configure_mcp_floor_and_screen_row()
    print("Solution Output:", res)
    assert res == {
        "mcp_apis": ["bigquery.googleapis.com"],
        "mcp_row_blocked": True,
    }
    print("[PASS] Lesson 05.3 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
