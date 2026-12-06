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
"""Lesson 09.1 Exercise [LIVE-CORE]: Context Set token-budget packer & metric-drift detector."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-CORE"


def pack_context_budget(
    assets: Sequence[Mapping[str, Any]],
    *,
    soft_budget: int = 4_000,
    output_format: Literal["yaml", "json", "xml"] = "yaml",
    index_tokens: int = 240,
) -> dict[str, Any]:
    """Pack up to 10 prioritized Knowledge Catalog assets within `soft_budget` tokens.

    TODO:
      1. Validate `output_format` in `{"yaml", "json", "xml"}` (multipliers 1.00, 1.22, 1.35).
      2. Sort assets deterministically by `(priority, name)` and validate each `fqn` if provided
         with `lakehouse_lab.catalog_ops.validate_dataplex_fqn`.
      3. Enforce the hard `10`-resource `lookupContext` cap and `soft_budget` ceiling.
      4. Return dict with `format`, `soft_budget`, `tokens_used`, `included`, `dropped`, `blocked`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement pack_context_budget() for Lesson 09.1."
    )


def detect_metric_drift(
    contracts: Sequence[Mapping[str, str]],
    *,
    canonical_layer: str = "context_set",
) -> list[dict[str, Any]]:
    """Detect formula, status-filter, or join-key drift across LookML, MetricFlow, and SQL.

    TODO:
      1. Index canonical metric contracts where `layer == canonical_layer`.
      2. Compare `formula`, `required_status`, and `join_key` (normalized whitespace) for every
         non-canonical layer entry.
      3. Return sorted drift findings `{"metric", "layer", "drifted_fields"}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement detect_metric_drift() for Lesson 09.1."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 09.1 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 09.1 Exercise Plan ===")
        print("  1. TODO: Implement pack_context_budget() enforcing <= 10 assets & soft_budget.")
        print("  2. TODO: Implement detect_metric_drift() across context_set, lookml, metricflow.")
        print("  3. TODO: Complete exercise.sql flagging formula and status-filter drift.")
        return 0

    pack_context_budget([{"name": "sem_orders_metrics_v", "priority": 1, "schema_tokens": 200}])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
