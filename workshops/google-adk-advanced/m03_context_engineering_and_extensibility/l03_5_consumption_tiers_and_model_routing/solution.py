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
"""Reference solution for Lesson l03_5: Consumption Tier Validation & trafficType Downgrade Guard."""

from __future__ import annotations

import argparse
import sys

from adk_lab.offline import is_offline_mode, offline_mode_context
from adk_lab.usage import load_pricing

_EXPECTED_TRAFFIC: dict[str, str] = {
    "standard": "ON_DEMAND",
    "flex": "ON_DEMAND_FLEX",
    "priority": "ON_DEMAND_PRIORITY",
}


def validate_consumption_request(model: str, location: str, tier: str) -> dict[str, str]:
    """Validate PayGo tier/model/location rules and return generate_content HTTP headers."""
    norm_tier = tier.strip().lower()
    norm_loc = location.strip().lower()
    norm_model = model.strip()
    if norm_tier not in _EXPECTED_TRAFFIC:
        raise ValueError(f"Unsupported tier={tier!r}; expected standard, flex, or priority.")

    if norm_tier == "flex":
        if norm_loc != "global":
            raise ValueError(f"Flex PayGo requires location='global'; got {location!r}.")
        models_meta = load_pricing().get("models", {})
        if not bool(models_meta.get(norm_model, {}).get("flex_supported", False)):
            raise ValueError(f"Model {model!r} does not support Flex PayGo.")
        return {
            "X-Vertex-AI-LLM-Request-Type": "shared",
            "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
            "X-Server-Timeout": "600",
        }
    if norm_tier == "priority":
        return {
            "X-Vertex-AI-LLM-Request-Type": "shared",
            "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
        }
    return {"X-Vertex-AI-LLM-Request-Type": "shared"}


def assert_traffic_type_not_downgraded(requested_tier: str, observed_traffic_type: str) -> None:
    """Assert that Vertex AI served the request on the expected `trafficType`."""
    norm_tier = requested_tier.strip().lower()
    expected = _EXPECTED_TRAFFIC.get(norm_tier)
    if expected is None:
        raise ValueError(f"Unknown requested_tier={requested_tier!r}")
    actual = observed_traffic_type.strip().upper()
    if actual != expected:
        raise RuntimeError(
            f"PayGo trafficType downgrade detected: requested tier={norm_tier!r} "
            f"(expected {expected}), observed {actual!r}."
        )


def run_checks() -> None:
    """Verify Standard, Flex, Priority, Argon/regional rejection, and Priority->ON_DEMAND detection."""
    assert validate_consumption_request("gemini-3.8-flash", "global", "standard") == {
        "X-Vertex-AI-LLM-Request-Type": "shared"
    }
    flex_hdrs = validate_consumption_request("gemini-3.8-flash", "global", "flex")
    assert flex_hdrs["X-Vertex-AI-LLM-Shared-Request-Type"] == "flex"
    assert flex_hdrs["X-Server-Timeout"] == "600"
    prio_hdrs = validate_consumption_request("gemini-3.8-flash", "global", "priority")
    assert prio_hdrs["X-Vertex-AI-LLM-Shared-Request-Type"] == "priority"

    for bad_model, bad_loc in (("gemini-4-argon", "global"), ("gemini-3.8-flash", "us-central1")):
        try:
            validate_consumption_request(bad_model, bad_loc, "flex")
            raise AssertionError(f"Expected ValueError for flex on ({bad_model}, {bad_loc}).")
        except ValueError:
            pass

    assert_traffic_type_not_downgraded("flex", "ON_DEMAND_FLEX")
    assert_traffic_type_not_downgraded("priority", "ON_DEMAND_PRIORITY")
    try:
        assert_traffic_type_not_downgraded("priority", "ON_DEMAND")
        raise AssertionError("Expected RuntimeError on Priority -> ON_DEMAND downgrade.")
    except RuntimeError:
        pass
    print("[offline] l03_5 solution checks passed (PayGo headers, Flex guards, and downgrade checks verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l03_5 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
