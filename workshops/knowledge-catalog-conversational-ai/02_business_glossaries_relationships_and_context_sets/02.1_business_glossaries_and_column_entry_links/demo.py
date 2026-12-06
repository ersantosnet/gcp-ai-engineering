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
"""Lesson 02.1 demo: Business Glossaries, column `EntryLink`s & `lookup_entry_links`."""

from __future__ import annotations

import argparse
import sys
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    get_catalog_client,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import load_glossary_seed  # noqa: E402
from kc_ai_lab.ledger import record_resource  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.teardown import teardown_owner  # noqa: E402

ENTRY_LINK_TYPES: dict[str, str] = {
    "definition": "projects/dataplex-types/locations/global/entryLinkTypes/definition",
    "synonym": "projects/dataplex-types/locations/global/entryLinkTypes/synonym",
    "related": "projects/dataplex-types/locations/global/entryLinkTypes/related",
}


def build_glossary_term_entry_name(
    project_id: str,
    glossary_id: str,
    term_id: str,
    *,
    location: str = "global",
) -> str:
    """Build the synced `@dataplex` catalog entry path backing a `GlossaryTerm`."""
    loc = location.strip().lower()
    return (
        f"projects/{project_id}/locations/{loc}/entryGroups/@dataplex/entries/"
        f"projects/{project_id}/locations/{loc}/glossaries/{glossary_id}/terms/{term_id}"
    )


def build_column_definition_link(
    project_id: str,
    bq_location: str,
    glossary_id: str,
    term_id: str,
    linked_column: str,
    *,
    link_type: str = "definition",
) -> Any:
    """Build a directed `EntryLink` connecting a BigQuery column (`SOURCE`) to a term (`TARGET`)."""
    from google.cloud import dataplex_v1

    if link_type not in ENTRY_LINK_TYPES:
        raise ValueError(f"Unsupported link_type {link_type!r}; expected {sorted(ENTRY_LINK_TYPES)}.")
    parts = linked_column.split(".")
    if len(parts) != 3:
        raise ValueError(f"Expected `dataset.table.column`, got {linked_column!r}.")
    dataset, table, column = parts
    table_entry = build_bigquery_entry_name(project_id, bq_location, dataset, table)
    term_entry = build_glossary_term_entry_name(project_id, glossary_id, term_id)

    ref_cls = dataplex_v1.EntryLink.EntryReference
    return dataplex_v1.EntryLink(
        entry_link_type=ENTRY_LINK_TYPES[link_type],
        entry_references=[
            ref_cls(name=table_entry, path=f"Schema.{column}", type_=ref_cls.Type.SOURCE),
            ref_cls(name=term_entry, type_=ref_cls.Type.TARGET),
        ],
    )


def build_term_relation_link(
    project_id: str,
    glossary_id: str,
    source_term_id: str,
    target_term_id: str,
    *,
    link_type: str = "related",
) -> Any:
    """Build a `synonym` or `related` `EntryLink` between two glossary terms."""
    from google.cloud import dataplex_v1

    if link_type not in {"synonym", "related"}:
        raise ValueError(f"Term-to-term link_type must be synonym or related, got {link_type!r}.")
    ref_cls = dataplex_v1.EntryLink.EntryReference
    return dataplex_v1.EntryLink(
        entry_link_type=ENTRY_LINK_TYPES[link_type],
        entry_references=[
            ref_cls(
                name=build_glossary_term_entry_name(project_id, glossary_id, source_term_id),
                type_=ref_cls.Type.UNSPECIFIED,
            ),
            ref_cls(
                name=build_glossary_term_entry_name(project_id, glossary_id, target_term_id),
                type_=ref_cls.Type.UNSPECIFIED,
            ),
        ],
    )


def compile_glossary_seed(
    seed: Mapping[str, Any],
    project_id: str,
    bq_location: str,
) -> dict[str, int]:
    """Compile `data/glossary_seed.json` into `dataplex_v1` protos and validate synonym uniqueness."""
    from google.cloud import dataplex_v1

    glossary_id = str(seed["glossary_id"])
    _ = dataplex_v1.Glossary(
        display_name=str(seed["display_name"]),
        description=str(seed["description"]),
    )
    categories = seed.get("categories", [])
    category_ids = {str(c["category_id"]) for c in categories}
    for cat in categories:
        _ = dataplex_v1.GlossaryCategory(
            display_name=str(cat["display_name"]),
            description=str(cat.get("description", "")),
            parent=f"projects/{project_id}/locations/global/glossaries/{glossary_id}",
        )

    seen_synonyms: dict[str, str] = {}
    column_links = 0
    for term in seed.get("terms", []):
        cat_id = str(term["category_id"])
        if cat_id not in category_ids:
            raise ValueError(f"Term {term['term_id']!r} references unknown category {cat_id!r}.")
        _ = dataplex_v1.GlossaryTerm(
            display_name=str(term["display_name"]),
            description=str(term["description"]),
            parent=(
                f"projects/{project_id}/locations/global/glossaries/{glossary_id}"
                f"/categories/{cat_id}"
            ),
        )
        for syn in term.get("synonyms", []):
            norm = str(syn).strip().lower()
            if norm in seen_synonyms and seen_synonyms[norm] != term["term_id"]:
                raise ValueError(
                    f"Duplicate synonym {syn!r} shared by {seen_synonyms[norm]!r} and {term['term_id']!r}."
                )
            seen_synonyms[norm] = str(term["term_id"])
        for col in term.get("linked_columns", []):
            _ = build_column_definition_link(
                project_id,
                bq_location,
                glossary_id,
                str(term["term_id"]),
                str(col),
                link_type=str(term.get("entry_link_type", "definition")),
            )
            column_links += 1

    term_links = 0
    for tl in seed.get("term_links", []):
        _ = build_term_relation_link(
            project_id,
            glossary_id,
            str(tl["source_term_id"]),
            str(tl["target_term_id"]),
            link_type=str(tl.get("link_type", "related")),
        )
        term_links += 1

    return {
        "categories": len(categories),
        "terms": len(seed.get("terms", [])),
        "unique_synonyms": len(seen_synonyms),
        "column_links": column_links,
        "term_links": term_links,
    }


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return execution steps without invoking cloud APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        "1. Load `data/glossary_seed.json` via `kc_ai_lab.datasets.load_glossary_seed()`.",
        "2. Compile `Glossary`, `GlossaryCategory`, `GlossaryTerm`, and `EntryLink` (`definition`, `synonym`, `related`) protos and check synonym uniqueness.",
        "3. Construct `LookupEntryLinksRequest` specs for both `EntryMode.SOURCE` (column -> terms) and `EntryMode.TARGET` (term -> columns).",
        f"4. [Live only] Create an ephemeral glossary, category, and term in `{proj}` (`global`), query `lookup_entry_links`, and tear down cleanly via `teardown_owner` in `finally:`.",
    ]


def run_live(cfg: KcAiConfig) -> None:
    """Create ephemeral glossary hierarchy, inspect links, and clean up in reverse order."""
    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import dataplex_v1

    suffix = uuid.uuid4().hex[:6]
    owner_tag = f"lesson_02_1_{suffix}"
    glossary_id = f"kc-ai-gloss-{suffix}"
    opts = ClientOptions(quota_project_id=cfg.project_id)
    bg_client = dataplex_v1.BusinessGlossaryServiceClient(client_options=opts)
    cat_client = get_catalog_client(cfg)
    seed = load_glossary_seed()
    first_cat = seed["categories"][0]
    first_term = seed["terms"][0]

    try:
        glossary = bg_client.create_glossary(
            request=dataplex_v1.CreateGlossaryRequest(
                parent=f"projects/{cfg.project_id}/locations/global",
                glossary_id=glossary_id,
                glossary=dataplex_v1.Glossary(
                    display_name=f"{seed['display_name']} ({suffix})",
                    description=seed["description"],
                ),
            )
        ).result(timeout=120)
        record_resource("glossary", glossary.name, owner_tag=owner_tag)
        print(f"[02.1][live] Created ephemeral glossary: {glossary_id}")

        category = bg_client.create_glossary_category(
            request=dataplex_v1.CreateGlossaryCategoryRequest(
                parent=glossary.name,
                category_id=first_cat["category_id"],
                category=dataplex_v1.GlossaryCategory(
                    display_name=first_cat["display_name"],
                    description=first_cat["description"],
                    parent=glossary.name,
                ),
            )
        )
        record_resource("glossary_category", category.name, owner_tag=owner_tag)

        term = bg_client.create_glossary_term(
            request=dataplex_v1.CreateGlossaryTermRequest(
                parent=glossary.name,
                term_id=first_term["term_id"],
                term=dataplex_v1.GlossaryTerm(
                    display_name=first_term["display_name"],
                    description=first_term["description"],
                    parent=category.name,
                ),
            )
        )
        record_resource("glossary_term", term.name, owner_tag=owner_tag)
        print(f"[02.1][live] Created category={first_cat['category_id']} term={first_term['term_id']}")

        table_entry = build_bigquery_entry_name(
            cfg.project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
        )
        links_resp = cat_client.lookup_entry_links(
            request=dataplex_v1.LookupEntryLinksRequest(
                name=f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}",
                entry=table_entry,
                entry_mode=dataplex_v1.LookupEntryLinksRequest.EntryMode.SOURCE,
                entry_link_types=[ENTRY_LINK_TYPES["definition"]],
            )
        )
        print(
            "[02.1][live] Existing SOURCE definition links on retail_fct_orders_certified: "
            f"{len(links_resp.entry_links)}"
        )
    except GoogleAPICallError as exc:
        print(f"[02.1][live] API warning ({type(exc).__name__}): {exc}")
    finally:
        report = teardown_owner(owner_tag, cfg)
        print(
            f"[02.1][live] Teardown complete: deleted={len(report.deleted)} "
            f"failed={len(report.failed)} remaining={report.remaining_active}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.1: Business Glossaries & column EntryLinks."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Compile seed JSON & EntryLinks offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[02.1] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        from google.cloud import dataplex_v1

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        seed = load_glossary_seed()
        summary = compile_glossary_seed(seed, proj, cfg.bq_location)
        print(f"  OK compiled glossary_seed.json: {summary}")
        table_entry = build_bigquery_entry_name(
            proj, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
        )
        req_src = dataplex_v1.LookupEntryLinksRequest(
            name=f"projects/{proj}/locations/{cfg.dataplex_entry_location}",
            entry=table_entry,
            entry_mode=dataplex_v1.LookupEntryLinksRequest.EntryMode.SOURCE,
            entry_link_types=[ENTRY_LINK_TYPES["definition"]],
        )
        req_tgt = dataplex_v1.LookupEntryLinksRequest(
            name=f"projects/{proj}/locations/global",
            entry=build_glossary_term_entry_name(proj, seed["glossary_id"], "net-realized-margin"),
            entry_mode=dataplex_v1.LookupEntryLinksRequest.EntryMode.TARGET,
        )
        print(f"  OK LookupEntryLinksRequest modes: {req_src.entry_mode.name}, {req_tgt.entry_mode.name}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
