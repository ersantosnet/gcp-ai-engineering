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
"""Lesson 07.4 demo: Keyword-only `CheckGroundingClient`, glossary `FactChunk`s, and A2UI bridge."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.integrations.discovery_engine import (  # noqa: E402
    CheckGroundingClient,
    FactChunk,
    GroundingLimits,
    GroundingResult,
    GroundingStatus,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import load_glossary_seed  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

MAX_GROUNDING_FACTS: int = 200
MAX_GROUNDING_TOKENS: int = 4_096
DEFAULT_CITATION_THRESHOLD: float = 0.6
SUPPORTED_A2UI_VERSIONS: frozenset[str] = frozenset({"0.8", "0.9"})

SAMPLE_ANSWER = (
    "Net Realized Margin is computed as SUM((sale_price - unit_cost) * quantity) over "
    "kc_ai_workshop.retail_fct_orders_certified, strictly excluding Cancelled and Returned orders. "
    "Regulatory Default in fintech_loan_ledger requires dpd_bkt_cd = 'B4' (90+ days past due) "
    "or woff_flg = 1, whereas 30+ DPD includes buckets B2, B3, and B4."
)


def estimate_token_count(text: str) -> int:
    """Fast conservative character-to-token estimate (~4 chars/token) for pre-flight gating."""
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, (len(cleaned) + 3) // 4)


def build_glossary_fact_chunks(max_facts: int = MAX_GROUNDING_FACTS) -> list[FactChunk]:
    """Convert `data/glossary_seed.json` terms into keyword-only `FactChunk` objects."""
    if isinstance(max_facts, bool) or not (1 <= max_facts <= MAX_GROUNDING_FACTS):
        raise ValueError(f"`max_facts` must be in 1..{MAX_GROUNDING_FACTS}, got {max_facts!r}.")
    seed = load_glossary_seed()
    chunks: list[FactChunk] = []
    for term in seed.get("terms", ()):
        if len(chunks) >= max_facts:
            break
        synonyms = ", ".join(str(s) for s in term.get("synonyms", ()))
        cols = ", ".join(str(c) for c in term.get("linked_columns", ()))
        fact_text = f"{term['display_name']}: {term['description']}"
        if synonyms:
            fact_text += f" Synonyms: {synonyms}."
        if cols:
            fact_text += f" Linked columns: {cols}."
        chunks.append(
            FactChunk(
                text=fact_text,
                title=str(term["display_name"]),
                attributes={
                    "category_id": str(term.get("category_id", "")),
                    "term_id": str(term.get("term_id", "")),
                    "source": "knowledge_catalog_glossary",
                },
            )
        )
    return chunks


def create_grounding_client(
    *,
    project_id: str | None = None,
    location: str = "global",
    grounding_config: str = "default_grounding_config",
    citation_threshold: float = DEFAULT_CITATION_THRESHOLD,
    enable_claim_level_score: bool = True,
    max_facts: int = MAX_GROUNDING_FACTS,
) -> CheckGroundingClient:
    """Instantiate `CheckGroundingClient` strictly via keyword arguments."""
    if not (0.0 <= citation_threshold <= 1.0):
        raise ValueError(f"`citation_threshold` must be in [0.0, 1.0], got {citation_threshold!r}.")
    if isinstance(max_facts, bool) or not (1 <= max_facts <= MAX_GROUNDING_FACTS):
        raise ValueError(f"`max_facts` must be in 1..{MAX_GROUNDING_FACTS}, got {max_facts!r}.")
    return CheckGroundingClient(
        project_id=project_id,
        location=location,
        grounding_config=grounding_config,
        citation_threshold=citation_threshold,
        enable_claim_level_score=enable_claim_level_score,
        limits=GroundingLimits(max_facts=max_facts),
    )


def build_a2ui_surface(
    *,
    answer_text: str,
    result: GroundingResult | None,
    fact_titles: Sequence[str],
    schema_version: str = "0.9",
    citation_threshold: float = DEFAULT_CITATION_THRESHOLD,
) -> dict[str, Any]:
    """Build a declarative A2UI (`v0.8` or `v0.9`) JSON card without raw HTML/JS."""
    if schema_version not in SUPPORTED_A2UI_VERSIONS:
        raise ValueError(
            f"Unsupported A2UI schema_version {schema_version!r}; expected {sorted(SUPPORTED_A2UI_VERSIONS)}."
        )
    if result is None:
        badge_label = "PENDING_LIVE_CHECK"
        severity = "info"
        score_val: float | None = None
    elif (
        result.status is GroundingStatus.OK
        and result.support_score is not None
        and result.support_score >= citation_threshold
    ):
        badge_label = f"GROUNDED ({result.support_score:.2f})"
        severity = "success"
        score_val = round(float(result.support_score), 4)
    else:
        badge_label = f"REVIEW_REQUIRED ({result.status.value})"
        severity = "warning"
        score_val = round(float(result.support_score), 4) if result.support_score is not None else None

    return {
        "a2uiVersion": schema_version,
        "surfaceId": "kc-ai-grounded-answer",
        "components": [
            {
                "id": "root-card",
                "type": "Card",
                "props": {"title": "Governed Analytics Answer", "elevation": 1},
                "children": ["status-badge", "answer-body", "citations-list"],
            },
            {
                "id": "status-badge",
                "type": "Badge",
                "props": {"label": badge_label, "severity": severity, "supportScore": score_val},
            },
            {
                "id": "answer-body",
                "type": "Text",
                "props": {"content": answer_text, "format": "plain"},
            },
            {
                "id": "citations-list",
                "type": "List",
                "props": {"heading": "Knowledge Catalog Evidence", "items": list(fact_titles)},
            },
        ],
    }


async def run_live_grounding_check(cfg: KcAiConfig, answer_text: str) -> dict[str, Any]:
    """Execute live `CheckGroundingClient.check_grounding_async` with deterministic cleanup."""
    facts = build_glossary_fact_chunks()
    est_tokens = estimate_token_count(answer_text)
    if est_tokens > MAX_GROUNDING_TOKENS:
        raise ValueError(
            f"Answer estimate ({est_tokens} tokens) exceeds {MAX_GROUNDING_TOKENS}-token cap."
        )
    client = create_grounding_client(project_id=cfg.project_id, location="global")
    try:
        result = await client.check_grounding_async(answer_candidate=answer_text, facts=facts)
    finally:
        await client.close()

    surface = build_a2ui_surface(
        answer_text=answer_text,
        result=result,
        fact_titles=[f.title or "glossary-fact" for f in facts],
        schema_version="0.9",
    )
    return {
        "project": cfg.masked_project_id,
        "status": result.status.value,
        "support_score": result.support_score,
        "num_claims": result.num_claims,
        "num_facts_evaluated": result.num_facts_evaluated,
        "error": result.error,
        "a2ui_surface": surface,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print grounding & A2UI plan.")
    parser.add_argument("--dry-run", action="store_true", help="Verify kw-only client, limits, and A2UI.")
    parser.add_argument("--answer", default=SAMPLE_ANSWER, help="Candidate narrative to verify.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        _ = load_config()
        facts = build_glossary_fact_chunks()
        est_tokens = estimate_token_count(args.answer)
        assert est_tokens <= MAX_GROUNDING_TOKENS

        # Confirm strictly keyword-only CheckGroundingClient.__init__.
        try:
            CheckGroundingClient("example-project")  # type: ignore[misc]
        except TypeError:
            positional_rejected = True
        else:
            raise AssertionError("CheckGroundingClient must reject positional arguments.")

        client = create_grounding_client(project_id="example-project", location="global")
        assert client is not None
        surface = build_a2ui_surface(
            answer_text=args.answer,
            result=None,
            fact_titles=[f.title or "glossary-fact" for f in facts],
            schema_version="0.9",
        )
        report = {
            "lesson": "07.4",
            "keyword_only_enforced": positional_rejected,
            "max_facts_limit": GroundingLimits().max_facts,
            "max_token_cap": MAX_GROUNDING_TOKENS,
            "fact_chunks_loaded": len(facts),
            "estimated_answer_tokens": est_tokens,
            "grounding_statuses": [s.value for s in GroundingStatus],
            "a2ui_surface": surface,
        }
        print(json.dumps(report, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("discoveryengine.googleapis.com",),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    outcome = asyncio.run(run_live_grounding_check(cfg, args.answer))
    print(json.dumps(outcome, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
