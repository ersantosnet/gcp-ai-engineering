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
"""Agent discovery and zero-deprecation loading tests across all 23 ADK Basics lessons."""

from __future__ import annotations

import warnings

import pytest
from google.adk.agents import BaseAgent
from google.adk.apps import App
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.cli.utils.agent_loader import AgentLoader
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.workflow import BaseNode

from conftest import ALL_23_LESSONS, LEGACY_18_STUBS, WORKSHOP_DIR

FORBIDDEN_TOP_LEVEL_PREFIXES: tuple[str, ...] = (
    "lectures",
    "architectures",
    "cheatsheets",
    "slides",
    "references",
    "infra",
    "tests",
    "data",
    "assets",
    "m00_setup",
    *LEGACY_18_STUBS,
)


def _is_adk_deprecation(record: warnings.WarningMessage) -> bool:
    """Return True when a DeprecationWarning originates from `google.adk`."""
    filename = (record.filename or "").replace("\\", "/")
    message = str(record.message)
    return "/google/adk/" in filename or "google.adk" in message or "GOOGLE_GENAI_USE" in message


def test_nested_agent_loader_discovers_all_23_lessons_without_leaks() -> None:
    """NestedAgentLoader discovers all 23 dotted lessons with zero hub or stub leaks."""
    loader = NestedAgentLoader(str(WORKSHOP_DIR))
    listed = set(loader.list_agents())

    expected = {f"{mod}.{lesson}" for mod, lesson in ALL_23_LESSONS}
    missing = sorted(expected - listed)
    assert not missing, f"Missing lessons in NestedAgentLoader: {missing}"

    leaked = [
        name
        for name in sorted(listed)
        if name.split(".", 1)[0] in FORBIDDEN_TOP_LEVEL_PREFIXES
    ]
    assert not leaked, f"Non-agent directories leaked into NestedAgentLoader: {leaked}"


@pytest.mark.parametrize(("mod", "lesson"), ALL_23_LESSONS)
def test_nested_and_flat_loader_load_every_lesson(mod: str, lesson: str) -> None:
    """Every lesson loads cleanly through both NestedAgentLoader and flat AgentLoader."""
    nested_loader = NestedAgentLoader(str(WORKSHOP_DIR))
    flat_loader = AgentLoader(str(WORKSHOP_DIR / mod))

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        nested_obj = nested_loader.load_agent(f"{mod}.{lesson}")
        flat_obj = flat_loader.load_agent(lesson)

    assert isinstance(nested_obj, (BaseAgent, BaseNode, App)), (
        f"Nested load of {mod}.{lesson} returned unexpected type {type(nested_obj)!r}"
    )
    assert isinstance(flat_obj, (BaseAgent, BaseNode, App)), (
        f"Flat load of {mod}/{lesson} returned unexpected type {type(flat_obj)!r}"
    )

    adk_deprecations = [
        f"{w.filename}:{w.lineno}: {w.message}"
        for w in caught
        if issubclass(w.category, DeprecationWarning) and _is_adk_deprecation(w)
    ]
    assert not adk_deprecations, (
        f"Unexpected ADK DeprecationWarning(s) loading {mod}.{lesson}: {adk_deprecations}"
    )


def test_special_app_and_yaml_exports() -> None:
    """Verify App plugin wiring on l04_4/l06_4 and declarative YAML loading on l06_1."""
    loader = NestedAgentLoader(str(WORKSHOP_DIR))

    for dotted_name in (
        "m04_state_sessions_artifacts.l04_4_artifacts_on_cloud_storage",
        "m06_config_testing_and_first_deploy.l06_4_capstone_thelook_analyst",
    ):
        loaded_app = loader.load_agent(dotted_name)
        assert isinstance(loaded_app, App), f"Expected App export for {dotted_name}"
        plugin_types = [type(plugin) for plugin in (loaded_app.plugins or [])]
        assert SaveFilesAsArtifactsPlugin in plugin_types, (
            f"{dotted_name} App missing SaveFilesAsArtifactsPlugin: {plugin_types}"
        )

    yaml_agent = loader.load_agent(
        "m06_config_testing_and_first_deploy.l06_1_declarative_yaml_agents"
    )
    assert isinstance(yaml_agent, BaseAgent)
    assert yaml_agent.name == "thelook_yaml_analyst"
    tool_names = [getattr(tool, "name", getattr(tool, "__name__", "")) for tool in yaml_agent.tools]
    assert "load_artifacts" in tool_names, f"Expected load_artifacts in YAML tools: {tool_names}"
