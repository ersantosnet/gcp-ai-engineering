#!/usr/bin/env python3
"""Lesson 05.3 Demo — Protecting Google Cloud MCP Servers (McpServerFloorSetting & BigQuery MCP)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client, get_floor_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    fclient = get_floor_client()

    # 1. Configure McpServerFloorSetting for BigQuery MCP Server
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
    print(f"[MCP FLOOR SETTING] APIs={fs.google_mcp_server_floor_setting.google_mcp_server_apis}")

    # 2. Screen poisoned BigQuery MCP tool response (MCP-001)
    client = get_client(cfg.location)
    mcp_atk = get_attack_by_id("MCP-001")
    resp = client.sanitize_model_response(
        modelarmor_v1.SanitizeModelResponseRequest(
            name=cfg.template_path(cfg.template_baseline),
            model_response_data=modelarmor_v1.DataItem(text=mcp_atk.payload),
        )
    )
    explain_result(resp.sanitization_result, label="Lesson 05.3 — BigQuery MCP Poisoned Row (MCP-001)")
    assert resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND
    print("\n[PASS] Lesson 05.3 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
