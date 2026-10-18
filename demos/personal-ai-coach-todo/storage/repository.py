"""Unified tenant-isolated repository layer (`storage/repository.py`).

Enforces `mandatory-secure-web-skills`:
- All SQLite queries use strict parameterized `?` placeholders (zero string concatenation).
- All data access methods require an explicit `owner_user_id` (or `recipient_user_id`) and verify
  ownership at the database query boundary to prevent Insecure Direct Object Reference (IDOR).
- Provides both `SQLiteStrideRepository` (default for zero-cost local/offline development) and
  `FirestoreStrideRepository` (GCP Always Free Tier Native Mode adapter).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import json
import sqlite3
import threading
from typing import Any

from models.schemas import (
    CoachMemoryFact,
    CollaborativeRequest,
    GoalItem,
    HabitItem,
    HabitLogItem,
    InviteLinkRecord,
    MaintenanceTracker,
    TaskItem,
    UserProfile,
)


class StrideRepository(ABC):
  """Abstract tenant-scoped persistence interface for StrideAI."""

  @abstractmethod
  def upsert_user(self, profile: UserProfile) -> UserProfile:
    raise NotImplementedError

  @abstractmethod
  def get_user(self, user_id: str) -> UserProfile | None:
    raise NotImplementedError

  @abstractmethod
  def list_users(self) -> list[UserProfile]:
    raise NotImplementedError

  @abstractmethod
  def upsert_goal(self, owner_user_id: str, goal: GoalItem) -> GoalItem:
    raise NotImplementedError

  @abstractmethod
  def list_goals(self, owner_user_id: str) -> list[GoalItem]:
    raise NotImplementedError

  @abstractmethod
  def upsert_task(self, owner_user_id: str, task: TaskItem) -> TaskItem:
    raise NotImplementedError

  @abstractmethod
  def get_task(self, owner_user_id: str, task_id: str) -> TaskItem | None:
    raise NotImplementedError

  @abstractmethod
  def list_tasks(
      self, owner_user_id: str, status: str | None = None
  ) -> list[TaskItem]:
    raise NotImplementedError

  @abstractmethod
  def upsert_habit(self, owner_user_id: str, habit: HabitItem) -> HabitItem:
    raise NotImplementedError

  @abstractmethod
  def get_habit(self, owner_user_id: str, habit_id: str) -> HabitItem | None:
    raise NotImplementedError

  @abstractmethod
  def list_habits(self, owner_user_id: str) -> list[HabitItem]:
    raise NotImplementedError

  @abstractmethod
  def add_habit_log(self, owner_user_id: str, log: HabitLogItem) -> HabitLogItem:
    raise NotImplementedError

  @abstractmethod
  def list_habit_logs(
      self, owner_user_id: str, habit_id: str | None = None
  ) -> list[HabitLogItem]:
    raise NotImplementedError

  @abstractmethod
  def upsert_maintenance(
      self, owner_user_id: str, tracker: MaintenanceTracker
  ) -> MaintenanceTracker:
    raise NotImplementedError

  @abstractmethod
  def get_maintenance(
      self, owner_user_id: str, tracker_id: str
  ) -> MaintenanceTracker | None:
    raise NotImplementedError

  @abstractmethod
  def list_maintenance(self, owner_user_id: str) -> list[MaintenanceTracker]:
    raise NotImplementedError

  @abstractmethod
  def upsert_collaborative_request(
      self, recipient_user_id: str, req: CollaborativeRequest
  ) -> CollaborativeRequest:
    raise NotImplementedError

  @abstractmethod
  def get_collaborative_request(
      self, recipient_user_id: str, request_id: str
  ) -> CollaborativeRequest | None:
    raise NotImplementedError

  @abstractmethod
  def list_collaborative_requests(
      self, recipient_user_id: str, status: str | None = None
  ) -> list[CollaborativeRequest]:
    raise NotImplementedError

  @abstractmethod
  def upsert_invite_link(
      self, owner_user_id: str, link: InviteLinkRecord
  ) -> InviteLinkRecord:
    raise NotImplementedError

  @abstractmethod
  def get_invite_link_by_hash(self, token_hash: str) -> InviteLinkRecord | None:
    raise NotImplementedError

  @abstractmethod
  def list_invite_links(self, owner_user_id: str) -> list[InviteLinkRecord]:
    raise NotImplementedError

  @abstractmethod
  def add_coach_memory(
      self, owner_user_id: str, memory: CoachMemoryFact
  ) -> CoachMemoryFact:
    raise NotImplementedError

  @abstractmethod
  def list_coach_memories(self, owner_user_id: str) -> list[CoachMemoryFact]:
    raise NotImplementedError


def _verify_owner(expected_user_id: str, actual_user_id: str) -> None:
  if expected_user_id != actual_user_id:
    raise PermissionError(
        "Cross-tenant ownership violation: authenticated user does not match record owner."
    )


class SQLiteStrideRepository(StrideRepository):
  """Thread-safe SQLite repository using strictly parameterized `?` SQL statements."""

  def __init__(self, db_path: str = ":memory:") -> None:
    self._db_path = db_path
    self._lock = threading.RLock()
    self._conn = sqlite3.connect(db_path, check_same_thread=False)
    self._conn.row_factory = sqlite3.Row
    self._init_schema()

  def _init_schema(self) -> None:
    with self._lock:
      cur = self._conn.cursor()
      cur.executescript(
          """
          CREATE TABLE IF NOT EXISTS users (
              user_id TEXT PRIMARY KEY,
              payload_json TEXT NOT NULL
          );
          CREATE TABLE IF NOT EXISTS goals (
              goal_id TEXT NOT NULL,
              user_id TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (user_id, goal_id)
          );
          CREATE TABLE IF NOT EXISTS tasks (
              task_id TEXT NOT NULL,
              user_id TEXT NOT NULL,
              status TEXT NOT NULL,
              due_date TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (user_id, task_id)
          );
          CREATE TABLE IF NOT EXISTS habits (
              habit_id TEXT NOT NULL,
              user_id TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (user_id, habit_id)
          );
          CREATE TABLE IF NOT EXISTS habit_logs (
              log_id TEXT NOT NULL,
              user_id TEXT NOT NULL,
              habit_id TEXT NOT NULL,
              completed_date TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (user_id, log_id)
          );
          CREATE TABLE IF NOT EXISTS maintenance_trackers (
              tracker_id TEXT NOT NULL,
              user_id TEXT NOT NULL,
              next_due_date TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (user_id, tracker_id)
          );
          CREATE TABLE IF NOT EXISTS collaborative_requests (
              request_id TEXT NOT NULL,
              recipient_user_id TEXT NOT NULL,
              status TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (recipient_user_id, request_id)
          );
          CREATE TABLE IF NOT EXISTS invite_links (
              link_id TEXT NOT NULL,
              owner_user_id TEXT NOT NULL,
              token_hash TEXT NOT NULL UNIQUE,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (owner_user_id, link_id)
          );
          CREATE TABLE IF NOT EXISTS coach_memories (
              memory_id TEXT NOT NULL,
              user_id TEXT NOT NULL,
              payload_json TEXT NOT NULL,
              PRIMARY KEY (user_id, memory_id)
          );
          """
      )
      self._conn.commit()

  def upsert_user(self, profile: UserProfile) -> UserProfile:
    with self._lock:
      self._conn.execute(
          "INSERT OR REPLACE INTO users (user_id, payload_json) VALUES (?, ?)",
          (profile.user_id, profile.model_dump_json()),
      )
      self._conn.commit()
      return profile

  def get_user(self, user_id: str) -> UserProfile | None:
    with self._lock:
      row = self._conn.execute(
          "SELECT payload_json FROM users WHERE user_id = ?",
          (user_id,),
      ).fetchone()
      if not row:
        return None
      return UserProfile.model_validate_json(row["payload_json"])

  def list_users(self) -> list[UserProfile]:
    with self._lock:
      rows = self._conn.execute(
          "SELECT payload_json FROM users ORDER BY user_id ASC"
      ).fetchall()
      return [UserProfile.model_validate_json(r["payload_json"]) for r in rows]

  def upsert_goal(self, owner_user_id: str, goal: GoalItem) -> GoalItem:
    _verify_owner(owner_user_id, goal.user_id)
    with self._lock:
      self._conn.execute(
          "INSERT OR REPLACE INTO goals (goal_id, user_id, payload_json) VALUES (?, ?, ?)",
          (goal.goal_id, owner_user_id, goal.model_dump_json()),
      )
      self._conn.commit()
      return goal

  def list_goals(self, owner_user_id: str) -> list[GoalItem]:
    with self._lock:
      rows = self._conn.execute(
          "SELECT payload_json FROM goals WHERE user_id = ? ORDER BY goal_id ASC",
          (owner_user_id,),
      ).fetchall()
      return [GoalItem.model_validate_json(r["payload_json"]) for r in rows]

  def upsert_task(self, owner_user_id: str, task: TaskItem) -> TaskItem:
    _verify_owner(owner_user_id, task.user_id)
    with self._lock:
      self._conn.execute(
          """
          INSERT OR REPLACE INTO tasks (task_id, user_id, status, due_date, payload_json)
          VALUES (?, ?, ?, ?, ?)
          """,
          (
              task.task_id,
              owner_user_id,
              task.status,
              task.due_date,
              task.model_dump_json(),
          ),
      )
      self._conn.commit()
      return task

  def get_task(self, owner_user_id: str, task_id: str) -> TaskItem | None:
    with self._lock:
      row = self._conn.execute(
          "SELECT payload_json FROM tasks WHERE user_id = ? AND task_id = ?",
          (owner_user_id, task_id),
      ).fetchone()
      if not row:
        return None
      return TaskItem.model_validate_json(row["payload_json"])

  def list_tasks(
      self, owner_user_id: str, status: str | None = None
  ) -> list[TaskItem]:
    with self._lock:
      if status:
        rows = self._conn.execute(
            "SELECT payload_json FROM tasks WHERE user_id = ? AND status = ? ORDER BY due_date ASC, task_id ASC",
            (owner_user_id, status),
        ).fetchall()
      else:
        rows = self._conn.execute(
            "SELECT payload_json FROM tasks WHERE user_id = ? ORDER BY due_date ASC, task_id ASC",
            (owner_user_id,),
        ).fetchall()
      return [TaskItem.model_validate_json(r["payload_json"]) for r in rows]

  def upsert_habit(self, owner_user_id: str, habit: HabitItem) -> HabitItem:
    _verify_owner(owner_user_id, habit.user_id)
    with self._lock:
      self._conn.execute(
          "INSERT OR REPLACE INTO habits (habit_id, user_id, payload_json) VALUES (?, ?, ?)",
          (habit.habit_id, owner_user_id, habit.model_dump_json()),
      )
      self._conn.commit()
      return habit

  def get_habit(self, owner_user_id: str, habit_id: str) -> HabitItem | None:
    with self._lock:
      row = self._conn.execute(
          "SELECT payload_json FROM habits WHERE user_id = ? AND habit_id = ?",
          (owner_user_id, habit_id),
      ).fetchone()
      if not row:
        return None
      return HabitItem.model_validate_json(row["payload_json"])

  def list_habits(self, owner_user_id: str) -> list[HabitItem]:
    with self._lock:
      rows = self._conn.execute(
          "SELECT payload_json FROM habits WHERE user_id = ? ORDER BY habit_id ASC",
          (owner_user_id,),
      ).fetchall()
      return [HabitItem.model_validate_json(r["payload_json"]) for r in rows]

  def add_habit_log(self, owner_user_id: str, log: HabitLogItem) -> HabitLogItem:
    _verify_owner(owner_user_id, log.user_id)
    with self._lock:
      self._conn.execute(
          """
          INSERT OR REPLACE INTO habit_logs (log_id, user_id, habit_id, completed_date, payload_json)
          VALUES (?, ?, ?, ?, ?)
          """,
          (
              log.log_id,
              owner_user_id,
              log.habit_id,
              log.completed_date,
              log.model_dump_json(),
          ),
      )
      self._conn.commit()
      return log

  def list_habit_logs(
      self, owner_user_id: str, habit_id: str | None = None
  ) -> list[HabitLogItem]:
    with self._lock:
      if habit_id:
        rows = self._conn.execute(
            "SELECT payload_json FROM habit_logs WHERE user_id = ? AND habit_id = ? ORDER BY completed_date DESC",
            (owner_user_id, habit_id),
        ).fetchall()
      else:
        rows = self._conn.execute(
            "SELECT payload_json FROM habit_logs WHERE user_id = ? ORDER BY completed_date DESC",
            (owner_user_id,),
        ).fetchall()
      return [HabitLogItem.model_validate_json(r["payload_json"]) for r in rows]

  def upsert_maintenance(
      self, owner_user_id: str, tracker: MaintenanceTracker
  ) -> MaintenanceTracker:
    _verify_owner(owner_user_id, tracker.user_id)
    with self._lock:
      self._conn.execute(
          """
          INSERT OR REPLACE INTO maintenance_trackers (tracker_id, user_id, next_due_date, payload_json)
          VALUES (?, ?, ?, ?)
          """,
          (
              tracker.tracker_id,
              owner_user_id,
              tracker.next_due_date,
              tracker.model_dump_json(),
          ),
      )
      self._conn.commit()
      return tracker

  def get_maintenance(
      self, owner_user_id: str, tracker_id: str
  ) -> MaintenanceTracker | None:
    with self._lock:
      row = self._conn.execute(
          "SELECT payload_json FROM maintenance_trackers WHERE user_id = ? AND tracker_id = ?",
          (owner_user_id, tracker_id),
      ).fetchone()
      if not row:
        return None
      return MaintenanceTracker.model_validate_json(row["payload_json"])

  def list_maintenance(self, owner_user_id: str) -> list[MaintenanceTracker]:
    with self._lock:
      rows = self._conn.execute(
          "SELECT payload_json FROM maintenance_trackers WHERE user_id = ? ORDER BY next_due_date ASC",
          (owner_user_id,),
      ).fetchall()
      return [
          MaintenanceTracker.model_validate_json(r["payload_json"]) for r in rows
      ]

  def upsert_collaborative_request(
      self, recipient_user_id: str, req: CollaborativeRequest
  ) -> CollaborativeRequest:
    _verify_owner(recipient_user_id, req.recipient_user_id)
    with self._lock:
      self._conn.execute(
          """
          INSERT OR REPLACE INTO collaborative_requests (request_id, recipient_user_id, status, payload_json)
          VALUES (?, ?, ?, ?)
          """,
          (
              req.request_id,
              recipient_user_id,
              req.status,
              req.model_dump_json(),
          ),
      )
      self._conn.commit()
      return req

  def get_collaborative_request(
      self, recipient_user_id: str, request_id: str
  ) -> CollaborativeRequest | None:
    with self._lock:
      row = self._conn.execute(
          "SELECT payload_json FROM collaborative_requests WHERE recipient_user_id = ? AND request_id = ?",
          (recipient_user_id, request_id),
      ).fetchone()
      if not row:
        return None
      return CollaborativeRequest.model_validate_json(row["payload_json"])

  def list_collaborative_requests(
      self, recipient_user_id: str, status: str | None = None
  ) -> list[CollaborativeRequest]:
    with self._lock:
      if status:
        rows = self._conn.execute(
            "SELECT payload_json FROM collaborative_requests WHERE recipient_user_id = ? AND status = ? ORDER BY request_id ASC",
            (recipient_user_id, status),
        ).fetchall()
      else:
        rows = self._conn.execute(
            "SELECT payload_json FROM collaborative_requests WHERE recipient_user_id = ? ORDER BY request_id ASC",
            (recipient_user_id,),
        ).fetchall()
      return [
          CollaborativeRequest.model_validate_json(r["payload_json"])
          for r in rows
      ]

  def upsert_invite_link(
      self, owner_user_id: str, link: InviteLinkRecord
  ) -> InviteLinkRecord:
    _verify_owner(owner_user_id, link.owner_user_id)
    with self._lock:
      self._conn.execute(
          """
          INSERT OR REPLACE INTO invite_links (link_id, owner_user_id, token_hash, payload_json)
          VALUES (?, ?, ?, ?)
          """,
          (
              link.link_id,
              owner_user_id,
              link.token_hash,
              link.model_dump_json(),
          ),
      )
      self._conn.commit()
      return link

  def get_invite_link_by_hash(self, token_hash: str) -> InviteLinkRecord | None:
    with self._lock:
      row = self._conn.execute(
          "SELECT payload_json FROM invite_links WHERE token_hash = ?",
          (token_hash,),
      ).fetchone()
      if not row:
        return None
      return InviteLinkRecord.model_validate_json(row["payload_json"])

  def list_invite_links(self, owner_user_id: str) -> list[InviteLinkRecord]:
    with self._lock:
      rows = self._conn.execute(
          "SELECT payload_json FROM invite_links WHERE owner_user_id = ? ORDER BY link_id ASC",
          (owner_user_id,),
      ).fetchall()
      return [
          InviteLinkRecord.model_validate_json(r["payload_json"]) for r in rows
      ]

  def add_coach_memory(
      self, owner_user_id: str, memory: CoachMemoryFact
  ) -> CoachMemoryFact:
    _verify_owner(owner_user_id, memory.user_id)
    with self._lock:
      self._conn.execute(
          "INSERT OR REPLACE INTO coach_memories (memory_id, user_id, payload_json) VALUES (?, ?, ?)",
          (memory.memory_id, owner_user_id, memory.model_dump_json()),
      )
      self._conn.commit()
      return memory

  def list_coach_memories(self, owner_user_id: str) -> list[CoachMemoryFact]:
    with self._lock:
      rows = self._conn.execute(
          "SELECT payload_json FROM coach_memories WHERE user_id = ? ORDER BY memory_id ASC",
          (owner_user_id,),
      ).fetchall()
      return [
          CoachMemoryFact.model_validate_json(r["payload_json"]) for r in rows
      ]


class FirestoreStrideRepository(StrideRepository):
  """Cloud Firestore Native Mode repository (`users/{owner_uid}/...`) for GCP Always Free Tier.

  Accepts an optional `firestore_client` (such as `google.cloud.firestore.Client` or a mock
  client in unit tests) and keeps a global token_hash lookup index for O(1) invite link verification.
  """

  def __init__(
      self,
      firestore_client: Any = None,
      root_collection: str = "stride_users",
  ) -> None:
    if firestore_client is None:
      from google.cloud import firestore  # type: ignore

      firestore_client = firestore.Client()
    self._db = firestore_client
    self._root = root_collection

  def _user_doc(self, user_id: str) -> Any:
    return self._db.collection(self._root).document(user_id)

  def _subcol(self, user_id: str, subcollection: str) -> Any:
    return self._user_doc(user_id).collection(subcollection)

  def upsert_user(self, profile: UserProfile) -> UserProfile:
    self._user_doc(profile.user_id).set(json.loads(profile.model_dump_json()))
    return profile

  def get_user(self, user_id: str) -> UserProfile | None:
    snap = self._user_doc(user_id).get()
    if not snap.exists:
      return None
    return UserProfile.model_validate(snap.to_dict())

  def list_users(self) -> list[UserProfile]:
    snaps = self._db.collection(self._root).stream()
    return [UserProfile.model_validate(s.to_dict()) for s in snaps if s.exists]

  def upsert_goal(self, owner_user_id: str, goal: GoalItem) -> GoalItem:
    _verify_owner(owner_user_id, goal.user_id)
    self._subcol(owner_user_id, "goals").document(goal.goal_id).set(
        json.loads(goal.model_dump_json())
    )
    return goal

  def list_goals(self, owner_user_id: str) -> list[GoalItem]:
    snaps = self._subcol(owner_user_id, "goals").stream()
    return [GoalItem.model_validate(s.to_dict()) for s in snaps if s.exists]

  def upsert_task(self, owner_user_id: str, task: TaskItem) -> TaskItem:
    _verify_owner(owner_user_id, task.user_id)
    self._subcol(owner_user_id, "tasks").document(task.task_id).set(
        json.loads(task.model_dump_json())
    )
    return task

  def get_task(self, owner_user_id: str, task_id: str) -> TaskItem | None:
    snap = self._subcol(owner_user_id, "tasks").document(task_id).get()
    if not snap.exists:
      return None
    return TaskItem.model_validate(snap.to_dict())

  def list_tasks(
      self, owner_user_id: str, status: str | None = None
  ) -> list[TaskItem]:
    snaps = self._subcol(owner_user_id, "tasks").stream()
    items = [TaskItem.model_validate(s.to_dict()) for s in snaps if s.exists]
    if status:
      items = [t for t in items if t.status == status]
    return sorted(items, key=lambda t: (t.due_date, t.task_id))

  def upsert_habit(self, owner_user_id: str, habit: HabitItem) -> HabitItem:
    _verify_owner(owner_user_id, habit.user_id)
    self._subcol(owner_user_id, "habits").document(habit.habit_id).set(
        json.loads(habit.model_dump_json())
    )
    return habit

  def get_habit(self, owner_user_id: str, habit_id: str) -> HabitItem | None:
    snap = self._subcol(owner_user_id, "habits").document(habit_id).get()
    if not snap.exists:
      return None
    return HabitItem.model_validate(snap.to_dict())

  def list_habits(self, owner_user_id: str) -> list[HabitItem]:
    snaps = self._subcol(owner_user_id, "habits").stream()
    return [HabitItem.model_validate(s.to_dict()) for s in snaps if s.exists]

  def add_habit_log(self, owner_user_id: str, log: HabitLogItem) -> HabitLogItem:
    _verify_owner(owner_user_id, log.user_id)
    self._subcol(owner_user_id, "habit_logs").document(log.log_id).set(
        json.loads(log.model_dump_json())
    )
    return log

  def list_habit_logs(
      self, owner_user_id: str, habit_id: str | None = None
  ) -> list[HabitLogItem]:
    snaps = self._subcol(owner_user_id, "habit_logs").stream()
    logs = [HabitLogItem.model_validate(s.to_dict()) for s in snaps if s.exists]
    if habit_id:
      logs = [l for l in logs if l.habit_id == habit_id]
    return sorted(logs, key=lambda l: l.completed_date, reverse=True)

  def upsert_maintenance(
      self, owner_user_id: str, tracker: MaintenanceTracker
  ) -> MaintenanceTracker:
    _verify_owner(owner_user_id, tracker.user_id)
    self._subcol(owner_user_id, "maintenance").document(tracker.tracker_id).set(
        json.loads(tracker.model_dump_json())
    )
    return tracker

  def get_maintenance(
      self, owner_user_id: str, tracker_id: str
  ) -> MaintenanceTracker | None:
    snap = self._subcol(owner_user_id, "maintenance").document(tracker_id).get()
    if not snap.exists:
      return None
    return MaintenanceTracker.model_validate(snap.to_dict())

  def list_maintenance(self, owner_user_id: str) -> list[MaintenanceTracker]:
    snaps = self._subcol(owner_user_id, "maintenance").stream()
    items = [
        MaintenanceTracker.model_validate(s.to_dict())
        for s in snaps
        if s.exists
    ]
    return sorted(items, key=lambda m: m.next_due_date)

  def upsert_collaborative_request(
      self, recipient_user_id: str, req: CollaborativeRequest
  ) -> CollaborativeRequest:
    _verify_owner(recipient_user_id, req.recipient_user_id)
    self._subcol(recipient_user_id, "inbox").document(req.request_id).set(
        json.loads(req.model_dump_json())
    )
    return req

  def get_collaborative_request(
      self, recipient_user_id: str, request_id: str
  ) -> CollaborativeRequest | None:
    snap = self._subcol(recipient_user_id, "inbox").document(request_id).get()
    if not snap.exists:
      return None
    return CollaborativeRequest.model_validate(snap.to_dict())

  def list_collaborative_requests(
      self, recipient_user_id: str, status: str | None = None
  ) -> list[CollaborativeRequest]:
    snaps = self._subcol(recipient_user_id, "inbox").stream()
    items = [
        CollaborativeRequest.model_validate(s.to_dict())
        for s in snaps
        if s.exists
    ]
    if status:
      items = [r for r in items if r.status == status]
    return items

  def upsert_invite_link(
      self, owner_user_id: str, link: InviteLinkRecord
  ) -> InviteLinkRecord:
    _verify_owner(owner_user_id, link.owner_user_id)
    payload = json.loads(link.model_dump_json())
    self._subcol(owner_user_id, "invite_links").document(link.link_id).set(
        payload
    )
    self._db.collection(f"{self._root}_invite_index").document(
        link.token_hash
    ).set(payload)
    return link

  def get_invite_link_by_hash(self, token_hash: str) -> InviteLinkRecord | None:
    snap = (
        self._db.collection(f"{self._root}_invite_index")
        .document(token_hash)
        .get()
    )
    if not snap.exists:
      return None
    return InviteLinkRecord.model_validate(snap.to_dict())

  def list_invite_links(self, owner_user_id: str) -> list[InviteLinkRecord]:
    snaps = self._subcol(owner_user_id, "invite_links").stream()
    return [
        InviteLinkRecord.model_validate(s.to_dict()) for s in snaps if s.exists
    ]

  def add_coach_memory(
      self, owner_user_id: str, memory: CoachMemoryFact
  ) -> CoachMemoryFact:
    _verify_owner(owner_user_id, memory.user_id)
    self._subcol(owner_user_id, "coach_memories").document(memory.memory_id).set(
        json.loads(memory.model_dump_json())
    )
    return memory

  def list_coach_memories(self, owner_user_id: str) -> list[CoachMemoryFact]:
    snaps = self._subcol(owner_user_id, "coach_memories").stream()
    return [
        CoachMemoryFact.model_validate(s.to_dict()) for s in snaps if s.exists
    ]
