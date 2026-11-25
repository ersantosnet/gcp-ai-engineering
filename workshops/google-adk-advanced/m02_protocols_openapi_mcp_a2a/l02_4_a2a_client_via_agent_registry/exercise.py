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
"""Exercise stub for Lesson l02_4: Agent Registry Resource Formatting & AgentCard Validation."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def format_registry_agent_resource(project_id: str, location: str, agent_id: str) -> str:
    """Return canonical Agent Registry resource path `projects/{project}/locations/{loc}/agents/{id}`.

    Raise `ValueError` if any segment is empty or whitespace-only.
    """
    raise NotImplementedError(
        "TODO: Implement format_registry_agent_resource(project_id, location, agent_id)."
    )


def validate_agent_card_endpoints(card_dict: Mapping[str, Any]) -> tuple[bool, str]:
    """Validate that an A2A AgentCard declares non-empty `skills` and an HTTP(S) `url` or `supportedInterfaces`."""
    raise NotImplementedError(
        "TODO: Implement validate_agent_card_endpoints(card_dict)."
    )


def run_checks() -> None:
    """Verify Agent Registry resource formatting and AgentCard endpoint validation."""
    format_registry_agent_resource("my-project-id", "us-central1", "thelook-fx-specialist")


if __name__ == "__main__":
    run_checks()
