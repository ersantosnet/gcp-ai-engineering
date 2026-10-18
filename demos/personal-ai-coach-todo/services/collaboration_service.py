"""Collaborative Task Inbox & Revocable SHA-256 Capability Invite Links (`services/collaboration_service.py`).

Enables two frictionless collaboration paths:
1. Authenticated Peer Proposals: Signed-in family members, partners, or friends propose tasks to a user.
2. Revocable Capability Invite Links (`/share/<token>`): SHA-256 hashed capability tokens with
   expiration (`expires_at`), daily usage caps (`max_uses_per_day`), and lazy expiration cleanup.

All incoming proposals land in `status="pending"` inside the recipient's Approval Inbox with an
automated Workload Conflict Summary, never mutating active tasks until the owner explicitly accepts.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Literal

from fastapi import HTTPException

from models.schemas import (
    CollaborativeRequest,
    InviteLinkRecord,
    TaskCategoryType,
    TaskItem,
    UrgencyType,
    mask_email,
    utc_now_iso,
)
from storage.repository import StrideRepository


def hash_capability_token(raw_token: str) -> str:
  """Returns the hex SHA-256 digest of a capability invite token."""
  return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def infer_task_category(title: str, description: str = "") -> TaskCategoryType:
  """Lightweight deterministic keyword classifier for collaborative task proposals."""
  combined = f"{title} {description}".lower()
  if any(w in combined for w in ("gym", "run", "track", "workout", "squat", "lift", "cardio")):
    return "gym"
  if any(w in combined for w in ("meal", "grocery", "protein", "cook", "dinner", "salmon", "food")):
    return "nutrition"
  if any(w in combined for w in ("clean", "vacuum", "dishes", "laundry", "tidy", "declutter")):
    return "home_cleaning"
  if any(w in combined for w in ("filter", "bulb", "oil", "repair", "fix", "service", "plumber", "hvac")):
    return "maintenance"
  return "errands"


class CollaborationService:
  """Manages SHA-256 capability invite links, workload impact checks, and inbox decisions."""

  def __init__(self, repo: StrideRepository) -> None:
    self._repo = repo

  def create_invite_link(
      self,
      owner_user_id: str,
      label: str,
      days_valid: int = 30,
      max_uses_per_day: int = 10,
  ) -> tuple[str, InviteLinkRecord]:
    """Creates a revocable capability link and returns `(raw_token_shown_once, InviteLinkRecord)`."""
    raw_token = f"stride_{secrets.token_urlsafe(24)}"
    token_hash = hash_capability_token(raw_token)
    expires_dt = datetime.now(timezone.utc) + timedelta(days=max(1, days_valid))
    record = InviteLinkRecord(
        owner_user_id=owner_user_id,
        token_hash=token_hash,
        label=label,
        expires_at=expires_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        max_uses_per_day=max_uses_per_day,
        use_count=0,
        active=True,
    )
    self._repo.upsert_invite_link(owner_user_id, record)
    return raw_token, record

  def revoke_invite_link(
      self, owner_user_id: str, link_id: str
  ) -> InviteLinkRecord:
    """Revokes an existing capability invite link owned by `owner_user_id`."""
    links = self._repo.list_invite_links(owner_user_id)
    target = next((l for l in links if l.link_id == link_id), None)
    if not target:
      raise HTTPException(status_code=404, detail="Invite link not found.")
    updated = target.model_copy(update={"active": False})
    return self._repo.upsert_invite_link(owner_user_id, updated)

  def evaluate_workload_conflict(
      self, recipient_user_id: str, suggested_due_date: str
  ) -> str:
    """Computes an AI-ready workload conflict summary for the recipient on `suggested_due_date`."""
    user = self._repo.get_user(recipient_user_id)
    capacity = user.daily_focus_capacity if user else 3
    active_tasks = [
        t
        for t in self._repo.list_tasks(recipient_user_id, status="todo")
        if t.due_date == suggested_due_date
    ]
    must_dos = [t for t in active_tasks if t.priority == "p1_must_do"]
    total_mins = sum(t.estimated_minutes for t in active_tasks)

    if len(must_dos) >= capacity:
      return (
          f"High load alert: {len(must_dos)}/{capacity} Must-Do slots already full on "
          f"{suggested_due_date} ({total_mins} mins committed). Consider counter-scheduling."
      )
    return (
        f"Fits schedule cleanly: {len(must_dos)}/{capacity} Must-Do slots used on "
        f"{suggested_due_date} ({total_mins} mins committed)."
    )

  def submit_peer_proposal(
      self,
      sender_user_id: str,
      recipient_user_id: str,
      title: str,
      description: str,
      suggested_due_date: str,
      urgency: UrgencyType = "normal",
  ) -> CollaborativeRequest:
    """Submits a collaborative task proposal from an authenticated peer user."""
    sender = self._repo.get_user(sender_user_id)
    if not sender:
      raise HTTPException(status_code=403, detail="Unknown sender profile.")
    recipient = self._repo.get_user(recipient_user_id)
    if not recipient:
      raise HTTPException(status_code=404, detail="Recipient user not found.")

    pending = self._repo.list_collaborative_requests(
        recipient_user_id, status="pending"
    )
    if len(pending) >= 25:
      raise HTTPException(
          status_code=429,
          detail="Recipient's pending approval inbox is currently full (max 25 items).",
      )

    category = infer_task_category(title, description)
    conflict_summary = self.evaluate_workload_conflict(
        recipient_user_id, suggested_due_date
    )
    req = CollaborativeRequest(
        recipient_user_id=recipient_user_id,
        sender_name=sender.display_name,
        sender_identity_masked=sender.email_masked,
        title=title,
        description=description,
        ai_suggested_category=category,
        workload_conflict_summary=conflict_summary,
        suggested_due_date=suggested_due_date,
        urgency=urgency,
        status="pending",
    )
    return self._repo.upsert_collaborative_request(recipient_user_id, req)

  def submit_invite_link_proposal(
      self,
      raw_token: str,
      sender_name: str,
      sender_email: str,
      title: str,
      description: str,
      suggested_due_date: str,
      urgency: UrgencyType = "normal",
  ) -> CollaborativeRequest:
    """Validates a capability invite link token and submits a pending proposal to the link owner."""
    token_hash = hash_capability_token(raw_token)
    link = self._repo.get_invite_link_by_hash(token_hash)
    if not link or not link.active:
      raise HTTPException(
          status_code=410,
          detail="This collaborative invite link has been revoked or does not exist.",
      )

    # Lazy expiration check & cleanup (stays 100% within Firestore Always Free Tier)
    now_iso = utc_now_iso()
    if link.expires_at < now_iso:
      expired_link = link.model_copy(update={"active": False})
      self._repo.upsert_invite_link(link.owner_user_id, expired_link)
      raise HTTPException(
          status_code=410,
          detail="This collaborative invite link has expired.",
      )

    if link.use_count >= link.max_uses_per_day:
      raise HTTPException(
          status_code=429,
          detail="Daily submission limit reached for this invite link.",
      )

    updated_link = link.model_copy(update={"use_count": link.use_count + 1})
    self._repo.upsert_invite_link(link.owner_user_id, updated_link)

    category = infer_task_category(title, description)
    conflict_summary = self.evaluate_workload_conflict(
        link.owner_user_id, suggested_due_date
    )
    req = CollaborativeRequest(
        recipient_user_id=link.owner_user_id,
        sender_name=sender_name,
        sender_identity_masked=mask_email(sender_email),
        sender_link_id=link.link_id,
        title=title,
        description=description,
        ai_suggested_category=category,
        workload_conflict_summary=conflict_summary,
        suggested_due_date=suggested_due_date,
        urgency=urgency,
        status="pending",
    )
    return self._repo.upsert_collaborative_request(link.owner_user_id, req)

  def decide_collaborative_request(
      self,
      owner_user_id: str,
      request_id: str,
      decision: Literal["accept", "decline"],
      override_due_date: str | None = None,
      response_note: str = "",
  ) -> tuple[CollaborativeRequest, TaskItem | None]:
    """Atomically accepts (spawning a linked TaskItem) or declines a collaborative proposal."""
    req = self._repo.get_collaborative_request(owner_user_id, request_id)
    if not req:
      raise HTTPException(
          status_code=404, detail="Collaborative task request not found."
      )
    if req.status != "pending":
      raise HTTPException(
          status_code=400,
          detail=f"Request '{request_id}' has already been {req.status}.",
      )

    now_iso = utc_now_iso()
    if decision == "decline":
      declined = req.model_copy(
          update={
              "status": "declined",
              "recipient_response_note": response_note
              or "Declined due to current schedule capacity.",
              "responded_at": now_iso,
          }
      )
      self._repo.upsert_collaborative_request(owner_user_id, declined)
      return declined, None

    final_due_date = override_due_date or req.suggested_due_date
    priority = "p1_must_do" if req.urgency == "high" else "p2_important"
    spawned_task = TaskItem(
        user_id=owner_user_id,
        title=req.title,
        notes=f"From {req.sender_name}: {req.description}".strip(),
        category=req.ai_suggested_category,
        priority=priority,
        due_date=final_due_date,
        estimated_minutes=25,
        energy_level="medium",
        source_request_id=req.request_id,
        status="todo",
    )
    self._repo.upsert_task(owner_user_id, spawned_task)

    accepted = req.model_copy(
        update={
            "status": "accepted",
            "suggested_due_date": final_due_date,
            "recipient_response_note": response_note
            or f"Accepted and scheduled for {final_due_date}.",
            "accepted_task_id": spawned_task.task_id,
            "responded_at": now_iso,
        }
    )
    self._repo.upsert_collaborative_request(owner_user_id, accepted)
    return accepted, spawned_task
