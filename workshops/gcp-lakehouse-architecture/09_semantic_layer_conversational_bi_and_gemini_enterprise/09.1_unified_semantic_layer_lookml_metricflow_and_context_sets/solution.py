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
"""Lesson 09.1 Solution [LIVE-CORE]: Context Set token-budget packer & metric-drift detector."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import validate_dataplex_fqn  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
MAX_LOOKUP_CONTEXT_RESOURCES = 10
_FORMAT_MULTIPLIERS: dict[str, float] = {
    "yaml": 1.00,
    "json": 1.22,
    "xml": 1.35,
}
_WS_RE = re.compile(r"\s+")


def _norm(value: str) -> str:
    return _WS_RE.sub(" ", (value or "").strip())


def pack_context_budget(
    assets: Sequence[Mapping[str, Any]],
    *,
    soft_budget: int = 4_000,
    output_format: Literal["yaml", "json", "xml"] = "yaml",
    index_tokens: int = 240,
) -> dict[str, Any]:
    """Pack up to 10 validated Knowledge Catalog assets within `soft_budget` tokens."""
    if output_format not in _FORMAT_MULTIPLIERS:
        raise ValueError(f"Unsupported output_format {output_format!r}; use yaml, json, or xml.")
    if soft_budget < 500:
        raise ValueError("soft_budget must be >= 500 tokens.")

    mult = _FORMAT_MULTIPLIERS[output_format]
    used = int(round(index_tokens * mult))
    included: list[str] = []
    dropped: list[str] = []
    blocked: list[tuple[str, str]] = []

    ranked = sorted(assets, key=lambda a: (int(a.get("priority", 99)), str(a.get("name", ""))))
    for asset in ranked:
        name = str(asset["name"])
        fqn = asset.get("fqn")
        if fqn is not None:
            ok, reason = validate_dataplex_fqn(str(fqn))
            if not ok:
                blocked.append((name, reason))
                continue

        raw_tokens = sum(
            int(asset.get(k, 0))
            for k in ("schema_tokens", "join_tokens", "concept_tokens", "golden_tokens")
        )
        scaled = int(round(raw_tokens * mult))
        if len(included) < MAX_LOOKUP_CONTEXT_RESOURCES and (used + scaled) <= soft_budget:
            included.append(name)
            used += scaled
        else:
            dropped.append(name)

    return {
        "format": output_format,
        "soft_budget": soft_budget,
        "tokens_used": used,
        "included": included,
        "dropped": dropped,
        "blocked": blocked,
    }


def detect_metric_drift(
    contracts: Sequence[Mapping[str, str]],
    *,
    canonical_layer: str = "context_set",
) -> list[dict[str, Any]]:
    """Detect normalized formula, status-filter, or join-key drift across semantic layers."""
    canonical = {c["metric"]: c for c in contracts if c.get("layer") == canonical_layer}
    findings: list[dict[str, Any]] = []
    for item in contracts:
        layer = item.get("layer", "")
        if layer == canonical_layer:
            continue
        metric = item["metric"]
        base = canonical.get(metric)
        if base is None:
            findings.append(
                {
                    "metric": metric,
                    "layer": layer,
                    "drifted_fields": ["missing_canonical_contract"],
                }
            )
            continue
        drifted = [
            field
            for field in ("formula", "required_status", "join_key")
            if _norm(item.get(field, "")) != _norm(base.get(field, ""))
        ]
        if drifted:
            findings.append({"metric": metric, "layer": layer, "drifted_fields": drifted})

    findings.sort(key=lambda row: (row["metric"], row["layer"]))
    return findings


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[LIVE] Semantic drift audit returned {len(rows)} comparison rows.")
    print(json.dumps(rows, indent=2, default=str))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    candidates = [
        {"name": f"asset_{i:02d}", "fqn": f"acme-prod.lakehouse_gold.tbl_{i:02d}", "priority": i, "schema_tokens": 150, "join_tokens": 60, "concept_tokens": 90, "golden_tokens": 100}
        for i in range(1, 13)
    ] + [
        {"name": "sys_cols", "fqn": "acme-prod.lakehouse_gold.INFORMATION_SCHEMA.COLUMNS", "priority": 0, "schema_tokens": 50}
    ]
    packed = pack_context_budget(candidates, soft_budget=4_500, output_format="yaml")
    assert len(packed["included"]) == 10
    assert len(packed["blocked"]) == 1
    assert len(packed["dropped"]) == 2

    drift = detect_metric_drift(
        [
            {"metric": "net_revenue_usd", "layer": "context_set", "formula": "SUM(total_usd - COALESCE(refund_usd, 0))", "required_status": "COMPLETED", "join_key": "customer_id"},
            {"metric": "net_revenue_usd", "layer": "lookml", "formula": "SUM(total_usd - COALESCE(refund_usd, 0))", "required_status": "COMPLETED", "join_key": "customer_id"},
            {"metric": "net_revenue_usd", "layer": "metricflow", "formula": "SUM(total_usd)", "required_status": "COMPLETED,SHIPPED", "join_key": "customer_id"},
        ]
    )
    assert len(drift) == 1 and drift[0]["layer"] == "metricflow"
    assert drift[0]["drifted_fields"] == ["formula", "required_status"]

    steps = (
        (
            "Budget Packing Verified",
            f"included={len(packed['included'])}/10, dropped={len(packed['dropped'])}, blocked_fqn={len(packed['blocked'])}, tokens={packed['tokens_used']}/{packed['soft_budget']}",
        ),
        (
            "Drift Detection Verified",
            f"flagged {drift[0]['layer']}.{drift[0]['metric']} ({', '.join(drift[0]['drifted_fields'])})",
        ),
    )
    return run_lesson_cli(
        lesson_id="09.1",
        title="Unified Semantic Layer Solution",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
