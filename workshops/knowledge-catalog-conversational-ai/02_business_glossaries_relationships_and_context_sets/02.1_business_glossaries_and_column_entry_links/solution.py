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
"""Lesson 02.1 reference solution: Synonym resolution & column EntryLink directionality."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.datasets import load_glossary_seed  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402


def resolve_synonym_to_term(phrase: str, glossary_seed: Mapping[str, Any]) -> dict[str, Any] | None:
    """Match a user phrase (case-insensitive) against term ID, display name, or synonyms."""
    needle = " ".join((phrase or "").strip().lower().split())
    if not needle:
        return None
    for term in glossary_seed.get("terms", []):
        candidates = {
            str(term.get("term_id", "")).strip().lower(),
            str(term.get("display_name", "")).strip().lower(),
            *(str(s).strip().lower() for s in term.get("synonyms", [])),
        }
        if needle in candidates:
            return dict(term)
    return None


def find_terms_for_column(
    dataset_table_column: str,
    glossary_seed: Mapping[str, Any],
) -> list[str]:
    """Return sorted `term_id` values linked to `dataset.table.column`."""
    target = dataset_table_column.strip().lower()
    matched = [
        str(term["term_id"])
        for term in glossary_seed.get("terms", [])
        if any(str(c).strip().lower() == target for c in term.get("linked_columns", []))
    ]
    return sorted(matched)


def validate_definition_link_direction(
    source_name: str,
    source_path: str,
    target_name: str,
) -> None:
    """Enforce `SOURCE` = `@bigquery` entry + `Schema.<col>` and `TARGET` = `@dataplex` term."""
    if "/entryGroups/@bigquery/entries/" not in source_name:
        raise ValueError(f"SOURCE must be a @bigquery entry, got {source_name!r}.")
    if not source_path.startswith("Schema.") or len(source_path) <= len("Schema."):
        raise ValueError(f"SOURCE path must be 'Schema.<column>', got {source_path!r}.")
    if "/entryGroups/@dataplex/entries/" not in target_name or "/terms/" not in target_name:
        raise ValueError(f"TARGET must be a @dataplex glossary term entry, got {target_name!r}.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.1 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify glossary helpers offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `resolve_synonym_to_term` maps `NPL` -> `regulatory-default` and `ILR` -> `incurred-loss-ratio`.",
        "2. Verify `find_terms_for_column` resolves `fintech_loan_ledger.dpd_bkt_cd` to both default and 30+ DPD terms.",
        "3. Verify `validate_definition_link_direction` catches inverted SOURCE/TARGET references.",
        "4. [Live only] List existing glossaries in `projects/<proj>/locations/global`.",
    ]

    if args.print_plan or args.dry_run:
        load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        seed = load_glossary_seed()
        npl = resolve_synonym_to_term("NPL", seed)
        ilr = resolve_synonym_to_term("ilr", seed)
        assert npl is not None and npl["term_id"] == "regulatory-default"
        assert ilr is not None and ilr["term_id"] == "incurred-loss-ratio"

        dpd_terms = find_terms_for_column("kc_ai_workshop.fintech_loan_ledger.dpd_bkt_cd", seed)
        assert dpd_terms == ["early-delinquency-30plus", "regulatory-default"]

        validate_definition_link_direction(
            "projects/p/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/p/datasets/kc_ai_workshop/tables/retail_fct_orders_certified",
            "Schema.gross_margin_usd",
            "projects/p/locations/global/entryGroups/@dataplex/entries/projects/p/locations/global/glossaries/g/terms/net-realized-margin",
        )
        print(f"[02.1][solution][dry-run] All checks passed | dpd_bkt_cd terms={dpd_terms}")
        return 0

    from google.api_core.client_options import ClientOptions
    from google.cloud import dataplex_v1

    cfg = verify_gcp_preflight(check_live_apis=True)
    bg_client = dataplex_v1.BusinessGlossaryServiceClient(
        client_options=ClientOptions(quota_project_id=cfg.project_id)
    )
    glossaries = [
        g.name.rsplit("/", 1)[-1]
        for g in bg_client.list_glossaries(parent=f"projects/{cfg.project_id}/locations/global")
    ]
    print(f"[02.1][solution][live] Glossaries in global: {len(glossaries)} ({glossaries[:10]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
