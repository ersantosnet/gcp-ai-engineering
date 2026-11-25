# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l04_5 (Optional D10): SpannerToolset SQL + vector similarity search."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeSpannerClient
from google.adk.tools.spanner.settings import (
    Capabilities,
    SpannerVectorStoreSettings,
)
from pydantic import ValidationError

if __package__:
    from .agent import root_agent, spanner_settings
else:
    from agent import root_agent, spanner_settings

LESSON_DIR = Path(__file__).resolve().parent
OWNER_TAG = "l04_5_spanner"
PROMPTS = (
    "Check our operational SHIPPED orders in Spanner and find the top 2 winter outerwear matches.",
)


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return FakeSpannerClient-backed read-only tools offline or live SpannerToolset agent."""
    if not offline:
        return root_agent.model_copy(deep=True)

    spanner = FakeSpannerClient(instance_id="adk-thelook-ops", database_id="thelook_orders")

    def spanner_execute_sql(sql: str) -> dict[str, Any]:
        """Offline read-only Spanner operational SQL query over seeded TheLook orders."""
        rows = spanner.execute_sql(sql)
        return {"mode": "[offline]", "rows": rows, "formatted": spanner.format_rows(rows)}

    def spanner_vector_store_similarity_search(query: str, top_k: int = 2) -> dict[str, Any]:
        """Offline cosine similarity search over seeded TheLook product embeddings."""
        # Deterministic 3D query embedding representing winter outerwear semantics
        q_vec = [0.94, 0.28, 0.14] if "winter" in query.lower() or "parka" in query.lower() else [0.15, 0.90, 0.20]
        matches = spanner.vector_similarity_search(q_vec, top_k=top_k)
        return {"mode": "[offline]", "query": query, "matches": matches}

    return root_agent.model_copy(
        update={"tools": [spanner_execute_sql, spanner_vector_store_similarity_search]},
        deep=True,
    )


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify invalid vector_length=0 raises ValidationError and capabilities stay DATA_READ only."""
    prefix = "[offline] " if offline else "[live] "
    assert spanner_settings.capabilities == [Capabilities.DATA_READ], (
        f"Expected read-only capabilities, got {spanner_settings.capabilities}"
    )
    try:
        SpannerVectorStoreSettings(
            project_id=cfg.project_id or "my-project-id",
            instance_id="adk-thelook-ops",
            database_id="thelook_orders",
            table_name="thelook_product_vectors",
            content_column="title",
            embedding_column="embedding",
            vector_length=0,
            vertex_ai_embedding_model_name="gemini-embedding-2",
        )
    except ValidationError as exc:
        return (
            f"{prefix}Break-It PASS: SpannerVectorStoreSettings(vector_length=0) raised "
            f"ValidationError ({exc.error_count()} error); capabilities verified as [Capabilities.DATA_READ]."
        )
    raise AssertionError("Expected Pydantic ValidationError for vector_length=0.")


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l04_5_spanner_operational_data_and_vector_search",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "spanner.googleapis.com"),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
