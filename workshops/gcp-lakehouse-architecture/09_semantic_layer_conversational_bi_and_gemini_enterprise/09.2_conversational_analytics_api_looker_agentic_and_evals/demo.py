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
"""Lesson 09.2 [LIVE-CORE, Break-It #15a]: Conversational Analytics REST, Looker Agentic & Evals."""

from __future__ import annotations

import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import build_conversational_analytics_headers  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    LakehouseConfig,
    resolve_model_location,
)
from lakehouse_lab.sql_guard import (  # noqa: E402
    detect_cross_location_join,
    validate_sql_guardrails,
)
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
CONVERSATIONAL_API_BASE = "https://geminidataanalytics.googleapis.com/v1beta"
MAX_EXPLORES_PER_AGENT = 5
VALID_TRIGGER_INTERVALS: frozenset[str] = frozenset(
    {"15m", "30m", "hourly", "daily", "weekly", "monthly"}
)
VALID_TRIGGER_CHANNELS: frozenset[str] = frozenset({"email", "slack", "looker_mobile_firebase"})
VALID_SCHEDULED_CHANNELS: frozenset[str] = frozenset({"email", "slack"})

_JOIN_ON_RE = re.compile(
    r"\bON\s+[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"
    r"[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)",
    re.IGNORECASE,
)


class SemanticHallucinationError(ValueError):
    """Raised when generated Conversational SQL violates the Context Set semantic contract."""


@dataclass(frozen=True, slots=True)
class SemanticContract:
    """Certified metric contract guarding Conversational SQL against silent drift."""

    metric_name: str
    required_join_column: str
    forbidden_join_columns: tuple[str, ...] = ("region", "channel", "status")
    required_sql_tokens: tuple[str, ...] = ("COMPLETED", "refund_usd")


def build_conversational_chat_request(
    cfg: LakehouseConfig,
    question: str,
    *,
    include_iceberg_pcnt: bool = True,
    include_cross_cloud_ref: bool = True,
    model_id: str = DEFAULT_GEMINI_MODEL,
) -> dict[str, Any]:
    """Build a wire-valid `AuthorizedSession` REST payload for `geminidataanalytics.googleapis.com`."""
    endpoint_loc = resolve_model_location(model_id, default_region=cfg.region)
    # Keep `body...tableReferences` strictly limited to proto3 BigQueryTableReference fields
    # (`projectId`, `datasetId`, `tableId`); store display/catalog annotations at top level.
    table_refs: list[dict[str, str]] = [
        {
            "projectId": cfg.project_id,
            "datasetId": cfg.bq_dataset,
            "tableId": "sem_orders_metrics_v",
        }
    ]
    table_surfaces: list[dict[str, str]] = [
        {
            "table": f"{cfg.project_id}.{cfg.bq_dataset}.sem_orders_metrics_v",
            "surface": "bigquery_native",
        }
    ]
    if include_iceberg_pcnt:
        table_refs.append(
            {
                "projectId": cfg.project_id,
                "datasetId": cfg.iceberg_namespace,
                "tableId": "gold_orders",
            }
        )
        table_surfaces.append(
            {
                "table": (
                    f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.gold_orders"
                ),
                "catalogId": cfg.lakehouse_catalog,
                "surface": "lakehouse_iceberg_rest_pcnt",
            }
        )
    if include_cross_cloud_ref:
        table_refs.append(
            {
                "projectId": cfg.project_id,
                "datasetId": "borderless_federated_catalog",
                "tableId": "partner_returns",
            }
        )
        table_surfaces.append(
            {
                "table": f"{cfg.project_id}.borderless_federated_catalog.partner_returns",
                "surface": "borderless_cross_cloud",
            }
        )

    context_set_uri = (
        f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
        "/entryGroups/retail-revenue-context"
    )
    return {
        "method": "POST",
        "url": f"{CONVERSATIONAL_API_BASE}/projects/{cfg.project_id}/locations/{endpoint_loc}:chat",
        "headers": build_conversational_analytics_headers(cfg.project_id),
        "model": model_id,
        "judge_model": DEFAULT_GEMINI_PRO_MODEL,
        "context_set_uri": context_set_uri,
        "table_surfaces": table_surfaces,
        "body": {
            "messages": [{"userMessage": {"text": question}}],
            "inlineContext": {
                "systemInstruction": (
                    "Compute net_revenue_usd as SUM(total_usd - COALESCE(refund_usd, 0)) "
                    "restricted to status = 'COMPLETED'. Join orders to customers strictly on "
                    "customer_id, never on region. Never mix US public datasets with us-central1."
                ),
                "datasourceReferences": {"bq": {"tableReferences": table_refs}},
            },
        },
    }


def invoke_conversational_analytics_rest(
    cfg: LakehouseConfig,
    question: str,
    *,
    session: Any | None = None,
    timeout_sec: float = 30.0,
) -> dict[str, Any]:
    """Send a Conversational Analytics chat turn via `AuthorizedSession` (no GAPIC required)."""
    req = build_conversational_chat_request(cfg, question)
    if session is None:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        http: Any = AuthorizedSession(creds)
    else:
        http = session
    resp = http.post(req["url"], headers=req["headers"], json=req["body"], timeout=timeout_sec)
    resp.raise_for_status()
    payload = resp.json()
    if isinstance(payload, list):
        return {"messages": payload}
    return dict(payload)


def build_looker_agentic_specs() -> dict[str, Any]:
    """Define Looker Explore/Dashboard Data Agents and Triggered/Scheduled Agentic Workflows."""
    return {
        "explore_data_agent": {
            "name": "retail_revenue_explore_agent",
            "explores": ["orders_semantic", "customers_tier", "shipments_geo"],
            "max_explores_allowed": MAX_EXPLORES_PER_AGENT,
            "lookml_metadata_inspected": [
                "name",
                "label",
                "description",
                "type",
                "dimension_group",
                "synonyms",
            ],
            "ignores_hidden_fields": True,
            "filter_sample_limit": 100,
            "verified_queries_enabled": True,
            "publish_to_gemini_enterprise": True,
            "advanced_analytics_python_sandbox": True,
        },
        "lookml_dashboard_agent": {
            "parameter": "agent",
            "is_dashboard_agent": True,
            "default_dashboard_agent": True,
            "enabled_dashboard_agent": True,
            "shared_constant": "@{REVENUE_DEFINITION_RULES}",
            "verified_queries_supported": False,
        },
        "triggered_workflow": {
            "mode": "triggered",
            "measure": "orders_semantic.recognized_revenue_usd",
            "condition": "drop_pct > 15.0 vs trailing_7d_avg",
            "interval": "hourly",
            "channels": ["slack", "email", "looker_mobile_firebase"],
            "key_driver_analysis_enabled": True,
            "key_driver_analysis_default": False,
        },
        "scheduled_workflow": {
            "mode": "scheduled",
            "cadence": "weekly_monday_08_00_utc",
            "channels": ["email", "slack"],
            "key_driver_analysis_enabled": False,
        },
        "dak_boundary_note": (
            "Data Agent Kit (DAK) is a developer IDE/CLI plugin for coding assistance, "
            "not a hosted end-user BI runtime."
        ),
    }


def validate_looker_workflow(spec: Mapping[str, Any]) -> tuple[bool, list[str]]:
    """Validate Looker Agentic Workflow interval and channel contracts."""
    errors: list[str] = []
    mode: Literal["triggered", "scheduled"] | str = str(spec.get("mode", ""))
    channels = set(spec.get("channels", ()))
    if not channels:
        errors.append("At least one delivery channel is required.")
    if mode == "triggered":
        if str(spec.get("interval", "")) not in VALID_TRIGGER_INTERVALS:
            errors.append(f"Invalid trigger interval: {spec.get('interval')!r}.")
        bad_ch = channels - VALID_TRIGGER_CHANNELS
        if bad_ch:
            errors.append(f"Unsupported triggered channels: {sorted(bad_ch)}.")
    elif mode == "scheduled":
        bad_ch = channels - VALID_SCHEDULED_CHANNELS
        if bad_ch:
            errors.append(f"Unsupported scheduled channels: {sorted(bad_ch)}.")
    else:
        errors.append(f"Unknown workflow mode: {mode!r}.")
    return (len(errors) == 0, errors)


def validate_semantic_sql_contract(
    sql: str,
    contract: SemanticContract,
    *,
    max_bytes_billed: int,
    writable_location: str = "us-central1",
    raise_on_violation: bool = True,
) -> list[str]:
    """Catch Break-It #15a: combine `sql_guard` checks with Context Set metric-contract checks."""
    violations: list[str] = []
    guard = validate_sql_guardrails(sql, readonly=True, max_bytes_billed=max_bytes_billed)
    if not guard.ok:
        violations.extend(f"[{v.code}] {v.message}" for v in guard.violations)

    xloc = detect_cross_location_join(sql, writable_location=writable_location)
    if xloc:
        violations.append(f"[CROSS_LOCATION_JOIN] {', '.join(xloc)}")

    joins = [(left.lower(), right.lower()) for left, right in _JOIN_ON_RE.findall(sql)]
    forbidden = {c.lower() for c in contract.forbidden_join_columns}
    for left, right in joins:
        if left in forbidden or right in forbidden:
            violations.append(
                f"[FANOUT_JOIN_KEY] Forbidden join predicate `{left} = {right}` "
                f"(expected `{contract.required_join_column}`)."
            )
    if joins and not any(
        left == contract.required_join_column.lower()
        and right == contract.required_join_column.lower()
        for left, right in joins
    ):
        violations.append(
            f"[MISSING_CERTIFIED_JOIN] Missing certified join on `{contract.required_join_column}`."
        )

    sql_lower = sql.lower()
    for token in contract.required_sql_tokens:
        if token.lower() not in sql_lower:
            violations.append(
                f"[MISSING_CONTRACT_TOKEN] Metric `{contract.metric_name}` requires `{token}`."
            )

    if violations and raise_on_violation:
        raise SemanticHallucinationError(
            f"Break-It #15a blocked ungrounded SQL for `{contract.metric_name}`: "
            + "; ".join(violations)
        )
    return violations


def wilson_lower_bound(passed: int, total: int, z: float = 1.96) -> float:
    """Compute the lower bound of a Wilson score confidence interval."""
    if total <= 0:
        raise ValueError("total must be > 0.")
    if not (0 <= passed <= total):
        raise ValueError("passed must be between 0 and total.")
    p = passed / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = p + z2 / (2.0 * total)
    margin = z * math.sqrt((p * (1.0 - p)) / total + z2 / (4.0 * total * total))
    return round((center - margin) / denom, 4)


UNGROUNDED_SQL_SAMPLE = (
    "SELECT c.tier, SUM(o.total_usd) AS net_revenue_usd "
    "FROM `my-project-id.lakehouse_bronze.orders_raw` AS o "
    "INNER JOIN `my-project-id.lakehouse_silver.customers` AS c ON o.region = c.region "
    "GROUP BY c.tier LIMIT 25"
)
GROUNDED_SQL_SAMPLE = (
    "SELECT c.tier, SUM(o.total_usd - COALESCE(o.refund_usd, NUMERIC '0')) AS net_revenue_usd "
    "FROM `my-project-id.lakehouse_bronze.orders_raw` AS o "
    "INNER JOIN `my-project-id.lakehouse_silver.customers` AS c ON o.customer_id = c.customer_id "
    "WHERE o.status = 'COMPLETED' "
    "GROUP BY c.tier LIMIT 25"
)


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[LIVE] Break-It #15a numeric comparison returned {len(rows)} tier rows:")
    print(json.dumps(rows, indent=2, default=str))
    req = build_conversational_chat_request(cfg, "Show Q2 net revenue by customer tier.")
    print(
        f"[INFO] Conversational Analytics REST target ready: {req['url']} "
        f"(model={req['model']}, judge={req['judge_model']}, "
        f"x-goog-user-project={cfg.masked_project})"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    req = build_conversational_chat_request(cfg, "Show Q2 net revenue by customer tier.")
    looker = build_looker_agentic_specs()
    trig_ok, trig_errs = validate_looker_workflow(looker["triggered_workflow"])
    sched_ok, sched_errs = validate_looker_workflow(looker["scheduled_workflow"])
    assert trig_ok, trig_errs
    assert sched_ok, sched_errs
    assert len(looker["explore_data_agent"]["explores"]) <= MAX_EXPLORES_PER_AGENT

    contract = SemanticContract(metric_name="net_revenue_usd", required_join_column="customer_id")
    bad_findings = validate_semantic_sql_contract(
        UNGROUNDED_SQL_SAMPLE,
        contract,
        max_bytes_billed=cfg.max_bytes_billed,
        raise_on_violation=False,
    )
    good_findings = validate_semantic_sql_contract(
        GROUNDED_SQL_SAMPLE,
        contract,
        max_bytes_billed=cfg.max_bytes_billed,
        raise_on_violation=False,
    )
    assert len(bad_findings) >= 3
    assert good_findings == []

    ci_small = wilson_lower_bound(9, 10)
    ci_prod = wilson_lower_bound(94, 100)

    steps = (
        (
            "Conversational Analytics REST",
            f"POST {req['url']} via AuthorizedSession (x-goog-user-project) | {len(req['body']['inlineContext']['datasourceReferences']['bq']['tableReferences'])} table surfaces (Native + P.C.N.T + Borderless)",
        ),
        (
            "Looker Agentic Workflows",
            f"Explore agent ({len(looker['explore_data_agent']['explores'])}/5 Explores, verified queries=True) | Dashboard agent (verified=False) | Triggered + Scheduled KDA valid",
        ),
        (
            "Break-It #15a (Ungrounded SQL)",
            f"BLOCKED ({len(bad_findings)} semantic violations: fan-out join + missing COMPLETED & refund_usd)",
        ),
        (
            "Remediated (Grounded SQL)",
            "PASS (0 violations; readonly=True, >= 50 MiB cap, customer_id join, COMPLETED + refund_usd)",
        ),
        (
            "Eval Wilson 95% Lower Bound",
            f"9/10 -> {ci_small:.4f} (too wide) vs. 94/100 -> {ci_prod:.4f} | models={req['model']} / judge={req['judge_model']}",
        ),
    )
    return run_lesson_cli(
        lesson_id="09.2",
        title="Conversational Analytics API, Looker Agentic Workflows & Break-It #15a",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
