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
"""Dynamic InstructionProvider reading live TheLook SLA policy text from Cloud Storage."""

from __future__ import annotations

import os
from datetime import UTC, datetime

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
DEFAULT_POLICY_BLOB = "policies/thelook_analytics_sla.md"


def read_policy_from_gcs(bucket_name: str, blob_name: str) -> str:
    """Download UTF-8 policy text lazily from Google Cloud Storage at turn runtime."""
    from google.cloud import storage

    client = storage.Client()
    return client.bucket(bucket_name).blob(blob_name).download_as_text(encoding="utf-8")


def build_analyst_instruction(context: ReadonlyContext) -> str:
    """Compute a turn-scoped system instruction grounded in Cloud Storage policy text."""
    session_id = context.session.id
    user_id = context.user_id
    tier = str(context.state.get("analyst_tier", "Standard"))
    now_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    policy_text = context.state.get("cached_policy_text")
    if not policy_text:
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
        bucket = (
            str(context.state.get("app:policy_bucket") or "")
            or os.getenv("ADK_ARTIFACTS_BUCKET")
            or f"{project_id}-adk-basics"
        )
        blob_name = os.getenv("THELOOK_POLICY_BLOB", DEFAULT_POLICY_BLOB)
        policy_text = read_policy_from_gcs(bucket, blob_name)

    return (
        f"You are the TheLook e-commerce analytics assistant.\n"
        f"Timestamp: {now_utc} | Session: {session_id} | User: {user_id} | Tier: {tier}.\n"
        f"Enforce the active TheLook Analytics SLA policy verbatim:\n{policy_text}\n"
        f"Cite exact byte caps and PII restrictions when advising the analyst."
    )


root_agent = LlmAgent(
    name="thelook_dynamic_policy_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst whose system prompt refreshes dynamically from Cloud Storage.",
    instruction=build_analyst_instruction,
)
