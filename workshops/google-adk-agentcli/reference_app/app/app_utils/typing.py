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
"""Pydantic models for TheLook Analyst Stage 4 HTTP endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Feedback(BaseModel):
    """Structured user feedback payload recorded by `POST /feedback`."""

    score: float = Field(ge=0.0, le=1.0, description="Normalized quality score in [0.0, 1.0].")
    text: str = Field(default="", max_length=1000, description="Optional short qualitative comment.")
    invocation_id: str = Field(min_length=1, max_length=128, description="ADK invocation identifier.")
    user_id: str = Field(default="anonymous", max_length=128)
    log_type: Literal["feedback"] = "feedback"
