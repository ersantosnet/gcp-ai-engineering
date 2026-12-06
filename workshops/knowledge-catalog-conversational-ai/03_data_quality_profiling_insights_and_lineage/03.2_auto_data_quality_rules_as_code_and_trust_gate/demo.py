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
"""Lesson 03.2 demo: Auto Data Quality rules-as-code CI validation, trust gate & scorecard plot."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.plots import plot_dq_scorecard  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.safety import SafetyVerdict, check_metadata_gate  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("dataplex.googleapis.com", "bigquery.googleapis.com")
MAX_RULES_PER_SCAN = 1000
VALID_DQ_DIMENSIONS: frozenset[str] = frozenset(
    {
        "COMPLETENESS",
        "UNIQUENESS",
        "VALIDITY",
        "ACCURACY",
        "CONSISTENCY",
        "INTEGRITY",
        "FRESHNESS",
    }
)
RULE_FILES: dict[str, Path] = {
    "retail_fct_orders_certified": (
        WORKSHOP_ROOT / "data" / "dq_rules" / "retail_fct_orders_certified.yaml"
    ),
    "ins_claims_txn": WORKSHOP_ROOT / "data" / "dq_rules" / "ins_claims_txn.yaml",
}


def load_and_validate_dq_yaml(yaml_path: Path) -> dataplex_v1.DataQualitySpec:
    """Parse a GitOps DQ YAML file and validate strictly via `DataQualitySpec.from_json`."""
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected YAML mapping in {yaml_path.name}.")
    spec = dataplex_v1.DataQualitySpec.from_json(json.dumps(raw))
    if not (1 <= len(spec.rules) <= MAX_RULES_PER_SCAN):
        raise ValueError(
            f"{yaml_path.name}: rule count {len(spec.rules)} outside [1, {MAX_RULES_PER_SCAN}]."
        )
    if not spec.catalog_publishing_enabled:
        raise ValueError(f"{yaml_path.name}: `catalogPublishingEnabled` must be true for AI gates.")

    seen_names: set[str] = set()
    for rule in spec.rules:
        if not rule.name or rule.name in seen_names:
            raise ValueError(f"{yaml_path.name}: missing or duplicate rule name {rule.name!r}.")
        seen_names.add(rule.name)
        if rule.dimension.upper() not in VALID_DQ_DIMENSIONS:
            raise ValueError(
                f"{yaml_path.name}: unsupported dimension {rule.dimension!r} on rule {rule.name!r}."
            )
        if rule._pb.WhichOneof("rule_type") == "sql_assertion":
            if rule.threshold != 0.0:
                raise ValueError(
                    f"{yaml_path.name}: sqlAssertion rule {rule.name!r} must omit threshold."
                )
        elif not (0.0 < rule.threshold <= 1.0):
            raise ValueError(
                f"{yaml_path.name}: rule {rule.name!r} threshold {rule.threshold} outside (0, 1]."
            )
    return spec


def build_dq_datascan(
    *,
    project_id: str,
    dataset: str,
    table: str,
    spec: dataplex_v1.DataQualitySpec,
) -> dataplex_v1.DataScan:
    """Wrap a validated `DataQualitySpec` inside an on-demand `DataScan` protobuf."""
    return dataplex_v1.DataScan(
        display_name=f"KC AI Workshop — {table} Auto DQ",
        description="Rules-as-code Auto Data Quality scan from Lesson 03.2.",
        labels={"workshop": "kc-ai", "lesson": "03-2", "rules_as_code": "true"},
        data=dataplex_v1.DataSource(
            resource=f"//bigquery.googleapis.com/projects/{project_id}/datasets/{dataset}/tables/{table}"
        ),
        execution_spec=dataplex_v1.DataScan.ExecutionSpec(
            trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand())
        ),
        data_quality_spec=spec,
    )


def evaluate_trust_gates(project_id: str, dataset: str) -> dict[str, SafetyVerdict]:
    """Compare Layer 1 Metadata Gate verdicts for healthy vs failing-DQ tables (0 B billed)."""
    return {
        "retail_fct_orders_certified": check_metadata_gate(
            table=f"{project_id}.{dataset}.retail_fct_orders_certified",
            sensitivity="INTERNAL",
            tier="GOLD",
            is_certified=True,
            dq_passed=True,
        ),
        "ins_claims_txn": check_metadata_gate(
            table=f"{project_id}.{dataset}.ins_claims_txn",
            sensitivity="INTERNAL",
            tier="GOLD",
            is_certified=True,
            dq_passed=False,
        ),
    }


def render_seed_scorecard_chart(output_path: Path | None = None) -> Path:
    """Render deterministic 7-dimension scorecard derived from `seed_kc_mesh.sql` invariants."""
    target = (
        Path(output_path)
        if output_path is not None
        else Path(tempfile.gettempdir()) / "kc_ai_l032_ins_claims_scorecard.png"
    )
    # In seed_kc_mesh.sql, ins_claims_txn has 20/240 NULL paid_loss_usd (0.9167) and
    # loss_date aged 45..134 days (> 14-day freshness SLA -> 0.0).
    dimensions = [
        "COMPLETENESS",
        "UNIQUENESS",
        "VALIDITY",
        "ACCURACY",
        "CONSISTENCY",
        "INTEGRITY",
        "FRESHNESS",
    ]
    scores = [round(1.0 - 20 / 240, 4), 1.0, 1.0, 1.0, 1.0, 1.0, 0.0]
    plot_dq_scorecard(
        dimensions=dimensions,
        scores=scores,
        threshold=0.95,
        title="ins_claims_txn Expected Auto DQ Scorecard (Circuit Breaker Trips)",
        output_path=target,
        close=True,
    )
    return target


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 03.2 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        "1. Parse and validate `data/dq_rules/retail_fct_orders_certified.yaml` (7 dimensions) via `DataQualitySpec.from_json`",
        "2. Parse and validate `data/dq_rules/ins_claims_txn.yaml` (3 rules: COMPLETENESS, FRESHNESS, VALIDITY) via `DataQualitySpec.from_json`",
        f"3. Build `DataScan` specs targeting `{proj}.{cfg.bq_dataset}` and check `<= 1,000` rules/scan cap",
        "4. Evaluate Layer 1 `check_metadata_gate()` circuit breaker (retail ALLOW vs ins_claims_txn BLOCK at 0 B)",
        "5. Render headless Matplotlib scorecard via `kc_ai_lab.plots.plot_dq_scorecard`",
        "6. In live mode, run `validate_only=True` on Auto DQ scans, execute `demo.sql` read-only audit, and clean up any created scan in `finally:`",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Run full offline GitOps YAML validation, gate test, and chart generation."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    validated: dict[str, dict[str, Any]] = {}
    for table, path in RULE_FILES.items():
        spec = load_and_validate_dq_yaml(path)
        scan = build_dq_datascan(
            project_id=project_id,
            dataset=cfg.bq_dataset,
            table=table,
            spec=spec,
        )
        validated[table] = {
            "rule_count": len(scan.data_quality_spec.rules),
            "dimensions": [r.dimension for r in scan.data_quality_spec.rules],
            "catalog_publishing_enabled": scan.data_quality_spec.catalog_publishing_enabled,
        }

    verdicts = evaluate_trust_gates(project_id, cfg.bq_dataset)
    chart_path = render_seed_scorecard_chart()
    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "validated_specs": validated,
        "trust_gate": {
            tbl: {
                "allowed": v.allowed,
                "stage": v.stage,
                "bytes_billed": v.bytes_billed,
                "reason": v.reason,
            }
            for tbl, v in verdicts.items()
        },
        "scorecard_chart_exists": chart_path.is_file(),
        "scorecard_chart_bytes": chart_path.stat().st_size,
    }


def run_live(cfg: KcAiConfig) -> int:
    """Create and delete a temporary Auto DQ scan and evaluate live SQL scorecard rows."""
    from google.api_core.client_options import ClientOptions
    from google.cloud import bigquery

    ds_client = dataplex_v1.DataScanServiceClient(
        client_options=ClientOptions(quota_project_id=cfg.project_id)
    )
    bq_client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
    suffix = uuid.uuid4().hex[:8]
    created_scans: list[str] = []

    try:
        retail_spec = load_and_validate_dq_yaml(RULE_FILES["retail_fct_orders_certified"])
        retail_scan = build_dq_datascan(
            project_id=cfg.project_id,
            dataset=cfg.bq_dataset,
            table="retail_fct_orders_certified",
            spec=retail_spec,
        )
        scan_id = f"kc-ai-l032-dq-{suffix}"
        created = ds_client.create_data_scan(
            request=dataplex_v1.CreateDataScanRequest(
                parent=parent,
                data_scan_id=scan_id,
                data_scan=retail_scan,
            )
        ).result(timeout=180)
        created_scans.append(created.name)
        print(f"[03.2][live] Created temporary Auto DQ scan: {scan_id}")

        claims_spec = load_and_validate_dq_yaml(RULE_FILES["ins_claims_txn"])
        claims_scan = build_dq_datascan(
            project_id=cfg.project_id,
            dataset=cfg.bq_dataset,
            table="ins_claims_txn",
            spec=claims_spec,
        )
        ds_client.create_data_scan(
            request=dataplex_v1.CreateDataScanRequest(
                parent=parent,
                data_scan_id=f"kc-ai-l032-claims-{suffix}",
                data_scan=claims_scan,
                validate_only=True,
            )
        )
        print("[03.2][live] Validated ins_claims_txn Auto DQ spec via validate_only=True")

        sql_text = (Path(__file__).resolve().parent / "demo.sql").read_text(encoding="utf-8")
        sql_text = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
        job_cfg = bigquery.QueryJobConfig(maximum_bytes_billed=cfg.max_bytes_billed)
        rows = list(bq_client.query(sql_text, job_config=job_cfg).result(timeout=120))
        claims_passed = True
        for row in rows:
            print(
                f"[03.2][sql] table={row['table_name']} dim={row['dimension']} "
                f"pass_rate={row['pass_rate']:.4f} passed={row['passed']}"
            )
            if row["table_name"] == "ins_claims_txn" and not row["passed"]:
                claims_passed = False

        verdict = check_metadata_gate(
            table=f"{cfg.project_id}.{cfg.bq_dataset}.ins_claims_txn",
            sensitivity="INTERNAL",
            tier="GOLD",
            is_certified=True,
            dq_passed=claims_passed,
        )
        print(
            f"[03.2][gate] ins_claims_txn allowed={verdict.allowed} "
            f"stage={verdict.stage} bytes_billed={verdict.bytes_billed}"
        )
    finally:
        for scan_name in reversed(created_scans):
            try:
                ds_client.delete_data_scan(name=scan_name).result(timeout=120)
                print(f"[03.2][cleanup] Deleted temporary scan: {scan_name.rsplit('/', 1)[-1]}")
            except Exception as exc:
                safe_msg = sanitize_text(str(exc), project_id=cfg.project_id)
                print(f"[03.2][cleanup][warn] Could not delete scan: {safe_msg}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.2: Auto DQ Rules-as-Code & Trust Gate.")
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate YAML rules, circuit breaker, and Matplotlib scorecard offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[03.2][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
