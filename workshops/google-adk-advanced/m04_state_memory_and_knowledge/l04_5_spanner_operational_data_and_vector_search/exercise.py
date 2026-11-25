# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l04_5: Read-only SpannerVectorStoreSettings with gemini-embedding-2."""

from __future__ import annotations

from google.adk.tools.spanner.settings import SpannerVectorStoreSettings


def build_spanner_vector_settings(
    project_id: str,
    instance_id: str,
    database_id: str,
    *,
    vector_length: int = 768,
) -> SpannerVectorStoreSettings:
    """Create a validated `SpannerVectorStoreSettings` pinned to `gemini-embedding-2` and `COSINE`.

    TODO:
      1. Validate `project_id`, `instance_id`, and `database_id` are non-empty and `vector_length > 0`.
      2. Construct and return `SpannerVectorStoreSettings` targeting `table_name="thelook_product_vectors"`,
         `content_column="title"`, `embedding_column="embedding"`, `vector_length=vector_length`,
         `vertex_ai_embedding_model_name="gemini-embedding-2"`, `distance_type="COSINE"`,
         `nearest_neighbors_algorithm="EXACT_NEAREST_NEIGHBORS"`, `top_k=3`.
    """
    raise NotImplementedError("TODO: Implement build_spanner_vector_settings in l04_5/exercise.py")


def run_checks() -> None:
    settings = build_spanner_vector_settings("my-project-id", "adk-thelook-ops", "thelook_orders")
    assert settings.vertex_ai_embedding_model_name == "gemini-embedding-2"
    assert settings.distance_type == "COSINE"
    assert settings.vector_length == 768


if __name__ == "__main__":
    run_checks()
