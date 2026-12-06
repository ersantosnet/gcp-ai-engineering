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
"""Lesson 03.2 reference solution: GitOps Auto DQ validator, rule templates & fail-closed AI gate."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.safety import SafetyVerdict, check_metadata_gate  # noqa: E402

SEVEN_DIMENSIONS: frozenset[str] = frozenset(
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


def validate_gitops_dq_file(yaml_path: Path, *, require_all_seven_dims: bool = False) -> list[str]:
    """Validate an Auto DQ YAML file against `DataQualitySpec.from_json` and return issues."""
    issues: list[str] = []
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return [f"{yaml_path.name}: top-level YAML value must be a mapping."]
    try:
        spec = dataplex_v1.DataQualitySpec.from_json(json.dumps(raw))
    except Exception as exc:
        return [f"{yaml_path.name}: protobuf schema validation failed: {exc}"]

    if not (1 <= len(spec.rules) <= 1000):
        issues.append(f"{yaml_path.name}: rule count {len(spec.rules)} must be in [1, 1000].")
    if not spec.catalog_publishing_enabled:
        issues.append(f"{yaml_path.name}: catalogPublishingEnabled must be true.")

    present_dims = {rule.dimension.upper() for rule in spec.rules}
    unknown = sorted(present_dims - SEVEN_DIMENSIONS)
    if unknown:
        issues.append(f"{yaml_path.name}: unknown dimensions {unknown}.")
    if require_all_seven_dims:
        missing = sorted(SEVEN_DIMENSIONS - present_dims)
        if missing:
            issues.append(f"{yaml_path.name}: missing required dimensions {missing}.")
    return issues


def build_freshness_template_rule(
    *,
    rule_name: str,
    template_resource_name: str,
    date_column: str,
    max_age_days: int = 14,
) -> dataplex_v1.DataQualityRule:
    """Create a `FRESHNESS` `DataQualityRule` referencing a reusable rule template."""
    if max_age_days <= 0:
        raise ValueError("`max_age_days` must be positive.")
    param_val = dataplex_v1.DataQualityRule.TemplateReference.ParameterValue
    return dataplex_v1.DataQualityRule(
        name=rule_name,
        description=f"Template-backed freshness check on {date_column} (<= {max_age_days} days).",
        dimension="FRESHNESS",
        threshold=1.0,
        template_reference=dataplex_v1.DataQualityRule.TemplateReference(
            name=template_resource_name,
            values={
                "date_column": param_val(value=date_column),
                "max_age_days": param_val(value=str(max_age_days)),
            },
        ),
    )


def gate_from_scorecard_aspect(
    *,
    table: str,
    sensitivity: str,
    tier: str,
    is_certified: bool,
    scorecard_aspect: Mapping[str, object] | None,
) -> SafetyVerdict:
    """Evaluate `check_metadata_gate()` fail-closed from a `data-quality-scorecard` mapping."""
    dq_passed = bool(scorecard_aspect is not None and scorecard_aspect.get("passed") is True)
    return check_metadata_gate(
        table=table,
        sensitivity=sensitivity,
        tier=tier,
        is_certified=is_certified,
        dq_passed=dq_passed,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.2 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[03.2][solution][plan]")
        print("  1. Validate retail_fct_orders_certified.yaml (all 7 dimensions required)")
        print("  2. Validate ins_claims_txn.yaml (3 targeted rules)")
        print("  3. Build TemplateReference freshness rule")
        print("  4. Assert fail-closed gate on missing and failed scorecards (0 B billed)")
        if not args.dry_run:
            return 0

    retail_yaml = WORKSHOP_ROOT / "data" / "dq_rules" / "retail_fct_orders_certified.yaml"
    claims_yaml = WORKSHOP_ROOT / "data" / "dq_rules" / "ins_claims_txn.yaml"
    retail_issues = validate_gitops_dq_file(retail_yaml, require_all_seven_dims=True)
    claims_issues = validate_gitops_dq_file(claims_yaml, require_all_seven_dims=False)
    assert not retail_issues, retail_issues
    assert not claims_issues, claims_issues

    tpl_rule = build_freshness_template_rule(
        rule_name="claims-freshness-from-template",
        template_resource_name=(
            "projects/your-gcp-project-id/locations/us-central1"
            "/dataQualityRuleTemplates/partition-freshness-v1"
        ),
        date_column="loss_date",
        max_age_days=14,
    )
    assert tpl_rule.template_reference.values["max_age_days"].value == "14"

    missing_verdict = gate_from_scorecard_aspect(
        table="your-gcp-project-id.kc_ai_workshop.ins_claims_txn",
        sensitivity="INTERNAL",
        tier="GOLD",
        is_certified=True,
        scorecard_aspect=None,
    )
    failed_verdict = gate_from_scorecard_aspect(
        table="your-gcp-project-id.kc_ai_workshop.ins_claims_txn",
        sensitivity="INTERNAL",
        tier="GOLD",
        is_certified=True,
        scorecard_aspect={"passed": False, "score": 0.64},
    )
    passed_verdict = gate_from_scorecard_aspect(
        table="your-gcp-project-id.kc_ai_workshop.retail_fct_orders_certified",
        sensitivity="INTERNAL",
        tier="GOLD",
        is_certified=True,
        scorecard_aspect={"passed": True, "score": 1.0},
    )
    assert not missing_verdict.allowed and missing_verdict.bytes_billed == 0
    assert not failed_verdict.allowed and failed_verdict.bytes_billed == 0
    assert passed_verdict.allowed and passed_verdict.bytes_billed == 0

    print(
        json.dumps(
            {
                "status": "ok",
                "retail_issues": retail_issues,
                "claims_issues": claims_issues,
                "template_rule": tpl_rule.name,
                "gate_verdicts": {
                    "missing_scorecard": missing_verdict.stage,
                    "failed_scorecard": failed_verdict.stage,
                    "passed_scorecard": passed_verdict.stage,
                },
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
