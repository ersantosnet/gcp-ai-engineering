# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""ADK 2.15 NestedAgentLoader and flat AgentLoader discovery tests for all 25 lessons."""

from __future__ import annotations

import warnings

import pytest
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.cli.utils.agent_loader import AgentLoader

from conftest import ALL_25_LESSONS, LEGACY_STUB_DIRS, WORKSHOP_DIR

FORBIDDEN_NON_LESSON_PREFIXES: frozenset[str] = frozenset(
    {
        "lectures",
        "architectures",
        "cheatsheets",
        "slides",
        "references",
        "infra",
        "tests",
        "data",
        "assets",
        *LEGACY_STUB_DIRS,
    }
)


def test_nested_agent_loader_discovers_all_25_lessons_and_excludes_hubs_and_stubs() -> None:
    """NestedAgentLoader must list all 25 curriculum lessons and leak zero hubs or legacy stubs."""
    loader = NestedAgentLoader(str(WORKSHOP_DIR))
    listed = list(loader.list_agents())
    normalized = {item.replace("/", ".") for item in listed}

    leaked = [
        item
        for item in listed
        if item.replace("/", ".").split(".", 1)[0] in FORBIDDEN_NON_LESSON_PREFIXES
    ]
    assert not leaked, f"NestedAgentLoader leaked non-lesson directories: {leaked}"

    expected = {f"{mod}.{lesson}" for mod, lesson in ALL_25_LESSONS}
    missing = sorted(expected - normalized)
    assert not missing, f"NestedAgentLoader missed lessons: {missing}"


@pytest.mark.parametrize(("mod_name", "lesson_name"), ALL_25_LESSONS)
def test_nested_and_flat_agent_loaders_load_every_lesson(
    mod_name: str, lesson_name: str
) -> None:
    """Every lesson must load cleanly via both NestedAgentLoader and flat AgentLoader with 0 creds."""
    dotted = f"{mod_name}.{lesson_name}"
    nested_loader = NestedAgentLoader(str(WORKSHOP_DIR))
    flat_loader = AgentLoader(str(WORKSHOP_DIR / mod_name))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        if mod_name.startswith("m90_"):
            warnings.simplefilter("ignore", DeprecationWarning)
        nested_loaded = nested_loader.load_agent(dotted)
        flat_loaded = flat_loader.load_agent(lesson_name)

    assert nested_loaded is not None, f"NestedAgentLoader returned None for {dotted}"
    assert flat_loaded is not None, f"AgentLoader returned None for {lesson_name}"
