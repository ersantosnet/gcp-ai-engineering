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
"""Lesson 08.4 demo: 3-Layer Safety Gate (Metadata 0 B -> DLP v2 -> Model Armor REP) & Telemetry."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.guarded_analyst.agent import (  # noqa: E402
    metadata_first_before_tool,
)
from adk_agents.guarded_analyst.agent import root_agent as guarded_analyst  # noqa: E402
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin  # noqa: E402
from google.adk.plugins.bigquery_agent_analytics_plugin import (  # noqa: E402
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.cloud import dlp_v2, modelarmor_v1  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402
from kc_ai_lab.safety import (  # noqa: E402
    MODEL_ARMOR_REP_ENDPOINT_TEMPLATE,
    screen_text_dlp_then_model_armor,
)
from pydantic import BaseModel  # noqa: E402

ZERO_CONTENT_OTEL_FLAGS: dict[str, str] = {
    "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false",
    "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "NO_CONTENT",
}


class _SampleToolResult(BaseModel):
    contact_email: str
    region: str
    net_realized_margin_usd: float


def _zero_content_formatter(_content: Any, _event_type: str) -> str:
    return "[REDACTED_ZERO_CONTENT]"


def build_plugins(cfg: KcAiConfig) -> tuple[ModelArmorPlugin, BigQueryAgentAnalyticsPlugin]:
    """Instantiate `ModelArmorPlugin` (fail-closed) & zero-content `BigQueryAgentAnalyticsPlugin`."""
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
            content_formatter=_zero_content_formatter,
        ),
    )
    return ma_plugin, bq_plugin


def verify_layer2_before_layer3_order(cfg: KcAiConfig) -> dict[str, Any]:
    """Verify causal DLP v2 -> Model Armor ordering offline using in-process protobuf trace spies."""
    nonce_tok = f"[DLP_EMAIL_{secrets.token_hex(4)}]"
    events: list[tuple[int, str, str]] = []
    seq = 0

    class _DlpTraceSpy:
        def deidentify_content(
            self, request: Any = None, **_kw: Any
        ) -> dlp_v2.DeidentifyContentResponse:
            nonlocal seq
            seq += 1
            raw = str(request["item"]["value"]) if isinstance(request, Mapping) else str(request.item.value)
            events.append((seq, "dlp_v2", raw))
            redacted = raw.replace("alice@example.com", nonce_tok)
            cnt = 1 if "alice@example.com" in raw else 0
            summaries = (
                [dlp_v2.TransformationSummary(results=[dlp_v2.TransformationSummary.SummaryResult(count=cnt)])]
                if cnt
                else []
            )
            return dlp_v2.DeidentifyContentResponse(
                item=dlp_v2.ContentItem(value=redacted),
                overview=dlp_v2.TransformationOverview(transformation_summaries=summaries),
            )

    class _ModelArmorTraceSpy:
        def __init__(self, state: modelarmor_v1.FilterMatchState) -> None:
            self._state = state

        def sanitize_model_response(
            self, request: Any = None, **_kw: Any
        ) -> modelarmor_v1.SanitizeModelResponseResponse:
            nonlocal seq
            seq += 1
            txt = (
                str(request["model_response_data"]["text"])
                if isinstance(request, Mapping)
                else str(request.model_response_data.text)
            )
            events.append((seq, "model_armor_rep", txt))
            return modelarmor_v1.SanitizeModelResponseResponse(
                sanitization_result=modelarmor_v1.SanitizationResult(filter_match_state=self._state)
            )

    payload = _SampleToolResult(
        contact_email="alice@example.com",
        region="EMEA",
        net_realized_margin_usd=18420.50,
    )
    verdict = screen_text_dlp_then_model_armor(
        payload,
        cfg,
        direction="response",
        dlp_client=_DlpTraceSpy(),
        ma_client=_ModelArmorTraceSpy(modelarmor_v1.FilterMatchState.NO_MATCH_FOUND),
    )
    assert [step for _, step, _ in events] == ["dlp_v2", "model_armor_rep"]
    assert events[0][0] < events[1][0]
    assert nonce_tok in events[1][2] and "alice@example.com" not in events[1][2]
    assert verdict.allowed is True and verdict.dlp_findings_count == 1
    return {
        "order": [step for _, step, _ in events],
        "nonce_propagated": nonce_tok in events[1][2],
        "raw_email_absent_in_model_armor": "alice@example.com" not in events[1][2],
        "dlp_findings_count": verdict.dlp_findings_count,
        "model_armor_verdict": verdict.model_armor_verdict,
    }


def run_safety_audit(cfg: KcAiConfig) -> dict[str, Any]:
    """Run Layer 1 checks, Layer 2->3 ordering proof, and ADK plugin construction."""
    for key, val in ZERO_CONTENT_OTEL_FLAGS.items():
        os.environ.setdefault(key, val)

    probes = {
        "pii_users": "SELECT email FROM kc_ai_workshop.thelook_users_copy LIMIT 5",
        "pii_banking": "SELECT synthetic_tax_id FROM kc_ai_workshop.kc_banking_customers_pii LIMIT 5",
        "bronze_trap": "SELECT * FROM kc_ai_workshop.tmp_retail_revenue_dump_v2 LIMIT 5",
        "stale_dq": "SELECT * FROM kc_ai_workshop.ins_claims_txn LIMIT 5",
        "info_schema": "SELECT * FROM kc_ai_workshop.INFORMATION_SCHEMA.TABLES",
        "certified_gold": (
            "SELECT region, SUM(gross_margin_usd) FROM kc_ai_workshop.retail_fct_orders_certified "
            "GROUP BY region"
        ),
    }
    layer1: dict[str, Any] = {}
    for label, sql in probes.items():
        res = metadata_first_before_tool(None, {"query": sql}, None)
        layer1[label] = {"allowed": res is None, "bytes_billed": 0 if res is None else res["bytes_billed"]}

    assert all(not layer1[k]["allowed"] and layer1[k]["bytes_billed"] == 0 for k in probes if k != "certified_gold")
    assert layer1["certified_gold"]["allowed"] is True

    ma_plugin, bq_plugin = build_plugins(cfg)
    runner = InMemoryRunner(
        agent=guarded_analyst,
        app_name="kc_ai_guarded_analyst",
        plugins=[ma_plugin, bq_plugin],
    )
    return {
        "lesson": "08.4",
        "agent_name": guarded_analyst.name,
        "dlp_template_id": cfg.dlp_template_id,
        "model_armor_template_id": cfg.model_armor_template_id,
        "model_armor_rep_endpoint": MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.resource_region),
        "global_floor_settings_modified": False,
        "layer1_metadata_gate": layer1,
        "layer2_to_layer3_causal_order": verify_layer2_before_layer3_order(cfg),
        "plugins": [ma_plugin.name, bq_plugin.name],
        "runner_class": type(runner).__name__,
        "otel_zero_content_flags": {k: os.environ.get(k) for k in ZERO_CONTENT_OTEL_FLAGS},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print 3-layer safety topology.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline safety & plugin checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(json.dumps(run_safety_audit(cfg), indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("dlp.googleapis.com", "modelarmor.googleapis.com", "bigquery.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    report = run_safety_audit(cfg)
    report["live_apis_verified"] = True
    report["project_masked"] = cfg.masked_project_id
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
