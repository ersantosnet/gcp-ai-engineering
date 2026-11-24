# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson l04_3 Exercise — FirestoreSessionService & DatabaseSessionService(db_url=...)."""

from __future__ import annotations

from typing import Any


def build_session_service(
    backend: str,
    *,
    project_id: str = "my-project-id",
    database_id: str = "adk-basics-sessions",
    db_url: str | None = None,
) -> Any:
    """TODO 1: Construct a persistent ADK 2.15 session service for `"firestore"` or `"database"`.

    Requirements:
      - For `"firestore"`: pass `client=firestore.AsyncClient(project=project_id, database=database_id)`
        into `FirestoreSessionService(client=...)`.
      - For `"database"`: require non-empty `db_url` and pass `DatabaseSessionService(db_url=db_url)`.
      - Raise `ValueError` for unknown backends or missing `db_url`.
    """
    raise NotImplementedError("TODO 1: Implement build_session_service().")


def verify_sqlite_cold_restart() -> dict[str, Any]:
    """TODO 2: Persist a session in a temporary SQLite DB, close it, reopen, and verify events."""
    raise NotImplementedError("TODO 2: Implement verify_sqlite_cold_restart().")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    res = verify_sqlite_cold_restart()
    assert res["reloaded_event_count"] >= 2


if __name__ == "__main__":
    run_checks()
