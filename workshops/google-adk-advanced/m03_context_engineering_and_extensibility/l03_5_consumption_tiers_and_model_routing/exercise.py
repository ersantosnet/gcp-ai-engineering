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
"""Exercise stub for Lesson l03_5: Consumption Tier Validation & trafficType Downgrade Guard."""

from __future__ import annotations


def validate_consumption_request(model: str, location: str, tier: str) -> dict[str, str]:
    """Validate Vertex AI PayGo eligibility and return exact `X-Vertex-AI-LLM-*` HTTP headers.

    Rules:
      - Supported `tier`: `"standard"`, `"flex"`, `"priority"` (else raise `ValueError`).
      - For `tier == "flex"`:
        1. `location` MUST be `"global"` (else raise `ValueError`).
        2. `model` MUST support Flex PayGo (`gemini-3.8-flash` or `gemini-3.5-flash-lite`;
           reject `gemini-4-argon` with `ValueError`).
        3. Return `{"X-Vertex-AI-LLM-Request-Type": "shared", "X-Vertex-AI-LLM-Shared-Request-Type": "flex", "X-Server-Timeout": "600"}`.
      - For `tier == "priority"`: return `{"X-Vertex-AI-LLM-Request-Type": "shared", "X-Vertex-AI-LLM-Shared-Request-Type": "priority"}`.
      - For `tier == "standard"`: return `{"X-Vertex-AI-LLM-Request-Type": "shared"}`.
    """
    raise NotImplementedError(
        "TODO: Implement validate_consumption_request(model, location, tier)."
    )


def assert_traffic_type_not_downgraded(requested_tier: str, observed_traffic_type: str) -> None:
    """Raise `RuntimeError` if `observed_traffic_type` downgraded from `requested_tier`."""
    raise NotImplementedError(
        "TODO: Implement assert_traffic_type_not_downgraded(requested_tier, observed_traffic_type)."
    )


def run_checks() -> None:
    """Verify Standard/Flex/Priority headers, Argon/regional rejection, and downgrade detection."""
    validate_consumption_request("gemini-3.8-flash", "global", "flex")


if __name__ == "__main__":
    run_checks()
