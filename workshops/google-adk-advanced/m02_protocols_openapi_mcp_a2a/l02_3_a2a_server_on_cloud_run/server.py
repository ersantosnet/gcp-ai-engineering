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
"""Working Starlette ASGI entrypoint for the TheLook FX A2A server (`server:app`)."""

from __future__ import annotations

import os

from google.adk.a2a.utils.agent_to_a2a import to_a2a

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

app = to_a2a(
    root_agent,
    host=os.getenv("A2A_HOST", "").strip() or "127.0.0.1",
    port=int(os.getenv("PORT", "").strip() or "8001"),
    protocol=os.getenv("A2A_PROTOCOL", "").strip() or "http",
)
