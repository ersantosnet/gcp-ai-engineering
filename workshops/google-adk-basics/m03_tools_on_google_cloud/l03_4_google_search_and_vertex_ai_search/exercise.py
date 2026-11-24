#!/usr/bin/env python3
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
"""Learner exercise for Lesson l03_4: Google Search and Vertex AI Search Grounding."""

from __future__ import annotations

from google.adk.tools import VertexAiSearchTool


def build_datastore_resource_path(project_id: str, location: str, data_store_id: str) -> str:
    """Build the canonical Discovery Engine data store resource path.

    TODO:
      Validate that `project_id`, `location`, and `data_store_id` are non-empty,
      then return:
      `f"projects/{project_id}/locations/{location}/collections/default_collection/dataStores/{data_store_id}"`.
    """
    raise NotImplementedError("TODO: implement build_datastore_resource_path() in l03_4/exercise.py")


def build_policy_search_tool(data_store_path: str, max_results: int = 5) -> VertexAiSearchTool:
    """Validate `data_store_path` and `max_results` (1..20), returning `VertexAiSearchTool`.

    TODO:
      1. Raise `ValueError` if `not data_store_path.startswith("projects/")` or `"/dataStores/" not in data_store_path`.
      2. Raise `ValueError` if `not 1 <= max_results <= 20`.
      3. Return `VertexAiSearchTool(data_store_id=data_store_path, max_results=max_results)`.
    """
    raise NotImplementedError("TODO: implement build_policy_search_tool() in l03_4/exercise.py")


def run_checks() -> None:
    path = build_datastore_resource_path("my-project-id", "global", "thelook-policies-ds")
    assert path == "projects/my-project-id/locations/global/collections/default_collection/dataStores/thelook-policies-ds"
    tool = build_policy_search_tool(path, max_results=5)
    assert tool.data_store_id == path
    print("[OK] Lesson l03_4 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
