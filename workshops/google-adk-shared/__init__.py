# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Temporary backwards-compatibility shim for legacy ADK workshop runners.

Replaced by the installable `adk_lab` package (`import adk_lab`) and scheduled
for removal at the end of Phase 4 once all four workshops migrate off
`offline_llm.py`.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def _load_offline_llm() -> ModuleType:
    if __package__:
        try:
            from . import offline_llm as mod

            return mod
        except ImportError:
            pass
    mod_path = Path(__file__).resolve().parent / "offline_llm.py"
    spec = importlib.util.spec_from_file_location("google_adk_shared_offline_llm", mod_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load offline_llm shim from {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_offline_llm = _load_offline_llm()
ScriptedLlm = _offline_llm.ScriptedLlm
configure_adk_execution = _offline_llm.configure_adk_execution
has_live_credentials = _offline_llm.has_live_credentials
patch_agent_models = _offline_llm.patch_agent_models

__all__ = [
    "ScriptedLlm",
    "configure_adk_execution",
    "has_live_credentials",
    "patch_agent_models",
]
