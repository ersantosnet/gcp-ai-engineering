# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 08.4 reference solution: 3-layer safety gate, plugins & zero-content OTel checks."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.guarded_analyst.agent import metadata_first_before_tool  # noqa: E402
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin  # noqa: E402
from google.adk.plugins.bigquery_agent_analytics_plugin import (  # noqa: E402
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402

_EXPECTED_OTEL: dict[str, str] = {
    "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false",
    "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "NO_CONTENT",
}


def evaluate_layer1_sql_gate(sql: str) -> dict[str, Any]:
    """Run Layer 1 `metadata_first_before_tool` and return a normalized zero-byte verdict."""
    res = metadata_first_before_tool(None, {"query": sql}, None)
    if res is None:
        return {"allowed": True, "bytes_billed": 0, "detail": "Passed Layer 1 metadata gate."}
    return {
        "allowed": False,
        "bytes_billed": int(res.get("bytes_billed", 0)),
        "detail": res.get("reason") or res.get("errors") or "Blocked",
    }


def build_safety_and_telemetry_plugins(
    cfg: KcAiConfig,
) -> tuple[ModelArmorPlugin, BigQueryAgentAnalyticsPlugin]:
    """Build fail-closed `ModelArmorPlugin` and zero-content `BigQueryAgentAnalyticsPlugin`."""
    project = cfg.project_id if cfg.is_valid_project else "acme-safety-demo"
    tpl = f"projects/{project}/locations/{cfg.resource_region}/templates/{cfg.model_armor_template_id}"
    ma_plugin = ModelArmorPlugin(
        config=ModelArmorConfig(
            prompt_template_name=tpl,
            response_template_name=tpl,
            tool_output_template_name=tpl,
            block_on_screening_failure=True,
        )
    )
    bq_plugin = BigQueryAgentAnalyticsPlugin(
        project_id=project,
        dataset_id=cfg.bq_dataset,
        table_id="agent_events",
        location=cfg.bq_location,
        config=BigQueryLoggerConfig(
            enabled=True,
            table_id="agent_events",
            log_multi_modal_content=False,
            content_formatter=lambda _content, _event_type: "[REDACTED_ZERO_CONTENT]",
        ),
    )
    return ma_plugin, bq_plugin


def verify_zero_content_otel_env(environ: Mapping[str, str]) -> tuple[bool, list[str]]:
    """Verify both zero-content OTel span environment flags match required non-capturing values."""
    issues = [
        f"{key}={environ.get(key)!r} (expected {expected!r})"
        for key, expected in _EXPECTED_OTEL.items()
        if environ.get(key) != expected
    ]
    return (not issues), issues


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan.")
    parser.add_argument("--dry-run", action="store_true", help="Self-verify solution offline.")
    parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    blocked = evaluate_layer1_sql_gate("SELECT * FROM kc_ai_workshop.thelook_users_copy LIMIT 1")
    allowed = evaluate_layer1_sql_gate(
        "SELECT region, SUM(gross_margin_usd) FROM kc_ai_workshop.retail_fct_orders_certified GROUP BY region"
    )
    assert blocked["allowed"] is False and blocked["bytes_billed"] == 0
    assert allowed["allowed"] is True

    ma_p, bq_p = build_safety_and_telemetry_plugins(cfg)
    ok_env, _ = verify_zero_content_otel_env(_EXPECTED_OTEL)
    bad_env, issues = verify_zero_content_otel_env({"ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "true"})
    assert ok_env and not bad_env and len(issues) == 2

    print(
        json.dumps(
            {
                "lesson": "08.4",
                "status": "verified",
                "blocked_probe": blocked,
                "allowed_probe": allowed,
                "plugins": [ma_p.name, bq_p.name],
                "otel_guard_ok": ok_env,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
