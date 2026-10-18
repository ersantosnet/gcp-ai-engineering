"""Habit Discipline Engine: 'Never Miss Twice' Streak Resilience & 2-Minute MVE (`services/habit_engine.py`).

Implements behavioral psychology principles (James Clear's *Atomic Habits* & BJ Fogg's *Tiny Habits*):
- Supports both `full` completions and 2-minute `minimum_viable` downshift completions on low-energy days.
- Detects 'Never Miss Twice' risk when a user missed yesterday (`days_since_last == 2`) so the AI Life Coach
  can proactively suggest the 2-minute Minimum Viable Effort version before midnight.
- Consumes a Streak Freeze if a single day was missed so 1 off-day never triggers an all-or-nothing quit spiral.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException

from models.schemas import (
    EffortTierType,
    EnergyLevelType,
    HabitItem,
    HabitLogItem,
)
from storage.repository import StrideRepository


def _parse_iso_date(d_str: str) -> date:
  y, m, d = (int(part) for part in d_str.split("-"))
  return date(y, m, d)


class HabitDisciplineEngine:
  """Manages habit check-ins, streak freeze protection, and 'Never Miss Twice' radar."""

  def __init__(self, repo: StrideRepository) -> None:
    self._repo = repo

  def evaluate_habit_status(
      self, habit: HabitItem, today_iso: str
  ) -> dict[str, Any]:
    """Computes real-time streak risk and 'Never Miss Twice' status for `habit`."""
    today_dt = _parse_iso_date(today_iso)
    completed_today = habit.last_completed_date == today_iso
    days_gap = 999
    if habit.last_completed_date:
      last_dt = _parse_iso_date(habit.last_completed_date)
      days_gap = (today_dt - last_dt).days

    never_miss_twice_warning = not completed_today and days_gap >= 2
    due_today = not completed_today and (
        habit.frequency_type == "daily"
        or (habit.frequency_type == "weekdays" and today_dt.weekday() < 5)
        or (
            habit.frequency_type == "times_per_week"
            and habit.completions_this_week < habit.target_per_week
        )
    )
    return {
        "habit_id": habit.habit_id,
        "title": habit.title,
        "category": habit.category,
        "completed_today": completed_today,
        "due_today": due_today,
        "days_since_last_completion": days_gap,
        "never_miss_twice_warning": never_miss_twice_warning,
        "current_streak": habit.current_streak,
        "best_streak": habit.best_streak,
        "completions_this_week": habit.completions_this_week,
        "target_per_week": habit.target_per_week,
        "minimum_viable_effort": habit.minimum_viable_effort,
        "anchor_habit": habit.anchor_habit,
        "streak_freezes_remaining": habit.streak_freezes_remaining,
    }

  def get_user_habit_radar(
      self, owner_user_id: str, today_iso: str
  ) -> dict[str, Any]:
    """Returns all habits for `owner_user_id` enriched with 'Never Miss Twice' alerts."""
    habits = self._repo.list_habits(owner_user_id)
    evaluated = [self.evaluate_habit_status(h, today_iso) for h in habits]
    at_risk = [e for e in evaluated if e["never_miss_twice_warning"]]
    completed_count = sum(1 for e in evaluated if e["completed_today"])
    avg_consistency = (
        round(sum(h.consistency_30d_pct for h in habits) / len(habits), 1)
        if habits
        else 100.0
    )
    return {
        "today_iso": today_iso,
        "total_habits": len(habits),
        "completed_today_count": completed_count,
        "average_30d_consistency_pct": avg_consistency,
        "never_miss_twice_alerts": at_risk,
        "habits": evaluated,
    }

  def log_checkin(
      self,
      owner_user_id: str,
      habit_id: str,
      completed_date_iso: str,
      effort_tier: EffortTierType = "full",
      energy_level: EnergyLevelType = "medium",
      note: str = "",
  ) -> dict[str, Any]:
    """Records a full or 2-minute MVE habit completion and updates streak & consistency metrics."""
    habit = self._repo.get_habit(owner_user_id, habit_id)
    if not habit:
      raise HTTPException(
          status_code=404, detail=f"Habit '{habit_id}' not found."
      )

    if habit.last_completed_date == completed_date_iso:
      return {
          "status": "already_completed_today",
          "habit": habit.model_dump(),
          "coach_message": (
              f"You already logged '{habit.title}' for {completed_date_iso} "
              f"(Streak: {habit.current_streak} days). Keep up the momentum!"
          ),
      }

    today_dt = _parse_iso_date(completed_date_iso)
    freeze_used = False
    new_freezes = habit.streak_freezes_remaining

    if habit.last_completed_date is None:
      new_streak = 1
    else:
      last_dt = _parse_iso_date(habit.last_completed_date)
      gap_days = (today_dt - last_dt).days
      if gap_days <= 1:
        new_streak = habit.current_streak + 1
      elif gap_days == 2 and habit.streak_freezes_remaining > 0:
        # 1 missed day rescued via Never Miss Twice + Streak Freeze!
        new_streak = habit.current_streak + 1
        new_freezes = habit.streak_freezes_remaining - 1
        freeze_used = True
      elif habit.frequency_type == "times_per_week" and gap_days <= 4:
        new_streak = habit.current_streak + 1
      else:
        new_streak = 1

    new_best = max(habit.best_streak, new_streak)
    new_weekly = min(habit.target_per_week + 2, habit.completions_this_week + 1)
    new_consistency = min(100, habit.consistency_30d_pct + 2)

    updated_habit = habit.model_copy(
        update={
            "current_streak": new_streak,
            "best_streak": new_best,
            "completions_this_week": new_weekly,
            "consistency_30d_pct": new_consistency,
            "last_completed_date": completed_date_iso,
            "streak_freezes_remaining": new_freezes,
        }
    )
    self._repo.upsert_habit(owner_user_id, updated_habit)

    log_entry = HabitLogItem(
        habit_id=habit_id,
        user_id=owner_user_id,
        completed_date=completed_date_iso,
        effort_tier=effort_tier,
        energy_level=energy_level,
        note=note
        or (
            f"Completed 2-Min MVE: {habit.minimum_viable_effort}"
            if effort_tier == "minimum_viable"
            else "Completed full session"
        ),
    )
    self._repo.add_habit_log(owner_user_id, log_entry)

    if effort_tier == "minimum_viable":
      coach_msg = (
          f"Identity win! Logging the 2-Minute Minimum Viable version ('{habit.minimum_viable_effort}') "
          f"protected your habit chain on a low-energy day. Current streak: {new_streak} days."
      )
    elif freeze_used:
      coach_msg = (
          f"Never Miss Twice rescue! Used 1 Streak Freeze to bridge yesterday and bumped "
          f"'{habit.title}' to {new_streak} days."
      )
    else:
      coach_msg = (
          f"Strong discipline! '{habit.title}' is now on a {new_streak}-day streak "
          f"({new_weekly}/{habit.target_per_week} this week)."
      )

    return {
        "status": "logged",
        "effort_tier": effort_tier,
        "streak_freeze_used": freeze_used,
        "habit": updated_habit.model_dump(),
        "log": log_entry.model_dump(),
        "coach_message": coach_msg,
    }
