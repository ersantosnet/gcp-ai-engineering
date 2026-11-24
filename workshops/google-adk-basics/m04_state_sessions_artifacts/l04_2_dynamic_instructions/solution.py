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
"""Lesson l04_2 Reference Solution — Dynamic InstructionProvider with `context.session.id`."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence

from google.adk.agents import LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from adk_lab.fakes import FakeGcsClient
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models


def format_turn_instruction(context: ReadonlyContext, policy_text: str) -> str:
    """Build a dynamic instruction string from `ReadonlyContext` and GCS `policy_text`."""
    cleaned = policy_text.strip()
    if not cleaned:
        raise ValueError("policy_text must not be empty.")
    session_id = context.session.id
    tier = str(context.state.get("analyst_tier", "Standard"))
    return (
        f"You are the TheLook policy analyst for session `{session_id}` (tier: {tier}).\n"
        f"Active GCS Policy:\n{cleaned}"
    )


def run_checks() -> None:
    """Verify `context.session.id`, empty-policy guard, and offline InstructionProvider run."""

    async def _verify() -> None:
        with offline_mode_context(True):
            fake_gcs = FakeGcsClient(default_bucket="my-project-id-adk-basics")
            policy_text = fake_gcs.download_text(
                "my-project-id-adk-basics",
                "policies/thelook_analytics_sla.md",
            )
            rendered_prompts: list[str] = []

            def _provider(ctx: ReadonlyContext) -> str:
                prompt = format_turn_instruction(ctx, policy_text)
                rendered_prompts.append(prompt)
                return prompt

            agent = LlmAgent(
                name="thelook_policy_solution",
                model="gemini-3.8-flash",
                description="Dynamic instruction solution agent.",
                instruction=_provider,
            )
            patch_agent_models(
                agent,
                ScriptedLlm(
                    script_data={
                        "turns": [
                            {
                                "text": (
                                    "[offline] Confirmed 100 MB maximum_bytes_billed cap "
                                    "and zero unmasked PII."
                                )
                            }
                        ]
                    }
                ),
            )
            svc = InMemorySessionService()
            session = await svc.create_session(
                app_name="l04_2_solution",
                user_id="u1",
                session_id="sess_dynamic_42",
                state={"analyst_tier": "Principal"},
            )

            # Verify empty-policy rejection
            ro_ctx = ReadonlyContext(
                InvocationContext(
                    invocation_id="inv_check",
                    agent=agent,
                    session=session,
                    session_service=svc,
                )
            )
            try:
                format_turn_instruction(ro_ctx, "   ")
            except ValueError:
                pass
            else:
                raise AssertionError("Expected ValueError on empty policy_text")

            runner = Runner(app_name="l04_2_solution", agent=agent, session_service=svc)
            msg = types.Content(role="user", parts=[types.Part.from_text(text="State our SLA.")])
            finals: list[str] = []
            async for ev in runner.run_async(user_id="u1", session_id="sess_dynamic_42", new_message=msg):
                if ev.is_final_response() and ev.content and ev.content.parts:
                    finals.extend(p.text for p in ev.content.parts if p.text)

            assert rendered_prompts and "sess_dynamic_42" in rendered_prompts[0]
            assert "Principal" in rendered_prompts[0]
            assert "100 MB" in "\n".join(finals)
            print("[offline] l04_2 solution checks passed (session_id=sess_dynamic_42).")

    asyncio.run(_verify())


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_2 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
