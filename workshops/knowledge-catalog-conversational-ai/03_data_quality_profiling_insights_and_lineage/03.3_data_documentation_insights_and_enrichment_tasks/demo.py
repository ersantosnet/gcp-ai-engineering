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
"""Lesson 03.3 demo: DATA_DOCUMENTATION scans, GCS SOP signals & 4-tier Enrichment Tasks."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.datasets import CERTIFIED_TABLES  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("dataplex.googleapis.com", "bigquery.googleapis.com")

MAX_ENRICHMENT_TARGET_RESOURCES = 500
MAX_PROPOSALS_PER_BATCH = 250
EXPECTED_RUN_WINDOW_MINUTES = (20, 60)
MIN_AUTO_PUBLISH_CONFIDENCE = 0.85
MAX_ACCURACY_DROP_PP = 0.05

ENRICHMENT_MATURITY_TIERS: tuple[str, ...] = (
    "Basic",
    "Grounded",
    "Automated",
    "Self-learning",
)


@dataclass(frozen=True, slots=True)
class EnrichmentProposal:
    """Candidate metadata description produced by an Enrichment Task."""

    table: str
    column: str
    proposed_description: str
    source_sop: str
    confidence: float


@dataclass(frozen=True, slots=True)
class AutoPublishDecision:
    """Outcome of the 85% confidence / <= 5pp accuracy auto-publish guardrail."""

    table: str
    column: str
    decision: str
    reason: str


def build_documentation_scan(
    *,
    project_id: str,
    dataset: str,
    table: str,
    catalog_publishing_enabled: bool = False,
    scopes: Sequence[dataplex_v1.DataDocumentationSpec.GenerationScope] | None = None,
) -> dataplex_v1.DataScan:
    """Construct a `DATA_DOCUMENTATION` `DataScan` protobuf (draft-only by default)."""
    selected_scopes = list(
        scopes
        or (
            dataplex_v1.DataDocumentationSpec.GenerationScope.TABLE_AND_COLUMN_DESCRIPTIONS,
            dataplex_v1.DataDocumentationSpec.GenerationScope.SQL_QUERIES,
        )
    )
    return dataplex_v1.DataScan(
        display_name=f"KC AI Workshop — {table} Data Documentation",
        description="Structured insight & documentation scan from Lesson 03.3.",
        labels={"workshop": "kc-ai", "lesson": "03-3"},
        data=dataplex_v1.DataSource(
            resource=f"//bigquery.googleapis.com/projects/{project_id}/datasets/{dataset}/tables/{table}"
        ),
        execution_spec=dataplex_v1.DataScan.ExecutionSpec(
            trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand())
        ),
        data_documentation_spec=dataplex_v1.DataDocumentationSpec(
            catalog_publishing_enabled=catalog_publishing_enabled,
            generation_scopes=selected_scopes,
        ),
    )


def evaluate_auto_publish(
    proposal: EnrichmentProposal,
    *,
    maturity_tier: str,
    human_baseline_accuracy: float,
    sampled_auto_accuracy: float,
) -> AutoPublishDecision:
    """Enforce the Tier 3/4 `>= 85%` confidence and `<= 5pp` accuracy auto-publish guard."""
    if maturity_tier not in ENRICHMENT_MATURITY_TIERS:
        raise ValueError(f"Unknown maturity tier {maturity_tier!r}.")
    if maturity_tier in {"Basic", "Grounded"}:
        return AutoPublishDecision(
            table=proposal.table,
            column=proposal.column,
            decision="HUMAN_REVIEW",
            reason=f"Tier {maturity_tier!r} requires manual steward review.",
        )
    accuracy_drop = human_baseline_accuracy - sampled_auto_accuracy
    if proposal.confidence < MIN_AUTO_PUBLISH_CONFIDENCE:
        return AutoPublishDecision(
            table=proposal.table,
            column=proposal.column,
            decision="HUMAN_REVIEW",
            reason=(
                f"Confidence {proposal.confidence:.2f} below {MIN_AUTO_PUBLISH_CONFIDENCE:.2f} floor."
            ),
        )
    if accuracy_drop > MAX_ACCURACY_DROP_PP + 1e-9:
        return AutoPublishDecision(
            table=proposal.table,
            column=proposal.column,
            decision="HUMAN_REVIEW",
            reason=(
                f"Accuracy drop {accuracy_drop * 100:.1f}pp exceeds "
                f"{MAX_ACCURACY_DROP_PP * 100:.0f}pp ceiling."
            ),
        )
    return AutoPublishDecision(
        table=proposal.table,
        column=proposal.column,
        decision="AUTO_PUBLISH",
        reason=(
            f"Tier {maturity_tier!r} guard passed "
            f"(confidence={proposal.confidence:.2f}, drop={max(0.0, accuracy_drop) * 100:.1f}pp)."
        ),
    )


def build_enrichment_task_manifest(
    *,
    project_id: str,
    dataset: str,
    bucket: str,
    target_tables: Sequence[str],
    maturity_tier: str = "Grounded",
) -> dict[str, Any]:
    """Validate and build a Preview Enrichment Task configuration anchored to GCS SOP signals."""
    if maturity_tier not in ENRICHMENT_MATURITY_TIERS:
        raise ValueError(f"Invalid maturity_tier {maturity_tier!r}.")
    if not (1 <= len(target_tables) <= MAX_ENRICHMENT_TARGET_RESOURCES):
        raise ValueError(
            f"Target resource count {len(target_tables)} outside "
            f"[1, {MAX_ENRICHMENT_TARGET_RESOURCES}]."
        )
    signals_dir = WORKSHOP_ROOT / "data" / "knowledge_signals"
    sop_files = sorted(p.name for p in signals_dir.iterdir() if p.is_file()) if signals_dir.is_dir() else []
    return {
        "maturity_tier": maturity_tier,
        "target_resources": [f"{project_id}.{dataset}.{tbl}" for tbl in target_tables],
        "target_count": len(target_tables),
        "max_target_resources": MAX_ENRICHMENT_TARGET_RESOURCES,
        "max_proposals_per_batch": MAX_PROPOSALS_PER_BATCH,
        "expected_runtime_minutes": f"{EXPECTED_RUN_WINDOW_MINUTES[0]}-{EXPECTED_RUN_WINDOW_MINUTES[1]}",
        "gcs_signal_prefix": f"gs://{bucket}/knowledge_signals/",
        "local_sop_files": sop_files,
        "auto_publish_guard": {
            "min_confidence": MIN_AUTO_PUBLISH_CONFIDENCE,
            "max_accuracy_drop_pp": 5.0,
            "enabled": maturity_tier in {"Automated", "Self-learning"},
        },
        "cmek_supported_in_preview": False,
    }


def extract_sop_snippets() -> dict[str, str]:
    """Read headings and first rule line from local Markdown SOPs in `data/knowledge_signals/`."""
    signals_dir = WORKSHOP_ROOT / "data" / "knowledge_signals"
    snippets: dict[str, str] = {}
    if not signals_dir.is_dir():
        return snippets
    for path in sorted(signals_dir.glob("*.md")):
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        snippets[path.name] = " | ".join(lines[:2])
    return snippets


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 03.3 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        f"1. Build draft-only `DATA_DOCUMENTATION` scan (`DataDocumentationSpec`) for `{proj}.{cfg.bq_dataset}.fintech_loan_ledger`",
        "2. Inspect local SOP knowledge signals in `data/knowledge_signals/` (Markdown + PDF)",
        f"3. Validate Preview Enrichment Task manifest across {len(CERTIFIED_TABLES)} certified tables (<= 500 resources, <= 250 proposals/batch, 20-60 min)",
        "4. Evaluate 85% confidence / <= 5pp accuracy auto-publish guard across maturity tiers",
        "5. In live mode, create and delete a temporary `DATA_DOCUMENTATION` scan inside `finally:`",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Validate documentation scan proto, SOP signals, and enrichment guardrails offline."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    bucket = cfg.effective_bucket or f"{project_id}-kc-ai-workshop"
    doc_scan = build_documentation_scan(
        project_id=project_id,
        dataset=cfg.bq_dataset,
        table="fintech_loan_ledger",
        catalog_publishing_enabled=False,
    )
    manifest = build_enrichment_task_manifest(
        project_id=project_id,
        dataset=cfg.bq_dataset,
        bucket=bucket,
        target_tables=sorted(CERTIFIED_TABLES),
        maturity_tier="Grounded",
    )
    sample_proposals = [
        EnrichmentProposal(
            table="fintech_loan_ledger",
            column="int_accr_bp",
            proposed_description="Accrued interest rate in basis points; divide by 10000.0 for decimal rate.",
            source_sop="fintech_delinquency_dictionary.md",
            confidence=0.93,
        ),
        EnrichmentProposal(
            table="fintech_loan_ledger",
            column="prod_seg_cd",
            proposed_description="Product segment code (SME, AUTO, MORTGAGE, PERSONAL).",
            source_sop="schema_only",
            confidence=0.78,
        ),
    ]
    decisions = [
        asdict(
            evaluate_auto_publish(
                p,
                maturity_tier="Automated",
                human_baseline_accuracy=0.95,
                sampled_auto_accuracy=0.92,
            )
        )
        for p in sample_proposals
    ]
    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "documentation_scan": {
            "catalog_publishing_enabled": doc_scan.data_documentation_spec.catalog_publishing_enabled,
            "generation_scopes": [s.name for s in doc_scan.data_documentation_spec.generation_scopes],
        },
        "enrichment_manifest": {
            "maturity_tier": manifest["maturity_tier"],
            "target_count": manifest["target_count"],
            "max_proposals_per_batch": manifest["max_proposals_per_batch"],
            "expected_runtime_minutes": manifest["expected_runtime_minutes"],
            "local_sop_files": manifest["local_sop_files"],
            "cmek_supported_in_preview": manifest["cmek_supported_in_preview"],
        },
        "sop_snippets": extract_sop_snippets(),
        "auto_publish_decisions_tier3": decisions,
    }


def run_live(cfg: KcAiConfig) -> int:
    """Create, inspect, and delete a temporary `DATA_DOCUMENTATION` scan on live GCP."""
    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import GoogleAPICallError

    client = dataplex_v1.DataScanServiceClient(
        client_options=ClientOptions(quota_project_id=cfg.project_id)
    )
    parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
    scan_id = f"kc-ai-l033-doc-{uuid.uuid4().hex[:8]}"
    created_name: str | None = None

    try:
        doc_scan = build_documentation_scan(
            project_id=cfg.project_id,
            dataset=cfg.bq_dataset,
            table="fintech_loan_ledger",
            catalog_publishing_enabled=False,
        )
        try:
            created = client.create_data_scan(
                request=dataplex_v1.CreateDataScanRequest(
                    parent=parent,
                    data_scan_id=scan_id,
                    data_scan=doc_scan,
                )
            ).result(timeout=180)
            created_name = created.name
            print(f"[03.3][live] Created draft DATA_DOCUMENTATION scan: {scan_id}")
        except GoogleAPICallError as exc:
            safe_msg = sanitize_text(str(exc), project_id=cfg.project_id)
            print(f"[03.3][live] DATA_DOCUMENTATION scan notice: {safe_msg}")
    finally:
        if created_name:
            try:
                client.delete_data_scan(name=created_name).result(timeout=120)
                print(f"[03.3][cleanup] Deleted temporary scan: {scan_id}")
            except Exception as exc:
                safe_msg = sanitize_text(str(exc), project_id=cfg.project_id)
                print(f"[03.3][cleanup][warn] Could not delete scan: {safe_msg}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 03.3: Data Documentation Scans & Enrichment Tasks."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate DataDocumentationSpec, SOP signals, and auto-publish guard offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[03.3][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
