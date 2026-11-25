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
"""Exercise stub for Lesson l02_1: Filtered Read-Only OpenAPIToolset with SSRF Guard."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from google.adk.agents.readonly_context import ReadonlyContext


def build_filtered_openapi_toolset(
    spec_dict: dict[str, Any],
    allowed_operations: Sequence[str],
    token_provider: Callable[[ReadonlyContext], dict[str, str]] | None = None,
) -> Any:
    """Build an `OpenAPIToolset` exposing only `allowed_operations` with `allow_private_network_access=False`.

    Must configure `tool_filter=list(allowed_operations)`, `header_provider=token_provider`,
    and `allow_private_network_access=False`.
    """
    raise NotImplementedError(
        "TODO: Implement build_filtered_openapi_toolset(spec_dict, allowed_operations, token_provider)."
    )


def run_checks() -> None:
    """Verify read-only tool filtering and SSRF rejection of http://127.0.0.1:8080."""
    build_filtered_openapi_toolset({}, ["get_thelook_product"])


if __name__ == "__main__":
    run_checks()
