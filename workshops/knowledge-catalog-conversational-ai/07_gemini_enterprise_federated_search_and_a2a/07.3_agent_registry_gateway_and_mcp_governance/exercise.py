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
"""Lesson 07.3 exercise: Build `StreamableHTTP` MCP configs and block direct-A2A bypasses."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any


def build_streamable_http_params(
    url: str,
    *,
    headers: Mapping[str, str] | None = None,
    timeout_s: float = 30.0,
) -> Any:
    """Validate HTTPS URL and return `StreamableHTTPConnectionParams`."""
    raise NotImplementedError("TODO(07.3): Validate HTTPS and construct StreamableHTTPConnectionParams.")


def detect_direct_a2a_bypass(
    target_url: str,
    *,
    approved_gateway_hosts: Collection[str],
) -> bool:
    """Return True if routed via an approved Agent Gateway host; raise `ValueError` on direct-A2A bypass."""
    raise NotImplementedError("TODO(07.3): Block direct-A2A URLs that skip Agent Gateway policies.")


def build_a2a_endpoint_descriptors(
    gateway_base_url: str,
    *,
    agent_slug: str,
) -> dict[str, dict[str, str]]:
    """Return `GET {url}/v1/card`, `POST {url}/v1/message:send`, and `POST {url}/v1/message:stream`."""
    raise NotImplementedError("TODO(07.3): Build canonical A2A v1 route descriptors.")
