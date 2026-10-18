"""Phase 3 Test Suite: Habit Discipline Engine ('Never Miss Twice' + 2-Min MVE) & Maintenance Cadence."""

from __future__ import annotations

from data.seed_data import DEMO_OWNER_UID, REFERENCE_TODAY, seed_demo_repository
from services.habit_engine import HabitDisciplineEngine
from services.maintenance_engine import MaintenanceAndSlippageEngine
from storage.repository import SQLiteStrideRepository


def test_habit_streak_never_miss_twice_and_mve_downshift() -> None:
  repo = SQLiteStrideRepository(":memory:")
  seed_demo_repository(repo)
  engine = HabitDisciplineEngine(repo)

  # 1. Verify 'hab_evening_kitchen_reset' (last completed 2026-10-15) triggers Never Miss Twice on 2026-10-17
  radar = engine.get_user_habit_radar(DEMO_OWNER_UID, REFERENCE_TODAY)
  alert_ids = [a["habit_id"] for a in radar["never_miss_twice_alerts"]]
  assert "hab_evening_kitchen_reset" in alert_ids

  # 2. Log a 2-Minute Minimum Viable Effort (MVE) check-in to rescue the habit
  res = engine.log_checkin(
      owner_user_id=DEMO_OWNER_UID,
      habit_id="hab_evening_kitchen_reset",
      completed_date_iso=REFERENCE_TODAY,
      effort_tier="minimum_viable",
      energy_level="low",
  )
  assert res["status"] == "logged"
  assert res["effort_tier"] == "minimum_viable"
  assert res["streak_freeze_used"] is True
  assert res["habit"]["current_streak"] == 7  # Bumped from 6 -> 7
  assert res["habit"]["streak_freezes_remaining"] == 0

  # 3. Verify normal consecutive day check-in increments streak without consuming a freeze
  gym_res = engine.log_checkin(
      owner_user_id=DEMO_OWNER_UID,
      habit_id="hab_gym_strength",
      completed_date_iso=REFERENCE_TODAY,
      effort_tier="full",
      energy_level="high",
  )
  assert gym_res["status"] == "logged"
  assert gym_res["streak_freeze_used"] is False
  assert gym_res["habit"]["current_streak"] == 12


def test_maintenance_lead_time_spawning_rolling_reset_and_slippage_radar() -> None:
  repo = SQLiteStrideRepository(":memory:")
  seed_demo_repository(repo)
  maint = MaintenanceAndSlippageEngine(repo)

  # 1. First sweep spawns tasks for due-soon & overdue maintenance trackers (HVAC, Car Oil, Dishwasher)
  sweep1 = maint.run_maintenance_horizon_sweep(DEMO_OWNER_UID, REFERENCE_TODAY)
  assert sweep1["newly_spawned_count"] == 3

  # 2. Second sweep on the same day is strictly idempotent (spawns 0 duplicate tasks)
  sweep2 = maint.run_maintenance_horizon_sweep(DEMO_OWNER_UID, REFERENCE_TODAY)
  assert sweep2["newly_spawned_count"] == 0

  # 3. Complete 'mnt_dishwasher_filter' (30-day interval) on 2026-10-17 -> advances next_due_date to 2026-11-16
  cycle_res = maint.complete_maintenance_cycle(
      owner_user_id=DEMO_OWNER_UID,
      tracker_id="mnt_dishwasher_filter",
      completed_date_iso=REFERENCE_TODAY,
  )
  assert cycle_res["status"] == "cycle_reset"
  assert cycle_res["next_due_date"] == "2026-11-16"
  assert cycle_res["tracker"]["active_spawned_task_id"] is None

  # 4. Verify Anti-Slippage Radar detects overdue and procrastinated (snooze_count >= 3) tasks
  slippage = maint.get_slippage_alerts(DEMO_OWNER_UID, REFERENCE_TODAY)
  assert slippage["overdue_count"] >= 1
  assert slippage["procrastinated_count"] == 1
  assert (
      slippage["procrastinated_tasks"][0]["task_id"]
      == "task_top3_garage_declutter"
  )

  # 5. Break down the procrastinated garage task into three 10-minute micro-steps
  broken_task = maint.break_down_procrastinated_task(
      DEMO_OWNER_UID, "task_top3_garage_declutter"
  )
  assert len(broken_task.sub_steps) == 3
  assert broken_task.energy_level == "low"
