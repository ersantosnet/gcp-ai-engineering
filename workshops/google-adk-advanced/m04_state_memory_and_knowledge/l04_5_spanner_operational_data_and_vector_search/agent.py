# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_5 (Optional D10): Read-only Cloud Spanner SQL and gemini-embedding-2 vector search."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.spanner import SpannerToolset
from google.adk.tools.spanner.settings import (
    Capabilities,
    QueryResultMode,
    SpannerToolSettings,
    SpannerVectorStoreSettings,
)

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "").strip() or "gemini-embedding-2"
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
SPANNER_INSTANCE = os.getenv("SPANNER_INSTANCE_ID", "").strip() or "adk-thelook-ops"
SPANNER_DATABASE = os.getenv("SPANNER_DATABASE_ID", "").strip() or "thelook_orders"

spanner_vector_settings = SpannerVectorStoreSettings(
    project_id=PROJECT_ID,
    instance_id=SPANNER_INSTANCE,
    database_id=SPANNER_DATABASE,
    table_name="thelook_product_vectors",
    content_column="title",
    embedding_column="embedding",
    vector_length=768,
    vertex_ai_embedding_model_name=EMBEDDING_MODEL,
    selected_columns=["product_id", "title"],
    nearest_neighbors_algorithm="EXACT_NEAREST_NEIGHBORS",
    distance_type="COSINE",
    top_k=3,
)

spanner_settings = SpannerToolSettings(
    capabilities=[Capabilities.DATA_READ],
    max_executed_query_result_rows=50,
    query_result_mode=QueryResultMode.DICT_LIST,
    vector_store_settings=spanner_vector_settings,
)

thelook_spanner_toolset = SpannerToolset(spanner_tool_settings=spanner_settings)

root_agent = LlmAgent(
    name="thelook_spanner_ops_agent",
    model=MODEL_ID,
    description="TheLook operational order and product vector-search agent over read-only Cloud Spanner.",
    instruction=(
        "ROLE:THELOOK_SPANNER_OPS_AGENT Look up operational order statuses with read-only Spanner SQL "
        "and recommend semantically similar TheLook products via cosine vector similarity search."
    ),
    tools=[thelook_spanner_toolset],
)
