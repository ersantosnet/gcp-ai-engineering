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
"""Lesson 04.1 reference solution: `Attested Computation` contract inspection and runtime policy."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402
    EXECUTION_PERMITTED_RUNTIMES,
    INSPECT_ONLY_RUNTIMES,
    AttestationError,
    execute_attested_bq,
    extract_computation_block,
)
from okf_lab.config import OkfConfig, load_config  # noqa: E402
from okf_lab.parser import parse_okf_file  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def inspect_computation_contract(
    bundle_root: Path = ACME_BUNDLE,
    concept_rel_path: str = "computations/gross-margin-period.md",
) -> dict[str, Any]:
    """Parse an `Attested Computation` file and return runtime, parameter names, and attester readiness."""
    doc = parse_okf_file(bundle_root, bundle_root / concept_rel_path)
    runtime, code = extract_computation_block(doc, bundle_root)
    declared_params = [
        str(p["name"])
        for p in (doc.frontmatter.get("parameters") or [])
        if isinstance(p, dict) and p.get("name")
    ]
    return {
        "concept_id": doc.concept_id,
        "runtime": runtime,
        "policy": audit_runtime_execution_policy(runtime),
        "parameters": declared_params,
        "has_attester": bool(doc.frontmatter.get("attester")),
        "code_lines": len(code.splitlines()),
    }


def audit_runtime_execution_policy(runtime_name: str) -> str:
    """Return `'executable'`, `'inspect_only'`, or `'unsupported'` for `runtime_name`."""
    norm = runtime_name.strip().lower()
    if norm in EXECUTION_PERMITTED_RUNTIMES:
        return "executable"
    if norm in INSPECT_ONLY_RUNTIMES:
        return "inspect_only"
    return "unsupported"


def verify_python_runtime_refusal(cfg: OkfConfig | None = None) -> bool:
    """Create a temporary `runtime: python` contract and prove `execute_attested_bq` fails closed."""
    active_cfg = cfg if cfg is not None else load_config()
    with tempfile.TemporaryDirectory(prefix="okf_sol_04_1_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        py_path = tmp_root / "computations" / "py-metric.md"
        py_path.parent.mkdir(parents=True, exist_ok=True)
        py_path.write_text(
            "---\ntype: Attested Computation\ntitle: Python Metric\nruntime: python\n"
            "---\n\n# Python Metric\n\n## Computation\n\n```python\nVALUE = 42\n```\n",
            encoding="utf-8",
        )
        doc = parse_okf_file(tmp_root, py_path)
        rt, code = extract_computation_block(doc, tmp_root)
        if rt != "python" or "VALUE = 42" not in code:
            return False
        try:
            execute_attested_bq(doc, tmp_root, {}, active_cfg, dry_run=True)
        except AttestationError:
            return True
    return False


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.1 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    margin_contract = inspect_computation_contract(ACME_BUNDLE, "computations/gross-margin-period.md")
    rev_contract = inspect_computation_contract(ACME_BUNDLE, "computations/revenue-ytd.md")
    py_refused = verify_python_runtime_refusal()

    assert margin_contract["policy"] == "executable" and margin_contract["has_attester"]
    assert margin_contract["parameters"] == ["start_date", "end_date"]
    assert audit_runtime_execution_policy("python") == "inspect_only"
    assert audit_runtime_execution_policy("shell") == "unsupported"
    assert py_refused is True

    print(
        json.dumps(
            {
                "lesson": "04.1_attested_computation_contract_design",
                "margin_contract": margin_contract,
                "revenue_contract": rev_contract,
                "python_runtime_refused": py_refused,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
