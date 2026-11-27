# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Unit tests for concurrent `fcntl` ledger locking and 10-category teardown."""

from __future__ import annotations

import concurrent.futures
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from adk_lab import teardown as teardown_mod
from adk_lab.config import AdkLabConfig
from adk_lab.ledger import (
    clear_ledger,
    list_resources,
    record_resource,
    remove_resource,
    resolve_ledger_path,
)
from adk_lab.teardown import (
    RESOURCE_CATEGORIES,
    SUPPORTED_RESOURCE_KINDS,
    _destroy_single_resource,
    teardown_all,
    teardown_owner,
    teardown_workshop,
)
from adk_lab.teardown import main as teardown_main


def test_ledger_honors_env_override_and_thread_concurrency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resolved = resolve_ledger_path()
    assert resolved.parent == tmp_path

    fsync_calls: list[int] = []
    monkeypatch.setattr(os, "fsync", fsync_calls.append)

    def _write_item(idx: int) -> None:
        record_resource(
            "gcs_prefix",
            f"gs://my-project-id-adk-artifacts/run_{idx}/",
            owner_tag=f"thread_{idx % 3}",
            workshop="google-adk-basics",
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_write_item, range(8)))

    raw = json.loads(resolved.read_text(encoding="utf-8"))
    assert len(raw["resources"]) == 8
    assert len(list_resources(active_only=True)) == 8
    assert len(fsync_calls) == 8


def test_ledger_multiprocess_fcntl_locking(tmp_path: Path) -> None:
    ledger_path = tmp_path / "mp_ledger.json"
    if hasattr(os, "fork") and threading.active_count() == 1:
        pids: list[int] = []
        for wid in range(3):
            pid = os.fork()
            if pid == 0:
                exit_code = 1
                try:
                    for i in range(2):
                        record_resource(
                            "bq_table",
                            f"adk_workshop.proc_{wid}_{i}",
                            owner_tag=f"proc_{wid}",
                            workshop="google-adk-basics",
                            ledger_path=ledger_path,
                        )
                    exit_code = 0
                finally:
                    os._exit(exit_code)
            pids.append(pid)
        statuses: list[int] = []
        for pid in pids:
            _, status = os.waitpid(pid, 0)
            statuses.append(status)
        for status in statuses:
            assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0
    else:
        code = (
            "import sys; from pathlib import Path; from adk_lab.ledger import record_resource; "
            "lp = Path(sys.argv[1]); wid = int(sys.argv[2]); "
            "[record_resource('bq_table', f'adk_workshop.proc_{wid}_{i}', "
            "owner_tag=f'proc_{wid}', workshop='google-adk-basics', ledger_path=lp) for i in range(2)]"
        )
        procs = [
            subprocess.Popen([sys.executable, "-B", "-c", code, str(ledger_path), str(pid)])
            for pid in range(3)
        ]
        for proc in procs:
            assert proc.wait(timeout=15) == 0

    entries = list_resources(active_only=True, ledger_path=ledger_path)
    assert len(entries) == 6
    assert remove_resource("bq_table", "adk_workshop.proc_0_0", ledger_path=ledger_path) is True
    assert len(list_resources(active_only=True, ledger_path=ledger_path)) == 5
    assert clear_ledger(owner_tag="proc_1", ledger_path=ledger_path) == 2


def test_owner_and_workshop_teardown_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "fsync", lambda _fd: None)
    ledger_path = tmp_path / "isolation.json"
    record_resource(
        "bq_table",
        "adk_workshop.temp_a",
        owner_tag="lesson:a",
        workshop="google-adk-basics",
        metadata={"dry_run": True},
        ledger_path=ledger_path,
    )
    record_resource(
        "bq_table",
        "adk_workshop.temp_b",
        owner_tag="lesson:b",
        workshop="google-adk-intermediate",
        metadata={"dry_run": True},
        ledger_path=ledger_path,
    )

    res_a = teardown_owner("lesson:a", ledger_path=ledger_path, dry_run=False)
    assert len(res_a["deleted"]) == 1
    assert res_a["remaining_active"] == 0

    still_active = list_resources(active_only=True, ledger_path=ledger_path)
    assert len(still_active) == 1
    assert still_active[0]["owner_tag"] == "lesson:b"

    res_ws = teardown_workshop("google-adk-intermediate", ledger_path=ledger_path, dry_run=False)
    assert len(res_ws["deleted"]) == 1
    assert list_resources(active_only=True, ledger_path=ledger_path) == []


def test_teardown_dry_run_covers_all_10_resource_categories(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert len(RESOURCE_CATEGORIES) == 10
    ledger_path = tmp_path / "all_10_categories.json"
    seeded_entries = [
        {
            "kind": kind,
            "resource_id": f"resource-{idx}-{kind}",
            "owner_tag": "lesson:capstone",
            "workshop": "google-adk-advanced",
            "status": "ACTIVE",
            "created_at": "2026-11-24T00:00:00Z",
            "updated_at": "2026-11-24T00:00:00Z",
            "metadata": (
                {"prior_floor_setting": {"enable_floor_setting_enforcement": False}}
                if kind == "model_armor_floor_setting"
                else {}
            ),
        }
        for idx, kind in enumerate(SUPPORTED_RESOURCE_KINDS, 1)
    ]
    ledger_path.write_text(
        json.dumps({"version": 1, "updated_at": "2026-11-24T00:00:00Z", "resources": seeded_entries}),
        encoding="utf-8",
    )

    plan = teardown_all(ledger_path=ledger_path, dry_run=True)
    assert plan["dry_run"] is True
    assert len(plan["deleted"]) == len(SUPPORTED_RESOURCE_KINDS)
    assert plan["errors"] == []
    # Dry-run must leave all ledger entries untouched
    assert plan["remaining_active"] == len(SUPPORTED_RESOURCE_KINDS)

    engine_item = next(item for item in plan["deleted"] if item["kind"] == "agent_runtime_engine")
    assert "Sessions" in engine_item["action"]
    assert "Memory Bank" in engine_item["action"]

    floor_item = next(item for item in plan["deleted"] if item["kind"] == "model_armor_floor_setting")
    assert "Restore prior floor setting snapshot" in floor_item["action"]

    # Verify CLI --dry-run exits 0 cleanly
    rc = teardown_main(["--dry-run", "--ledger", str(ledger_path)])
    captured = capsys.readouterr()
    assert rc == 0
    assert "[TEARDOWN DRY-RUN]" in captured.out


def test_live_teardown_fails_closed_on_missing_or_placeholder_project_and_unsafe_targets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "fsync", lambda _fd: None)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("PROJECT_ID", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)

    ledger_path = tmp_path / "fail_closed.json"
    ledger_path.write_text(
        json.dumps(
            {
                "version": 1,
                "updated_at": "2026-11-24T00:00:00Z",
                "resources": [
                    {
                        "kind": "cloud_run_service",
                        "resource_id": "thelook-svc",
                        "owner_tag": "lesson:deploy",
                        "workshop": "google-adk-agentcli",
                        "status": "ACTIVE",
                        "created_at": "2026-11-24T00:00:00Z",
                        "updated_at": "2026-11-24T00:00:00Z",
                        "metadata": {"project_id": ""},
                    },
                    {
                        "kind": "cloud_run_service",
                        "resource_id": "thelook-svc-2",
                        "owner_tag": "lesson:deploy",
                        "workshop": "google-adk-agentcli",
                        "status": "ACTIVE",
                        "created_at": "2026-11-24T00:00:00Z",
                        "updated_at": "2026-11-24T00:00:00Z",
                        "metadata": {"project_id": "my-project-id"},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    res_empty = teardown_all(
        config=AdkLabConfig(project_id=""),
        ledger_path=ledger_path,
        dry_run=False,
    )
    assert res_empty["deleted"] == []
    assert len(res_empty["errors"]) == 2
    assert res_empty["remaining_active"] == 2
    assert res_empty["remaining_failed"] == 2
    entries = list_resources(active_only=False, ledger_path=ledger_path)
    assert all(e["status"] == "FAILED" for e in entries)

    # Retrying FAILED entries via CLI without valid project must still return exit code 1
    rc = teardown_main(["--ledger", str(ledger_path)])
    assert rc == 1

    valid_cfg = AdkLabConfig(project_id="acme-live-demo-01", location="us-central1")
    with pytest.raises(ValueError, match="empty prefix"):
        _destroy_single_resource("gcs_prefix", "gs://my-real-bucket/", {}, valid_cfg)
    with pytest.raises(ValueError, match="empty prefix"):
        _destroy_single_resource("gcs_prefix", "gs://my-real-bucket///", {}, valid_cfg)
    with pytest.raises(ValueError, match="Invalid BigQuery table identifier"):
        _destroy_single_resource("bq_table", ":adk_workshop.t1", {}, valid_cfg)
    with pytest.raises(ValueError, match="prior_floor_setting"):
        _destroy_single_resource(
            "model_armor_floor_setting",
            "projects/acme-live-demo-01/locations/global/floorSetting",
            {},
            valid_cfg,
        )
    assert teardown_mod._is_benign_teardown_error(ValueError("gs://my-bucket-404/")) is False
    assert (
        teardown_mod._is_benign_teardown_error(
            RuntimeError("DELETE .../reasoningEngines/4041234567890123456 returned HTTP 500")
        )
        is False
    )
    assert (
        teardown_mod._is_benign_teardown_error(
            RuntimeError("DELETE .../reasoningEngines/123 returned HTTP 404: missing")
        )
        is True
    )


def test_live_teardown_rest_routing_and_combined_owner_workshop_cli(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class _FakeResp:
        def __init__(self, status_code: int = 200, payload: dict[str, Any] | None = None) -> None:
            self.status_code = status_code
            self._payload = payload or {}
            self.text = ""

        def json(self) -> dict[str, Any]:
            return self._payload

    class _FakeSession:
        def __init__(self) -> None:
            self.gets: list[tuple[str, dict[str, Any] | None]] = []
            self.deletes: list[str] = []

        def get(self, url: str, params: dict[str, Any] | None = None, **_kwargs: Any) -> _FakeResp:
            self.gets.append((url, params))
            if "storage.googleapis.com" in url:
                return _FakeResp(200, {"items": [{"name": "runs/demo/output.json"}]})
            if "firestore.googleapis.com" in url:
                return _FakeResp(
                    200,
                    {
                        "documents": [
                            {
                                "name": (
                                    "projects/acme-live-demo-01/databases/(default)"
                                    "/documents/adk_sessions/s1"
                                )
                            }
                        ]
                    },
                )
            return _FakeResp(200, {})

        def delete(self, url: str, **_kwargs: Any) -> _FakeResp:
            self.deletes.append(url)
            return _FakeResp(200, {})

    fake_session = _FakeSession()
    monkeypatch.setattr(teardown_mod, "_authorized_session", lambda: fake_session)
    valid_cfg = AdkLabConfig(project_id="acme-live-demo-01", location="us-central1")

    assert (
        _destroy_single_resource(
            "model_armor_template",
            "projects/acme-live-demo-01/locations/europe-west4/templates/tpl-1",
            {},
            valid_cfg,
        )
        == "DELETED"
    )
    assert (
        _destroy_single_resource(
            "agent_runtime_engine",
            "projects/acme-live-demo-01/locations/europe-west4/reasoningEngines/eng-1",
            {},
            valid_cfg,
        )
        == "DELETED"
    )
    assert (
        _destroy_single_resource(
            "gcs_prefix",
            "gs://acme-live-demo-01-adk-artifacts/runs/demo/",
            {},
            valid_cfg,
        )
        == "DELETED"
    )
    assert (
        _destroy_single_resource(
            "bq_table",
            "acme-live-demo-01.adk_workshop.temp_table",
            {},
            valid_cfg,
        )
        == "DELETED"
    )
    assert (
        _destroy_single_resource(
            "firestore_session_doc",
            "adk_sessions",
            {},
            valid_cfg,
        )
        == "DELETED"
    )

    assert any(
        url.startswith("https://modelarmor.europe-west4.rep.googleapis.com/v1/")
        for url in fake_session.deletes
    )
    assert any(
        url.startswith("https://europe-west4-aiplatform.googleapis.com/v1beta1/")
        for url in fake_session.deletes
    )
    assert any(
        url.startswith("https://storage.googleapis.com/storage/v1/b/acme-live-demo-01-adk-artifacts/o/")
        for url in fake_session.deletes
    )
    assert any(
        url.endswith("/projects/acme-live-demo-01/datasets/adk_workshop/tables/temp_table")
        for url in fake_session.deletes
    )
    assert any(
        url.endswith("/documents/adk_sessions/s1") for url in fake_session.deletes
    )

    combo_ledger = tmp_path / "combo.json"
    combo_ledger.write_text(
        json.dumps(
            {
                "version": 1,
                "updated_at": "2026-11-24T00:00:00Z",
                "resources": [
                    {
                        "kind": "bq_table",
                        "resource_id": "adk_workshop.t1",
                        "owner_tag": "lesson:a",
                        "workshop": "google-adk-basics",
                        "status": "ACTIVE",
                        "created_at": "2026-11-24T00:00:00Z",
                        "updated_at": "2026-11-24T00:00:00Z",
                        "metadata": {},
                    },
                    {
                        "kind": "bq_table",
                        "resource_id": "adk_workshop.t2",
                        "owner_tag": "lesson:a",
                        "workshop": "google-adk-advanced",
                        "status": "ACTIVE",
                        "created_at": "2026-11-24T00:00:00Z",
                        "updated_at": "2026-11-24T00:00:00Z",
                        "metadata": {},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    rc = teardown_main(
        [
            "--owner",
            "lesson:a",
            "--workshop",
            "google-adk-basics",
            "--dry-run",
            "--ledger",
            str(combo_ledger),
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "owner=lesson:a workshop=google-adk-basics" in out
    assert "planned_or_deleted=1" in out
    assert "adk_workshop.t1" in out
    assert "adk_workshop.t2" not in out


def test_teardown_identifier_validation_and_benign_error_classification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Validate bq_table/sibling whitespace rejection before auth and strict HTTP benign errors."""

    def _forbid_auth() -> Any:
        raise AssertionError("_authorized_session must not be called for invalid identifiers")

    monkeypatch.setattr(teardown_mod, "_authorized_session", _forbid_auth)
    valid_cfg = AdkLabConfig(project_id="acme-live-demo-01", location="us-central1")

    invalid_bq_ids = (
        "",
        "   ",
        "``",
        "`proj.ds.tbl",
        "` proj.ds.tbl `",
        ":adk_workshop.t1",
        " :ds.tbl",
        "proj: .tbl",
        "proj:ds. ",
        " : . ",
        "proj: ds .tbl",
        "proj:ds.t bl",
        "pr oj:ds.tbl",
        "proj::ds.tbl",
        "proj:ds.tbl:extra",
        "proj. .tbl",
        "proj. ds .tbl",
        "proj.d s.tbl",
        "proj.\t.tbl",
        "proj.\n.tbl",
        " .ds.tbl",
        "proj.ds. ",
        " ds .tbl",
        "ds. tbl ",
        "proj..tbl",
        "...",
        " . . ",
        "proj/bad.ds.tbl",
    )
    for bad_bq in invalid_bq_ids:
        with pytest.raises(ValueError, match="Invalid BigQuery table identifier"):
            _destroy_single_resource("bq_table", bad_bq, {}, valid_cfg)

    for bad_gcs in (
        "gs://my-real-bucket/   ",
        "gs://my-real-bucket/ / ",
        "gs://my bucket/runs/demo/",
        "gs://gs://my-real-bucket/runs/",
    ):
        with pytest.raises(ValueError):
            _destroy_single_resource("gcs_prefix", bad_gcs, {}, valid_cfg)

    for bad_fs in (
        "   ",
        "///",
        " / ",
        "adk_sessions/ ",
        "adk_sessions/ /doc1",
        "adk_sessions//doc1",
        "projects/acme-live-demo-01/databases/(default)/documents/",
        "projects/acme-live-demo-01/databases/(default)/documents/ ",
    ):
        with pytest.raises(ValueError):
            _destroy_single_resource("firestore_session_doc", bad_fs, {}, valid_cfg)

    for kind, bad_id in (
        ("agent_runtime_engine", "   "),
        ("agent_runtime_engine", "projects/acme-live-demo-01/locations/ /reasoningEngines/eng-1"),
        ("model_armor_template", "projects/acme-live-demo-01/locations/ /templates/tpl-1"),
        ("cloud_run_service", "thelook-svc?force=true"),
    ):
        with pytest.raises(ValueError):
            _destroy_single_resource(kind, bad_id, {}, valid_cfg)

    # Valid bq_table formats (colon, colon-free 2/3-part, outer padding, matched backticks)
    deleted_urls: list[str] = []

    class _FakeResp:
        status_code = 200
        text = ""

    class _FakeSession:
        def delete(self, url: str, **_kwargs: Any) -> _FakeResp:
            deleted_urls.append(url)
            return _FakeResp()

    monkeypatch.setattr(teardown_mod, "_authorized_session", lambda: _FakeSession())
    valid_bq_cases = (
        ("proj.ds.tbl", "/projects/proj/datasets/ds/tables/tbl"),
        ("proj:ds.tbl", "/projects/proj/datasets/ds/tables/tbl"),
        ("ds.tbl", "/projects/acme-live-demo-01/datasets/ds/tables/tbl"),
        (" `proj.ds.tbl` ", "/projects/proj/datasets/ds/tables/tbl"),
        (" `proj:ds.tbl` ", "/projects/proj/datasets/ds/tables/tbl"),
    )
    for raw_id, expected_suffix in valid_bq_cases:
        deleted_urls.clear()
        assert _destroy_single_resource("bq_table", raw_id, {}, valid_cfg) == "DELETED"
        assert len(deleted_urls) == 1
        assert deleted_urls[0].endswith(expected_suffix)
        assert "%20" not in deleted_urls[0]

    # Caveat 2: explicit non-404 status codes / HTTP status text must never classify as benign
    class _StatusErr(RuntimeError):
        def __init__(self, msg: str, *, code: Any = None, status_code: Any = None) -> None:
            super().__init__(msg)
            if code is not None:
                self.code = code
            if status_code is not None:
                self.status_code = status_code

    assert teardown_mod._is_benign_teardown_error(_StatusErr("not found", status_code=500)) is False
    assert teardown_mod._is_benign_teardown_error(_StatusErr("not found", code=403)) is False
    assert (
        teardown_mod._is_benign_teardown_error(
            RuntimeError("DELETE .../tables/t1 returned HTTP 500: upstream not found")
        )
        is False
    )
    assert teardown_mod._is_benign_teardown_error(_StatusErr("missing", status_code=404)) is True
    assert teardown_mod._is_benign_teardown_error(RuntimeError("resource not found")) is True
