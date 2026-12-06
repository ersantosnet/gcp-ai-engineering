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
"""Multi-query semantic Discovery Agent over Knowledge Catalog `search_entries` & `lookup_context`."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.cloud import dataplex_v1
from kc_ai_lab.catalog_ops import (
    get_catalog_client,
    lookup_entry_context,
    validate_lookup_context_resources,
)
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, load_config


def search_catalog_entries(query: str, page_size: int = 8) -> dict[str, Any]:
    """Run semantic `search_entries` scoped to the configured project and return ranked candidates."""
    cfg = load_config()
    client = get_catalog_client(cfg)
    req = dataplex_v1.SearchEntriesRequest(
        name=f"projects/{cfg.project_id}/locations/global",
        query=query,
        page_size=min(max(1, page_size), 20),
        semantic_search=True,
    )
    hits = [
        {
            "entry": item.dataplex_entry.name,
            "fqn": item.dataplex_entry.fully_qualified_name,
            "entry_type": item.dataplex_entry.entry_type,
        }
        for item in client.search_entries(request=req)
    ]
    return {"query": query, "count": len(hits), "entries": hits}


def fetch_compressed_context(resources: list[str], prompt_hint: str = "", budget: int = 4000) -> dict[str, Any]:
    """Retrieve YAML-compressed `lookup_context` for at most 10 candidate Dataplex entry names."""
    cfg = load_config()
    validated = validate_lookup_context_resources(resources)
    client = get_catalog_client(cfg)
    resp = lookup_entry_context(
        client,
        cfg.project_id,
        cfg.dataplex_entry_location,
        validated,
        context=prompt_hint or None,
        output_format="yaml",
        context_budget=budget,
    )
    return {"resource_count": len(validated), "context_yaml": resp.context}


root_agent = LlmAgent(
    name="knowledge_catalog_discovery_agent",
    model=DEFAULT_GEMINI_MODEL,
    description="Discovers and reranks certified enterprise assets via Knowledge Catalog semantic search and lookup_context.",
    instruction=(
        "You are the Knowledge Catalog Discovery Agent. Decompose analytical questions into scoped "
        "search_catalog_entries calls (semantic_search=True), filter out BRONZE_ADHOC traps and "
        "RESTRICTED_PII assets, and compress at most 10 selected entries with fetch_compressed_context "
        "in YAML format. Never suggest querying INFORMATION_SCHEMA."
    ),
    tools=[search_catalog_entries, fetch_compressed_context],
)
