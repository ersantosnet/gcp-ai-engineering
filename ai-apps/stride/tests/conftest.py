# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Shared pytest fixtures, test environment isolation, and `FakeFirestoreClient`."""

from __future__ import annotations

import copy
import os
import secrets
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")

import pytest

from stride.clock import FixedClock
from stride.storage.base import StrideRepository
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.sqlite_repo import SQLiteRepository


class FakeDocSnap:
    """In-memory Firestore DocumentSnapshot double with deep-copy isolation."""

    def __init__(
        self, doc_ref: FakeDocRef, data: dict[str, Any] | None
    ) -> None:
        self._ref = doc_ref
        self._data = copy.deepcopy(data) if data is not None else None

    @property
    def id(self) -> str:
        return self._ref.id

    @property
    def reference(self) -> FakeDocRef:
        return self._ref

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._data) if self._data is not None else None


class FakeDocRef:
    """In-memory Firestore DocumentReference double supporting set/get/delete/subcollections."""

    def __init__(self, store: dict[str, dict[str, Any]], path: str) -> None:
        self._store = store
        self._path = path

    @property
    def id(self) -> str:
        return self._path.rsplit("/", 1)[-1]

    @property
    def path(self) -> str:
        return self._path

    def set(self, data: dict[str, Any], merge: bool = False) -> None:
        incoming = copy.deepcopy(data)
        if merge and self._path in self._store:
            merged = copy.deepcopy(self._store[self._path])
            merged.update(incoming)
            self._store[self._path] = merged
        else:
            self._store[self._path] = incoming

    def get(self) -> FakeDocSnap:
        return FakeDocSnap(self, self._store.get(self._path))

    def delete(self) -> None:
        self._store.pop(self._path, None)

    def collection(self, name: str) -> FakeCollectionRef:
        if not name or "/" in name:
            raise ValueError(f"Invalid Firestore collection name: {name!r}")
        return FakeCollectionRef(self._store, f"{self._path}/{name}")


class FakeQuery:
    """Chainable single/multi-predicate Firestore Query double."""

    def __init__(
        self,
        store: dict[str, dict[str, Any]],
        prefix: str,
        filters: list[tuple[str, str, Any]] | None = None,
        orders: list[tuple[str, bool]] | None = None,
        limit_count: int | None = None,
    ) -> None:
        self._store = store
        self._prefix = prefix
        self._filters = list(filters or [])
        self._orders = list(orders or [])
        self._limit = limit_count

    def where(
        self,
        field_path: str | None = None,
        op_string: str | None = None,
        value: Any = None,
        *,
        filter: Any = None,
    ) -> FakeQuery:
        if filter is not None:
            f_path = filter.field_path
            f_op = filter.op_string
            f_val = filter.value
        else:
            if field_path is None or op_string is None:
                raise ValueError("where() requires (field_path, op_string, value) or filter=")
            f_path, f_op, f_val = field_path, op_string, value
        return FakeQuery(
            self._store,
            self._prefix,
            filters=[*self._filters, (f_path, f_op, f_val)],
            orders=self._orders,
            limit_count=self._limit,
        )

    def order_by(self, field_path: str, direction: str = "ASCENDING") -> FakeQuery:
        desc = str(direction).upper().endswith("DESCENDING")
        return FakeQuery(
            self._store,
            self._prefix,
            filters=self._filters,
            orders=[*self._orders, (field_path, desc)],
            limit_count=self._limit,
        )

    def limit(self, count: int) -> FakeQuery:
        return FakeQuery(
            self._store,
            self._prefix,
            filters=self._filters,
            orders=self._orders,
            limit_count=count,
        )

    @staticmethod
    def _matches(doc: dict[str, Any], field_path: str, op: str, expected: Any) -> bool:
        cur: Any = doc
        for part in field_path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                cur = None
                break
            cur = cur[part]
        if op == "==":
            return cur == expected
        if op == "!=":
            return cur != expected
        if op == "<":
            return cur is not None and cur < expected
        if op == "<=":
            return cur is not None and cur <= expected
        if op == ">":
            return cur is not None and cur > expected
        if op == ">=":
            return cur is not None and cur >= expected
        if op == "in":
            return cur in expected
        if op == "array_contains":
            return isinstance(cur, list) and expected in cur
        raise ValueError(f"Unsupported Firestore operator: {op!r}")

    def stream(self) -> list[FakeDocSnap]:
        target_depth = self._prefix.count("/") + 1
        prefix_slash = self._prefix + "/"
        matched: list[tuple[str, dict[str, Any]]] = []
        for path, payload in list(self._store.items()):
            if (
                path.startswith(prefix_slash)
                and path.count("/") == target_depth
                and all(self._matches(payload, f, op, val) for f, op, val in self._filters)
            ):
                matched.append((path, payload))
        for field_path, desc in reversed(self._orders):
            matched.sort(
                key=lambda item: (item[1].get(field_path) is None, item[1].get(field_path)),
                reverse=desc,
            )
        if self._limit is not None:
            matched = matched[: self._limit]
        return [
            FakeDocSnap(FakeDocRef(self._store, path), payload)
            for path, payload in matched
        ]

    def get(self) -> list[FakeDocSnap]:
        return self.stream()


class FakeCollectionRef(FakeQuery):
    """In-memory Firestore CollectionReference double."""

    def __init__(self, store: dict[str, dict[str, Any]], prefix: str) -> None:
        super().__init__(store, prefix)

    def document(self, doc_id: str | None = None) -> FakeDocRef:
        resolved = doc_id if doc_id is not None else secrets.token_hex(10)
        if (
            not isinstance(resolved, str)
            or not resolved
            or "/" in resolved
            or resolved in (".", "..")
            or (resolved.startswith("__") and resolved.endswith("__") and len(resolved) >= 4)
        ):
            raise ValueError(f"Invalid Firestore document ID: {resolved!r}")
        return FakeDocRef(self._store, f"{self._prefix}/{resolved}")


class FakeWriteBatch:
    """Atomic in-memory Firestore WriteBatch double with rollback parity and 500-op cap."""

    MAX_BATCH_OPS: int = 500

    def __init__(self, store: dict[str, dict[str, Any]] | None = None) -> None:
        self._store = store
        self._ops: list[Callable[[], None]] = []
        self._touched_paths: set[str] = set()

    def _record_path(self, doc_ref: FakeDocRef) -> None:
        if doc_ref.path in self._touched_paths:
            raise ValueError(
                f"Firestore WriteBatch cannot modify the same document twice in one commit: {doc_ref.path!r}"
            )
        self._touched_paths.add(doc_ref.path)

    def set(
        self, doc_ref: FakeDocRef, data: dict[str, Any], merge: bool = False
    ) -> FakeWriteBatch:
        self._record_path(doc_ref)
        snapshot = copy.deepcopy(data)
        self._ops.append(lambda: doc_ref.set(snapshot, merge=merge))
        return self

    def delete(self, doc_ref: FakeDocRef) -> FakeWriteBatch:
        self._record_path(doc_ref)
        self._ops.append(doc_ref.delete)
        return self

    def commit(self) -> None:
        if len(self._ops) > self.MAX_BATCH_OPS:
            raise ValueError(
                f"Firestore WriteBatch exceeds maximum of {self.MAX_BATCH_OPS} operations "
                f"(got {len(self._ops)})."
            )
        rollback_snapshot = (
            copy.deepcopy(self._store) if self._store is not None else None
        )
        try:
            for op in self._ops:
                op()
        except Exception:
            if self._store is not None and rollback_snapshot is not None:
                self._store.clear()
                self._store.update(rollback_snapshot)
            raise
        finally:
            self._ops.clear()
            self._touched_paths.clear()


class FakeFirestoreClient:
    """Injectable in-memory Cloud Firestore client for offline parity testing."""

    def __init__(self) -> None:
        self.store: dict[str, dict[str, Any]] = {}

    def collection(self, name: str) -> FakeCollectionRef:
        if not name or "/" in name:
            raise ValueError(f"Invalid top-level Firestore collection: {name!r}")
        return FakeCollectionRef(self.store, name)

    def batch(self) -> FakeWriteBatch:
        return FakeWriteBatch(self.store)


@pytest.fixture
def fixed_clock() -> FixedClock:
    return FixedClock("2026-11-22T12:00:00Z")


@pytest.fixture
def sqlite_repo(tmp_path: Path) -> Iterator[SQLiteRepository]:
    repository = SQLiteRepository(tmp_path / "stride_test.db")
    try:
        yield repository
    finally:
        repository.close()


@pytest.fixture
def firestore_repo() -> FirestoreRepository:
    return FirestoreRepository(
        firestore_client=FakeFirestoreClient(),
        collection_prefix="stride_test",
    )


@pytest.fixture(params=["sqlite", "firestore"])
def repo(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[StrideRepository]:
    if request.param == "sqlite":
        repository: StrideRepository = SQLiteRepository(tmp_path / "stride_parity.db")
    else:
        repository = FirestoreRepository(
            firestore_client=FakeFirestoreClient(),
            collection_prefix="stride_parity",
        )
    try:
        yield repository
    finally:
        repository.close()
