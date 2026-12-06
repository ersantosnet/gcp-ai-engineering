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
"""Lesson 09.2 reference solution: OKF/Skill CI audit, FinOps labels & `billableTokenUsage`."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.ca_client import build_ca_job_labels  # noqa: E402
from kc_ai_lab.okf import check_catalog_yaml_readonly, load_okf_bundle  # noqa: E402
from kc_ai_lab.pricing import (  # noqa: E402
    check_pricing_staleness,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    load_pricing,
)


def audit_skills_and_okf(workshop_root: Path) -> dict[str, Any]:
    """Validate OKF v0.2 Context Set, read-only `catalog.yaml`, and portable `skills/*/SKILL.md`."""
    okf_dir = workshop_root / "data" / "okf_context_set"
    bundle = load_okf_bundle(okf_dir)
    cat = check_catalog_yaml_readonly(okf_dir)
    skill_names: list[str] = []
    for smd in sorted((workshop_root / "skills").glob("*/SKILL.md")):
        lines = smd.read_text(encoding="utf-8").splitlines()
        end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
        if not lines or lines[0].strip() != "---" or end_idx == -1:
            raise ValueError(f"{smd}: invalid frontmatter.")
        fm = yaml.safe_load("\n".join(lines[1:end_idx])) or {}
        if not fm.get("name") or not fm.get("description"):
            raise ValueError(f"{smd}: missing name or description.")
        skill_names.append(str(fm["name"]))
    return {
        "okf_version": bundle["okf_version"],
        "document_count": len(bundle["documents"]),
        "catalog_tool_managed": cat["tool_managed"],
        "skills": skill_names,
    }


def build_finops_label_bundle(data_agent_id: str) -> dict[str, dict[str, str]]:
    """Return validated CA BigQuery labels and Data Lineage FinOps labels."""
    return {
        "ca_job_labels": build_ca_job_labels(data_agent_id=data_agent_id),
        "lineage_labels": {"goog-dataplex-workload-type": "LINEAGE"},
    }


def estimate_monthly_finops(
    doc_usage_records: Sequence[Mapping[str, Any]],
    total_bq_bytes: int,
    *,
    model: str = "gemini-3.8-flash",
    as_of: datetime.date | None = None,
) -> dict[str, Any]:
    """Compute combined `DATA_DOCUMENTATION` token USD (incl. `thoughtsTokenCount`) + BQ scan USD."""
    pricing = load_pricing()
    per_run = [compute_billable_token_usage(r, model=model, pricing=pricing) for r in doc_usage_records]
    doc_usd = round(sum(float(x["estimated_usd"]) for x in per_run), 6)
    thoughts_total = sum(int(x["thoughts_tokens"]) for x in per_run)
    bq_usd = estimate_bq_scan_cost_usd(total_bq_bytes, pricing=pricing)
    return {
        "data_documentation_usd": doc_usd,
        "thoughts_tokens_billed_as_output": thoughts_total,
        "bigquery_scan_usd": bq_usd,
        "total_usd": round(doc_usd + bq_usd, 6),
        "staleness_warning": check_pricing_staleness(pricing, as_of=as_of),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan.")
    parser.add_argument("--dry-run", action="store_true", help="Self-verify solution offline.")
    parser.parse_args(list(argv) if argv is not None else None)

    audit = audit_skills_and_okf(WORKSHOP_ROOT)
    assert audit["okf_version"] == "0.2" and len(audit["skills"]) == 2
    labels = build_finops_label_bundle("kc-ai-finance-agent")
    assert labels["ca_job_labels"]["ca-bq-job"] == "true"
    assert labels["lineage_labels"]["goog-dataplex-workload-type"] == "LINEAGE"
    est = estimate_monthly_finops(
        [{"promptTokenCount": 100_000, "candidatesTokenCount": 5_000, "thoughtsTokenCount": 25_000}],
        100 * (1024**3),
        as_of=datetime.date(2026, 12, 6),
    )
    assert est["thoughts_tokens_billed_as_output"] == 25_000 and est["staleness_warning"] is None
    print(json.dumps({"lesson": "09.2", "status": "verified", "audit": audit, "estimate": est}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
