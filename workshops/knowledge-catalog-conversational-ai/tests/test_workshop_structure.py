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
"""Structural sanity tests for workshop hubs, skills, fixtures, and module layout."""

from __future__ import annotations

import json
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_MODULES: tuple[str, ...] = (
    "01_catalog_foundations_and_ai_context_model",
    "02_business_glossaries_relationships_and_context_sets",
    "03_data_quality_profiling_insights_and_lineage",
    "04_data_domains_products_and_event_governance",
    "05_managed_connectivity_and_cross_cloud_federation",
    "06_conversational_analytics_and_bigquery_data_agents",
    "07_gemini_enterprise_federated_search_and_a2a",
    "08_adk_agents_hosted_mcp_and_safety_gates",
    "09_eval_finops_context_testing_and_capstone",
)


def test_core_files_and_skills_present() -> None:
    for rel in (
        "README.md",
        "INSTRUCTOR_GUIDE.md",
        "pyproject.toml",
        ".env.example",
        ".gitignore",
        "00_setup_and_knowledge_catalog_compass.ipynb",
        "skills/knowledge-catalog-governance/SKILL.md",
        "skills/data-context-verifier/SKILL.md",
        "references/README.md",
        "data/kc_ai_docs_urls.json",
        "data/seed_kc_mesh.sql",
        "data/eval_golden_20.jsonl",
    ):
        assert (WORKSHOP_ROOT / rel).is_file(), f"Missing required file: {rel}"
    assert not (WORKSHOP_ROOT / "kc_ai_lab" / "offline.py").exists()


def test_modules_and_hub_directories_present() -> None:
    for mod in EXPECTED_MODULES:
        assert (WORKSHOP_ROOT / mod / "README.md").is_file(), f"Missing {mod}/README.md"
    for hub in ("lectures", "architectures", "cheatsheets", "slides", "references"):
        assert (WORKSHOP_ROOT / hub / "README.md").is_file(), f"Missing {hub}/README.md"
    manifest = json.loads((WORKSHOP_ROOT / "data" / "kc_ai_docs_urls.json").read_text(encoding="utf-8"))
    assert manifest["http_verified"] is True and len(manifest["urls"]) == 471
