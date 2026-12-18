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
"""Lesson 03.1 exercise: Build deterministic OKF v0.3 CI validation gates and Break-It audits."""

from __future__ import annotations

import datetime
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.validator import ValidationReport, validate_bundle  # noqa: E402, F401

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def evaluate_ci_gate(
    bundle_root: Path,
    *,
    strict: bool = False,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Validate `bundle_root` and return a CI gate verdict dictionary.

    Requirements:
    - Invoke `validate_bundle(bundle_root, strict=strict, as_of=as_of)`.
    - Return `{"ok": bool, "exit_code": 0 | 1, "concept_count": int,
      "error_codes": list[str], "warning_codes": list[str], "info_codes": list[str]}`.
    """
    raise NotImplementedError("TODO(03.1): Implement evaluate_ci_gate using okf_lab.validator.")


def classify_findings_by_severity(report: ValidationReport) -> dict[str, list[dict[str, str]]]:
    """Group `report.findings` into `error`, `warning`, and `info` buckets sorted by `(code, path)`."""
    raise NotImplementedError("TODO(03.1): Implement classify_findings_by_severity.")


def audit_mutated_bundle_scenarios(base_bundle_root: Path = ACME_BUNDLE) -> dict[str, bool]:
    """Copy `base_bundle_root` to a temporary directory and verify `E201`, `E202`, `E220`, and `E230`.

    Requirements:
    - Never mutate files inside `base_bundle_root`.
    - Return `{scenario_name: True}` when each expected error code is triggered and `report.ok is False`.
    """
    raise NotImplementedError("TODO(03.1): Implement ephemeral Break-It mutation checks.")


if __name__ == "__main__":
    evaluate_ci_gate(ACME_BUNDLE, strict=False)
