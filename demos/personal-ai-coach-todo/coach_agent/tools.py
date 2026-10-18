"""Owner-Scoped Google ADK FunctionTools with ToolContext & HITL Confirmation (`coach_agent/tools.py`).

Security & Ownership Invariant (`mandatory-secure-web-skills`):
- `owner_uid` is NEVER accepted from LLM-supplied tool arguments.
- Every tool resolves `owner_uid` exclusively from `tool_context.state["authenticated_user_id"]`
  set by the server-side BFF session layer, preventing IDOR via prompt injection.
"""

from __future__ import annotations

from typing import Any

from google.adk.tools import FunctionTool, ToolContext

from data.seed_data import DEMO_OWNER_UID, REFERENCE_TODAY, seed_demo_repository
from models.schemas import (
    CoachMemoryFact,
    EffortTierType,
    EnergyLevelType,
    TaskCategoryType,
    TaskItem,
    TaskPriorityType,
)
from services.collaboration_service import CollaborationService
from services.habit_engine import HabitDisciplineEngine
from services.maintenance_engine import MaintenanceAndSlippageEngine
from storage.repository import SQLiteStrideRepository, StrideRepository

_SHARED_REPO: StrideRepository | None = None


def get_shared_repository() -> StrideRepository:
  global _SHARED_REPO
  if _SHARED_REPO is None:
    _SHARED_REPO = SQLiteStrideRepository(":memory:")
    seed_demo_repository(_SHARED_REPO)
  return _SHARED_REPO


def set_shared_repository(repo: StrideRepository) -> None:
  global _SHARED_REPO
  _SHARED_REPO = repo


def _resolve_authenticated_owner_uid(tool_context: ToolContext) -> str:
  """Resolves `authenticated_user_id` strictly from server-populated `tool_context.state`."""
  uid = tool_context.state.get("authenticated_user_id")
  if not uid or not isinstance(uid, str):
    raise PermissionError(
        "Unauthenticated tool invocation: 'authenticated_user_id' missing from session state."
    )
  return uid


def quick_capture_task(
    title: str,
    category: str,
    due_date: str,
    priority: str,
    estimated_minutes: int,
    rrule: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
  """Captures a new personal task or errand into the authenticated user's To-Do list.

  Args:
      title: Actionable task title (e.g. 'Buy running shoes on Friday').
      category: One of 'gym', 'nutrition', 'home_cleaning', 'maintenance', 'errands', 'deep_work'.
      due_date: Due date in YYYY-MM-DD format.
      priority: One of 'p1_must_do', 'p2_important', or 'p3_backlog'.
      estimated_minutes: Estimated duration in minutes (2 to 480).
      rrule: Optional RFC 5545 recurrence rule (e.g. 'FREQ=MONTHLY' or empty string '').
  """
  owner_uid = _resolve_authenticated_owner_uid(tool_context)
  repo = get_shared_repository()

  valid_cat: TaskCategoryType = (
      category  # type: ignore[assignment]
      if category
      in (
          "gym",
          "nutrition",
          "home_cleaning",
          "maintenance",
          "errands",
          "deep_work",
          "collaborative",
      )
      else "errands"
  )
  valid_prio: TaskPriorityType = (
      priority  # type: ignore[assignment]
      if priority in ("p1_must_do", "p2_important", "p3_backlog")
      else "p2_important"
  )

  task = TaskItem(
      user_id=owner_uid,
      title=title,
      category=valid_cat,
      priority=valid_prio,
      due_date=due_date if len(due_date) == 10 else REFERENCE_TODAY,
      estimated_minutes=max(2, min(480, estimated_minutes)),
      rrule=rrule,
      status="todo",
  )
  repo.upsert_task(owner_uid, task)

  audit = list(tool_context.state.get("tool_audit_log", []))
  audit.append(f"quick_capture_task:{task.task_id}")
  tool_context.state["tool_audit_log"] = audit

  return {
      "status": "created",
      "task": task.model_dump(),
      "coach_note": f"Captured '{task.title}' under {task.category} for {task.due_date}.",
  }


def log_habit_checkin(
    habit_id: str,
    effort_tier: str,
    energy_level: str,
    note: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
  """Logs a daily or weekly habit check-in ('full' or 2-minute 'minimum_viable' downshift).

  Args:
      habit_id: Target habit ID (e.g. 'hab_gym_strength', 'hab_evening_kitchen_reset').
      effort_tier: Either 'full' or 'minimum_viable' (2-minute rule version for low-energy days).
      energy_level: User energy level ('low', 'medium', or 'high').
      note: Short reflection note.
  """
  owner_uid = _resolve_authenticated_owner_uid(tool_context)
  repo = get_shared_repository()
  engine = HabitDisciplineEngine(repo)
  today_iso = str(tool_context.state.get("today_iso", REFERENCE_TODAY))

  tier: EffortTierType = (
      "minimum_viable" if effort_tier == "minimum_viable" else "full"
  )
  energy: EnergyLevelType = (
      energy_level  # type: ignore[assignment]
      if energy_level in ("low", "medium", "high")
      else "medium"
  )
  result = engine.log_checkin(
      owner_user_id=owner_uid,
      habit_id=habit_id,
      completed_date_iso=today_iso,
      effort_tier=tier,
      energy_level=energy,
      note=note,
  )
  tool_context.state["last_habit_checkin"] = result
  return result


def break_down_stuck_task(
    task_id: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
  """Decomposes an overwhelming or repeatedly snoozed task into three 10-minute micro-steps.

  Args:
      task_id: ID of the stuck/procrastinated task (e.g. 'task_top3_garage_declutter').
  """
  owner_uid = _resolve_authenticated_owner_uid(tool_context)
  repo = get_shared_repository()
  maint = MaintenanceAndSlippageEngine(repo)
  updated = maint.break_down_procrastinated_task(owner_uid, task_id)
  return {
      "status": "decomposed",
      "task": updated.model_dump(),
      "coach_message": (
          f"Let's remove the friction from '{updated.title}'. Ignore the whole project—"
          f"just start with Step 1 for 10 minutes: {updated.sub_steps[0]}"
      ),
  }


def run_maintenance_horizon_scan(
    tool_context: ToolContext,
) -> dict[str, Any]:
  """Scans home, vehicle, and health maintenance trackers and spawns due tasks."""
  owner_uid = _resolve_authenticated_owner_uid(tool_context)
  repo = get_shared_repository()
  maint = MaintenanceAndSlippageEngine(repo)
  today_iso = str(tool_context.state.get("today_iso", REFERENCE_TODAY))
  return maint.run_maintenance_horizon_sweep(owner_uid, today_iso)


def respond_to_collaborative_request(
    request_id: str,
    decision: str,
    override_due_date: str,
    response_note: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
  """Accepts or declines an incoming collaborative task request from a partner/friend (HITL guarded).

  Args:
      request_id: Collaborative request ID (e.g. 'req_sam_pharmacy').
      decision: 'accept' or 'decline'.
      override_due_date: Optional YYYY-MM-DD date to reschedule when accepting (or '' for default).
      response_note: Polite response note back to the collaborator.
  """
  owner_uid = _resolve_authenticated_owner_uid(tool_context)

  # Human-in-the-Loop (HITL) Confirmation Gate per Tier-1 NotebookLM P1 grounding
  is_confirmed = bool(
      tool_context.state.get("hitl_confirmed", False)
      or getattr(tool_context, "is_confirmed", False)
  )
  if not is_confirmed:
    tool_context.state["pending_hitl_confirmation"] = {
        "tool": "respond_to_collaborative_request",
        "request_id": request_id,
        "decision": decision,
        "override_due_date": override_due_date,
    }
    return {
        "status": "CONFIRMATION_REQUIRED",
        "request_id": request_id,
        "proposed_decision": decision,
        "message": (
            f"HITL CONFIRMATION REQUIRED: Please confirm you want to '{decision}' "
            f"collaborative task request '{request_id}'."
        ),
    }

  repo = get_shared_repository()
  collab = CollaborationService(repo)
  norm_decision = "decline" if decision.strip().lower() == "decline" else "accept"
  updated_req, spawned_task = collab.decide_collaborative_request(
      owner_user_id=owner_uid,
      request_id=request_id,
      decision=norm_decision,  # type: ignore[arg-type]
      override_due_date=override_due_date.strip() or None,
      response_note=response_note,
  )
  return {
      "status": "COMPLETED",
      "request": updated_req.model_dump(),
      "spawned_task": spawned_task.model_dump() if spawned_task else None,
  }


def save_coach_memory_insight(
    topic: str,
    fact: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
  """Saves a durable user habit preference or schedule insight into long-term Coach Memory."""
  owner_uid = _resolve_authenticated_owner_uid(tool_context)
  repo = get_shared_repository()
  mem = CoachMemoryFact(user_id=owner_uid, topic=topic, fact=fact)
  repo.add_coach_memory(owner_uid, mem)
  return {"status": "saved_memory", "memory": mem.model_dump()}


quick_capture_task_tool = FunctionTool(quick_capture_task)
log_habit_checkin_tool = FunctionTool(log_habit_checkin)
break_down_stuck_task_tool = FunctionTool(break_down_stuck_task)
run_maintenance_horizon_scan_tool = FunctionTool(run_maintenance_horizon_scan)
respond_to_collaborative_request_tool = FunctionTool(
    respond_to_collaborative_request,
    require_confirmation=True,
)
save_coach_memory_insight_tool = FunctionTool(save_coach_memory_insight)
