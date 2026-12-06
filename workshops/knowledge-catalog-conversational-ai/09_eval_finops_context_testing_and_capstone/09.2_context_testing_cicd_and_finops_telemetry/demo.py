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
"""Lesson 09.2 demo: Context testing (`agy`, `@google-cloud/kcmd`, skills) & FinOps telemetry."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.ca_client import build_ca_job_labels  # noqa: E402
from kc_ai_lab.okf import check_catalog_yaml_readonly, load_okf_bundle  # noqa: E402
from kc_ai_lab.plots import plot_finops_breakdown  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402
from kc_ai_lab.pricing import (  # noqa: E402
    check_pricing_staleness,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    load_pricing,
)

LINEAGE_WORKLOAD_LABELS: dict[str, str] = {"goog-dataplex-workload-type": "LINEAGE"}
DEMO_SQL_PATH: Path = Path(__file__).with_name("demo.sql")


def inspect_portable_skills(workshop_root: Path = WORKSHOP_ROOT) -> list[dict[str, str]]:
    """Parse YAML frontmatter from portable `skills/*/SKILL.md` files."""
    skills_dir = workshop_root / "skills"
    found: list[dict[str, str]] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        lines = skill_md.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0].strip() != "---":
            raise ValueError(f"{skill_md}: missing YAML frontmatter.")
        end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
        if end_idx == -1:
            raise ValueError(f"{skill_md}: unclosed YAML frontmatter.")
        meta = yaml.safe_load("\n".join(lines[1:end_idx])) or {}
        if not meta.get("name") or not meta.get("description"):
            raise ValueError(f"{skill_md}: requires `name` and `description`.")
        found.append(
            {
                "name": str(meta["name"]),
                "path": skill_md.relative_to(workshop_root).as_posix(),
            }
        )
    return found


def build_finops_report(*, output_plot: Path | None = None) -> dict[str, Any]:
    """Validate OKF v0.2, skills, `DataScan.execution_identity`, labels, and `billableTokenUsage`."""
    okf_dir = WORKSHOP_ROOT / "data" / "okf_context_set"
    bundle = load_okf_bundle(okf_dir)
    cat_manifest = check_catalog_yaml_readonly(okf_dir)
    skills = inspect_portable_skills(WORKSHOP_ROOT)

    has_exec_identity = "execution_identity" in dataplex_v1.DataScan._meta.fields
    assert has_exec_identity, "Expected `execution_identity` on dataplex_v1.DataScan"

    pricing = load_pricing()
    retrieved = datetime.date.fromisoformat(str(pricing["retrieved_date"]))
    fresh_warn = check_pricing_staleness(pricing, as_of=retrieved + datetime.timedelta(days=15))
    stale_warn = check_pricing_staleness(pricing, as_of=retrieved + datetime.timedelta(days=95))
    assert fresh_warn is None and stale_warn is not None

    doc_usage = compute_billable_token_usage(
        {
            "promptTokenCount": 420_000,
            "candidatesTokenCount": 35_000,
            "thoughtsTokenCount": 145_000,
        },
        model="gemini-3.8-flash",
        pricing=pricing,
    )
    bq_scan_usd = estimate_bq_scan_cost_usd(250 * (1024**3), pricing=pricing)  # 250 GiB
    dcu_usd = round(12.0 * float(pricing.get("dataplex_dcu_hour", 0.089)), 6)
    dlp_usd = round(0.5 * float(pricing.get("dlp_inspect_per_gb", 1.0)), 6)
    ma_usd = round(0.8 * float(pricing.get("model_armor_per_1m_tokens", 0.10)), 6)

    breakdown = {
        "BigQuery Scan (250 GiB)": bq_scan_usd,
        "DATA_DOC Tokens (incl. thoughts)": float(doc_usage["estimated_usd"]),
        "Dataplex Auto DQ / Profile DCU": dcu_usd,
        "Cloud DLP v2": dlp_usd,
        "Model Armor REP": ma_usd,
    }
    if output_plot is not None:
        plot_finops_breakdown(
            list(breakdown.keys()),
            list(breakdown.values()),
            output_path=output_plot,
            close=True,
        )

    return {
        "lesson": "09.2",
        "context_testing_tools": {
            "antigravity_cli": "agy",
            "data_agent_kit_cli": "@google-cloud/kcmd (curate-context)",
            "okf_version": bundle["okf_version"],
            "okf_document_count": len(bundle["documents"]),
            "catalog_yaml_tool_managed": cat_manifest["tool_managed"],
            "portable_skills": skills,
        },
        "finops_contracts": {
            "datascan_has_execution_identity": has_exec_identity,
            "ca_job_labels": build_ca_job_labels(data_agent_id="kc-ai-retail-analyst"),
            "lineage_labels": LINEAGE_WORKLOAD_LABELS,
            "pricing_retrieved_date": pricing["retrieved_date"],
            "pricing_staleness_days": pricing["staleness_warning_days"],
            "stale_guard_triggered_at_95d": stale_warn is not None,
            "data_documentation_billable_tokens": doc_usage,
            "illustrative_monthly_breakdown_usd": breakdown,
            "telemetry_sql": DEMO_SQL_PATH.name,
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print context-testing & FinOps plan.")
    parser.add_argument("--dry-run", action="store_true", help="Validate OKF, skills & FinOps offline.")
    parser.add_argument("--output-plot", type=Path, default=None, help="Optional PNG output path (dpi=100).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        print(json.dumps(build_finops_report(output_plot=args.output_plot), indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("bigquery.googleapis.com", "dataplex.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    from google.cloud import bigquery

    sql_text = DEMO_SQL_PATH.read_text(encoding="utf-8").replace(
        "`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}."
    )
    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    job_cfg = bigquery.QueryJobConfig(
        dry_run=True,
        use_query_cache=False,
        maximum_bytes_billed=cfg.max_bytes_billed,
        labels=build_ca_job_labels(data_agent_id="kc-ai-finops-audit"),
    )
    dry_job = client.query(sql_text, job_config=job_cfg)
    report = build_finops_report(output_plot=args.output_plot)
    report["project_masked"] = cfg.masked_project_id
    report["live_bq_dry_run_bytes"] = int(dry_job.total_bytes_processed or 0)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
