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
"""Pytest marker registration and feature filtering for tests/adk_e2e/."""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register optional --adk-feature filter for targeted E2E runs."""
    parser.addoption(
        "--adk-feature",
        action="append",
        default=[],
        help="Filter E2E tests by feature ID (e.g. F03). Repeatable.",
    )


def pytest_configure(config: pytest.Config) -> None:
    """Register all ADK E2E tier, phase, and feature pytest markers."""
    markers = (
        "tier1: Tier 1 Category-Partition feature coverage tests",
        "tier2: Tier 2 Boundary value analysis and negative/fail-closed tests",
        "tier3: Tier 3 Pairwise cross-feature interaction tests",
        "tier4: Tier 4 Real-world multi-step end-to-end scenarios",
        "phase0: Ready after Milestone M0 (Phase 0 shared foundation & hygiene)",
        "phase1: Ready after Milestone M1 (Phase 1 google-adk-basics)",
        "phase2: Ready after Milestone M2 (Phase 2 google-adk-intermediate)",
        "phase3: Ready after Milestone M3 (Phase 3 google-adk-advanced + studio)",
        "phase4: Ready after Milestone M4 (Phase 4 google-adk-agentcli + console)",
        "phase5: Ready after Milestone M5 (Phase 5 repo integration & regression)",
        "feature(id): Feature ID tag from PROJECT.md Feature Inventory (F01..F20)",
    )
    for marker in markers:
        config.addinivalue_line("markers", marker)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Apply --adk-feature selection if requested on the pytest command line."""
    raw_filters: list[str] = config.getoption("--adk-feature") or []
    wanted = {f.strip().upper() for item in raw_filters for f in item.split(",") if f.strip()}
    if not wanted:
        return

    selected: list[pytest.Item] = []
    deselected: list[pytest.Item] = []
    for item in items:
        item_features = {
            str(arg).strip().upper()
            for mark in item.iter_markers(name="feature")
            for arg in mark.args
        }
        if item_features & wanted:
            selected.append(item)
        else:
            deselected.append(item)

    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected
