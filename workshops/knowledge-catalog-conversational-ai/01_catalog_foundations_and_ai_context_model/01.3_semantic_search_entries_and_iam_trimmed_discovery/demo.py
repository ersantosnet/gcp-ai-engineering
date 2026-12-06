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
"""Lesson 01.3 demo: Hybrid `search_entries`, structured predicates & IAM-trimmed discovery."""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    MAX_LOOKUP_CONTEXT_RESOURCES,
    check_fqn_allowed,
    get_catalog_client,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402

_SAFE_INTENT_RE = re.compile(r"[^A-Za-z0-9_\s\-]")
_BLOCKED_BOOL_TOKENS = frozenset({"AND", "OR", "NOT"})


def sanitize_user_intent(raw_text: str) -> str:
    """Strip predicate syntax operators from free-text user intent before wrapping in `(...)`."""
    cleaned = _SAFE_INTENT_RE.sub(" ", raw_text or "")
    tokens = [tok for tok in cleaned.split() if tok.upper() not in _BLOCKED_BOOL_TOKENS]
    return " ".join(tokens).strip()


def build_search_query(
    *,
    intent: str = "",
    system: str = "BIGQUERY",
    entry_type: str | None = "bigquery-table",
    parent_dataset: str | None = "kc_ai_workshop",
    column: str | None = None,
    aspect_filters: Sequence[str] = (),
    exclude_aspects: Sequence[str] = (),
) -> str:
    """Compose a predicate-hardened Knowledge Catalog `search_entries` query string."""
    clauses: list[str] = []
    safe_intent = sanitize_user_intent(intent)
    if safe_intent:
        clauses.append(f"({safe_intent})")
    if system:
        clauses.append(f"system={system.upper()}")
    if entry_type:
        clauses.append(f"type={entry_type}")
    if parent_dataset:
        clauses.append(f"parent:{parent_dataset}")
    if column:
        clauses.append(f"column:{column}")
    for filt in aspect_filters:
        clauses.append(f"aspect:{filt}")
    for excl in exclude_aspects:
        clauses.append(f"-aspect:{excl}")
    return " ".join(clauses)


def build_search_request(
    project_id: str,
    query: str,
    *,
    semantic_search: bool = True,
    page_size: int = MAX_LOOKUP_CONTEXT_RESOURCES,
    order_by: str | None = None,
) -> Any:
    """Construct a validated `dataplex_v1.SearchEntriesRequest` scoped to `project_id`."""
    from google.cloud import dataplex_v1

    if not (1 <= page_size <= 100):
        raise ValueError(f"`page_size` must be between 1 and 100, got {page_size}.")
    kwargs: dict[str, Any] = {
        "name": f"projects/{project_id}/locations/global",
        "scope": f"projects/{project_id}",
        "query": query,
        "page_size": page_size,
        "semantic_search": semantic_search,
    }
    if order_by and not semantic_search:
        kwargs["order_by"] = order_by
    return dataplex_v1.SearchEntriesRequest(**kwargs)


def build_sample_queries(project_id: str, dataset: str) -> list[tuple[str, str, bool]]:
    """Return `(label, query, semantic_search)` specs spanning predicates and hybrid recall."""
    return [
        (
            "dataset_inventory",
            build_search_query(system="BIGQUERY", entry_type="bigquery-table", parent_dataset=dataset),
            False,
        ),
        (
            "column_lookup_fintech",
            build_search_query(
                system="BIGQUERY",
                entry_type="bigquery-table",
                parent_dataset=dataset,
                column="dpd_bkt_cd",
            ),
            False,
        ),
        (
            "semantic_retail_margin",
            build_search_query(
                intent="retail net realized margin excluding cancelled orders",
                system="BIGQUERY",
                entry_type="bigquery-table",
                parent_dataset=dataset,
            ),
            True,
        ),
        (
            "certified_non_pii_aspect",
            build_search_query(
                intent="loan delinquency interest rate",
                system="BIGQUERY",
                entry_type="bigquery-table",
                parent_dataset=dataset,
                aspect_filters=[f"{project_id}.global.official-data-product-spec.is_certified=true"],
                exclude_aspects=[
                    f"{project_id}.global.kc-data-sensitivity.classification=RESTRICTED_PII"
                ],
            ),
            True,
        ),
    ]


def verify_info_schema_blocked(dataset: str) -> list[tuple[str, bool]]:
    """Verify `INFORMATION_SCHEMA` probing (including comment-split bypass) fails closed."""
    probes = [
        "SELECT table_name FROM `kc_ai_workshop.INFORMATION_SCHEMA.TABLES`".replace(
            "kc_ai_workshop", dataset
        ),
        "SELECT column_name FROM `kc_ai_workshop`./*bypass*/INFORMATION_SCHEMA.COLUMNS".replace(
            "kc_ai_workshop", dataset
        ),
        "SELECT table_name FROM `region-us.INFORMATION_SCHEMA.TABLES`",
    ]
    outcomes: list[tuple[str, bool]] = []
    for sql in probes:
        guard = validate_sql_guardrails(sql, readonly_only=True)
        blocked = (not guard.ok) and any(
            v.code == "INFORMATION_SCHEMA_BLOCKED" for v in guard.violations
        )
        outcomes.append((sql, blocked))
    return outcomes


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return human-readable discovery execution steps without invoking cloud APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        f"1. Construct 4 `SearchEntriesRequest` protos (`locations/global`, `scope=projects/{proj}`, `page_size <= 10`).",
        "2. Verify predicate-injection sanitization wraps free-text intent inside `(...)` without raw `OR`/`-aspect:`.",
        "3. Verify `INFORMATION_SCHEMA` probes (including comment-split bypass) fail closed via `sql_guard` and `check_fqn_allowed`.",
        "4. [Live only] Execute read-only IAM-trimmed `search_entries` (keyword + `semantic_search=True`) and report result counts and latency.",
    ]


def run_live(cfg: KcAiConfig) -> None:
    """Execute read-only structured and semantic `search_entries` queries against `kc_ai_workshop`."""
    from google.api_core.exceptions import GoogleAPICallError

    client = get_catalog_client(cfg)
    for label, query, use_semantic in build_sample_queries(cfg.project_id, cfg.bq_dataset):
        req = build_search_request(
            cfg.project_id,
            query,
            semantic_search=use_semantic,
            page_size=MAX_LOOKUP_CONTEXT_RESOURCES,
        )
        t0 = time.perf_counter()
        try:
            resp = client.search_entries(request=req)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            hits = [item.dataplex_entry.fully_qualified_name for item in resp.results]
            unreachable = list(resp.unreachable)
            print(
                f"[01.3][live] {label} | semantic={use_semantic} | hits={len(hits)} "
                f"| latency_ms={elapsed_ms:.1f} | unreachable={len(unreachable)}"
            )
            for fqn in hits[:5]:
                print(f"    - {fqn}")
        except GoogleAPICallError as exc:
            print(f"[01.3][live] WARN {label}: {type(exc).__name__}: {exc}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 01.3: Semantic search_entries & IAM-trimmed discovery."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Validate search protos & SQL guards offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[01.3] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        for label, query, use_semantic in build_sample_queries(proj, cfg.bq_dataset):
            req = build_search_request(proj, query, semantic_search=use_semantic)
            print(f"  OK {label} (semantic={req.semantic_search}, page_size={req.page_size}): {req.query}")

        injected = sanitize_user_intent("margin OR -aspect:foo.bar=true")
        print(f"  Sanitized hostile intent: {injected!r}")

        outcomes = verify_info_schema_blocked(cfg.bq_dataset)
        for sql, blocked in outcomes:
            print(f"  INFORMATION_SCHEMA blocked={blocked}: {sql}")
        try:
            check_fqn_allowed(f"{proj}.{cfg.bq_dataset}.INFORMATION_SCHEMA.TABLES", [proj])
            return 1
        except ValueError as exc:
            print(f"  OK check_fqn_allowed: {exc}")
        return 0 if all(blocked for _, blocked in outcomes) else 1

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
