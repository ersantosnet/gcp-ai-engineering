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
"""Lesson 01.4 reference solution: Resource batching, strict options & token FinOps math."""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    ALLOWED_LOOKUP_CONTEXT_FORMATS,
    MAX_LOOKUP_CONTEXT_RESOURCES,
    build_bigquery_entry_name,
    get_catalog_client,
    lookup_entry_context,
    validate_lookup_context_resources,
)
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.pricing import estimate_gemini_cost_usd  # noqa: E402


def batch_context_resources(
    resources: Sequence[str],
    *,
    total_char_budget: int = 8000,
) -> list[tuple[list[str], int]]:
    """Deduplicate, sort deterministically, and split resources into batches of `<= 10`."""
    if total_char_budget <= 0:
        raise ValueError(f"`total_char_budget` must be positive, got {total_char_budget}.")
    unique_sorted = sorted({str(r).strip() for r in resources if str(r).strip()})
    if not unique_sorted:
        raise ValueError("`resources` must contain at least one non-empty entry name.")
    chunks = [
        validate_lookup_context_resources(unique_sorted[i : i + MAX_LOOKUP_CONTEXT_RESOURCES])
        for i in range(0, len(unique_sorted), MAX_LOOKUP_CONTEXT_RESOURCES)
    ]
    total_items = len(unique_sorted)
    result: list[tuple[list[str], int]] = []
    allocated = 0
    for idx, chunk in enumerate(chunks):
        if idx == len(chunks) - 1:
            budget = max(1, total_char_budget - allocated)
        else:
            budget = max(1, int(total_char_budget * (len(chunk) / total_items)))
            allocated += budget
        result.append((chunk, budget))
    return result


def build_verified_options(
    output_format: str = "yaml",
    context_budget: int | None = None,
    *,
    extra: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return validated `LookupContextRequest.options` allowing only `format` and `context_budget`."""
    if extra:
        disallowed = sorted(set(extra.keys()) - {"format", "context_budget"})
        if disallowed:
            raise ValueError(f"Unverified LookupContextRequest option keys: {disallowed}.")
    fmt = output_format.strip().lower()
    if fmt not in ALLOWED_LOOKUP_CONTEXT_FORMATS:
        raise ValueError(f"Unsupported format {output_format!r}.")
    opts: dict[str, str] = {"format": fmt}
    if context_budget is not None:
        if context_budget <= 0:
            raise ValueError("`context_budget` must be positive.")
        opts["context_budget"] = str(int(context_budget))
    return opts


def summarize_compression_savings(
    raw_text: str,
    context_text: str,
    *,
    queries_per_month: int = 10_000,
    model: str = DEFAULT_GEMINI_MODEL,
) -> dict[str, float | int]:
    """Compute estimated tokens (`ceil(len/4)`), percent reduction, and monthly USD saved."""
    raw_toks = math.ceil(len(raw_text) / 4) if raw_text else 0
    ctx_toks = math.ceil(len(context_text) / 4) if context_text else 0
    reduction_pct = round((1.0 - ctx_toks / max(1, raw_toks)) * 100.0, 2) if raw_toks else 0.0
    raw_usd = estimate_gemini_cost_usd(
        model, input_tokens=raw_toks * queries_per_month, output_tokens=0
    )
    ctx_usd = estimate_gemini_cost_usd(
        model, input_tokens=ctx_toks * queries_per_month, output_tokens=0
    )
    return {
        "raw_tokens": raw_toks,
        "context_tokens": ctx_toks,
        "reduction_pct": reduction_pct,
        "raw_monthly_usd": raw_usd,
        "context_monthly_usd": ctx_usd,
        "monthly_savings_usd": round(raw_usd - ctx_usd, 6),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.4 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline batching & FinOps checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `batch_context_resources` splits 14 entries into batches of 10 and 4 summing to budget.",
        "2. Verify `build_verified_options` rejects `all_schema_fields` and `view=BASIC`.",
        "3. Verify `summarize_compression_savings` computes exact token delta and USD savings.",
        "4. [Live only] Call `lookup_entry_context` on `retail_fct_orders_certified` in YAML format.",
    ]

    if args.print_plan or args.dry_run:
        load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        batches = batch_context_resources([f"entry-{i:02d}" for i in range(14)], total_char_budget=7000)
        assert [len(b[0]) for b in batches] == [10, 4]
        assert sum(b[1] for b in batches) == 7000
        assert build_verified_options("YAML", 3000) == {"format": "yaml", "context_budget": "3000"}
        for bad in ({"all_schema_fields": "true"}, {"view": "BASIC"}):
            try:
                build_verified_options("yaml", 3000, extra=bad)
                return 1
            except ValueError:
                pass
        stats = summarize_compression_savings("x" * 8000, "y" * 2000, queries_per_month=10_000)
        assert stats["reduction_pct"] == 75.0
        print(f"[01.4][solution][dry-run] All checks passed | stats={stats}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    client = get_catalog_client(cfg)
    entry_name = build_bigquery_entry_name(
        cfg.project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
    )
    resp = lookup_entry_context(
        client,
        project_id=cfg.project_id,
        location=cfg.dataplex_entry_location,
        resources=[entry_name],
        output_format="yaml",
        context_budget=3000,
    )
    print(f"[01.4][solution][live] Received YAML context chars={len(resp.context)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
