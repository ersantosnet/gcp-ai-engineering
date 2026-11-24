#!/usr/bin/env python3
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
"""Learner exercise for Lesson l01_4: Packaging with `App` and the ADK CLI."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.apps import App


def package_as_app(app_name: str, agent: LlmAgent) -> App:
    """Validate `app_name` as a Python identifier and wrap `agent` in an ADK `App`.

    TODO:
      1. Raise `ValueError` if `not app_name.isidentifier()`.
      2. Return `App(name=app_name, root_agent=agent)`.
    """
    raise NotImplementedError("TODO: implement package_as_app() in l01_4/exercise.py")


def build_local_cli_commands(
    lesson_rel_path: str,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> dict[str, str]:
    """Return loopback-safe `adk` CLI commands for local execution and telemetry checks.

    TODO:
      1. Reject any `host` not in `{"127.0.0.1", "localhost"}` with `ValueError`.
      2. Validate `1024 <= port <= 65535`; raise `ValueError` otherwise.
      3. Return a dict with keys `"run"`, `"web"`, `"api_server"`, and `"telemetry_status"`.
    """
    raise NotImplementedError("TODO: implement build_local_cli_commands() in l01_4/exercise.py")


def run_checks() -> None:
    agent = LlmAgent(name="thelook_analyst", model="gemini-3.8-flash")
    packaged = package_as_app("l01_4_app_and_adk_cli", agent)
    assert packaged.name == "l01_4_app_and_adk_cli"
    cmds = build_local_cli_commands("m01_agent_foundations/l01_4_app_and_adk_cli", port=8000)
    assert "127.0.0.1" in cmds["web"]
    assert "adk telemetry status" == cmds["telemetry_status"]
    print("[OK] Lesson l01_4 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
