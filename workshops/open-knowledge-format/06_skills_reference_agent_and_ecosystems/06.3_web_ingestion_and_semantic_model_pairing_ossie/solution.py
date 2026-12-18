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
"""Lesson 06.3 reference solution: IP SSRF boundary checks, Apache Ossie Stage 1+2 pairing, and bounded semantic queries."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import verify_ossie_model_hash  # noqa: E402
from okf_lab.parser import YAML12SafeLoader, parse_okf_file  # noqa: E402
from okf_lab.web_fetcher import SsrfBlockedError, validate_ip_is_global  # noqa: E402

OSSIE_SAMPLE_DIR = WORKSHOP_ROOT / "data" / "ossie_model_sample"


def audit_ip_ssrf_boundaries(ip_literals: Sequence[str]) -> dict[str, bool]:
    """Return `{ip: True}` for global IPs and `{ip: False}` when `validate_ip_is_global` raises `SsrfBlockedError`."""
    outcomes: dict[str, bool] = {}
    for literal in ip_literals:
        try:
            validate_ip_is_global(literal)
            outcomes[literal] = True
        except SsrfBlockedError:
            outcomes[literal] = False
    return outcomes


def verify_paired_ossie_concept(
    concept_path: Path = OSSIE_SAMPLE_DIR / "gross-margin-ossie.md",
    ossie_dir: Path = OSSIE_SAMPLE_DIR,
) -> dict[str, Any]:
    """Verify Stage 1 `verify_ossie_model_hash()` (`hmac.compare_digest`) and Stage 2 metric/dimension alignment."""
    doc = parse_okf_file(ossie_dir, concept_path)
    fm = doc.frontmatter
    model_rel = str(fm.get("semantic_model", "")).strip()
    expected_hash = str(fm.get("semantic_model_version", "")).strip()
    model_path = ossie_dir / model_rel

    hash_ok, computed = verify_ossie_model_hash(model_path, expected_hash)
    ossie_data = yaml.load(model_path.read_text(encoding="utf-8"), Loader=YAML12SafeLoader)  # noqa: S506
    metric_names = {str(m["name"]) for m in ossie_data.get("metrics", ())}
    dim_names = {str(d["name"]) for d in ossie_data.get("dimensions", ())}

    declared_metric = str(fm.get("metric", "")).strip()
    declared_dims = [str(d).strip() for d in (fm.get("dimensions") or ())]
    default_time_dim = str(fm.get("default_time_dimension", "")).strip()

    stage2_ok = (
        declared_metric in metric_names
        and bool(declared_dims)
        and set(declared_dims).issubset(dim_names)
        and default_time_dim in dim_names
    )
    return {
        "stage_1_ok": hash_ok,
        "stage_2_ok": stage2_ok,
        "computed_hash": computed,
        "metric": declared_metric,
        "dimensions": declared_dims,
        "default_time_dimension": default_time_dim,
    }


def validate_semantic_query_request(
    concept_fm: Mapping[str, Any],
    *,
    metric: str,
    requested_dimensions: Sequence[str],
) -> dict[str, Any]:
    """Fail closed (`ValueError`) if `metric` or any dimension falls outside the OKF Stage 2 contract."""
    allowed_metric = str(concept_fm.get("metric", "")).strip()
    allowed_dims = {str(d).strip() for d in (concept_fm.get("dimensions") or ())}
    if metric.strip() != allowed_metric:
        raise ValueError(f"Metric {metric!r} is not permitted; expected {allowed_metric!r}.")
    bad_dims = sorted({d.strip() for d in requested_dimensions} - allowed_dims)
    if bad_dims:
        raise ValueError(f"Disallowed dimension(s) requested: {bad_dims}; allowed={sorted(allowed_dims)}.")
    return {
        "allowed": True,
        "metric": allowed_metric,
        "dimensions": [d.strip() for d in requested_dimensions],
        "default_time_dimension": concept_fm.get("default_time_dimension"),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.3 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    ip_audit = audit_ip_ssrf_boundaries(
        ["93.184.216.34", "169.254.169.254", "100.64.0.1", "::ffff:169.254.169.254", "::1"]
    )
    ossie_audit = verify_paired_ossie_concept()
    doc = parse_okf_file(OSSIE_SAMPLE_DIR, OSSIE_SAMPLE_DIR / "gross-margin-ossie.md")
    allowed_req = validate_semantic_query_request(
        doc.frontmatter, metric="gross_margin", requested_dimensions=["order_date", "channel"]
    )

    bad_dim_blocked = False
    try:
        validate_semantic_query_request(
            doc.frontmatter, metric="gross_margin", requested_dimensions=["customer_ssn"]
        )
    except ValueError:
        bad_dim_blocked = True

    assert ip_audit["93.184.216.34"] is True
    assert ip_audit["100.64.0.1"] is False
    assert ip_audit["::ffff:169.254.169.254"] is False
    assert ossie_audit["stage_1_ok"] is True and ossie_audit["stage_2_ok"] is True
    assert allowed_req["allowed"] is True and bad_dim_blocked is True

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "ip_ssrf_audit": ip_audit,
                "ossie_pairing_audit": ossie_audit,
                "allowed_semantic_query": allowed_req,
                "disallowed_dimension_blocked": bad_dim_blocked,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
