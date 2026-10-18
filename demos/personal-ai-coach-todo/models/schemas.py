"""Strict Pydantic v2 domain models, input allow-lists, and PII masking (`models/schemas.py`)."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Literal
import uuid

from pydantic import BaseModel, Field, field_validator

SAFE_TEXT_RE = re.compile(r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HHMM_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
RRULE_SAFE_RE = re.compile(r"^(FREQ=(DAILY|WEEKLY|MONTHLY|YEARLY)(;[A-Z]+=[\w,]+)*)?$")

CoachPersonaType = Literal[
    "supportive_strategist",
    "balanced_coach",
    "high_accountability",
]
GoalCategoryType = Literal[
    "health",
    "career",
    "home",
    "finance",
    "personal",
]
TaskCategoryType = Literal[
    "gym",
    "nutrition",
    "home_cleaning",
    "maintenance",
    "errands",
    "deep_work",
    "collaborative",
]
TaskPriorityType = Literal[
    "p1_must_do",
    "p2_important",
    "p3_backlog",
]
TaskStatusType = Literal[
    "todo",
    "in_progress",
    "completed",
    "archived",
]
EnergyLevelType = Literal["low", "medium", "high"]
HabitCategoryType = Literal[
    "gym_fitness",
    "healthy_eating",
    "clean_house",
    "mindfulness",
    "custom",
]
HabitFrequencyType = Literal["daily", "weekdays", "times_per_week"]
EffortTierType = Literal["full", "minimum_viable"]
MaintenanceAreaType = Literal[
    "home_appliance",
    "vehicle",
    "health_medical",
    "financial_admin",
]
InboxStatusType = Literal["pending", "accepted", "declined"]
UrgencyType = Literal["low", "normal", "high"]


def utc_now_iso() -> str:
  return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def mask_email(email: str) -> str:
  """Masks an email address (`alex.smith@example.com` -> `a***@example.com`) per PII rules."""
  cleaned = (email or "").strip()
  if "@" not in cleaned:
    return "***"
  local, domain = cleaned.split("@", 1)
  if not local or not domain:
    return "***"
  return f"{local[0]}***@{domain}"


def _validate_safe_text(val: str, field_name: str = "text") -> str:
  cleaned = val.strip()
  if not SAFE_TEXT_RE.match(cleaned):
    raise ValueError(f"Field '{field_name}' contains invalid control characters.")
  return cleaned


class UserProfile(BaseModel):
  """Tenant user profile with masked PII email and quiet-hours configuration."""

  user_id: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_\-]+$")
  email_masked: str = Field(min_length=3, max_length=120)
  display_name: str = Field(min_length=1, max_length=80)
  timezone: str = Field(default="America/Los_Angeles", max_length=64)
  coach_persona: CoachPersonaType = Field(default="supportive_strategist")
  daily_focus_capacity: int = Field(default=3, ge=1, le=10)
  quiet_hours_start: str = Field(default="22:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
  quiet_hours_end: str = Field(default="07:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
  notification_channels: list[str] = Field(
      default_factory=lambda: ["web_push", "email"]
  )

  @field_validator("email_masked", mode="before")
  @classmethod
  def ensure_masked_email(cls, v: str) -> str:
    if "@" in v and "***" not in v:
      return mask_email(v)
    return v


class GoalItem(BaseModel):
  """Long-term personal goal with intrinsic 'why_it_matters' motivation anchor."""

  goal_id: str = Field(
      default_factory=lambda: f"goal_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  user_id: str = Field(min_length=3, max_length=64)
  title: str = Field(min_length=2, max_length=140)
  category: GoalCategoryType = Field(default="personal")
  why_it_matters: str = Field(min_length=2, max_length=400)
  target_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
  progress_pct: int = Field(default=0, ge=0, le=100)
  status: Literal["active", "achieved", "paused"] = Field(default="active")

  @field_validator("title", "why_it_matters")
  @classmethod
  def sanitize_strings(cls, v: str) -> str:
    return _validate_safe_text(v)


class TaskItem(BaseModel):
  """Actionable To-Do item, errand, or spawned maintenance task."""

  task_id: str = Field(
      default_factory=lambda: f"task_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  user_id: str = Field(min_length=3, max_length=64)
  goal_id: str | None = Field(default=None, max_length=64)
  title: str = Field(min_length=2, max_length=160)
  notes: str = Field(default="", max_length=800)
  category: TaskCategoryType = Field(default="errands")
  priority: TaskPriorityType = Field(default="p2_important")
  due_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
  due_time: str | None = Field(default=None)
  estimated_minutes: int = Field(default=25, ge=2, le=480)
  energy_level: EnergyLevelType = Field(default="medium")
  rrule: str = Field(default="", max_length=120)
  snooze_count: int = Field(default=0, ge=0, le=100)
  source_request_id: str | None = Field(default=None, max_length=64)
  gcal_event_id: str | None = Field(default=None, max_length=128)
  sub_steps: list[str] = Field(default_factory=list)
  status: TaskStatusType = Field(default="todo")
  created_at: str = Field(default_factory=utc_now_iso)

  @field_validator("title", "notes")
  @classmethod
  def sanitize_task_text(cls, v: str) -> str:
    return _validate_safe_text(v)

  @field_validator("rrule")
  @classmethod
  def validate_rrule(cls, v: str) -> str:
    cleaned = v.strip().upper()
    if cleaned and not RRULE_SAFE_RE.match(cleaned):
      raise ValueError("Invalid RFC 5545 RRULE format.")
    return cleaned


class HabitItem(BaseModel):
  """Recurring habit with 'Never Miss Twice' resilience and 2-Minute Minimum Viable Effort."""

  habit_id: str = Field(
      default_factory=lambda: f"hab_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  user_id: str = Field(min_length=3, max_length=64)
  goal_id: str | None = Field(default=None, max_length=64)
  title: str = Field(min_length=2, max_length=140)
  category: HabitCategoryType = Field(default="gym_fitness")
  frequency_type: HabitFrequencyType = Field(default="daily")
  target_per_week: int = Field(default=5, ge=1, le=7)
  anchor_habit: str = Field(default="After morning coffee", max_length=140)
  minimum_viable_effort: str = Field(
      default="2-minute starter version",
      max_length=160,
  )
  current_streak: int = Field(default=0, ge=0)
  best_streak: int = Field(default=0, ge=0)
  completions_this_week: int = Field(default=0, ge=0, le=14)
  consistency_30d_pct: int = Field(default=80, ge=0, le=100)
  last_completed_date: str | None = Field(default=None)
  streak_freezes_remaining: int = Field(default=2, ge=0, le=5)

  @field_validator("title", "anchor_habit", "minimum_viable_effort")
  @classmethod
  def sanitize_habit_text(cls, v: str) -> str:
    return _validate_safe_text(v)


class HabitLogItem(BaseModel):
  """Individual habit completion record."""

  log_id: str = Field(
      default_factory=lambda: f"hlog_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  habit_id: str = Field(min_length=3, max_length=64)
  user_id: str = Field(min_length=3, max_length=64)
  completed_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
  effort_tier: EffortTierType = Field(default="full")
  note: str = Field(default="", max_length=300)
  energy_level: EnergyLevelType = Field(default="medium")


class MaintenanceTracker(BaseModel):
  """Home, vehicle, health, or financial recurring maintenance cadence tracker."""

  tracker_id: str = Field(
      default_factory=lambda: f"mnt_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  user_id: str = Field(min_length=3, max_length=64)
  title: str = Field(min_length=2, max_length=140)
  area: MaintenanceAreaType = Field(default="home_appliance")
  interval_days: int = Field(default=90, ge=1, le=1825)
  lead_time_days: int = Field(default=7, ge=1, le=60)
  last_completed_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
  next_due_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
  active_spawned_task_id: str | None = Field(default=None, max_length=64)
  estimated_cost_usd: float = Field(default=0.0, ge=0.0, le=50000.0)
  instructions_checklist: list[str] = Field(default_factory=list)


class CollaborativeRequest(BaseModel):
  """Task proposed by a partner, family member, or friend awaiting owner acceptance."""

  request_id: str = Field(
      default_factory=lambda: f"req_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  recipient_user_id: str = Field(min_length=3, max_length=64)
  sender_name: str = Field(min_length=1, max_length=80)
  sender_identity_masked: str = Field(default="c***@example.com", max_length=120)
  sender_link_id: str | None = Field(default=None, max_length=64)
  title: str = Field(min_length=2, max_length=160)
  description: str = Field(default="", max_length=600)
  ai_suggested_category: TaskCategoryType = Field(default="collaborative")
  workload_conflict_summary: str = Field(default="", max_length=300)
  suggested_due_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
  urgency: UrgencyType = Field(default="normal")
  status: InboxStatusType = Field(default="pending")
  recipient_response_note: str = Field(default="", max_length=300)
  accepted_task_id: str | None = Field(default=None, max_length=64)
  created_at: str = Field(default_factory=utc_now_iso)
  responded_at: str | None = Field(default=None)

  @field_validator("sender_identity_masked", mode="before")
  @classmethod
  def ensure_sender_masked(cls, v: str) -> str:
    if "@" in v and "***" not in v:
      return mask_email(v)
    return v

  @field_validator("sender_name", "title", "description", "recipient_response_note")
  @classmethod
  def sanitize_collab_text(cls, v: str) -> str:
    return _validate_safe_text(v)


class InviteLinkRecord(BaseModel):
  """Revocable capability invite link storing only a SHA-256 token hash."""

  link_id: str = Field(
      default_factory=lambda: f"lnk_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  owner_user_id: str = Field(min_length=3, max_length=64)
  token_hash: str = Field(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")
  label: str = Field(min_length=1, max_length=60)
  expires_at: str = Field(min_length=10, max_length=32)
  max_uses_per_day: int = Field(default=10, ge=1, le=100)
  use_count: int = Field(default=0, ge=0)
  active: bool = Field(default=True)
  created_at: str = Field(default_factory=utc_now_iso)


class CoachMemoryFact(BaseModel):
  """Long-term user preference or habit insight extracted by the AI Life Coach."""

  memory_id: str = Field(
      default_factory=lambda: f"mem_{uuid.uuid4().hex[:10]}",
      pattern=r"^[a-zA-Z0-9_\-]+$",
  )
  user_id: str = Field(min_length=3, max_length=64)
  topic: str = Field(min_length=2, max_length=60)
  fact: str = Field(min_length=2, max_length=400)
  created_at: str = Field(default_factory=utc_now_iso)
  ttl_expires_at: str | None = Field(default=None)
