# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l04_5: Read-only SpannerVectorStoreSettings with gemini-embedding-2."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode
from google.adk.tools.spanner.settings import SpannerVectorStoreSettings


def build_spanner_vector_settings(
    project_id: str,
    instance_id: str,
    database_id: str,
    *,
    vector_length: int = 768,
) -> SpannerVectorStoreSettings:
    """Return validated `SpannerVectorStoreSettings` pinned to `gemini-embedding-2` and `COSINE`."""
    proj, inst, db = project_id.strip(), instance_id.strip(), database_id.strip()
    if not proj or not inst or not db:
        raise ValueError("project_id, instance_id, and database_id must all be non-empty.")
    if vector_length <= 0:
        raise ValueError(f"vector_length must be > 0, got {vector_length}.")
    return SpannerVectorStoreSettings(
        project_id=proj,
        instance_id=inst,
        database_id=db,
        table_name="thelook_product_vectors",
        content_column="title",
        embedding_column="embedding",
        vector_length=vector_length,
        vertex_ai_embedding_model_name="gemini-embedding-2",
        selected_columns=["product_id", "title"],
        nearest_neighbors_algorithm="EXACT_NEAREST_NEIGHBORS",
        distance_type="COSINE",
        top_k=3,
    )


def run_checks(offline: bool = True) -> None:
    settings = build_spanner_vector_settings("my-project-id", "adk-thelook-ops", "thelook_orders", vector_length=768)
    assert settings.vertex_ai_embedding_model_name == "gemini-embedding-2"
    assert settings.distance_type == "COSINE"
    assert settings.vector_length == 768
    try:
        build_spanner_vector_settings("my-project-id", "adk-thelook-ops", "thelook_orders", vector_length=0)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for vector_length=0.")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l04_5 solution checks passed: model={settings.vertex_ai_embedding_model_name}, dim={settings.vector_length}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_5 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
