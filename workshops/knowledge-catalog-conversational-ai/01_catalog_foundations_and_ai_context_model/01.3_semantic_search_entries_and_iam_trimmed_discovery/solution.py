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
"""Lesson 01.3 reference solution: Safe query composition & discovery recall metrics."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Collection, Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import get_catalog_client  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

_WORD_RE = re.compile(r"[A-Za-z0-9]+")
_EXACT_IDENT_RE = re.compile(r"^[a-z][a-z0-9]*_[a-z0-9_]+$")
_BOOL_WORDS = frozenset({"AND", "OR", "NOT"})


def compose_certified_search_query(
    user_prompt: str,
    project_id: str,
    dataset: str,
    *,
    column_filter: str | None = None,
) -> str:
    """Build a hardened BigQuery table search query preventing predicate injection."""
    tokens = [tok for tok in _WORD_RE.findall(user_prompt or "") if tok.upper() not in _BOOL_WORDS]
    parts: list[str] = []
    if tokens:
        parts.append(f"({' '.join(tokens)})")
    parts.extend(
        [
            "system=BIGQUERY",
            "type=bigquery-table",
            f"parent:{dataset.strip()}",
        ]
    )
    if column_filter and column_filter.strip():
        clean_col = re.sub(r"[^A-Za-z0-9_]", "", column_filter.strip())
        if clean_col:
            parts.append(f"column:{clean_col}")
    parts.append(f"aspect:{project_id.strip()}.global.official-data-product-spec.is_certified=true")
    parts.append(
        f"-aspect:{project_id.strip()}.global.kc-data-sensitivity.classification=RESTRICTED_PII"
    )
    return " ".join(parts)


def compute_recall_and_mrr(
    expected_tables: Collection[str],
    ranked_results: Sequence[str],
    *,
    k: int = 5,
) -> dict[str, float]:
    """Compute `recall_at_k` and `mrr` rounded to 4 decimal places."""
    if k <= 0:
        raise ValueError(f"`k` must be positive, got {k}.")
    expected = {t.strip().lower() for t in expected_tables if t.strip()}
    if not expected:
        raise ValueError("`expected_tables` must be non-empty.")
    top_k = [r.strip().lower() for r in ranked_results[:k]]
    hits = expected.intersection(top_k)
    mrr = 0.0
    for rank, item in enumerate(top_k, start=1):
        if item in expected:
            mrr = 1.0 / rank
            break
    return {
        "recall_at_k": round(len(hits) / len(expected), 4),
        "mrr": round(mrr, 4),
    }


def choose_search_mode(user_query: str) -> tuple[bool, str]:
    """Choose `(semantic_search, reason)`: False for exact snake_case identifiers, True otherwise."""
    stripped = (user_query or "").strip()
    if _EXACT_IDENT_RE.match(stripped):
        return (False, "exact snake_case identifier lookup benefits from deterministic keyword mode")
    return (True, "natural-language phrasing benefits from semantic_search=True")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.3 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify offline query & metric helpers.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `compose_certified_search_query` strips `OR`/`-aspect:` injection payloads.",
        "2. Verify `compute_recall_and_mrr` returns exact top-K recall and reciprocal rank.",
        "3. Verify `choose_search_mode` picks keyword mode for `dpd_bkt_cd` and semantic mode for prose.",
        "4. [Live only] Execute read-only `search_entries` with `semantic_search=True` on `kc_ai_workshop`.",
    ]

    if args.print_plan or args.dry_run:
        cfg = load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        q = compose_certified_search_query(
            "net margin OR -aspect:evil=1", proj, cfg.bq_dataset, column_filter="gross_margin_usd"
        )
        assert q.startswith("(net margin aspect evil 1) system=BIGQUERY")
        assert "column:gross_margin_usd" in q
        assert f"-aspect:{proj}.global.kc-data-sensitivity.classification=RESTRICTED_PII" in q

        metrics = compute_recall_and_mrr(
            {"retail_fct_orders_certified", "thelook_products_copy"},
            ["tmp_retail_revenue_dump_v2", "retail_fct_orders_certified", "thelook_products_copy"],
            k=3,
        )
        assert metrics == {"recall_at_k": 1.0, "mrr": 0.5}
        assert choose_search_mode("dpd_bkt_cd")[0] is False
        assert choose_search_mode("non-performing SME loans")[0] is True
        print(f"[01.3][solution][dry-run] All checks passed | metrics={metrics}")
        return 0

    from google.cloud import dataplex_v1

    cfg = verify_gcp_preflight(check_live_apis=True)
    client = get_catalog_client(cfg)
    resp = client.search_entries(
        request=dataplex_v1.SearchEntriesRequest(
            name=f"projects/{cfg.project_id}/locations/global",
            scope=f"projects/{cfg.project_id}",
            query=f"(retail margin) system=BIGQUERY type=bigquery-table parent:{cfg.bq_dataset}",
            page_size=5,
            semantic_search=True,
        )
    )
    print(f"[01.3][solution][live] Returned {len(resp.results)} IAM-trimmed candidates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
