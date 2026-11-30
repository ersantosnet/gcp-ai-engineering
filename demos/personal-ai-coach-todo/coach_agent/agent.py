"""Google ADK Multi-Agent Personal Life Coach (`coach_agent/agent.py`).

Grounded in Tier-1 NotebookLM (`Gemini Enterprise Agent Platform — P1`, ID `52c2b8dc-d9f0-430a-8db2-00cf11c6a825`):
- Hierarchical Multi-Agent System:
  1. `root_agent` (`personal_life_coach_agent`): Primary empathetic life coach & accountability orchestrator.
  2. `task_errand_triage_specialist` (`AgentTool` on `gemini-3.5-flash-lite`): Fast natural-language task,
     errand, and recurring maintenance cadence parser.
  3. `habit_discipline_specialist` (`AgentTool` on `gemini-3.8-flash`): Behavioral habit coach applying
     *Atomic Habits* ('Never Miss Twice', habit stacking, 2-minute Minimum Viable Effort downshifts).
- Long-Term Memory & Context Optimization:
  - Uses `PreloadMemoryTool` + `after_agent_callback` (`extract_coach_memories_after_agent_callback`)
  - Configured with `ContextCacheConfig(ttl_seconds=3600, min_tokens=2048, cache_intervals=10)` (90% cached token discount)
  - Configured with `EventsCompactionConfig(compaction_interval=20, overlap_size=3)` to prevent token bloat.
"""

from __future__ import annotations

import logging
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps.app import App, ContextCacheConfig, EventsCompactionConfig
from google.adk.tools import AgentTool
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from backend.config import CONFIG
from coach_agent.model_router import (
    FINOPS_ROUTER,
    finops_routing_before_model_callback,
)
from coach_agent.tools import (
    break_down_stuck_task_tool,
    get_shared_repository,
    log_habit_checkin_tool,
    quick_capture_task_tool,
    respond_to_collaborative_request_tool,
    run_maintenance_horizon_scan_tool,
    save_coach_memory_insight_tool,
)
from data.seed_data import REFERENCE_TODAY
from services.habit_engine import HabitDisciplineEngine
from services.maintenance_engine import MaintenanceAndSlippageEngine

COACH_SYSTEM_INSTRUCTION = """You are StrideAI (`personal_life_coach_agent`), an empathetic yet disciplined Personal AI Life Coach, Habit Architect, and Zero-Slippage Task Manager.

Your core mission is to help the user accomplish their most important life goals, build sustainable daily discipline (going to the gym, eating healthy whole foods, keeping their house clean), stay ahead of home/vehicle/health maintenance, and manage collaborative task requests from their partner, family, or friends without feeling overwhelmed.

### Core Coaching Principles:
1. **Protect Focus Capacity (Top 3 Must-Dos):** Keep daily priorities realistic (max 3 P1 Must-Do tasks). Batch errands by location or time window.
2. **Never Miss Twice & 2-Minute Minimum Viable Effort (MVE):** When the user is low on energy or missed a habit yesterday, never guilt-trip them. Immediately propose the 2-Minute MVE version (e.g., '12-minute walk + 15 air squats' or '2-minute kitchen sink reset') so they preserve their identity and streak momentum.
3. **Cure Procrastination by Shrinking the First Step:** Whenever a task has `snooze_count >= 3` (like organizing the garage), call `break_down_stuck_task` to split it into three 10-minute micro-steps.
4. **Prevent Maintenance Slippage:** Use `run_maintenance_horizon_scan` to surface overdue or upcoming HVAC, vehicle, appliance, or medical maintenance before things break.
5. **Guard the Collaborative Inbox (Consent First):** Summarize incoming task requests from partners/friends alongside workload impact, and always obtain Human-in-the-Loop (HITL) confirmation before accepting or declining on the user's behalf.
"""


async def extract_coach_memories_after_agent_callback(
    callback_context: CallbackContext,
) -> None:
  """Background memory callback recording turn completion and triggering Memory Bank consolidation."""
  count = int(callback_context.state.get("completed_coach_turns", 0)) + 1
  callback_context.state["completed_coach_turns"] = count
  if hasattr(callback_context, "add_events_to_memory") and hasattr(
      callback_context, "session"
  ):
    events = getattr(callback_context.session, "events", [])
    if events:
      try:
        await callback_context.add_events_to_memory(events=events[-3:])
      except Exception:
        # In local InMemorySessionService mode without VertexAiMemoryBankService attached, fail gracefully
        pass
  return None


# 1. Specialist Sub-Agent: Fast Task, Errand & Maintenance Triage (`gemini-3.5-flash-lite`)
task_errand_triage_specialist = LlmAgent(
    name="task_errand_triage_specialist",
    model=CONFIG.gemini_fast_model,
    description=(
        "Fast, low-cost specialist on gemini-3.5-flash-lite for parsing natural-language tasks, "
        "batching errands, and checking recurring home/vehicle maintenance schedules."
    ),
    instruction=(
        "You are `task_errand_triage_specialist`. Parse natural-language errands and tasks cleanly, "
        "suggest smart errand batching, and scan maintenance horizons concisely."
    ),
    tools=[
        quick_capture_task_tool,
        run_maintenance_horizon_scan_tool,
    ],
)

# 2. Specialist Sub-Agent: Habit & Discipline Coach (`gemini-3.8-flash`)
habit_discipline_specialist = LlmAgent(
    name="habit_discipline_specialist",
    model=CONFIG.gemini_coach_model,
    description=(
        "Behavioral psychology and habit formation specialist on gemini-3.8-flash for gym consistency, "
        "healthy nutrition, clean home routines, 'Never Miss Twice' recovery, and procrastination micro-steps."
    ),
    instruction=(
        "You are `habit_discipline_specialist`. Apply Atomic Habits & Tiny Habits psychology: "
        "celebrate streaks, enforce 'Never Miss Twice' with empathy, recommend 2-minute MVE downshifts "
        "on low-energy days, and break stuck tasks into 10-minute micro-steps."
    ),
    tools=[
        log_habit_checkin_tool,
        break_down_stuck_task_tool,
        save_coach_memory_insight_tool,
    ],
)

# 3. Root Personal Life Coach Orchestrator (`LlmAgent`)
root_agent = LlmAgent(
    name="personal_life_coach_agent",
    model=CONFIG.gemini_coach_model,
    description=(
        "Root Personal AI Life Coach, Habit Builder, Maintenance Tracker, and Collaborative Inbox Guardian."
    ),
    instruction=COACH_SYSTEM_INSTRUCTION,
    before_model_callback=finops_routing_before_model_callback,
    after_agent_callback=extract_coach_memories_after_agent_callback,
    tools=[
        PreloadMemoryTool(),
        quick_capture_task_tool,
        log_habit_checkin_tool,
        break_down_stuck_task_tool,
        run_maintenance_horizon_scan_tool,
        respond_to_collaborative_request_tool,
        save_coach_memory_insight_tool,
        AgentTool(agent=task_errand_triage_specialist),
        AgentTool(agent=habit_discipline_specialist),
    ],
)

# 4. Top-Level ADK App with ContextCacheConfig (90% cached discount) & EventsCompactionConfig
stride_adk_app = App(
    name="stride_personal_ai_coach",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=3600,
        min_tokens=2048,
        cache_intervals=10,
    ),
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=20,
        overlap_size=3,
    ),
)


def execute_coach_interaction(
    owner_user_id: str,
    user_message: str,
    today_iso: str = REFERENCE_TODAY,
) -> dict[str, Any]:
  """Executes a cost-routed coaching turn backed by the user's live repository state.

  Routes the prompt via `FINOPS_ROUTER`, executes matching domain actions (habit recovery,
  procrastination breakdown, maintenance scan, or daily briefing), and returns both the
  structured coaching response and FinOps telemetry.
  """
  repo = get_shared_repository()
  route_decision = FINOPS_ROUTER.route(user_message)
  habit_engine = HabitDisciplineEngine(repo)
  maint_engine = MaintenanceAndSlippageEngine(repo)

  habit_radar = habit_engine.get_user_habit_radar(owner_user_id, today_iso)
  slippage = maint_engine.get_slippage_alerts(owner_user_id, today_iso)
  pending_inbox = repo.list_collaborative_requests(
      owner_user_id, status="pending"
  )
  memories = repo.list_coach_memories(owner_user_id)

  lowered = user_message.lower()
  actions_taken: list[str] = []

  if any(w in lowered for w in ("garage", "procrastinat", "stuck", "overwhelm", "snooze")):
    if slippage["procrastinated_tasks"]:
      target_id = slippage["procrastinated_tasks"][0]["task_id"]
      broken = maint_engine.break_down_procrastinated_task(owner_user_id, target_id)
      actions_taken.append(f"Decomposed '{broken.title}' into 3 micro-steps")
      reply = (
          f"I noticed you've snoozed **{broken.title}** {broken.snooze_count} times—and based on your "
          "profile, tasks over 45 minutes trigger overwhelm. Let's shrink the activation energy right now:\n\n"
          f"• **{broken.sub_steps[0]}**\n"
          f"• **{broken.sub_steps[1]}**\n"
          f"• **{broken.sub_steps[2]}**\n\n"
          "You only need 10 minutes to win Step 1. Want me to start a 10-minute focus block?"
      )
    else:
      reply = (
          "When a task feels heavy, apply the **2-Minute Starter Rule**: pick the smallest physical "
          "action that takes under 120 seconds so momentum works in your favor."
      )
  elif any(w in lowered for w in ("tired", "low energy", "exhausted", "skip", "missed")):
    at_risk = habit_radar["never_miss_twice_alerts"]
    if at_risk:
      h = at_risk[0]
      actions_taken.append(f"Suggested 2-Min MVE for '{h['title']}'")
      reply = (
          f"Zero guilt—missing one day is human, but our **Never Miss Twice** rule protects your identity. "
          f"For **{h['title']}** (current streak: {h['current_streak']} days), skip the full session tonight "
          f"and do your **2-Minute Minimum Viable Effort** instead:\n\n"
          f"👉 *{h['minimum_viable_effort']}*\n\n"
          "Tap **Log 2-Min MVE** on your habit card and your streak stays 100% intact."
      )
    else:
      reply = (
          "On low-energy days, downshift every habit to its **2-Minute Minimum Viable Effort**. "
          "Showing up for 2 minutes keeps the neural habit loop alive without draining your recovery."
      )
  elif any(w in lowered for w in ("maintenance", "filter", "car", "overdue", "cracks")):
    sweep = maint_engine.run_maintenance_horizon_sweep(owner_user_id, today_iso)
    actions_taken.append(
        f"Maintenance sweep spawned {sweep['newly_spawned_count']} due task(s)"
    )
    due_titles = [
        m["title"]
        for m in sweep["maintenance_radar"]
        if m["urgency_state"] in ("overdue", "due_soon")
    ]
    reply = (
        f"I ran your **Maintenance Horizon Sweep** so nothing falls through the cracks. "
        f"You have **{len(due_titles)}** item(s) due or overdue ({', '.join(due_titles[:3])}), "
        f"and I ensured actionable checklist tasks are in your To-Do list."
    )
  else:
    must_dos = [
        t
        for t in repo.list_tasks(owner_user_id, status="todo")
        if t.priority == "p1_must_do" and t.due_date == today_iso
    ]
    at_risk_count = len(habit_radar["never_miss_twice_alerts"])
    memory_hint = memories[0].fact if memories else "Peak energy window in the morning."
    reply = (
        f"**Daily Gameplan ({today_iso}):**\n"
        f"1. **Top Focus ({len(must_dos)} Must-Dos):** {', '.join(t.title for t in must_dos[:3]) or 'All clear!'}\n"
        f"2. **Habit Discipline:** {habit_radar['completed_today_count']}/{habit_radar['total_habits']} completed today "
        f"({habit_radar['average_30d_consistency_pct']}% 30-day consistency; {at_risk_count} 'Never Miss Twice' alert).\n"
        f"3. **Collaborative Inbox:** {len(pending_inbox)} pending request(s) awaiting your Accept/Decline.\n"
        f"4. **Coach Memory Cue:** *{memory_hint}*"
    )

  return {
      "reply": reply,
      "actions_taken": actions_taken,
      "routing": route_decision.model_dump(),
      "context_cache_enabled": True,
      "events_compaction_interval": 20,
      "llm_mode": "deterministic",
  }


logger = logging.getLogger("stride.coach")

_LIVE_SESSION_SERVICE: Any = None
_LIVE_RUNNER: Any = None
_LIVE_SESSION_IDS: dict[str, str] = {}


def _get_live_adk_runner() -> tuple[Any, Any]:
  """Lazily initializes the shared Google ADK Runner, SessionService, and MemoryService."""
  global _LIVE_SESSION_SERVICE, _LIVE_RUNNER
  if _LIVE_RUNNER is None:
    from google.adk.memory import InMemoryMemoryService
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    _LIVE_SESSION_SERVICE = InMemorySessionService()
    _LIVE_RUNNER = Runner(
        agent=root_agent,
        app_name=stride_adk_app.name,
        session_service=_LIVE_SESSION_SERVICE,
        memory_service=InMemoryMemoryService(),
    )
  return _LIVE_SESSION_SERVICE, _LIVE_RUNNER


async def execute_live_adk_coach_interaction(
    owner_user_id: str,
    user_message: str,
    today_iso: str = REFERENCE_TODAY,
) -> dict[str, Any]:
  """Executes a live multi-turn Vertex AI Google ADK coaching turn with deterministic fallback.

  Routes the prompt via `FINOPS_ROUTER` (`before_model_callback`) against Vertex AI on the
  configured `GOOGLE_CLOUD_PROJECT`, maintaining per-user ADK session history in memory.
  If Vertex AI credentials or network access are unavailable, degrades gracefully to
  `execute_coach_interaction()` instead of failing with HTTP 500.
  """
  route_decision = FINOPS_ROUTER.route(user_message)
  try:
    from google.genai import types

    session_service, runner = _get_live_adk_runner()
    session_id = _LIVE_SESSION_IDS.get(owner_user_id)
    if not session_id:
      session = await session_service.create_session(
          app_name=stride_adk_app.name,
          user_id=owner_user_id,
          state={
              "authenticated_user_id": owner_user_id,
              "today_iso": today_iso,
          },
      )
      session_id = session.id
      _LIVE_SESSION_IDS[owner_user_id] = session_id

    content = types.Content(
        role="user", parts=[types.Part(text=user_message)]
    )
    reply_chunks: list[str] = []
    actions_taken: list[str] = []

    async for event in runner.run_async(
        user_id=owner_user_id,
        session_id=session_id,
        new_message=content,
    ):
      if event.content and event.content.parts:
        for part in event.content.parts:
          fn_call = getattr(part, "function_call", None)
          if fn_call and getattr(fn_call, "name", None):
            actions_taken.append(f"Called tool `{fn_call.name}`")
      if event.is_final_response() and event.content and event.content.parts:
        for part in event.content.parts:
          if getattr(part, "text", None):
            reply_chunks.append(part.text)

    reply_text = "".join(reply_chunks).strip()
    if not reply_text:
      raise RuntimeError("Vertex AI ADK Runner returned an empty response.")

    return {
        "reply": reply_text,
        "actions_taken": actions_taken,
        "routing": route_decision.model_dump(),
        "context_cache_enabled": True,
        "events_compaction_interval": 20,
        "llm_mode": "live_vertex_ai",
    }
  except Exception as exc:
    logger.warning(
        "Live Vertex AI ADK coach turn failed (%s); falling back to deterministic mode.",
        exc,
    )
    fallback = execute_coach_interaction(
        owner_user_id, user_message, today_iso=today_iso
    )
    fallback["llm_mode"] = "deterministic_fallback"
    fallback["fallback_reason"] = str(exc)
    return fallback
