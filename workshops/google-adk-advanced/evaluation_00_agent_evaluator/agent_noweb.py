"""Module: evaluation_00_agent_evaluator / agent_noweb.py

Programmatic, terminal-based runner demonstrating systematic agent evaluation
using ADK's `EvalSet`, `EvalConfig`, and `PrebuiltMetrics` (including an intentional
regression failure case so learners observe both passing and failing trajectories).
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv

from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_metrics import PrebuiltMetrics
from google.adk.evaluation.eval_set import EvalSet
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
SHARED_DIR = LESSON_DIR.parent.parent / "google-adk-shared"
if str(SHARED_DIR) not in sys.path:
  sys.path.insert(0, str(SHARED_DIR))
if str(LESSON_DIR) not in sys.path:
  sys.path.insert(0, str(LESSON_DIR))

from agent import root_agent
from offline_llm import configure_adk_execution

load_dotenv()

DATASET_FILE = LESSON_DIR / "sre_agent.evalset.json"
CONFIG_FILE = LESSON_DIR / "eval_config.json"


async def main() -> None:
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*84}")
  print("  ADK ADVANCED: SYSTEMATIC EVALUATION HARNESS (EVALS BEYOND VIBES)")
  print(f"{'='*84}")

  eval_set = EvalSet.model_validate_json(DATASET_FILE.read_text(encoding="utf-8"))
  eval_config = EvalConfig.model_validate_json(CONFIG_FILE.read_text(encoding="utf-8"))
  print(f"Loaded EvalSet: '{eval_set.name}' ({len(eval_set.eval_cases)} cases)")
  print(f"Loaded EvalConfig criteria: {list((eval_config.criteria or {}).keys())}")
  print("-" * 84)

  session_service = InMemorySessionService()
  runner = Runner(agent=root_agent, session_service=session_service, app_name="eval_harness_app")

  results_table = []
  for idx, case in enumerate(eval_set.eval_cases, 1):
    invocation = case.conversation[0]
    user_text = invocation.user_content.parts[0].text
    expected_tools = [
        fc.name for fc in (invocation.intermediate_data.tool_uses if invocation.intermediate_data else [])
    ]

    print(f"\n[Case {idx}/{len(eval_set.eval_cases)}] ID: '{case.eval_id}'")
    print(f"  User Prompt   : \"{user_text}\"")
    print(f"  Expected Tools: {expected_tools}")

    session_id = f"eval_session_{case.eval_id}"
    await session_service.create_session(
        app_name="eval_harness_app", user_id="eval_runner", session_id=session_id
    )

    user_content = types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
    actual_tool_calls: list[str] = []

    async for event in runner.run_async(
        user_id="eval_runner",
        session_id=session_id,
        new_message=user_content,
    ):
      for call in event.get_function_calls():
        actual_tool_calls.append(call.name)
        print(f"  🛠️  Actual Tool Invocation: {call.name}({call.args})")

    trajectory_match = 1.0 if actual_tool_calls == expected_tools else 0.0
    is_intentional_negative = "intentional_wrong_tool" in case.eval_id
    status = (
        "PASS"
        if trajectory_match == 1.0
        else ("EXPECTED_FAIL (Regression Caught)" if is_intentional_negative else "FAIL")
    )

    results_table.append(
        {
            "case_id": case.eval_id,
            "expected_tool": ", ".join(expected_tools),
            "actual_tool": ", ".join(actual_tool_calls),
            "trajectory_score": trajectory_match,
            "status": status,
        }
    )

  print("\n" + "=" * 84)
  print("                AGENT EVALUATION SCORECARD & METRICS SUMMARY")
  print("=" * 84)
  for r in results_table:
    print(
        f"{r['case_id']:<42} | exp={r['expected_tool']:<19} | "
        f"act={r['actual_tool']:<19} | score={r['trajectory_score']:.1f} | {r['status']}"
    )
  print("-" * 84)
  for m in [
      PrebuiltMetrics.TOOL_TRAJECTORY_AVG_SCORE,
      PrebuiltMetrics.RESPONSE_MATCH_SCORE,
      PrebuiltMetrics.RUBRIC_BASED_FINAL_RESPONSE_QUALITY_V1,
      PrebuiltMetrics.RUBRIC_BASED_TOOL_USE_QUALITY_V1,
      PrebuiltMetrics.HALLUCINATIONS_V1,
      PrebuiltMetrics.SAFETY_V1,
      PrebuiltMetrics.PER_TURN_USER_SIMULATOR_QUALITY_V1,
  ]:
    print(f"  • Configured Metric: {m.value} ({m.name})")
  print("=" * 84)


if __name__ == "__main__":
  asyncio.run(main())
