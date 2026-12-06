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
"""Lesson 07.2 exercise: Validate `agents-cli`, dual-header A2A auth, Gallery states, and quotas."""

from __future__ import annotations

from collections.abc import Mapping


def check_agents_cli_version(version_str: str) -> tuple[int, int, int]:
    """Parse `major.minor.patch` and raise `ValueError` if below `(1, 15, 0)`."""
    raise NotImplementedError("TODO(07.2): Enforce agents-cli >= 1.15.0.")


def validate_dual_auth_headers(headers: Mapping[str, str]) -> bool:
    """Return True only when distinct `Bearer ` values exist in both auth headers.

    Required headers (case-insensitive):
    - `X-Serverless-Authorization` (OIDC Cloud Run invoker)
    - `Authorization` (end-user OAuth 2.0 delegated credential)
    """
    raise NotImplementedError("TODO(07.2): Verify separate OIDC and OAuth 2.0 Bearer headers.")


def can_create_agent(edition: str, created_today: int) -> bool:
    """Enforce daily creation quotas: `Standard=1`, `Plus=10`, `Frontline=0`."""
    raise NotImplementedError("TODO(07.2): Check edition daily agent-creation quota.")


def validate_gallery_transition(current_state: str, target_state: str) -> None:
    """Validate Agent Gallery state transitions across Private/Enabled/Suspended/Disabled.

    Raise `ValueError` for unknown states or invalid transitions (e.g., `Disabled -> Enabled`).
    """
    raise NotImplementedError("TODO(07.2): Validate Agent Gallery lifecycle transition.")
