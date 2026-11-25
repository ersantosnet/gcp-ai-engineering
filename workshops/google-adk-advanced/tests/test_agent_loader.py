# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""ADK 2.15 NestedAgentLoader and flat AgentLoader discovery tests for all 26 lessons."""

from __future__ import annotations

import importlib.util
import sys
import warnings

import pytest
from conftest import ALL_26_LESSONS, LEGACY_STUB_DIRS, WORKSHOP_DIR
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.cli.utils.agent_loader import AgentLoader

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
        "studio",
        *LEGACY_STUB_DIRS,
    }
)

_EMPTY_ENV_KEYS: tuple[str, ...] = (
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_CLOUD_LOCATION",
    "GOOGLE_CLOUD_REGION",
    "ADK_LAB_REGION",
    "BQ_ANALYTICS_DATASET",
    "MODEL_ARMOR_TEMPLATE_ID",
    "A2A_AGENT_CARD_URL",
    "AGENT_ENGINE_RESOURCE_NAME",
    "VERTEX_RAG_CORPUS",
    "SPANNER_INSTANCE_ID",
    "SPANNER_DATABASE_ID",
    "EMBEDDING_MODEL",
    "GEMINI_MODEL",
    "GEMINI_MODEL_LOCATION",
    "GEMINI_LIVE_MODEL",
    "GEMINI_LITE_MODEL",
    "GEMINI_PRO_MODEL",
)


def test_nested_agent_loader_discovers_all_26_lessons_and_excludes_hubs_and_stubs() -> None:
    """NestedAgentLoader must list all 26 curriculum lessons and leak zero hubs or legacy stubs."""
    loader = NestedAgentLoader(str(WORKSHOP_DIR))
    listed = list(loader.list_agents())
    normalized = {item.replace("/", ".") for item in listed}

    leaked = [
        item
        for item in listed
        if item.replace("/", ".").split(".", 1)[0] in FORBIDDEN_NON_LESSON_PREFIXES
    ]
    assert not leaked, f"NestedAgentLoader leaked non-lesson directories: {leaked}"

    expected = {f"{mod}.{lesson}" for mod, lesson in ALL_26_LESSONS}
    missing = sorted(expected - normalized)
    assert not missing, f"NestedAgentLoader missed lessons: {missing}"


@pytest.mark.parametrize(("mod_name", "lesson_name"), ALL_26_LESSONS)
def test_nested_and_flat_agent_loaders_load_every_lesson(
    mod_name: str, lesson_name: str
) -> None:
    """Every lesson must load cleanly via both NestedAgentLoader and flat AgentLoader with 0 creds."""
    dotted = f"{mod_name}.{lesson_name}"
    nested_loader = NestedAgentLoader(str(WORKSHOP_DIR))
    flat_loader = AgentLoader(str(WORKSHOP_DIR / mod_name))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        nested_loaded = nested_loader.load_agent(dotted)
        flat_loaded = flat_loader.load_agent(lesson_name)

    assert nested_loaded is not None, f"NestedAgentLoader returned None for {dotted}"
    assert flat_loaded is not None, f"AgentLoader returned None for {lesson_name}"


@pytest.mark.parametrize(("mod_name", "lesson_name"), ALL_26_LESSONS)
def test_all_26_agent_modules_reload_cleanly_with_empty_and_whitespace_env(
    mod_name: str,
    lesson_name: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every agent.py must import cleanly with non-empty fallback defaults when env vars are empty or whitespace."""
    monkeypatch.setenv("GOOGLE_API_USE_CLIENT_CERTIFICATE", "false")
    agent_path = WORKSHOP_DIR / mod_name / lesson_name / "agent.py"

    for blank_val in ("", "   "):
        for key in _EMPTY_ENV_KEYS:
            monkeypatch.setenv(key, blank_val)
        temp_mod_name = f"_empty_env_probe_{lesson_name}_{len(blank_val)}"
        spec = importlib.util.spec_from_file_location(temp_mod_name, agent_path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[temp_mod_name] = mod
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                spec.loader.exec_module(mod)
            root = getattr(mod, "root_agent", None)
            assert root is not None, f"{lesson_name}/agent.py missing root_agent under blank={blank_val!r}"
            model_attr = getattr(root, "model", None)
            if isinstance(model_attr, str):
                assert model_attr.strip(), f"{lesson_name}/agent.py produced empty model string"
            elif model_attr is not None and hasattr(model_attr, "model"):
                assert str(model_attr.model).strip(), f"{lesson_name}/agent.py Gemini wrapper has empty model"
                loc = (getattr(model_attr, "client_kwargs", None) or {}).get("location")
                if loc is not None:
                    assert str(loc).strip(), f"{lesson_name}/agent.py Gemini wrapper has empty location"
        finally:
            sys.modules.pop(temp_mod_name, None)
