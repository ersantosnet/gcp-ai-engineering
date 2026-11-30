"""One-Command CLI Showcase & FinOps Benchmark Runner (`demo.py`).

Usage:
  uv run python demo.py --dry-run   # <1s deterministic verification of all 6 subsystems + FinOps cost table
  uv run python demo.py --live-llm  # Runs multi-turn Google ADK Life Coach trajectory
"""

from __future__ import annotations

import argparse
import asyncio
from typing import Any

from coach_agent.agent import execute_coach_interaction, root_agent
from coach_agent.tools import set_shared_repository
from data.seed_data import (
    DEMO_OWNER_UID,
    DEMO_PARTNER_UID,
    REFERENCE_TODAY,
    seed_demo_repository,
)
from services.calendar_sync_service import GoogleCalendarAndTasksSyncService
from services.collaboration_service import CollaborationService
from services.habit_engine import HabitDisciplineEngine
from services.maintenance_engine import MaintenanceAndSlippageEngine
from services.notification_service import ProactiveNotificationService
from storage.repository import SQLiteStrideRepository


def run_dry_run_showcase() -> dict[str, Any]:
  """Executes a deterministic end-to-end verification of all 6 StrideAI subsystems in <1s."""
  repo = SQLiteStrideRepository(":memory:")
  counts = seed_demo_repository(repo)
  set_shared_repository(repo)

  habit_engine = HabitDisciplineEngine(repo)
  maint_engine = MaintenanceAndSlippageEngine(repo)
  collab_svc = CollaborationService(repo)
  gcal_svc = GoogleCalendarAndTasksSyncService(repo)
  notify_svc = ProactiveNotificationService(repo)

  print("=" * 88)
  print("🧭 StrideAI — Personal AI Life Coach, Habit Studio & Collaborative Task Manager")
  print("=" * 88)
  print(f"[1/6] Seeded Tenant-Isolated Repository ({DEMO_OWNER_UID}): {counts}")

  # 2. Habit Engine: Never Miss Twice + 2-Minute MVE Rescue
  mve_checkin = habit_engine.log_checkin(
      owner_user_id=DEMO_OWNER_UID,
      habit_id="hab_evening_kitchen_reset",
      completed_date_iso=REFERENCE_TODAY,
      effort_tier="minimum_viable",
      energy_level="low",
  )
  print(
      f"[2/6] Habit 'Never Miss Twice' 2-Min MVE Rescue -> Streak: {mve_checkin['habit']['current_streak']}d "
      f"(Freeze Used: {mve_checkin['streak_freeze_used']})"
  )

  # 3. Maintenance Cadence Sweep & Procrastination Micro-Steps
  sweep = maint_engine.run_maintenance_horizon_sweep(
      DEMO_OWNER_UID, REFERENCE_TODAY
  )
  broken_task = maint_engine.break_down_procrastinated_task(
      DEMO_OWNER_UID, "task_top3_garage_declutter"
  )
  print(
      f"[3/6] Maintenance Horizon Sweep spawned {sweep['newly_spawned_count']} due tasks | "
      f"Decomposed snoozed task into {len(broken_task.sub_steps)} micro-steps"
  )

  # 4. Collaborative Task Inbox (Partner proposes -> Owner Accepts & Schedules)
  proposal = collab_svc.submit_peer_proposal(
      sender_user_id=DEMO_PARTNER_UID,
      recipient_user_id=DEMO_OWNER_UID,
      title="Pick up organic coffee beans on Elm Street",
      description="Can be batched with your UPS errand!",
      suggested_due_date=REFERENCE_TODAY,
  )
  accepted, spawned_task = collab_svc.decide_collaborative_request(
      owner_user_id=DEMO_OWNER_UID,
      request_id=proposal.request_id,
      decision="accept",
      override_due_date="2026-10-18",
  )
  print(
      f"[4/6] Collaborative Proposal '{proposal.title}' -> Status: {accepted.status} "
      f"(Spawned Task ID: {spawned_task.task_id if spawned_task else 'None'})"
  )

  # 5. Google Calendar Time-Blocking & 3 Free Cloud Scheduler Check-In Windows
  gcal_sync = gcal_svc.time_block_task_on_calendar(
      DEMO_OWNER_UID, "task_top1_gym_upper", "07:30"
  )
  morning_cron = notify_svc.run_scheduled_checkin_window(
      DEMO_OWNER_UID, "morning", REFERENCE_TODAY
  )
  print(
      f"[5/6] Google Calendar Sync Event: {gcal_sync['gcal_event_id']} | "
      f"Morning Cron Channels: {morning_cron['delivery']['channels_delivered']}"
  )

  # 6. Google ADK FinOps Model Router (Flash-Lite vs Flash)
  turn_fast = execute_coach_interaction(
      DEMO_OWNER_UID,
      "Give me my daily gameplan and top priorities",
      today_iso=REFERENCE_TODAY,
  )
  turn_coach = execute_coach_interaction(
      DEMO_OWNER_UID,
      "I keep procrastinating on cleaning the garage and feel overwhelmed",
      today_iso=REFERENCE_TODAY,
  )
  print(
      f"[6/6] ADK FinOps Routing:\n"
      f"      • Routine Turn -> {turn_fast['routing']['selected_model']} "
      f"(${turn_fast['routing']['estimated_cost_usd']} | {turn_fast['routing']['savings_vs_pro_pct']}% savings)\n"
      f"      • Deep Coach   -> {turn_coach['routing']['selected_model']} "
      f"(${turn_coach['routing']['estimated_cost_usd']} | {turn_coach['routing']['savings_vs_pro_pct']}% savings)"
  )
  print("=" * 88)
  print("💰 Projected Monthly GCP Cost (1-5 Family Users): ~$0.18 / month (Always Free Tier + Flash-Lite)")
  print("=" * 88)
  return {
      "seed_counts": counts,
      "mve_streak": mve_checkin["habit"]["current_streak"],
      "maintenance_spawned": sweep["newly_spawned_count"],
      "collaborative_status": accepted.status,
      "gcal_event_id": gcal_sync["gcal_event_id"],
      "fast_model": turn_fast["routing"]["selected_model"],
      "coach_model": turn_coach["routing"]["selected_model"],
  }


async def run_live_llm_demo() -> None:
  """Runs a live multi-turn ADK `InMemoryRunner` conversation when Vertex AI / Gemini credentials are configured."""
  from google.adk.memory import InMemoryMemoryService
  from google.adk.runners import Runner
  from google.adk.sessions import InMemorySessionService
  from google.genai import types

  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      app_name="stride_personal_ai_coach",
      session_service=session_service,
      memory_service=InMemoryMemoryService(),
  )
  session = await session_service.create_session(
      app_name="stride_personal_ai_coach",
      user_id=DEMO_OWNER_UID,
      state={
          "authenticated_user_id": DEMO_OWNER_UID,
          "today_iso": REFERENCE_TODAY,
      },
  )
  prompt = (
      "I feel overwhelmed by the garage declutter task I snoozed 3 times, and I also want to "
      "make sure I don't miss my evening kitchen reset habit twice in a row. Coach me!"
  )
  print(f"\nUser ({DEMO_OWNER_UID}): {prompt}\n")
  content = types.Content(role="user", parts=[types.Part(text=prompt)])
  async for event in runner.run_async(
      user_id=DEMO_OWNER_UID,
      session_id=session.id,
      new_message=content,
  ):
    if event.is_final_response() and event.content and event.content.parts:
      text = "".join(p.text or "" for p in event.content.parts)
      print(f"StrideAI Coach ({root_agent.name}):\n{text}\n")


def main() -> None:
  parser = argparse.ArgumentParser(description="StrideAI CLI Showcase Runner")
  parser.add_argument(
      "--dry-run",
      action="store_true",
      default=True,
      help="Run deterministic <1s verification of all 6 subsystems (default)",
  )
  parser.add_argument(
      "--live-llm",
      action="store_true",
      help="Execute live multi-turn Gemini ADK Runner trajectory",
  )
  args = parser.parse_args()
  run_dry_run_showcase()
  if args.live_llm:
    asyncio.run(run_live_llm_demo())


if __name__ == "__main__":
  main()
