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
"""Lesson 01.4 demo: `lookup_context` YAML compression, verified proto options & token budgets."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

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
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.plots import plot_context_compression  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.pricing import estimate_gemini_cost_usd  # noqa: E402

VERIFIED_OPTION_KEYS: frozenset[str] = frozenset({"format", "context_budget"})

BENCHMARK_TABLES: dict[str, dict[str, Any]] = {
    "retail_fct_orders_certified": {
        "description": "GOLD certified retail orders fact table joined with product unit cost. Exclude Cancelled and Returned statuses.",
        "columns": [
            ("order_id", "INT64", "Unique order key"),
            ("user_id", "INT64", "Customer surrogate key"),
            ("product_id", "INT64", "Product dimension key"),
            ("category", "STRING", "Product category"),
            ("brand", "STRING", "Product brand"),
            ("order_date", "DATE", "Order date"),
            ("status", "STRING", "Complete, Processing, Cancelled, or Returned"),
            ("region", "STRING", "Geographic sales region"),
            ("quantity", "INT64", "Units ordered"),
            ("sale_price", "FLOAT64", "Unit sale price USD"),
            ("unit_cost", "FLOAT64", "Unit product cost USD"),
            ("gross_margin_usd", "FLOAT64", "(sale_price - unit_cost) * quantity"),
            ("net_amount", "FLOAT64", "sale_price * quantity"),
        ],
        "tier": "GOLD",
        "kpi": "Net Realized Margin",
    },
    "fintech_loan_ledger": {
        "description": "Certified loan ledger with legacy code columns (dpd_bkt_cd, int_accr_bp, woff_flg).",
        "columns": [
            ("loan_id", "STRING", "Unique loan identifier"),
            ("acct_id", "STRING", "Account foreign key"),
            ("orig_dt", "DATE", "Origination date"),
            ("dpd_bkt_cd", "STRING", "B0 current, B1 1-29, B2 30-59, B3 60-89, B4 90+ DPD"),
            ("int_accr_bp", "INT64", "Annual interest rate in basis points (divide by 10000.0)"),
            ("woff_flg", "INT64", "1=charged off, 0=active"),
            ("prin_bal_usd", "FLOAT64", "Outstanding principal USD"),
            ("prod_seg_cd", "STRING", "SME, AUTO, MORTGAGE, PERSONAL"),
        ],
        "tier": "GOLD",
        "kpi": "Regulatory Default",
    },
    "ins_policy_master": {
        "description": "Certified active policy master with earned premium by line of business.",
        "columns": [
            ("policy_id", "STRING", "Unique policy identifier"),
            ("lob", "STRING", "AUTO, PROPERTY, LIABILITY, CYBER"),
            ("territory", "STRING", "US regional territory"),
            ("earned_premium_usd", "FLOAT64", "Earned premium USD"),
            ("effective_date", "DATE", "Policy effective date"),
        ],
        "tier": "GOLD",
        "kpi": "Incurred Loss Ratio",
    },
    "hc_encounters": {
        "description": "Synthetic non-PHI hospital encounter events for 30-day unplanned readmission KPIs.",
        "columns": [
            ("encounter_id", "STRING", "Unique encounter ID"),
            ("synthetic_member_key", "STRING", "Synthetic non-PHI member key"),
            ("provider_id", "STRING", "Facility foreign key"),
            ("discharge_date", "DATE", "Discharge date"),
            ("is_planned_transfer", "BOOL", "Exclude TRUE from unplanned readmission rate"),
            ("discharge_code", "STRING", "HOME, AMA, EXPIRED, HOSPICE"),
            ("length_of_stay_days", "INT64", "Stay duration in days"),
        ],
        "tier": "GOLD",
        "kpi": "30-Day Unplanned Readmission Rate",
    },
}


def estimate_tokens(text: str) -> int:
    """Estimate token count conservatively (~4 UTF-8 characters per token)."""
    return math.ceil(len(text) / 4) if text else 0


def validate_lookup_options(options: Mapping[str, str]) -> dict[str, str]:
    """Allow ONLY verified `LookupContextRequest.options` keys (`format`, `context_budget`).

    Rejects conceptual view labels (`BASIC`/`STANDARD`) and undocumented keys (`all_schema_fields`).
    """
    unknown = sorted(set(options.keys()) - VERIFIED_OPTION_KEYS)
    if unknown:
        raise ValueError(
            f"Unsupported LookupContextRequest.options keys {unknown}; "
            f"verified keys in google-cloud-dataplex==2.22.0 are {sorted(VERIFIED_OPTION_KEYS)}."
        )
    cleaned: dict[str, str] = {}
    if "format" in options:
        fmt = str(options["format"]).strip().lower()
        if fmt not in ALLOWED_LOOKUP_CONTEXT_FORMATS:
            raise ValueError(f"Unsupported format {fmt!r}; expected {sorted(ALLOWED_LOOKUP_CONTEXT_FORMATS)}.")
        cleaned["format"] = fmt
    if "context_budget" in options:
        budget = int(str(options["context_budget"]).strip())
        if budget <= 0:
            raise ValueError(f"`context_budget` must be positive, got {budget}.")
        cleaned["context_budget"] = str(budget)
    return cleaned


def measure_local_serialization_footprint(project_id: str, dataset: str) -> list[dict[str, Any]]:
    """Measure exact raw `dataplex_v1.Entry` JSON vs compact YAML token footprints offline."""
    from google.cloud import dataplex_v1
    from google.protobuf import struct_pb2

    rows: list[dict[str, Any]] = []
    for table, meta in BENCHMARK_TABLES.items():
        entry_name = build_bigquery_entry_name(project_id, "US", dataset, table)
        schema_struct = struct_pb2.Struct()
        schema_struct.update(
            {
                "fields": [
                    {
                        "name": col,
                        "dataType": dtype,
                        "mode": "NULLABLE",
                        "description": desc,
                        "metadataType": "PRIMITIVE",
                        "annotations": {"displayName": col, "sourceSystem": "BIGQUERY"},
                    }
                    for col, dtype, desc in meta["columns"]
                ]
            }
        )
        prod_struct = struct_pb2.Struct()
        prod_struct.update(
            {
                "tier": meta["tier"],
                "is_certified": True,
                "canonical_kpi": meta["kpi"],
                "steward_team": "data-platform-stewardship",
            }
        )
        entry = dataplex_v1.Entry(
            name=entry_name,
            entry_type="projects/dataplex-types/locations/global/entryTypes/bigquery-table",
            fully_qualified_name=f"bigquery:{project_id}.{dataset}.{table}",
            parent_entry=f"projects/{project_id}/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{project_id}/datasets/{dataset}",
            aspects={
                "dataplex-types.global.schema": dataplex_v1.Aspect(
                    aspect_type="projects/dataplex-types/locations/global/aspectTypes/schema",
                    data=schema_struct,
                ),
                f"{project_id}.global.official-data-product-spec": dataplex_v1.Aspect(
                    aspect_type=f"projects/{project_id}/locations/global/aspectTypes/official-data-product-spec",
                    data=prod_struct,
                ),
            },
        )
        raw_json = json.dumps(dataplex_v1.Entry.to_dict(entry), indent=2)
        compact_yaml = yaml.safe_dump(
            {
                "table": f"{dataset}.{table}",
                "tier": meta["tier"],
                "kpi": meta["kpi"],
                "summary": meta["description"],
                "columns": {col: f"{dtype} — {desc}" for col, dtype, desc in meta["columns"]},
            },
            sort_keys=False,
        )
        raw_toks = estimate_tokens(raw_json)
        yaml_toks = estimate_tokens(compact_yaml)
        rows.append(
            {
                "table": table,
                "raw_chars": len(raw_json),
                "yaml_chars": len(compact_yaml),
                "raw_tokens": raw_toks,
                "yaml_tokens": yaml_toks,
                "savings_pct": round((1.0 - yaml_toks / max(1, raw_toks)) * 100.0, 2),
            }
        )
    return rows


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return human-readable execution plan without invoking network APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        f"1. Verify `LookupContextRequest` resource bounds (`1 <= len <= {MAX_LOOKUP_CONTEXT_RESOURCES}`) and strict `options` keys (`format`, `context_budget`).",
        "2. Confirm conceptual labels (`BASIC`/`STANDARD`) and undocumented `all_schema_fields` are rejected.",
        f"3. Compare raw `Entry` JSON vs compact YAML token counts across 4 certified `{proj}.{cfg.bq_dataset}` tables and estimate 10,000-query `{DEFAULT_GEMINI_MODEL}` input costs.",
        "4. [Live only] Call `lookup_entry(EntryView.ALL)` vs `lookup_entry_context(output_format='yaml', context_budget=4000)` on `kc_ai_workshop` tables and optionally render `plot_context_compression` at `dpi=100`.",
    ]


def run_live(cfg: KcAiConfig, *, output_plot: Path | None = None) -> None:
    """Measure real `lookup_entry(EntryView.ALL)` vs `lookup_context(format='yaml')` footprints."""
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import dataplex_v1

    client = get_catalog_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}"
    labels: list[str] = []
    raw_tokens_list: list[int] = []
    ctx_tokens_list: list[int] = []

    for table in BENCHMARK_TABLES:
        entry_name = build_bigquery_entry_name(cfg.project_id, cfg.bq_location, cfg.bq_dataset, table)
        try:
            raw_entry = client.lookup_entry(
                request=dataplex_v1.LookupEntryRequest(
                    name=parent,
                    entry=entry_name,
                    view=dataplex_v1.EntryView.ALL,
                )
            )
            raw_json = json.dumps(dataplex_v1.Entry.to_dict(raw_entry), indent=2)
            ctx_resp = lookup_entry_context(
                client,
                project_id=cfg.project_id,
                location=cfg.dataplex_entry_location,
                resources=[entry_name],
                context=f"Analyze {BENCHMARK_TABLES[table]['kpi']} from {table}",
                output_format="yaml",
                context_budget=3500,
            )
            raw_t = estimate_tokens(raw_json)
            ctx_t = estimate_tokens(ctx_resp.context)
            pct = round((1.0 - ctx_t / max(1, raw_t)) * 100.0, 2)
            labels.append(table)
            raw_tokens_list.append(raw_t)
            ctx_tokens_list.append(ctx_t)
            print(
                f"[01.4][live] {table}: raw_tokens={raw_t} | lookup_context_yaml_tokens={ctx_t} "
                f"| reduction={pct}%"
            )
        except GoogleAPICallError as exc:
            print(f"[01.4][live] WARN {table}: {type(exc).__name__}: {exc}")

    if output_plot is not None and labels:
        plot_context_compression(labels, raw_tokens_list, ctx_tokens_list, output_path=output_plot)
        print(f"[01.4][live] Saved compression plot (dpi=100) to {output_plot}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 01.4: lookup_context YAML compression & token budgets."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Validate proto fields & local serialization benchmark.")
    parser.add_argument("--output-plot", type=Path, default=None, help="Optional PNG output path (dpi=100).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[01.4] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        from google.cloud import dataplex_v1

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        opts = validate_lookup_options({"format": "yaml", "context_budget": "4000"})
        sample_res = [
            build_bigquery_entry_name(proj, cfg.bq_location, cfg.bq_dataset, t)
            for t in BENCHMARK_TABLES
        ]
        req = dataplex_v1.LookupContextRequest(
            name=f"projects/{proj}/locations/{cfg.dataplex_entry_location}",
            resources=validate_lookup_context_resources(sample_res),
            context="Compute canonical KPIs across certified tables.",
            options=opts,
        )
        print(f"  OK LookupContextRequest: resources={len(req.resources)} options={dict(req.options)}")

        for bad_opt in ({"view": "STANDARD"}, {"all_schema_fields": "true"}):
            try:
                validate_lookup_options(bad_opt)
                return 1
            except ValueError as exc:
                print(f"  OK rejected unverified option {bad_opt}: {exc}")

        try:
            validate_lookup_context_resources([f"res-{i}" for i in range(11)])
            return 1
        except ValueError as exc:
            print(f"  OK rejected >10 resources: {exc}")

        rows = measure_local_serialization_footprint(proj, cfg.bq_dataset)
        total_raw = sum(r["raw_tokens"] for r in rows)
        total_yaml = sum(r["yaml_tokens"] for r in rows)
        for r in rows:
            print(
                f"  [local-serialization] {r['table']}: raw={r['raw_tokens']} tok "
                f"vs yaml={r['yaml_tokens']} tok (-{r['savings_pct']}%)"
            )
        raw_usd = estimate_gemini_cost_usd(
            DEFAULT_GEMINI_MODEL, input_tokens=total_raw * 10_000, output_tokens=0
        )
        yaml_usd = estimate_gemini_cost_usd(
            DEFAULT_GEMINI_MODEL, input_tokens=total_yaml * 10_000, output_tokens=0
        )
        print(
            f"  [10k queries @ {DEFAULT_GEMINI_MODEL}] raw=${raw_usd:.4f} vs yaml=${yaml_usd:.4f}"
        )
        if args.output_plot is not None:
            plot_context_compression(
                [r["table"] for r in rows],
                [r["raw_tokens"] for r in rows],
                [r["yaml_tokens"] for r in rows],
                output_path=args.output_plot,
            )
            print(f"  Saved plot (dpi=100) to {args.output_plot}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg, output_plot=args.output_plot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
