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
"""Dual SQLite and Cloud Firestore tenant-scoped storage package for Stride."""

from __future__ import annotations

from typing import Any

from stride.config import AppConfig
from stride.storage.base import (
    StrideRepository,
    build_default_categories,
    compute_habit_day_summary,
    deterministic_default_category_id,
    resolve_effective_daily_target,
    verify_owner,
)
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.migrate_v2 import backfill_v2_all_users, backfill_v2_for_user
from stride.storage.sqlite_repo import SQLiteRepository

SQLiteStrideRepository = SQLiteRepository
FirestoreStrideRepository = FirestoreRepository


def create_repository(
    config: AppConfig,
    firestore_client: Any = None,
) -> StrideRepository:
    """Constructs the active `StrideRepository` (`sqlite` or `firestore`) from `AppConfig`."""
    if config.storage_backend == "firestore":
        return FirestoreRepository(
            firestore_client=firestore_client,
            collection_prefix=config.firestore_collection_prefix,
            project=config.google_cloud_project or None,
        )
    return SQLiteRepository(config.sqlite_db_path)


__all__ = [
    "FirestoreRepository",
    "FirestoreStrideRepository",
    "SQLiteRepository",
    "SQLiteStrideRepository",
    "StrideRepository",
    "backfill_v2_all_users",
    "backfill_v2_for_user",
    "build_default_categories",
    "compute_habit_day_summary",
    "create_repository",
    "deterministic_default_category_id",
    "resolve_effective_daily_target",
    "verify_owner",
]
