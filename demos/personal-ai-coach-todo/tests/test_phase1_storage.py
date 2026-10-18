"""Phase 1 Test Suite: Config Secret Resolution, Schemas, PII Masking & Tenant-Isolated Storage."""

from __future__ import annotations

from typing import Any
import pytest
from pydantic import ValidationError

from backend.config import resolve_secret
from data.seed_data import (
    DEMO_INVITE_TOKEN_HASH,
    DEMO_OWNER_UID,
    DEMO_PARTNER_UID,
    seed_demo_repository,
)
from models.schemas import (
    GoalItem,
    TaskItem,
    UserProfile,
    mask_email,
)
from storage.repository import (
    FirestoreStrideRepository,
    SQLiteStrideRepository,
)


class _MockDocSnap:

  def __init__(self, data: dict[str, Any] | None) -> None:
    self._data = data

  @property
  def exists(self) -> bool:
    return self._data is not None

  def to_dict(self) -> dict[str, Any]:
    return dict(self._data or {})


class _MockDocRef:

  def __init__(self, store: dict[str, Any], path: str) -> None:
    self._store = store
    self._path = path

  def set(self, data: dict[str, Any]) -> None:
    self._store[self._path] = dict(data)

  def get(self) -> _MockDocSnap:
    return _MockDocSnap(self._store.get(self._path))

  def collection(self, name: str) -> _MockCollectionRef:
    return _MockCollectionRef(self._store, f"{self._path}/{name}")


class _MockCollectionRef:

  def __init__(self, store: dict[str, Any], prefix: str) -> None:
    self._store = store
    self._prefix = prefix

  def document(self, doc_id: str) -> _MockDocRef:
    return _MockDocRef(self._store, f"{self._prefix}/{doc_id}")

  def stream(self) -> list[_MockDocSnap]:
    results: list[_MockDocSnap] = []
    target_depth = self._prefix.count("/") + 1
    for k, v in self._store.items():
      if k.startswith(self._prefix + "/") and k.count("/") == target_depth:
        results.append(_MockDocSnap(v))
    return results


class _MockFirestoreClient:

  def __init__(self) -> None:
    self.store: dict[str, Any] = {}

  def collection(self, name: str) -> _MockCollectionRef:
    return _MockCollectionRef(self.store, name)


def test_secret_resolution_dev_vs_prod(monkeypatch: pytest.MonkeyPatch) -> None:
  monkeypatch.delenv("TEST_MISSING_SECRET", raising=False)
  ephemeral = resolve_secret("TEST_MISSING_SECRET", app_env="development")
  assert len(ephemeral) == 64

  with pytest.raises(RuntimeError, match="Failing closed"):
    resolve_secret("TEST_MISSING_SECRET", app_env="production")


def test_pii_email_masking_and_validation() -> None:
  assert mask_email("alex.rivera@example.com") == "a***@example.com"
  user = UserProfile(
      user_id="user_test",
      email_masked="sam.partner@domain.org",
      display_name="Sam",
  )
  assert user.email_masked == "s***@domain.org"

  with pytest.raises(ValidationError):
    TaskItem(
        user_id="user_test",
        title="Bad RRULE task",
        due_date="2026-10-17",
        rrule="DROP TABLE tasks;--",
    )


def test_sqlite_and_firestore_crud_parity_and_tenant_isolation() -> None:
  sqlite_repo = SQLiteStrideRepository(":memory:")
  fs_repo = FirestoreStrideRepository(firestore_client=_MockFirestoreClient())

  for repo in (sqlite_repo, fs_repo):
    counts = seed_demo_repository(repo)
    assert counts["goals"] == 4
    assert counts["habits"] == 5
    assert counts["maintenance_trackers"] == 5
    assert counts["tasks"] == 5
    assert counts["pending_inbox_requests"] == 3

    alex_tasks = repo.list_tasks(DEMO_OWNER_UID)
    assert len(alex_tasks) == 5
    sam_tasks = repo.list_tasks(DEMO_PARTNER_UID)
    assert len(sam_tasks) == 0

    # Verify cross-tenant IDOR protection on read and write
    assert repo.get_task(DEMO_PARTNER_UID, "task_top1_gym_upper") is None
    with pytest.raises(PermissionError, match="Cross-tenant ownership violation"):
      repo.upsert_goal(
          DEMO_PARTNER_UID,
          GoalItem(
              user_id=DEMO_OWNER_UID,
              title="Unauthorized goal mutation",
              why_it_matters="Should fail",
              target_date="2026-12-31",
          ),
      )

    # Verify SHA-256 invite link lookup
    link = repo.get_invite_link_by_hash(DEMO_INVITE_TOKEN_HASH)
    assert link is not None
    assert link.owner_user_id == DEMO_OWNER_UID
