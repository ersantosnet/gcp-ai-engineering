# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_3: Enterprise policy grounding via Vertex AI RAG Engine (`VertexAiRagRetrieval`)."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.retrieval.vertex_ai_rag_retrieval import VertexAiRagRetrieval

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
RAG_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
RAG_CORPUS = (
    os.getenv("VERTEX_RAG_CORPUS", "").strip()
    or f"projects/my-project-id/locations/{RAG_REGION}/ragCorpora/thelook-policies"
)

thelook_rag_tool = VertexAiRagRetrieval(
    name="retrieve_thelook_policies",
    description="Retrieve grounded policy passages from the TheLook enterprise RAG corpus.",
    rag_resources=[{"rag_corpus": RAG_CORPUS}],
    similarity_top_k=3,
    vector_distance_threshold=0.5,
)

root_agent = LlmAgent(
    name="thelook_policy_rag_agent",
    model=MODEL_ID,
    description="TheLook policy advisor grounding return, pricing, and governance answers in Vertex AI RAG Engine.",
    instruction=(
        "ROLE:THELOOK_POLICY_RAG_AGENT Answer TheLook return, discount, and data governance questions "
        "strictly using passages retrieved from the policy corpus. Cite policy IDs and exact thresholds."
    ),
    tools=[thelook_rag_tool],
)
