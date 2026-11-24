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
"""Declarative TheLook analyst loaded from `root_agent.yaml` via ADK `from_config`."""

from __future__ import annotations

import warnings
from pathlib import Path

from google.adk.agents import config_agent_utils

CONFIG_PATH = Path(__file__).resolve().parent / "root_agent.yaml"

# ADK 2.15's own config_agent_utils.from_config internally validates YAML via the
# deprecated LlmAgentConfig schema during reflection; suppress only that upstream noise.
with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message="LlmAgentConfig is deprecated",
        category=DeprecationWarning,
    )
    root_agent = config_agent_utils.from_config(str(CONFIG_PATH))
