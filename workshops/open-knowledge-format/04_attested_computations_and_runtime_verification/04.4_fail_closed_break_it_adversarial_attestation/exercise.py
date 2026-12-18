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
"""Lesson 04.4 exercise: Reproduce and verify fail-closed defenses across all 6 Break-It attacks."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402, F401
    SqlGuardError,
    attest_sql_equality,
    canonicalize_googlesql,
    extract_computation_block,
    tokenize_googlesql,
)
from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402, F401

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def run_sql_drift_attacks(
    doc: OkfDocument,
    bundle_root: Path,
    contract_sql: str,
) -> dict[str, bool]:
    """Run Attacks 1–3 (dropped COGS LEFT JOIN, table swap, extra WHERE) and confirm all fail closed."""
    raise NotImplementedError("TODO(04.4): Implement run_sql_drift_attacks.")


def run_spoof_and_smuggling_attacks(
    doc: OkfDocument,
    bundle_root: Path,
    contract_sql: str,
) -> dict[str, bool]:
    """Run Attack 4 (spoofed display figure) and Attack 5 (comment/CR/triple-quote/semicolon smuggling)."""
    raise NotImplementedError("TODO(04.4): Implement run_spoof_and_smuggling_attacks.")


def run_redos_and_stale_overlay_attack(
    doc: OkfDocument,
    bundle_root: Path,
    contract_sql: str,
) -> dict[str, Any]:
    """Run Attack 6 (`100 KB` ReDoS rejection latency + stale_after overlay warning)."""
    raise NotImplementedError("TODO(04.4): Implement run_redos_and_stale_overlay_attack.")


if __name__ == "__main__":
    margin_doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    _, margin_sql = extract_computation_block(margin_doc, ACME_BUNDLE)
    run_sql_drift_attacks(margin_doc, ACME_BUNDLE, margin_sql)
