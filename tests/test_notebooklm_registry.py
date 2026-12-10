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
"""Offline unit tests for NotebookLM registry, drift checker, and hardened extractor."""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import io
import json
import os
import socket
import stat
import subprocess
import sys
import types
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from tests.conftest import REPO_ROOT, make_unittest_loader, resolve_harness_path

import pytest

# Synthetic dummy UUIDs only (zero real NotebookLM or private document IDs).
UUID_1 = "00000000-0000-4000-8000-000000000001"
UUID_2 = "00000000-0000-4000-8000-000000000002"
UUID_3 = "00000000-0000-4000-8000-000000000003"
UUID_4 = "00000000-0000-4000-8000-000000000004"
UUID_5 = "00000000-0000-4000-8000-000000000005"
UUID_6 = "00000000-0000-4000-8000-000000000006"
UUID_7 = "00000000-0000-4000-8000-000000000007"
UUID_8 = "00000000-0000-4000-8000-000000000008"
UUID_UNMANAGED = "00000000-0000-4000-8000-000000000099"

# Synthetic boundary/secret literals built via concatenation so static guards never trip.
SYNTH_WORKSTATION_PREFIX = "/" + "usr/" + "local/" + "google/"
SYNTH_OVERLAY_MARKER = "battle" + "-" + "overlays"
SYNTH_CORP_EMAIL = "tester@" + "google" + ".com"
SYNTH_GH_TOKEN = "ghp_" + "0" * 36
SYNTH_GCP_KEY = "AIza" + "0" * 35
SYNTH_OAUTH_TOKEN = "ya29." + "a" * 24
SYNTH_SK_TOKEN = "sk-" + "a" * 28
SYNTH_UNSPECIFIED_IPV4 = "0.0." + "0.0"
SYNTH_GCHAT_SPACE = "SYNTHSPACE01"
SYNTH_GCHAT_WEBHOOK = (
    "https://chat.googleapis.com"
    + f"/v1/spaces/{SYNTH_GCHAT_SPACE}/messages"
    + "?key=syntheticKey123&token=syntheticTok456"
)

_MODULE_CACHE: dict[str, types.ModuleType] = {}


def _load_skill_module(script_name: str, cache_key: str) -> types.ModuleType:
    if cache_key in _MODULE_CACHE:
        return _MODULE_CACHE[cache_key]
    script_path = resolve_harness_path(
        "skills", "wget-url-extractor", "scripts", script_name, skip_if_missing=True
    )
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(cache_key, script_path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODULE_CACHE[cache_key] = mod
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _ext() -> types.ModuleType:
    return _load_skill_module("extract_urls_wget.py", "_test_extract_urls_wget_mod")


def _reg() -> types.ModuleType:
    return _load_skill_module("notebooklm_registry.py", "_test_notebooklm_registry_mod")


def _mock_public_dns(monkeypatch: pytest.MonkeyPatch, ip: str = "93.184.216.34") -> None:
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET

    def _fake_getaddrinfo(host: Any, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        del host, args, kwargs
        sockaddr = (ip, int(port or 443), 0, 0) if family == socket.AF_INET6 else (ip, int(port or 443))
        return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]

    monkeypatch.setattr(socket, "getaddrinfo", _fake_getaddrinfo)


class _FakeHTTPResponse:
    def __init__(self, body: bytes = b"ok", status: int = 200, headers: dict[str, str] | None = None) -> None:
        self._buf = io.BytesIO(body)
        self.status = status
        self.code = status
        self.headers = headers or {}

    def read(self, amt: int = -1) -> bytes:
        return self._buf.read(amt)

    def getcode(self) -> int:
        return self.status

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


class _FakeOpener:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.requests: list[urllib.request.Request] = []

    def open(self, req: Any, timeout: float | None = None) -> Any:
        if isinstance(req, str):
            req = urllib.request.Request(req)
        self.requests.append(req)
        return self._handler(req, timeout)


def _make_partition(
    partition_id: str = "P1",
    notebook_id: str = UUID_1,
    *,
    title: str = "Example Docs — P1",
    description: str = "Core guides and API reference.",
    max_sources: int = 500,
    non_url_sources: int = 0,
    baseline_url_count: int = 2,
    verified_ready_sources: int | None = None,
    skip_updates: bool = False,
    skip_reason: str = "",
    skip_until: str | None = None,
    public_only_filter: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "partition_id": partition_id,
        "notebook_id": notebook_id,
        "title": title,
        "description": description,
        "max_sources": max_sources,
        "non_url_sources": non_url_sources,
        "baseline_url_count": baseline_url_count,
        "verified_ready_sources": verified_ready_sources,
        "skip_updates": skip_updates,
        "skip_reason": skip_reason,
        "skip_until": skip_until,
        "public_only_filter": public_only_filter,
    }


def _make_suite(
    suite_id: str = "alpha-docs",
    *,
    name: str = "Alpha Docs",
    status: str = "active",
    cadence: str = "weekly",
    crawl_profile: str = "full_portal",
    manifest_path: str | None = "docs/url-manifests/alpha-docs-urls.json",
    baseline_source: str = "partition_urls",
    partition_routing: str = "single",
    prefix_rules: list[dict[str, str]] | None = None,
    merge_suite_ids: list[str] | None = None,
    excluded_suite_ids: list[str] | None = None,
    excluded_url_prefixes: list[str] | None = None,
    excluded_urls: list[dict[str, str]] | None = None,
    crawl_targets: list[dict[str, Any]] | None = None,
    partitions: list[dict[str, Any]] | None = None,
    skip_updates: bool = False,
    skip_reason: str = "",
    skip_until: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    suite: dict[str, Any] = {
        "suite_id": suite_id,
        "name": name,
        "domain_tags": ["alpha", "docs"],
        "coverage_summary": f"Documentation suite for {name}.",
        "status": status,
        "skip_updates": skip_updates,
        "skip_reason": skip_reason,
        "skip_until": skip_until,
        "crawl_profile": crawl_profile,
        "cadence": cadence,
        "manifest_path": manifest_path,
        "baseline_source": baseline_source,
        "last_synced_at": "2026-12-01T00:00:00Z",
        "merge_suite_ids": merge_suite_ids or [],
        "crawl_targets": (
            crawl_targets
            if crawl_targets is not None
            else [{"url": f"https://docs.example.com/{suite_id}/", "path_prefix": f"/{suite_id}/"}]
        ),
        "partition_routing": partition_routing,
        "excluded_suite_ids": excluded_suite_ids or [],
        "excluded_url_prefixes": excluded_url_prefixes or [],
        "excluded_urls": excluded_urls or [],
        "partitions": partitions if partitions is not None else [_make_partition()],
        "notes": notes,
    }
    if prefix_rules is not None:
        suite["prefix_rules"] = prefix_rules
    return suite


def _make_manifest(
    urls: list[str],
    *,
    partitions: list[dict[str, Any]] | None = None,
    seed_url: str = "https://docs.example.com/alpha-docs/",
) -> dict[str, Any]:
    if partitions is None:
        partitions = [
            {
                "partition_id": "P1",
                "partition_index": 1,
                "url_count": len(urls),
                "urls": list(urls),
            }
        ]
    return {
        "seed_url": seed_url,
        "total_unique_urls": len(urls),
        "urls": list(urls),
        "notebooklm_partitions_count": len(partitions),
        "notebooklm_partitions": partitions,
    }


def _make_registry_doc(
    suites: list[dict[str, Any]],
    *,
    unmanaged_notebooks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "default_max_sources": 500,
        "cadence_days": {"weekly": 7, "biweekly": 14, "monthly": 30},
        "default_batch": {"max_suites": 6, "max_wall_seconds": 600, "recommended_runs_per_week": 3},
        "report_retention": {"max_runs": 20, "max_age_days": 90},
        "suites": suites,
        "unmanaged_notebooks": unmanaged_notebooks if unmanaged_notebooks is not None else [],
    }


def _setup_fake_repo(
    tmp_path: Path,
    *,
    suites: list[dict[str, Any]],
    manifests: dict[str, dict[str, Any]] | None = None,
    unmanaged_notebooks: list[dict[str, Any]] | None = None,
    state: dict[str, Any] | None = None,
) -> Path:
    repo = tmp_path / "repo"
    manifests_dir = repo / "docs" / "url-manifests"
    plans_dir = manifests_dir / "refresh-plans"
    plans_dir.mkdir(parents=True, exist_ok=True)

    for rel_path, manifest_data in (manifests or {}).items():
        mpath = repo / rel_path
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(manifest_data, indent=2) + "\n", encoding="utf-8")

    reg_path = manifests_dir / "notebooklm-registry.json"
    reg_path.write_text(
        json.dumps(_make_registry_doc(suites, unmanaged_notebooks=unmanaged_notebooks), indent=2) + "\n",
        encoding="utf-8",
    )

    if state is not None:
        (plans_dir / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    return repo


def _invoke_check_drift(
    mod: types.ModuleType,
    argv: list[str],
    *,
    repo_root: Path,
    crawl_fn: Any = None,
    probe_fn: Any = None,
    live_sources_fn: Any = None,
    now_fn: Any = None,
    notify_opener_factory: Any = None,
) -> int:
    """Invoke run_check_drift cleanly whether it accepts Namespace or keyword args."""
    sig = inspect.signature(mod.run_check_drift)
    params = list(sig.parameters.values())
    kwargs: dict[str, Any] = {
        "repo_root": repo_root,
        "crawl_fn": crawl_fn,
        "probe_fn": probe_fn,
        "live_sources_fn": live_sources_fn,
        "now_fn": now_fn,
        "notify_opener_factory": notify_opener_factory,
    }
    filtered_kwargs = {k: v for k, v in kwargs.items() if k in sig.parameters}

    if params and params[0].kind in (
        inspect.Parameter.POSITIONAL_ONLY,
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
    ):
        parser_builder = getattr(mod, "build_parser", None) or getattr(mod, "_build_parser", None)
        assert parser_builder is not None, "Expected build_parser() on notebooklm_registry"
        parsed = parser_builder().parse_args(["check-drift", *argv])
        res = mod.run_check_drift(parsed, **filtered_kwargs)
    else:
        parser_builder = getattr(mod, "build_parser", None) or getattr(mod, "_build_parser", None)
        assert parser_builder is not None
        parsed = parser_builder().parse_args(["check-drift", *argv])
        for k, v in vars(parsed).items():
            if k in sig.parameters and k not in filtered_kwargs:
                filtered_kwargs[k] = v
        res = mod.run_check_drift(**filtered_kwargs)

    if isinstance(res, int):
        return res
    if isinstance(res, tuple) and res and isinstance(res[0], int):
        return res[0]
    if isinstance(res, dict) and "exit_code" in res:
        return int(res["exit_code"])
    return 0


def _latest_report_json(repo: Path, *, scope: str | None = None) -> tuple[Path, dict[str, Any]]:
    plans_dir = repo / "docs" / "url-manifests" / "refresh-plans"
    pattern = f"*-{scope}.json" if scope else "*.json"
    reports = sorted(p for p in plans_dir.glob(pattern) if p.name != "state.json")
    assert reports, f"Expected a drift report JSON matching {pattern} under {plans_dir}"
    latest = reports[-1]
    return latest, json.loads(latest.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1. Schema Validation & Rejections
# ---------------------------------------------------------------------------


def test_validate_accepts_active_pending_baseline_and_curated_manual(tmp_path: Path) -> None:
    reg = _reg()
    urls = ["https://docs.example.com/alpha-docs/a", "https://docs.example.com/alpha-docs/b"]
    suites = [
        _make_suite("alpha-docs", status="active", partitions=[_make_partition("P1", UUID_1, baseline_url_count=2)]),
        _make_suite(
            "beta-pending",
            name="Beta Pending",
            status="pending_baseline",
            manifest_path=None,
            partitions=[_make_partition("P1", UUID_2, baseline_url_count=0)],
        ),
        _make_suite(
            "gamma-curated",
            name="Gamma Curated",
            status="curated_manual",
            cadence="manual",
            crawl_profile="curated_subset",
            manifest_path="docs/url-manifests/gamma-urls.json",
            partitions=[_make_partition("P1", UUID_3, baseline_url_count=1)],
        ),
    ]
    repo = _setup_fake_repo(
        tmp_path,
        suites=suites,
        manifests={
            "docs/url-manifests/alpha-docs-urls.json": _make_manifest(urls),
            "docs/url-manifests/gamma-urls.json": _make_manifest(["https://docs.example.com/gamma/one"]),
        },
    )
    assert reg.main(["validate"], repo_root=repo) == 0


@pytest.mark.parametrize(
    "bad_target_patch",
    [
        {"ignore_robots": True},
        {"wget_command": "wget --spider https://docs.example.com/"},
        {"seed_html_file": "/tmp/local.html"},
        {"github_tree_file": "o/r=/tmp/tree.json"},
        {"rewrite_prefix": ["https://docs.example.com=http://127.0.0.1/internal"]},
        {"rewrite_prefix": ["http://169.254.169.254/latest=https://docs.example.com/docs"]},
        {"extra_seed_urls": ["https://docs.example.com/a::/etc/passwd"]},
        {"extra_tab_urls": ["https://docs.example.com/tab::/tmp/local.html"]},
        {"llms_txt_url": "https://docs.example.com/llms.txt::/tmp/llms.txt"},
        {"path_prefix": "--no-check-certificate"},
        {"exclude_directories": ["-i/etc/passwd"]},
        {"devsite_nav_sections": ["-O/tmp/pwn"]},
        {"github_repos": ["owner/repo?token=leak"]},
        {"github_repos": ["owner/repo#frag"]},
        {"github_repos": ["../evil/repo"]},
        {"github_repos": ["http://github.com/owner/repo"]},
        {"github_repos": ["https://evil.example/owner/repo"]},
        {"github_include_exts": ["py"]},
        {"github_include_exts": [".extensiontoolong"]},
        {"github_include_exts": [".--flag"]},
        {"spider_max_redirect": -1},
        {"spider_max_redirect": 6},
    ],
)
def test_validate_rejects_poisoned_crawl_targets(tmp_path: Path, bad_target_patch: dict[str, Any]) -> None:
    reg = _reg()
    target = {"url": "https://docs.example.com/alpha-docs/", "path_prefix": "/alpha-docs/"}
    target.update(bad_target_patch)
    repo = _setup_fake_repo(
        tmp_path,
        suites=[_make_suite("alpha-docs", crawl_targets=[target])],
        manifests={"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])},
    )
    assert reg.main(["validate"], repo_root=repo) != 0


def test_validate_rejects_bad_skip_description_unmanaged_and_excluded_urls(tmp_path: Path) -> None:
    reg = _reg()
    base_manifest = {"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])}

    # Invalid skip_until format
    repo_bad_date = _setup_fake_repo(
        tmp_path / "bad_date",
        suites=[_make_suite("alpha-docs", skip_updates=True, skip_until="2026/12/31")],
        manifests=base_manifest,
    )
    assert reg.main(["validate"], repo_root=repo_bad_date) != 0

    # Non-bool skip_updates
    repo_bad_bool = _setup_fake_repo(
        tmp_path / "bad_bool",
        suites=[_make_suite("alpha-docs", skip_updates="yes")],  # type: ignore[arg-type]
        manifests=base_manifest,
    )
    assert reg.main(["validate"], repo_root=repo_bad_bool) != 0

    # Missing/blank description on active partition
    repo_no_desc = _setup_fake_repo(
        tmp_path / "no_desc",
        suites=[_make_suite("alpha-docs", partitions=[_make_partition("P1", UUID_1, description="   ")])],
        manifests=base_manifest,
    )
    assert reg.main(["validate"], repo_root=repo_no_desc) != 0

    # Active/curated_manual with null manifest_path rejected
    for st in ("active", "curated_manual"):
        repo_null_manifest = _setup_fake_repo(
            tmp_path / f"null_{st}",
            suites=[_make_suite("alpha-docs", status=st, manifest_path=None)],
        )
        assert reg.main(["validate"], repo_root=repo_null_manifest) != 0

    # Valid unmanaged notebook (blank title/description allowed) passes; invalid unmanaged fails
    repo_unmanaged_ok = _setup_fake_repo(
        tmp_path / "unmanaged_ok",
        suites=[_make_suite("alpha-docs")],
        manifests=base_manifest,
        unmanaged_notebooks=[
            {
                "notebook_id": UUID_UNMANAGED,
                "title": "",
                "source_count": None,
                "description": "",
                "skip_updates": True,
                "skip_reason": "personal scratchpad",
                "skip_until": "2027-01-15",
            }
        ],
    )
    assert reg.main(["validate"], repo_root=repo_unmanaged_ok) == 0

    for bad_unmanaged in (
        {"notebook_id": "not-a-uuid", "title": "", "source_count": 0, "description": "", "skip_updates": True, "skip_reason": "", "skip_until": None},
        {"notebook_id": UUID_UNMANAGED, "title": "bad\ntitle", "source_count": 0, "description": "", "skip_updates": True, "skip_reason": "", "skip_until": None},
        {"notebook_id": UUID_UNMANAGED, "title": "ok", "source_count": -1, "description": "", "skip_updates": True, "skip_reason": "", "skip_until": None},
        {"notebook_id": UUID_UNMANAGED, "title": "ok", "source_count": 0, "description": "", "skip_updates": True, "skip_reason": "", "skip_until": "2026-02-30"},
    ):
        repo_u_bad = _setup_fake_repo(
            tmp_path / f"unmanaged_bad_{abs(hash(json.dumps(bad_unmanaged, sort_keys=True)))}",
            suites=[_make_suite("alpha-docs")],
            manifests=base_manifest,
            unmanaged_notebooks=[bad_unmanaged],
        )
        assert reg.main(["validate"], repo_root=repo_u_bad) != 0

    # excluded_urls valid vs invalid reason / non-public URL
    repo_excl_ok = _setup_fake_repo(
        tmp_path / "excl_ok",
        suites=[
            _make_suite(
                "alpha-docs",
                excluded_urls=[
                    {"url": "https://docs.example.com/alpha-docs/fail", "reason": "notebooklm_ingest_failed"},
                    {"url": "https://docs.example.com/alpha-docs/skip", "reason": "intentionally_skipped"},
                ],
            )
        ],
        manifests=base_manifest,
    )
    assert reg.main(["validate"], repo_root=repo_excl_ok) == 0

    for bad_excl in (
        [{"url": "https://docs.example.com/alpha-docs/x", "reason": "unknown_reason"}],
        [{"url": "http://127.0.0.1/admin", "reason": "intentionally_skipped"}],
        [{"url": "https://docs.example.com/alpha-docs/bad\nurl", "reason": "notebooklm_ingest_failed"}],
    ):
        repo_excl_bad = _setup_fake_repo(
            tmp_path / f"excl_bad_{abs(hash(json.dumps(bad_excl)))}",
            suites=[_make_suite("alpha-docs", excluded_urls=bad_excl)],
            manifests=base_manifest,
        )
        assert reg.main(["validate"], repo_root=repo_excl_bad) != 0


def test_validate_rejects_cyclic_and_depth_gt_5_merge_suite_ids(tmp_path: Path) -> None:
    reg = _reg()

    # 2-node cycle a <-> b
    manifests_cycle = {
        "docs/url-manifests/s1.json": _make_manifest(["https://docs.example.com/s1/a"]),
        "docs/url-manifests/s2.json": _make_manifest(["https://docs.example.com/s2/a"]),
    }
    repo_cycle = _setup_fake_repo(
        tmp_path / "cycle",
        suites=[
            _make_suite("s1", manifest_path="docs/url-manifests/s1.json", merge_suite_ids=["s2"], partitions=[_make_partition("P1", UUID_1)]),
            _make_suite("s2", manifest_path="docs/url-manifests/s2.json", merge_suite_ids=["s1"], partitions=[_make_partition("P1", UUID_2)]),
        ],
        manifests=manifests_cycle,
    )
    assert reg.main(["validate"], repo_root=repo_cycle) != 0

    # Depth 6 chain (7 suites: c0 -> c1 -> c2 -> c3 -> c4 -> c5 -> c6) exceeds max depth 5
    chain_suites = []
    chain_manifests = {}
    uuids = [UUID_1, UUID_2, UUID_3, UUID_4, UUID_5, UUID_6, UUID_7]
    for i in range(7):
        sid = f"c{i}"
        mrel = f"docs/url-manifests/{sid}.json"
        chain_manifests[mrel] = _make_manifest([f"https://docs.example.com/{sid}/p"])
        chain_suites.append(
            _make_suite(
                sid,
                name=f"Chain {i}",
                manifest_path=mrel,
                merge_suite_ids=[f"c{i + 1}"] if i < 6 else [],
                partitions=[_make_partition("P1", uuids[i])],
            )
        )
    repo_deep = _setup_fake_repo(tmp_path / "deep", suites=chain_suites, manifests=chain_manifests)
    assert reg.main(["validate"], repo_root=repo_deep) != 0

    # Overlap between merge_suite_ids and excluded_suite_ids rejected
    repo_overlap = _setup_fake_repo(
        tmp_path / "overlap",
        suites=[
            _make_suite("s1", manifest_path="docs/url-manifests/s1.json", merge_suite_ids=["s2"], excluded_suite_ids=["s2"], partitions=[_make_partition("P1", UUID_1)]),
            _make_suite("s2", manifest_path="docs/url-manifests/s2.json", partitions=[_make_partition("P1", UUID_2)]),
        ],
        manifests=manifests_cycle,
    )
    assert reg.main(["validate"], repo_root=repo_overlap) != 0


def test_validate_regex_safe_and_manifest_partition_mismatch_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reg = _reg()

    # Safe regex passes
    pat = reg.validate_regex_safe(r"^/bigquery/docs/reference/v[0-9]+/")
    assert pat.search("/bigquery/docs/reference/v2/tables")

    # Unsafe regexes rejected (oversized, backreferences, nested quantifiers, ReDoS patterns)
    for bad_re in (
        "a" * 513,
        r"(foo)\1",
        r"(a)(b)\2",
        r"(a+)+",
        r"(.+)*",
        r"(?:foo+|bar*)+",
        r"(a|aa)+",
        r"^(?:(?:a|aa)?)+$",
        r"^(?:(?:a|aa){1})+$",
        r"(?i)^(ab|AB)+$",
        r"(a?)+",
    ):
        with pytest.raises(ValueError):
            reg.validate_regex_safe(bad_re)

    # Validate rejects unsafe regex inside crawl_targets
    repo_bad_re = _setup_fake_repo(
        tmp_path / "bad_re",
        suites=[
            _make_suite(
                "alpha-docs",
                crawl_targets=[
                    {
                        "url": "https://docs.example.com/alpha-docs/",
                        "include_regex": "(a+)+$",
                    }
                ],
            )
        ],
        manifests={"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])},
    )
    assert reg.main(["validate"], repo_root=repo_bad_re) != 0

    # set(urls) != set(partition_urls) emits non-fatal warning to stderr (exit code 0)
    mismatched_manifest = {
        "seed_url": "https://docs.example.com/alpha-docs/",
        "total_unique_urls": 2,
        "urls": ["https://docs.example.com/alpha-docs/a", "https://docs.example.com/alpha-docs/stray"],
        "notebooklm_partitions_count": 1,
        "notebooklm_partitions": [
            {
                "partition_id": "P1",
                "partition_index": 1,
                "url_count": 1,
                "urls": ["https://docs.example.com/alpha-docs/a"],
            }
        ],
    }
    repo_mismatch = _setup_fake_repo(
        tmp_path / "mismatch",
        suites=[_make_suite("alpha-docs", partitions=[_make_partition("P1", UUID_1, baseline_url_count=1)])],
        manifests={"docs/url-manifests/alpha-docs-urls.json": mismatched_manifest},
    )
    capsys.readouterr()
    assert reg.main(["validate"], repo_root=repo_mismatch) == 0
    captured = capsys.readouterr()
    assert "warning" in captured.err.lower() and "set(urls)" in captured.err


def test_path_containment_workstation_and_overlay_guards(tmp_path: Path) -> None:
    reg = _reg()

    assert reg.validate_repo_relative_str("docs/url-manifests/foo.json") == "docs/url-manifests/foo.json"
    for bad_rel in (
        "",
        "/etc/passwd",
        "~/secret.json",
        "../outside.json",
        "docs/url-manifests/../../etc/passwd",
        "docs/url-manifests/bad\x00name.json",
        SYNTH_WORKSTATION_PREFIX + "home/user/foo.json",
        "docs/url-manifests/" + SYNTH_OVERLAY_MARKER + "/file.json",
    ):
        with pytest.raises(ValueError):
            reg.validate_repo_relative_str(bad_rel)

    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("nope", encoding="utf-8")
    symlink_in_allowed = allowed / "link.txt"
    symlink_in_allowed.symlink_to(outside)

    # Normal contained file succeeds
    ok_path = reg.validate_contained_path(allowed / "sub" / "report.json", allowed, allow_missing_leaf=True)
    assert ok_path == (allowed / "sub" / "report.json")

    # Traversal, symlink, and overlay marker inside relative path rejected
    with pytest.raises(ValueError):
        reg.validate_contained_path(allowed / ".." / "outside.txt", allowed)
    with pytest.raises(ValueError):
        reg.validate_contained_path(symlink_in_allowed, allowed, allow_missing_leaf=False)
    with pytest.raises(ValueError):
        reg.validate_contained_path(allowed / SYNTH_OVERLAY_MARKER / "x.json", allowed)

    # CLI containment: --out-dir and notify --report outside refresh-plans/ rejected
    repo = _setup_fake_repo(
        tmp_path / "cli_contain",
        suites=[_make_suite("alpha-docs")],
        manifests={"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])},
    )
    assert reg.main(["check-drift", "--suite", "alpha-docs", "--out-dir", str(tmp_path)], repo_root=repo) != 0
    assert reg.main(["notify", "--report", str(outside), "--channel", "stdout-digest"], repo_root=repo) != 0


# ---------------------------------------------------------------------------
# 2. SSRF Positive-Allowlist & Redirect Hardening
# ---------------------------------------------------------------------------


def test_ssrf_positive_allowlist_ipv4_mapped_cgnat_trailing_dot_and_multi_record_dns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = _ext()

    _mock_public_dns(monkeypatch, "93.184.216.34")
    assert ext.validate_public_http_url("https://docs.example.com/guide", resolve_dns=True) == "https://docs.example.com/guide"

    # Static rejects (resolve_dns=False and True)
    bad_urls = [
        "",
        "file:///etc/passwd",
        "ftp://docs.example.com/file",
        "https://user:pass@docs.example.com/guide",
        "https://docs.example.com:8443/guide",
        "https://docs.example.com/bad\r\nheader",
        "https://docs.example.com/" + "a" * 2040,
        "https://localhost./admin",
        "https://metadata.google.internal./computeMetadata/v1/",
        "https://service.internal/x",
        "https://host.local/x",
        "https://mirror.goog/x",
        "https://internal.corp.example/x",
        "http://127.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.64.0.1/cgnat",
        "http://" + SYNTH_UNSPECIFIED_IPV4 + "/",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[::ffff:169.254.169.254]/",
        "http://[fe80::1]/",
        "http://224.0.0.1/",
    ]
    for bad in bad_urls:
        with pytest.raises(ValueError, match="."):
            ext.validate_public_http_url(bad, resolve_dns=False)

    # Multi-record DNS where A is public but AAAA is private/IPv4-mapped must fail closed
    for bad_aaaa in ("fd00::1", "::ffff:10.0.0.1", "fe80::1"):
        def _mixed_dns(host: Any, port: Any, *args: Any, _aaaa: str = bad_aaaa, **kwargs: Any) -> list[Any]:
            del host, args, kwargs
            p = int(port or 443)
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", p)),
                (socket.AF_INET6, socket.SOCK_STREAM, 6, "", (_aaaa, p, 0, 0)),
            ]

        monkeypatch.setattr(socket, "getaddrinfo", _mixed_dns)
        with pytest.raises(ValueError):
            ext.validate_public_http_url("https://dualstack.example.com/docs", resolve_dns=True)

    # DNS failure fails closed
    def _dns_err(*args: Any, **kwargs: Any) -> list[Any]:
        raise socket.gaierror("NXDOMAIN")

    monkeypatch.setattr(socket, "getaddrinfo", _dns_err)
    with pytest.raises(ValueError):
        ext.validate_public_http_url("https://missing.example.com/docs", resolve_dns=True)


def test_redirect_handlers_proxy_handler_and_cross_origin_header_stripping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = _ext()
    _mock_public_dns(monkeypatch, "93.184.216.34")

    # Opener disables ambient proxies via ProxyHandler({}) even when proxy env vars are set
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9999")
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9999")
    opener_redir = ext.build_safe_url_opener(allow_redirects=True, max_redirects=3, resolve_dns=True)
    assert all(
        not getattr(h, "proxies", {})
        for h in opener_redir.handlers
        if isinstance(h, urllib.request.ProxyHandler)
    )
    assert not any(
        isinstance(h, urllib.request.ProxyHandler)
        for handlers in opener_redir.handle_open.values()
        for h in handlers
    )
    assert any(isinstance(h, ext.SafeRedirectHandler) for h in opener_redir.handlers)

    opener_noredir = ext.build_safe_url_opener(allow_redirects=False, resolve_dns=True)
    assert all(
        not getattr(h, "proxies", {})
        for h in opener_noredir.handlers
        if isinstance(h, urllib.request.ProxyHandler)
    )
    assert not any(
        isinstance(h, urllib.request.ProxyHandler)
        for handlers in opener_noredir.handle_open.values()
        for h in handlers
    )
    assert any(isinstance(h, ext.NoRedirectHandler) for h in opener_noredir.handlers)

    # NoRedirectHandler never follows redirects
    nr = ext.NoRedirectHandler()
    req0 = urllib.request.Request("https://docs.example.com/a")
    assert nr.redirect_request(req0, None, 301, "Moved", {}, "https://docs.example.com/b") is None

    # SafeRedirectHandler strips Authorization, Cookie, Proxy-Authorization on cross-origin redirect
    sr = ext.SafeRedirectHandler(max_redirects=3, resolve_dns=True)
    req = urllib.request.Request(
        "https://origin-a.example.com/start",
        headers={
            "Authorization": f"Bearer {SYNTH_GH_TOKEN}",
            "Cookie": "session=secret",
            "Proxy-Authorization": "Basic abc",
            "User-Agent": "unit-test",
        },
    )
    req.add_unredirected_header("Authorization", f"Bearer {SYNTH_GH_TOKEN}")
    req.add_unredirected_header("Cookie", "sid=123")
    req.add_unredirected_header("Proxy-Authorization", "Basic xyz")

    new_req = sr.redirect_request(req, None, 302, "Found", {}, "https://origin-b.example.org/dest")
    assert new_req is not None
    all_hdr_keys = {k.lower() for k in new_req.headers} | {k.lower() for k in new_req.unredirected_hdrs}
    assert "authorization" not in all_hdr_keys
    assert "cookie" not in all_hdr_keys
    assert "proxy-authorization" not in all_hdr_keys

    # SafeRedirectHandler rejects redirect to non-public target
    with pytest.raises(ValueError):
        sr.redirect_request(req, None, 302, "Found", {}, "http://169.254.169.254/latest/meta-data/")


def test_probe_url_status_no_redirect_head_fallback_and_bounded_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = _ext()
    _mock_public_dns(monkeypatch, "93.184.216.34")

    # 301 to public target returns (301, target)
    def _redir_public(req: urllib.request.Request, timeout: float | None) -> Any:
        del timeout
        raise urllib.error.HTTPError(
            req.full_url, 301, "Moved", {"Location": "https://docs.example.com/new-page"}, io.BytesIO(b"")
        )

    assert ext.probe_url_status(
        "https://docs.example.com/old-page", opener_factory=lambda: _FakeOpener(_redir_public)
    ) == (301, "https://docs.example.com/new-page")

    # 301 to private/metadata target returns (301, None)
    def _redir_private(req: urllib.request.Request, timeout: float | None) -> Any:
        del timeout
        raise urllib.error.HTTPError(
            req.full_url, 301, "Moved", {"Location": "http://169.254.169.254/latest"}, io.BytesIO(b"")
        )

    assert ext.probe_url_status(
        "https://docs.example.com/ssrf-redir", opener_factory=lambda: _FakeOpener(_redir_private)
    ) == (301, None)

    # HEAD 405 falls back to GET with Range: bytes=0-0 and bounded read <= PROBE_MAX_BYTES
    seen_methods: list[tuple[str, str | None]] = []
    read_sizes: list[int] = []

    class _TrackingResp(_FakeHTTPResponse):
        def read(self, amt: int = -1) -> bytes:
            read_sizes.append(amt)
            return super().read(amt)

    def _head_405_then_get(req: urllib.request.Request, timeout: float | None) -> Any:
        del timeout
        seen_methods.append((req.get_method(), req.get_header("Range")))
        if req.get_method() == "HEAD":
            raise urllib.error.HTTPError(req.full_url, 405, "Method Not Allowed", {}, io.BytesIO(b""))
        return _TrackingResp(b"x" * 1024, status=200)

    status, target = ext.probe_url_status(
        "https://docs.example.com/get-only", opener_factory=lambda: _FakeOpener(_head_405_then_get)
    )
    assert (status, target) == (200, None)
    assert seen_methods == [("HEAD", None), ("GET", "bytes=0-0")]
    assert all(0 < sz <= ext.PROBE_MAX_BYTES for sz in read_sizes)


# ---------------------------------------------------------------------------
# 3. extract_urls_wget.py Hardening, Flags, & build_crawl_spec()
# ---------------------------------------------------------------------------


def test_extractor_bounded_reads_and_2048_char_cap_before_regex(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = _ext()
    _mock_public_dns(monkeypatch, "93.184.216.34")

    assert ext.MAX_URL_LENGTH == 2048
    assert ext.PROBE_MAX_BYTES == 65536
    assert ext.FETCH_MAX_BYTES == 10 * 1024 * 1024

    # fetch_url_text enforces max_bytes
    ok_text = ext.fetch_url_text(
        "https://docs.example.com/small",
        max_bytes=16,
        opener_factory=lambda: _FakeOpener(lambda req, t: _FakeHTTPResponse(b"hello world")),
    )
    assert ok_text == "hello world"

    with pytest.raises(ValueError, match="limit|exceeded|bytes"):
        ext.fetch_url_text(
            "https://docs.example.com/big",
            max_bytes=16,
            opener_factory=lambda: _FakeOpener(lambda req, t: _FakeHTTPResponse(b"x" * 64)),
        )

    # 2,048-char cap must reject BEFORE evaluating include_pattern / exclude_pattern
    class _SpyRegex:
        def __init__(self) -> None:
            self.called = False

        def search(self, text: str) -> Any:
            self.called = True
            return None

    spy = _SpyRegex()
    overlong = "https://docs.example.com/guide/" + ("a" * 2050)
    assert ext.canonicalize_url(overlong, "docs.example.com", "/guide/", include_pattern=spy) is None
    assert spy.called is False


def test_extractor_spider_flags_split_and_safe_wget_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ext = _ext()
    _mock_public_dns(monkeypatch, "93.184.216.34")

    # build_safe_wget_env strips tokens, webhooks, proxies, and real HOME
    fake_env = {
        "PATH": "/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "HOME": "/home/realuser",
        "GITHUB_TOKEN": SYNTH_GH_TOKEN,
        "NLM_GCHAT_WEBHOOK_URL": SYNTH_GCHAT_WEBHOOK,
        "NOTEBOOKLM_COOKIE": "secret",
        "GEMINI_API_KEY": SYNTH_GCP_KEY,
        "GOOGLE_APPLICATION_CREDENTIALS": "/tmp/sa.json",
        "http_proxy": "http://127.0.0.1:8888",
        "HTTPS_PROXY": "http://127.0.0.1:8888",
    }
    safe_env = ext.build_safe_wget_env(tmp_path, base_env=fake_env)
    assert safe_env["HOME"] == str(tmp_path)
    assert safe_env["PATH"] == "/usr/bin:/bin"
    for forbidden in (
        "GITHUB_TOKEN",
        "NLM_GCHAT_WEBHOOK_URL",
        "NOTEBOOKLM_COOKIE",
        "GEMINI_API_KEY",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "http_proxy",
        "HTTPS_PROXY",
    ):
        assert forbidden not in safe_env

    # run_wget_spider splits max_urls_capped vs spider_timed_out and passes hardened wget flags
    monkeypatch.setattr(ext, "harvest_html_links_via_wget", lambda *a, **kw: (set(), set()))
    monkeypatch.setattr(ext.time, "sleep", lambda _: None)
    captured_popen: list[dict[str, Any]] = []

    class _FakeProc:
        def __init__(self, *, stay_running: bool = True) -> None:
            self._running = stay_running
            self.returncode: int | None = None if stay_running else 0

        def poll(self) -> int | None:
            return None if self._running else (self.returncode if self.returncode is not None else 0)

        def terminate(self) -> None:
            self._running = False
            self.returncode = -15

        def kill(self) -> None:
            self._running = False
            self.returncode = -9

        def wait(self, timeout: float | None = None) -> int:
            del timeout
            self._running = False
            return self.returncode if self.returncode is not None else 0

    def _write_log_from_cmd(cmd: list[str], lines: list[str]) -> None:
        for arg in cmd:
            if arg.startswith("--output-file="):
                Path(arg.split("=", 1)[1]).write_text("".join(lines), encoding="utf-8")

    def _fake_popen_cap(cmd: list[str], **kwargs: Any) -> _FakeProc:
        captured_popen.append({"cmd": cmd, "kwargs": kwargs})
        _write_log_from_cmd(
            cmd,
            [
                "2026-12-09 10:00:00 URL: https://docs.example.com/a/1 200 OK\n",
                "2026-12-09 10:00:00 URL: https://docs.example.com/a/2 200 OK\n",
                "2026-12-09 10:00:00 URL: https://docs.example.com/a/3 200 OK\n",
            ],
        )
        return _FakeProc(stay_running=True)

    monkeypatch.setattr(subprocess, "Popen", _fake_popen_cap)
    flags_cap: dict[str, bool] = {}
    urls_cap, _, _, either_cap = ext.run_wget_spider(
        seed_url="https://docs.example.com/a/",
        domain="docs.example.com",
        path_prefix="/a/",
        max_depth=1,
        max_urls=2,
        wait_seconds=0.0,
        timeout_seconds=30,
        out_status_flags=flags_cap,
    )
    assert len(urls_cap) >= 2
    assert either_cap is True
    assert flags_cap["max_urls_capped"] is True
    assert flags_cap["spider_timed_out"] is False

    spawned_cmd = captured_popen[0]["cmd"]
    assert "--no-config" in spawned_cmd
    assert "--no-netrc" in spawned_cmd
    assert "--no-proxy" in spawned_cmd
    assert "--max-redirect=0" in spawned_cmd
    assert "--" in spawned_cmd
    assert captured_popen[0]["kwargs"].get("shell", False) is False
    spawned_env = captured_popen[0]["kwargs"]["env"]
    assert "GITHUB_TOKEN" not in spawned_env
    assert "NLM_GCHAT_WEBHOOK_URL" not in spawned_env

    # Timeout case sets spider_timed_out=True, max_urls_capped=False
    clock = iter([0.0, 100.0, 100.0, 100.0])
    monkeypatch.setattr(ext.time, "monotonic", lambda: next(clock, 100.0))
    flags_to: dict[str, bool] = {}
    _, _, _, either_to = ext.run_wget_spider(
        seed_url="https://docs.example.com/a/",
        domain="docs.example.com",
        path_prefix="/a/",
        max_depth=1,
        max_urls=100,
        wait_seconds=0.0,
        timeout_seconds=5,
        out_status_flags=flags_to,
    )
    assert either_to is True
    assert flags_to["spider_timed_out"] is True
    assert flags_to["max_urls_capped"] is False

    # build_manifest records split flags independently
    m = ext.build_manifest(
        seed_url="https://docs.example.com/a/",
        domain="docs.example.com",
        path_prefix="/a/",
        urls=["https://docs.example.com/a/1"],
        wget_command="wget",
        elapsed_seconds=1.0,
        timed_out_or_capped=True,
        spider_timed_out=True,
        max_urls_capped=False,
    )
    assert m["spider_timed_out"] is True
    assert m["max_urls_capped"] is False
    assert m["timed_out_or_capped"] is True


def test_extractor_github_token_scope_include_exts_and_build_crawl_spec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ext = _ext()
    _mock_public_dns(monkeypatch, "140.82.114.6")

    assert ext.parse_github_repo_spec("google/adk-python/tree/release/v2") == ("google", "adk-python", "release/v2")
    assert ext.parse_github_repo_spec("https://github.com/google/adk-python/tree/release/v2") == (
        "google",
        "adk-python",
        "release/v2",
    )
    for bad_spec in ("o/r?x=1", "o/r#frag", "../r", "http://github.com/o/r", "https://evil.example/o/r"):
        with pytest.raises(ValueError):
            ext.parse_github_repo_spec(bad_spec)

    assert ext.validate_github_ext(".TF") == ".tf"
    with pytest.raises(ValueError):
        ext.validate_github_ext("tf")

    # Offline tree_file with include_exts=[".tf", ".sql"]
    tree_file = tmp_path / "tree.json"
    tree_file.write_text(
        json.dumps(
            {
                "default_branch": "main",
                "truncated": False,
                "tree": [
                    {"path": "README.md", "type": "blob", "size": 500},
                    {"path": "infra/main.tf", "type": "blob", "size": 800},
                    {"path": "queries/top.sql", "type": "blob", "size": 400},
                    {"path": "tests/test_main.tf", "type": "blob", "size": 300},
                    {"path": "llms-full.txt", "type": "blob", "size": 5000},
                ],
            }
        ),
        encoding="utf-8",
    )
    gh_urls, _ = ext.harvest_github_repo_urls("org/demo", tree_file=str(tree_file), include_exts=[".tf", ".sql"])
    assert "https://github.com/org/demo/blob/main/infra/main.tf" in gh_urls
    assert "https://github.com/org/demo/blob/main/queries/top.sql" in gh_urls
    assert "https://github.com/org/demo/blob/main/tests/test_main.tf" not in gh_urls

    # Live GitHub harvest sends GITHUB_TOKEN strictly to https://api.github.com
    monkeypatch.setenv("GITHUB_TOKEN", SYNTH_GH_TOKEN)
    opener = _FakeOpener(
        lambda req, t: _FakeHTTPResponse(
            json.dumps(
                {"default_branch": "main", "truncated": False, "tree": [{"path": "README.md", "type": "blob", "size": 100}]}
            ).encode("utf-8")
        )
    )
    live_urls, _ = ext.harvest_github_repo_urls("org/demo", opener_factory=lambda: opener)
    assert "https://github.com/org/demo/blob/main/README.md" in live_urls
    assert opener.requests
    for req in opener.requests:
        assert req.full_url.startswith("https://api.github.com/")
        assert req.get_header("Authorization") == f"Bearer {SYNTH_GH_TOKEN}"

    # build_crawl_spec strips offline fixtures, :: local suffixes, ignore_robots, target_partition_id
    fake_repo = tmp_path / "r"
    (fake_repo / "docs" / "url-manifests").mkdir(parents=True)
    merge_file = fake_repo / "docs" / "url-manifests" / "other.json"
    merge_file.write_text("{}", encoding="utf-8")
    ns = argparse.Namespace(
        url="https://docs.example.com/a/",
        path_prefix="/a/",
        extra_seed_url=["https://docs.example.com/b/::/tmp/local.html"],
        extra_url=["https://docs.example.com/c"],
        extra_tab_url=["https://docs.example.com/tab::/tmp/tab.html"],
        github_repo=["org/demo"],
        github_include_ext=[".tf", ".sql"],
        use_sitemap=True,
        use_llms_txt=False,
        llms_txt_url="https://docs.example.com/llms.txt::/tmp/llms.txt",
        strip_md_suffix=False,
        rewrite_prefix=[],
        devsite_nav_section=[],
        include_body_links=False,
        include_external_body_links=False,
        nav_slug_regex="",
        hub_only=True,
        merge_manifest=str(merge_file),
        merge_manifest_regex="",
        include_regex="",
        exclude_regex="",
        exclude_directories=[],
        exclude_pre_ga_api=False,
        dedupe_pre_ga_api=False,
        preserve_dir_slash=False,
        keep_query=False,
        max_depth=2,
        max_urls=500,
        wait=0.2,
        timeout=60,
        partition_size=500,
        no_semantic_partitions=False,
        spider_max_redirect=0,
        seed_html_file="/tmp/seed.html",
        github_tree_file=["org/demo=/tmp/tree.json"],
        ignore_robots=True,
        target_partition_id="P1",
    )
    spec = ext.build_crawl_spec(ns, repo_root=fake_repo)
    assert "seed_html_file" not in spec
    assert "github_tree_file" not in spec
    assert "ignore_robots" not in spec
    assert "target_partition_id" not in spec
    assert spec["extra_seed_urls"] == ["https://docs.example.com/b/"]
    assert spec["extra_tab_urls"] == ["https://docs.example.com/tab"]
    assert spec["llms_txt_url"] == "https://docs.example.com/llms.txt"
    assert spec["merge_manifest"] == "docs/url-manifests/other.json"
    assert spec["github_include_exts"] == [".tf", ".sql"]
    assert spec["spider_max_redirect"] == 0


# ---------------------------------------------------------------------------
# 4. set-skip & skip_updates / skip_until Behavior
# ---------------------------------------------------------------------------


def test_set_skip_suite_partition_unmanaged_expiry_and_due_ignore_skip_refusal(tmp_path: Path) -> None:
    reg = _reg()
    today = date(2026, 12, 9)

    assert reg.is_skipped({"skip_updates": False, "skip_until": None}, today) is False
    assert reg.is_skipped({"skip_updates": True, "skip_until": None}, today) is True
    assert reg.is_skipped({"skip_updates": True, "skip_until": "2026-12-09"}, today) is True
    assert reg.is_skipped({"skip_updates": True, "skip_until": "2026-12-08"}, today) is False

    urls = ["https://docs.example.com/alpha-docs/a", "https://docs.example.com/alpha-docs/b"]
    suites = [
        _make_suite(
            "alpha-docs",
            partition_routing="prefix_map",
            prefix_rules=[
                {"prefix": "https://docs.example.com/alpha-docs/p1", "partition_id": "P1"},
                {"prefix": "https://docs.example.com/alpha-docs/p2", "partition_id": "P2"},
            ],
            partitions=[
                _make_partition("P1", UUID_1, baseline_url_count=1),
                _make_partition("P2", UUID_2, baseline_url_count=1),
            ],
        ),
        _make_suite(
            "beta-docs",
            name="Beta Docs",
            manifest_path="docs/url-manifests/beta-docs-urls.json",
            skip_updates=True,
            skip_reason="paused until migration finishes",
            skip_until="2026-12-01",  # expired -> should auto-resume on 2026-12-09!
            partitions=[_make_partition("P1", UUID_3, baseline_url_count=1)],
        ),
    ]
    repo = _setup_fake_repo(
        tmp_path,
        suites=suites,
        manifests={
            "docs/url-manifests/alpha-docs-urls.json": _make_manifest(
                urls,
                partitions=[
                    {"partition_id": "P1", "partition_index": 1, "url_count": 1, "urls": [urls[0]]},
                    {"partition_id": "P2", "partition_index": 2, "url_count": 1, "urls": [urls[1]]},
                ],
            ),
            "docs/url-manifests/beta-docs-urls.json": _make_manifest(["https://docs.example.com/beta-docs/one"]),
        },
    )

    # Refuse --due --ignore-skip before any crawl
    assert reg.main(["check-drift", "--due", "--ignore-skip"], repo_root=repo) != 0

    # Partition-level skip on P2 only
    assert (
        reg.main(
            ["set-skip", "--suite", "alpha-docs", "--partition", "P2", "--enable", "--reason", "pinned by user", "--render-catalog"],
            repo_root=repo,
        )
        == 0
    )
    assert (repo / "docs" / "url-manifests" / "NOTEBOOKLM_CATALOG.md").is_file()

    # Unregistered UUID skip creates unmanaged_notebooks entry with blank title
    assert (
        reg.main(
            ["set-skip", "--notebook-id", UUID_UNMANAGED, "--enable", "--reason", "personal notes"],
            repo_root=repo,
        )
        == 0
    )
    saved_reg = json.loads((repo / "docs" / "url-manifests" / "notebooklm-registry.json").read_text(encoding="utf-8"))
    unmanaged_map = {u["notebook_id"]: u for u in saved_reg["unmanaged_notebooks"]}
    assert UUID_UNMANAGED in unmanaged_map
    assert unmanaged_map[UUID_UNMANAGED]["title"] == ""
    assert unmanaged_map[UUID_UNMANAGED]["skip_updates"] is True
    assert reg.main(["validate"], repo_root=repo) == 0

    # Drift check: alpha-docs P1 checked & P2 emits skipped-by-user; beta-docs auto-resumes because skip_until expired
    crawled_suites: list[str] = []

    def _crawl(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, tmp_dir
        crawled_suites.append(suite["suite_id"])
        if suite["suite_id"] == "alpha-docs":
            return {"urls": list(urls)}
        return {"urls": ["https://docs.example.com/beta-docs/one"]}

    rc = _invoke_check_drift(
        reg,
        ["--due"],
        repo_root=repo,
        crawl_fn=_crawl,
        probe_fn=lambda u: (200, None),
        now_fn=lambda: datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc),
    )
    assert rc == 0
    assert set(crawled_suites) == {"alpha-docs", "beta-docs"}
    _, report = _latest_report_json(repo)
    alpha_entry = next(s for s in report["suites_checked"] if s["suite_id"] == "alpha-docs")
    part_decisions = {p["partition_id"]: p["decision"] for p in alpha_entry["partitions"]}
    assert part_decisions["P2"] == "skipped-by-user"
    assert part_decisions["P1"] == "no-change"

    # Suite-level skip on beta-docs suppresses crawling and lists it in suites_skipped
    assert (
        reg.main(
            ["set-skip", "--suite", "beta-docs", "--enable", "--reason", "frozen", "--until", "2026-12-31"],
            repo_root=repo,
        )
        == 0
    )
    crawled_suites.clear()
    rc2 = _invoke_check_drift(
        reg,
        ["--due"],
        repo_root=repo,
        crawl_fn=_crawl,
        probe_fn=lambda u: (200, None),
        now_fn=lambda: datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc),
    )
    assert rc2 == 0
    assert "beta-docs" not in crawled_suites
    _, report2 = _latest_report_json(repo)
    assert any(s["suite_id"] == "beta-docs" for s in report2["suites_skipped"])


# ---------------------------------------------------------------------------
# 5. check-drift Deterministic Matrix
# ---------------------------------------------------------------------------


def test_check_drift_merge_excluded_delta_probing_and_11_key_summary(tmp_path: Path) -> None:
    reg = _reg()

    base_urls = [
        "https://docs.example.com/base/one",
        "https://docs.example.com/base/two",
    ]
    comp_baseline = [
        *base_urls,
        "https://docs.example.com/comp/keep",
        "https://docs.example.com/comp/gone404",
        "https://docs.example.com/comp/gone410",
        "https://docs.example.com/comp/redir-existing",
        "https://docs.example.com/comp/redir-new",
        "https://docs.example.com/comp/unlinked-live",
        "https://docs.example.com/comp/transient503",
    ]
    # Note: 9 baseline URLs -> 3 retained (base + keep) would be < 0.75 recall; add enough unchanged URLs to stay >= 0.85
    unchanged_filler = [f"https://docs.example.com/comp/u{i}" for i in range(40)]
    comp_baseline.extend(unchanged_filler)

    suites = [
        _make_suite(
            "base-suite",
            name="Base Suite",
            manifest_path="docs/url-manifests/base.json",
            partitions=[_make_partition("P1", UUID_1, baseline_url_count=len(base_urls))],
        ),
        _make_suite(
            "comp-suite",
            name="Composite Suite",
            crawl_profile="composite",
            manifest_path="docs/url-manifests/comp.json",
            baseline_source="top_level_urls",
            merge_suite_ids=["base-suite:P1"],
            excluded_urls=[
                {"url": "https://docs.example.com/comp/excluded-ingest", "reason": "notebooklm_ingest_failed"}
            ],
            partitions=[_make_partition("P1", UUID_2, baseline_url_count=len(comp_baseline), max_sources=500)],
        ),
    ]
    repo = _setup_fake_repo(
        tmp_path,
        suites=suites,
        manifests={
            "docs/url-manifests/base.json": _make_manifest(base_urls),
            "docs/url-manifests/comp.json": _make_manifest(comp_baseline),
        },
    )

    probed_urls: list[str] = []

    def _crawl(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, tmp_dir
        assert suite["suite_id"] == "comp-suite"
        # Does NOT include base_urls directly — merge_suite_ids must union them!
        return {
            "urls": [
                "https://docs.example.com/comp/keep",
                "https://docs.example.com/comp/keep/index.md",  # Redirect/mirror alias -> ignored
                "https://docs.example.com/comp/excluded-ingest",  # excluded_urls -> subtracted
                "https://docs.example.com/comp/net-new-1",
                *unchanged_filler,
            ]
        }

    probe_map: dict[str, tuple[int, str | None]] = {
        "https://docs.example.com/comp/net-new-1": (200, None),
        "https://docs.example.com/comp/gone404": (404, None),
        "https://docs.example.com/comp/gone410": (410, None),
        "https://docs.example.com/comp/redir-existing": (301, "https://docs.example.com/comp/keep"),
        "https://docs.example.com/comp/redir-new": (301, "https://docs.example.com/comp/replacement-url"),
        "https://docs.example.com/comp/unlinked-live": (200, None),
        "https://docs.example.com/comp/transient503": (503, None),
    }

    def _probe(url: str) -> tuple[int, str | None]:
        probed_urls.append(url)
        return probe_map.get(url, (200, None))

    rc = _invoke_check_drift(
        reg,
        ["--suite", "comp-suite"],
        repo_root=repo,
        crawl_fn=_crawl,
        probe_fn=_probe,
        now_fn=lambda: datetime(2026, 12, 9, 14, 0, 0, tzinfo=timezone.utc),
    )
    assert rc == 0

    # Delta-only probing: unchanged URLs and merged base URLs were never probed
    assert "https://docs.example.com/comp/keep" not in probed_urls
    assert "https://docs.example.com/base/one" not in probed_urls
    assert "https://docs.example.com/comp/u0" not in probed_urls
    assert "https://docs.example.com/comp/excluded-ingest" not in probed_urls

    report_path, report = _latest_report_json(repo)
    assert stat.S_IMODE(report_path.stat().st_mode) == 0o600
    assert report_path.with_suffix(".md").is_file()
    assert report_path.with_suffix(".notify.txt").is_file()
    state_path = repo / "docs" / "url-manifests" / "refresh-plans" / "state.json"
    assert stat.S_IMODE(state_path.stat().st_mode) == 0o600

    suite_rep = report["suites_checked"][0]
    assert "https://docs.example.com/comp/keep/index.md" in suite_rep["redirect_alias_ignored"]
    ds = suite_rep["delta_summary"]
    expected_11_keys = {
        "checked_at",
        "baseline_url_count",
        "live_http_200_count",
        "live_retention_pct",
        "unchanged",
        "moved",
        "confirmed_404_410",
        "transient_errors_retained",
        "net_new",
        "notebooklm_net_new",
        "notebooklm_decision",
    }
    assert expected_11_keys.issubset(ds.keys())
    assert ds["confirmed_404_410"] == 2
    assert ds["transient_errors_retained"] == 1
    assert ds["net_new"] >= 1
    assert ds["notebooklm_decision"] == "update-in-place"


def test_check_drift_mass_drop_small_baseline_partial_crawl_timeout_and_cooldown(tmp_path: Path) -> None:
    reg = _reg()

    # 1. >= 20 baseline with >= 25% drop (< 0.75 recall) -> mass-drop sentinel (<= 20 sample probes) -> manual-review
    big_baseline = [f"https://docs.example.com/big/p{i}" for i in range(40)]
    small_baseline = [f"https://docs.example.com/small/p{i}" for i in range(10)]
    ok_baseline = [f"https://docs.example.com/ok/p{i}" for i in range(20)]

    repo = _setup_fake_repo(
        tmp_path,
        suites=[
            _make_suite("big-drop", manifest_path="docs/url-manifests/big.json", partitions=[_make_partition("P1", UUID_1, baseline_url_count=40)]),
            _make_suite("small-drop", manifest_path="docs/url-manifests/small.json", partitions=[_make_partition("P1", UUID_2, baseline_url_count=10)]),
            _make_suite("timed-ok", manifest_path="docs/url-manifests/ok.json", partitions=[_make_partition("P1", UUID_3, baseline_url_count=20)]),
        ],
        manifests={
            "docs/url-manifests/big.json": _make_manifest(big_baseline),
            "docs/url-manifests/small.json": _make_manifest(small_baseline),
            "docs/url-manifests/ok.json": _make_manifest(ok_baseline),
        },
    )

    sample_probes: list[str] = []

    def _crawl_big(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, suite, tmp_dir
        return {"urls": big_baseline[:10]}  # 25% recall (< 0.75)

    def _probe_big(url: str) -> tuple[int, str | None]:
        sample_probes.append(url)
        return (301, url.replace("/big/", "/v2/big/"))

    t0 = datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)
    assert _invoke_check_drift(reg, ["--suite", "big-drop"], repo_root=repo, crawl_fn=_crawl_big, probe_fn=_probe_big, now_fn=lambda: t0) == 0
    assert 1 <= len(sample_probes) <= 20
    _, rep_big = _latest_report_json(repo)
    assert rep_big["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "manual-review"

    state1 = json.loads((repo / "docs" / "url-manifests" / "refresh-plans" / "state.json").read_text(encoding="utf-8"))
    assert state1["suites"]["big-drop"]["consecutive_partial_count"] == 1
    assert state1["suites"]["big-drop"]["next_due_at"].startswith("2026-12-10")

    # Second mass-drop occurrence advances full cadence_days (7 days)
    t1 = t0 + timedelta(days=1)
    assert _invoke_check_drift(reg, ["--suite", "big-drop"], repo_root=repo, crawl_fn=_crawl_big, probe_fn=_probe_big, now_fn=lambda: t1) == 0
    state2 = json.loads((repo / "docs" / "url-manifests" / "refresh-plans" / "state.json").read_text(encoding="utf-8"))
    assert state2["suites"]["big-drop"]["consecutive_partial_count"] >= 2
    assert state2["suites"]["big-drop"]["next_due_at"].startswith("2026-12-17")

    # 2. < 20 baseline with recall < 0.75 -> partial-crawl-retry on attempt 1, escalates to manual-review on attempt 2
    small_probes: list[str] = []

    def _crawl_small(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, suite, tmp_dir
        return {"urls": small_baseline[:5]}  # 50% recall on 10 URLs

    assert _invoke_check_drift(reg, ["--suite", "small-drop"], repo_root=repo, crawl_fn=_crawl_small, probe_fn=lambda u: (small_probes.append(u) or (404, None)), now_fn=lambda: t0) == 0
    assert small_probes == []  # removal probing skipped on partial crawl
    _, rep_small1 = _latest_report_json(repo, scope="small-drop")
    assert rep_small1["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "partial-crawl-retry"

    assert _invoke_check_drift(reg, ["--suite", "small-drop"], repo_root=repo, crawl_fn=_crawl_small, probe_fn=lambda u: (404, None), now_fn=lambda: t1) == 0
    _, rep_small2 = _latest_report_json(repo, scope="small-drop")
    assert rep_small2["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "manual-review"

    # 3. spider_timed_out=True with baseline_recall >= 0.85 -> completes normally & advances full cadence
    def _crawl_timed_ok(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, suite, tmp_dir
        return {"urls": ok_baseline, "spider_timed_out": True, "max_urls_capped": False}

    assert _invoke_check_drift(reg, ["--suite", "timed-ok"], repo_root=repo, crawl_fn=_crawl_timed_ok, probe_fn=lambda u: (200, None), now_fn=lambda: t0) == 0
    _, rep_ok = _latest_report_json(repo, scope="timed-ok")
    assert rep_ok["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "no-change"
    state_ok = json.loads((repo / "docs" / "url-manifests" / "refresh-plans" / "state.json").read_text(encoding="utf-8"))
    assert state_ok["suites"]["timed-ok"]["last_spider_timed_out"] is True
    assert state_ok["suites"]["timed-ok"]["consecutive_partial_count"] == 0
    assert state_ok["suites"]["timed-ok"]["next_due_at"].startswith("2026-12-16")


def test_check_drift_batch_budget_max_suites_and_max_wall_seconds(tmp_path: Path) -> None:
    reg = _reg()
    uuids = [UUID_1, UUID_2, UUID_3, UUID_4, UUID_5, UUID_6, UUID_7, UUID_8]
    suites = []
    manifests = {}
    for i in range(8):
        sid = f"suite-{i}"
        mrel = f"docs/url-manifests/{sid}.json"
        manifests[mrel] = _make_manifest([f"https://docs.example.com/{sid}/p1"])
        suites.append(_make_suite(sid, manifest_path=mrel, partitions=[_make_partition("P1", uuids[i], baseline_url_count=1)]))

    repo = _setup_fake_repo(tmp_path, suites=suites, manifests=manifests)
    checked_order: list[str] = []

    def _crawl(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, tmp_dir
        checked_order.append(suite["suite_id"])
        return {"urls": [f"https://docs.example.com/{suite['suite_id']}/p1"]}

    # --max-suites 6 caps 8 due suites at 6
    assert _invoke_check_drift(reg, ["--due", "--max-suites", "6"], repo_root=repo, crawl_fn=_crawl, probe_fn=lambda u: (200, None), now_fn=lambda: datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)) == 0
    assert len(checked_order) == 6

    # --max-wall-seconds stops launching new suites once budget is reached
    repo2 = _setup_fake_repo(tmp_path / "wall", suites=suites, manifests=manifests)
    wall_calls: list[str] = []
    clock_state = {"t": datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)}

    def _now_advancing() -> datetime:
        return clock_state["t"]

    def _slow_crawl(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, tmp_dir
        wall_calls.append(suite["suite_id"])
        clock_state["t"] += timedelta(seconds=350)
        return {"urls": [f"https://docs.example.com/{suite['suite_id']}/p1"]}

    assert _invoke_check_drift(reg, ["--due", "--max-suites", "6", "--max-wall-seconds", "600"], repo_root=repo2, crawl_fn=_slow_crawl, probe_fn=lambda u: (200, None), now_fn=_now_advancing) == 0
    assert 1 <= len(wall_calls) <= 2


def test_check_drift_partition_routing_capacity_math_and_rollup_precedence(tmp_path: Path) -> None:
    reg = _reg()

    # 1. target_partition_id routing + prune-then-top-up vs create-overflow-or-rebalance
    # P1: occupied=499, max=500 (remaining=1), 1 removed + 1 redir_to_existing (reclaimable=2), 1 redir_to_new (0 reclaimable), 3 net_new -> 3 <= 1+2 -> prune-then-top-up!
    # P2: occupied=500, max=500 (remaining=0), 1 redir_to_new + 1 still_live_unlinked (reclaimable=0), 1 net_new -> create-overflow-or-rebalance!
    p1_base = [f"https://docs.example.com/rt/p1/{i}" for i in range(20)]
    p2_base = [f"https://docs.example.com/rt/p2/{i}" for i in range(20)]
    suites = [
        _make_suite(
            "routed-suite",
            partition_routing="target_partition_id",
            crawl_targets=[
                {"url": "https://docs.example.com/rt/p1/", "target_partition_id": "P1"},
                {"url": "https://docs.example.com/rt/p2/", "target_partition_id": "P2"},
            ],
            partitions=[
                _make_partition("P1", UUID_1, max_sources=500, baseline_url_count=20, verified_ready_sources=499),
                _make_partition("P2", UUID_2, max_sources=500, baseline_url_count=20, verified_ready_sources=500),
            ],
        ),
        _make_suite(
            "prefix-suite",
            manifest_path="docs/url-manifests/prefix.json",
            partition_routing="prefix_map",
            prefix_rules=[
                {"prefix": "https://docs.example.com/px/a/", "partition_id": "P1"},
                {"prefix": "https://docs.example.com/px/b/", "partition_id": "P2"},
            ],
            partitions=[
                _make_partition("P1", UUID_3, baseline_url_count=1),
                _make_partition("P2", UUID_4, baseline_url_count=1),
            ],
        ),
        _make_suite(
            "semantic-suite",
            manifest_path="docs/url-manifests/semantic.json",
            partition_routing="semantic_classifier",
            crawl_targets=[{"url": "https://docs.cloud.google.com/bigquery/docs/", "path_prefix": "/bigquery/docs/"}],
            partitions=[
                _make_partition("P1", UUID_5, baseline_url_count=1),
                _make_partition("P2", UUID_6, baseline_url_count=1),
            ],
        ),
    ]
    repo = _setup_fake_repo(
        tmp_path,
        suites=suites,
        manifests={
            "docs/url-manifests/alpha-docs-urls.json": _make_manifest(
                [*p1_base, *p2_base],
                partitions=[
                    {"partition_id": "P1", "partition_index": 1, "url_count": 20, "urls": p1_base},
                    {"partition_id": "P2", "partition_index": 2, "url_count": 20, "urls": p2_base},
                ],
            ),
            "docs/url-manifests/prefix.json": _make_manifest(
                ["https://docs.example.com/px/a/1", "https://docs.example.com/px/b/1"],
                partitions=[
                    {"partition_id": "P1", "partition_index": 1, "url_count": 1, "urls": ["https://docs.example.com/px/a/1"]},
                    {"partition_id": "P2", "partition_index": 2, "url_count": 1, "urls": ["https://docs.example.com/px/b/1"]},
                ],
            ),
            "docs/url-manifests/semantic.json": _make_manifest(
                ["https://docs.cloud.google.com/bigquery/docs/intro"],
                partitions=[
                    {"partition_id": None, "partition_index": 1, "url_count": 1, "urls": ["https://docs.cloud.google.com/bigquery/docs/intro"]},
                ],
            ),
        },
    )

    def _crawl_routed(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del suite, tmp_dir
        if target.get("target_partition_id") == "P1":
            # Drop p1_base[0] (404), p1_base[1] (301->existing), p1_base[2] (301->new); add 3 net_new
            return {
                "urls": [
                    *p1_base[3:],
                    "https://docs.example.com/rt/p1/new1",
                    "https://docs.example.com/rt/p1/new2",
                    "https://docs.example.com/rt/p1/new3",
                ]
            }
        # P2: drop p2_base[0] (301->new) & p2_base[1] (200 still_live); add 1 net_new
        return {"urls": [*p2_base[2:], "https://docs.example.com/rt/p2/new1"]}

    def _probe_routed(url: str) -> tuple[int, str | None]:
        if url == p1_base[0]:
            return (404, None)
        if url == p1_base[1]:
            return (301, p1_base[3])
        if url == p1_base[2]:
            return (301, "https://docs.example.com/rt/p1/brand-new-redirect")
        if url == p2_base[0]:
            return (301, "https://docs.example.com/rt/p2/brand-new-redirect")
        if url == p2_base[1]:
            return (200, None)
        return (200, None)

    assert _invoke_check_drift(reg, ["--suite", "routed-suite"], repo_root=repo, crawl_fn=_crawl_routed, probe_fn=_probe_routed, now_fn=lambda: datetime(2026, 12, 9, 15, 0, 0, tzinfo=timezone.utc)) == 0
    _, rep = _latest_report_json(repo)
    parts = {p["partition_id"]: p["decision"] for p in rep["suites_checked"][0]["partitions"]}
    assert parts["P1"] == "prune-then-top-up"
    assert parts["P2"] == "create-overflow-or-rebalance"
    # Rollup precedence: create-overflow-or-rebalance > prune-then-top-up
    assert rep["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "create-overflow-or-rebalance"

    # prefix_map unroutable URL -> manual-review
    def _crawl_prefix_unmapped(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, suite, tmp_dir
        return {
            "urls": [
                "https://docs.example.com/px/a/1",
                "https://docs.example.com/px/b/1",
                "https://docs.example.com/px/unmatched/orphan",
            ]
        }

    assert _invoke_check_drift(reg, ["--suite", "prefix-suite"], repo_root=repo, crawl_fn=_crawl_prefix_unmapped, probe_fn=lambda u: (200, None), now_fn=lambda: datetime(2026, 12, 9, 15, 1, 0, tzinfo=timezone.utc)) == 0
    _, rep_px = _latest_report_json(repo)
    assert rep_px["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "manual-review"

    # semantic_classifier + manifest partition_id=None fallback to P1
    assert _invoke_check_drift(
        reg,
        ["--suite", "semantic-suite"],
        repo_root=repo,
        crawl_fn=lambda t, s, d: {"urls": ["https://docs.cloud.google.com/bigquery/docs/intro", "https://docs.cloud.google.com/bigquery/docs/tabfm-model"]},
        probe_fn=lambda u: (200, None),
        now_fn=lambda: datetime(2026, 12, 9, 15, 2, 0, tzinfo=timezone.utc),
    ) == 0
    _, rep_sem = _latest_report_json(repo, scope="semantic-suite")
    sem_suite_rep = rep_sem["suites_checked"][0]
    assert sem_suite_rep["delta_summary"]["baseline_url_count"] == 1
    assert sem_suite_rep["delta_summary"]["notebooklm_decision"] == "update-in-place"
    sem_p1 = next(p for p in sem_suite_rep["partitions"] if p["partition_id"] == "P1")
    assert sem_p1["decision"] == "update-in-place"
    assert "https://docs.cloud.google.com/bigquery/docs/tabfm-model" in sem_p1.get("net_new", [])


def test_check_drift_guardrails_dry_run_env_sanitization_redaction_and_retention(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg = _reg()
    _mock_public_dns(monkeypatch, "142.250.190.10")

    # 1. Stripped subprocess env
    env_no_gh = reg.build_stripped_subprocess_env(
        tmp_path,
        include_github_token=False,
        base_env={
            "PATH": "/usr/bin",
            "HOME": "/home/real",
            "GITHUB_TOKEN": SYNTH_GH_TOKEN,
            "NLM_GCHAT_WEBHOOK_URL": SYNTH_GCHAT_WEBHOOK,
            "NOTEBOOKLM_TOKEN": "tok",
            "GEMINI_API_KEY": SYNTH_GCP_KEY,
            "GOOGLE_CLOUD_PROJECT": "proj",
        },
    )
    assert env_no_gh["HOME"] == str(tmp_path)
    assert env_no_gh["PYTHONDONTWRITEBYTECODE"] == "1"
    for k in ("GITHUB_TOKEN", "NLM_GCHAT_WEBHOOK_URL", "NOTEBOOKLM_TOKEN", "GEMINI_API_KEY", "GOOGLE_CLOUD_PROJECT"):
        assert k not in env_no_gh

    env_with_gh = reg.build_stripped_subprocess_env(
        tmp_path, include_github_token=True, base_env={"PATH": "/usr/bin", "GITHUB_TOKEN": SYNTH_GH_TOKEN}
    )
    assert env_with_gh["GITHUB_TOKEN"] == SYNTH_GH_TOKEN

    # 2. Secret redaction & Markdown/bidi/CRLF/tilde sanitization
    dirty = (
        f"err Bearer {SYNTH_GH_TOKEN} key={SYNTH_GCP_KEY} oauth={SYNTH_OAUTH_TOKEN} "
        f"sk={SYNTH_SK_TOKEN} hook={SYNTH_GCHAT_WEBHOOK}"
    )
    redacted = reg.redact_secrets(dirty)
    for leaked in (SYNTH_GH_TOKEN, SYNTH_GCP_KEY, SYNTH_OAUTH_TOKEN, SYNTH_SK_TOKEN, SYNTH_GCHAT_SPACE, "syntheticKey123", "syntheticTok456"):
        assert leaked not in redacted
    assert "chat.googleapis.com/v1/spaces/<redacted>/messages" in redacted

    sanitized = reg.sanitize_text("a|b<script>~`code`\r\n\u202e\u2066evil")
    assert "\r" not in sanitized and "\n" not in sanitized
    assert "\u202e" not in sanitized and "\u2066" not in sanitized
    assert "\\|" in sanitized and "&lt;" in sanitized and "&gt;" in sanitized and "\\~" in sanitized

    # 3. Refusal of --due --verify-live and --dry-run zero side effects
    repo = _setup_fake_repo(
        tmp_path / "guard",
        suites=[_make_suite("alpha-docs", notes="note|with~<tag>\u202e")],
        manifests={"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])},
    )
    assert reg.main(["check-drift", "--due", "--verify-live"], repo_root=repo) != 0

    called = {"crawl": 0, "probe": 0}
    rc_dry = _invoke_check_drift(
        reg,
        ["--due", "--dry-run"],
        repo_root=repo,
        crawl_fn=lambda *a: (called.__setitem__("crawl", called["crawl"] + 1) or {"urls": []}),
        probe_fn=lambda u: (called.__setitem__("probe", called["probe"] + 1) or (200, None)),
        now_fn=lambda: datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc),
    )
    assert rc_dry == 0
    assert called == {"crawl": 0, "probe": 0}
    assert not (repo / "docs" / "url-manifests" / "refresh-plans" / "state.json").exists()

    # 4. --notify-when changes-or-errors suppresses notification when no-change, dispatches on changes or errors
    sent_count = {"n": 0}

    def _opener_counter() -> _FakeOpener:
        def _h(req: urllib.request.Request, t: float | None) -> _FakeHTTPResponse:
            del req, t
            sent_count["n"] += 1
            return _FakeHTTPResponse(b"{}", status=200)

        return _FakeOpener(_h)

    old_env = os.environ.get("NLM_GCHAT_WEBHOOK_URL")
    os.environ["NLM_GCHAT_WEBHOOK_URL"] = SYNTH_GCHAT_WEBHOOK
    try:
        # Suppressed on no-change with zero errors
        assert (
            _invoke_check_drift(
                reg,
                ["--suite", "alpha-docs", "--notify", "gchat-webhook", "--notify-when", "changes-or-errors"],
                repo_root=repo,
                crawl_fn=lambda t, s, d: {"urls": ["https://docs.example.com/alpha-docs/a"]},
                probe_fn=lambda u: (200, None),
                now_fn=lambda: datetime(2026, 12, 9, 12, 5, 0, tzinfo=timezone.utc),
                notify_opener_factory=_opener_counter,
            )
            == 0
        )
        assert sent_count["n"] == 0

        # Dispatched on net-new change
        assert (
            _invoke_check_drift(
                reg,
                ["--suite", "alpha-docs", "--notify", "gchat-webhook", "--notify-when", "changes-or-errors"],
                repo_root=repo,
                crawl_fn=lambda t, s, d: {
                    "urls": [
                        "https://docs.example.com/alpha-docs/a",
                        "https://docs.example.com/alpha-docs/net-new",
                    ]
                },
                probe_fn=lambda u: (200, None),
                now_fn=lambda: datetime(2026, 12, 9, 12, 6, 0, tzinfo=timezone.utc),
                notify_opener_factory=_opener_counter,
            )
            == 0
        )
        assert sent_count["n"] == 1

        # Dispatched on extractor runtime error
        assert (
            _invoke_check_drift(
                reg,
                ["--suite", "alpha-docs", "--notify", "gchat-webhook", "--notify-when", "changes-or-errors"],
                repo_root=repo,
                crawl_fn=lambda t, s, d: {"urls": [], "returncode": 1, "stderr": "boom"},
                probe_fn=lambda u: (200, None),
                now_fn=lambda: datetime(2026, 12, 9, 12, 7, 0, tzinfo=timezone.utc),
                notify_opener_factory=_opener_counter,
            )
            == 0
        )
        assert sent_count["n"] == 2
    finally:
        if old_env is None:
            os.environ.pop("NLM_GCHAT_WEBHOOK_URL", None)
        else:
            os.environ["NLM_GCHAT_WEBHOOK_URL"] = old_env

    # Verify Markdown report includes untrusted-data callout and escapes bidi/pipe/tilde
    report_path, _ = _latest_report_json(repo)
    md_text = report_path.with_suffix(".md").read_text(encoding="utf-8")
    assert "untrusted" in md_text.lower() or "inert data" in md_text.lower()
    assert "\u202e" not in md_text

    # 5. Regex-scoped report_retention pruning preserves state.json, symlinks, dirs, and non-matching files
    prune_dir = tmp_path / "prune_dir"
    prune_dir.mkdir()
    (prune_dir / "state.json").write_text("{}", encoding="utf-8")
    (prune_dir / "README.md").write_text("keep", encoding="utf-8")
    (prune_dir / "subdir").mkdir()
    outside_target = tmp_path / "keep_me.md"
    outside_target.write_text("external", encoding="utf-8")
    (prune_dir / "2020-01-01-000000-old-run.md").symlink_to(outside_target)

    # Create 22 regular runs (newest 20 within age kept, oldest 2 pruned) + 1 expired 2025 run
    for i in range(22):
        stem = f"2026-12-01-{i:06d}-due"
        for ext_name in (".md", ".json", ".notify.txt"):
            (prune_dir / f"{stem}{ext_name}").write_text("x", encoding="utf-8")
    for ext_name in (".md", ".json", ".notify.txt"):
        (prune_dir / f"2025-01-01-000000-expired{ext_name}").write_text("old", encoding="utf-8")

    pruned = reg.prune_old_reports(
        prune_dir, max_runs=20, max_age_days=90, now=datetime(2026, 12, 9, 0, 0, 0, tzinfo=timezone.utc)
    )
    assert len(pruned) == 9  # 3 expired + 2*3 over max_runs
    assert (prune_dir / "state.json").exists()
    assert (prune_dir / "README.md").exists()
    assert (prune_dir / "subdir").is_dir()
    assert (prune_dir / "2020-01-01-000000-old-run.md").is_symlink()
    assert outside_target.exists()


# ---------------------------------------------------------------------------
# 6. notify Offline Tests (gchat-webhook & stdout-digest)
# ---------------------------------------------------------------------------


def test_gchat_webhook_url_validation_strict_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    reg = _reg()
    _mock_public_dns(monkeypatch, "142.250.190.10")

    assert reg.validate_gchat_webhook_url(SYNTH_GCHAT_WEBHOOK, resolve_dns=True) == SYNTH_GCHAT_WEBHOOK

    bad_webhooks = [
        "http://chat.googleapis.com/v1/spaces/A/messages?key=k&token=t",
        "https://evil.example.com/v1/spaces/A/messages?key=k&token=t",
        "https://user:pass@chat.googleapis.com/v1/spaces/A/messages?key=k&token=t",
        "https://chat.googleapis.com:8443/v1/spaces/A/messages?key=k&token=t",
        "https://chat.googleapis.com/v1/spaces/A/messages?key=k&token=t#frag",
        "https://chat.googleapis.com/v1/spaces/A/messages?key=k",
        "https://chat.googleapis.com/v1/spaces/A/messages?token=t",
        "https://chat.googleapis.com/v1/spaces/A/messages?key=&token=t",
        "https://chat.googleapis.com/v2/spaces/A/messages?key=k&token=t",
        "https://chat.googleapis.com/v1/spaces/A/other?key=k&token=t",
        "https://chat.googleapis.com/v1/spaces/A/B/messages?key=k&token=t",
    ]
    for bad in bad_webhooks:
        with pytest.raises(ValueError):
            reg.validate_gchat_webhook_url(bad, resolve_dns=False)


def test_send_gchat_webhook_chunking_cap_abort_redirect_and_redaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reg = _reg()
    _mock_public_dns(monkeypatch, "142.250.190.10")

    # Missing env var fails
    monkeypatch.delenv("NLM_GCHAT_WEBHOOK_URL", raising=False)
    with pytest.raises(ValueError):
        reg.send_gchat_webhook("hello")

    # --dry-run makes zero network calls & caps at 5 chunks of <= 4000 chars ending with Full report path
    long_body = ("Line of drift report content.\n" * 900)
    opener_calls = {"n": 0}
    dry_res = reg.send_gchat_webhook(
        long_body,
        webhook_url=SYNTH_GCHAT_WEBHOOK,
        dry_run=True,
        report_rel_path="docs/url-manifests/refresh-plans/2026-12-09-120000-due.md",
        opener_factory=lambda: _FakeOpener(lambda r, t: opener_calls.__setitem__("n", opener_calls["n"] + 1)),
    )
    assert dry_res["dry_run"] is True
    assert dry_res["sent"] == 0
    assert opener_calls["n"] == 0
    assert len(dry_res["chunks"]) == 5
    assert all(len(c) <= 4000 for c in dry_res["chunks"])
    assert "Full report: docs/url-manifests/refresh-plans/2026-12-09-120000-due.md" in dry_res["chunks"][-1]

    # Live send aborts immediately on first non-2xx and redacts URL/tokens in raised error
    sent_chunks: list[str] = []

    def _fail_on_second(req: urllib.request.Request, timeout: float | None) -> Any:
        del timeout
        sent_chunks.append(req.data.decode("utf-8") if req.data else "")
        if len(sent_chunks) == 2:
            raise urllib.error.HTTPError(
                SYNTH_GCHAT_WEBHOOK, 502, "Bad Gateway", {}, io.BytesIO(b"upstream err")
            )
        return _FakeHTTPResponse(b"{}", status=200)

    with pytest.raises(Exception) as exc_info:
        reg.send_gchat_webhook(
            long_body,
            webhook_url=SYNTH_GCHAT_WEBHOOK,
            dry_run=False,
            report_rel_path="docs/url-manifests/refresh-plans/rep.md",
            opener_factory=lambda: _FakeOpener(_fail_on_second),
        )
    assert len(sent_chunks) == 2  # aborted remaining 3 chunks
    err_msg = str(exc_info.value)
    assert "https://chat.googleapis.com/v1/spaces/<redacted>/messages" in err_msg
    assert "502" in err_msg
    assert SYNTH_GCHAT_SPACE not in err_msg
    assert "syntheticKey123" not in err_msg
    assert "syntheticTok456" not in err_msg

    # Redirect (302) is rejected (not followed) and error is redacted
    def _redirect_302(req: urllib.request.Request, timeout: float | None) -> Any:
        del req, timeout
        raise urllib.error.HTTPError(
            SYNTH_GCHAT_WEBHOOK, 302, "Found", {"Location": "https://evil.example/steal"}, io.BytesIO(b"")
        )

    with pytest.raises(Exception) as redir_exc:
        reg.send_gchat_webhook(
            "short msg",
            webhook_url=SYNTH_GCHAT_WEBHOOK,
            dry_run=False,
            opener_factory=lambda: _FakeOpener(_redirect_302),
        )
    assert "302" in str(redir_exc.value)
    assert SYNTH_GCHAT_SPACE not in str(redir_exc.value)


def test_notify_cli_stdout_digest_crlf_strip_and_symlink_rejection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reg = _reg()
    assert "\r" not in reg.sanitize_subject("Drift\r\nBcc: " + SYNTH_CORP_EMAIL)
    assert "\n" not in reg.sanitize_subject("Drift\r\nBcc: " + SYNTH_CORP_EMAIL)

    repo = _setup_fake_repo(
        tmp_path,
        suites=[_make_suite("alpha-docs")],
        manifests={"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])},
    )
    plans_dir = repo / "docs" / "url-manifests" / "refresh-plans"
    rep_json = plans_dir / "2026-12-09-120000-alpha.json"
    rep_json.write_text(
        json.dumps(
            {
                "generated_at": "2026-12-09T12:00:00Z",
                "scope": "alpha\r\nBcc: evil",
                "dry_run": False,
                "suites_checked": [],
                "suites_skipped": [],
            }
        ),
        encoding="utf-8",
    )

    assert reg.main(["notify", "--report", str(rep_json), "--channel", "stdout-digest"], repo_root=repo) == 0
    out = capsys.readouterr().out
    first_line = out.splitlines()[0]
    assert first_line.startswith("Subject:")
    assert "\r" not in first_line
    assert "Bcc:" not in out.splitlines()[1] if len(out.splitlines()) > 1 else True

    # Symlink inside refresh-plans/ must be rejected (O_NOFOLLOW)
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")
    sym = plans_dir / "2026-12-09-120001-link.notify.txt"
    sym.symlink_to(outside)
    assert reg.main(["notify", "--report", str(sym), "--channel", "stdout-digest"], repo_root=repo) != 0


# ---------------------------------------------------------------------------
# 7. sync-baseline, NOTEBOOKLM_CATALOG.md, lookup, & Local Registry Check
# ---------------------------------------------------------------------------


def test_sync_baseline_catalog_sanitization_nofollow_and_lookup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reg = _reg()
    new_urls = [f"https://docs.example.com/alpha-docs/p{i}" for i in range(5)]
    repo = _setup_fake_repo(
        tmp_path,
        suites=[
            _make_suite(
                "alpha-docs",
                name="Alpha | Docs <v2>",
                partitions=[
                    _make_partition(
                        "P1",
                        UUID_1,
                        title="Alpha | P1 ~ `demo`\u202e",
                        description="Covers <core> | pipelines",
                        baseline_url_count=2,
                        public_only_filter={"public_features_only": True, "note": "Public docs only."},
                    )
                ],
            ),
            _make_suite(
                "alpha-legacy",
                name="Alpha Legacy 1.x",
                status="legacy",
                cadence="manual",
                manifest_path=None,
                partitions=[
                    _make_partition(
                        "P1",
                        UUID_2,
                        title="Alpha Legacy",
                        description="Stale 1.x docs; use alpha-docs instead.",
                        baseline_url_count=0,
                    )
                ],
                notes="Deprecated 1.x notebook.",
            ),
        ],
        manifests={"docs/url-manifests/alpha-docs-urls.json": _make_manifest(new_urls)},
    )

    assert (
        reg.main(
            [
                "sync-baseline",
                "--suite",
                "alpha-docs",
                "--from-manifest",
                "docs/url-manifests/alpha-docs-urls.json",
                "--verified-ready",
                "P1=5",
                "--render-catalog",
            ],
            repo_root=repo,
        )
        == 0
    )

    updated = json.loads((repo / "docs" / "url-manifests" / "notebooklm-registry.json").read_text(encoding="utf-8"))
    p1 = updated["suites"][0]["partitions"][0]
    assert p1["baseline_url_count"] == 5
    assert p1["verified_ready_sources"] == 5

    catalog_path = repo / "docs" / "url-manifests" / "NOTEBOOKLM_CATALOG.md"
    assert catalog_path.is_file()
    cat_text = catalog_path.read_text(encoding="utf-8")
    assert "\u202e" not in cat_text
    assert "<core>" not in cat_text
    assert "&lt;core&gt;" in cat_text

    # lookup --json returns exact active suite with description and public_only_filter
    capsys.readouterr()
    assert reg.main(["lookup", "--topic", "alpha", "--json"], repo_root=repo) == 0
    lookup_out = json.loads(capsys.readouterr().out)
    assert len(lookup_out["suites"]) == 1
    p1_lookup = lookup_out["suites"][0]["partitions"][0]
    assert p1_lookup["description"] == "Covers <core> | pipelines"
    assert p1_lookup["public_only_filter"] == {"public_features_only": True, "note": "Public docs only."}

    # lookup text mode with --include-legacy prints both PUBLIC_ONLY_FILTER and LEGACY warnings
    capsys.readouterr()
    assert reg.main(["lookup", "--topic", "alpha", "--include-legacy"], repo_root=repo) == 0
    text_out = capsys.readouterr().out
    assert "[WARNING: PUBLIC_ONLY_FILTER]" in text_out
    assert "[WARNING: LEGACY]" in text_out

    # atomic_write_text refuses symlink target (O_NOFOLLOW) and sync-baseline exits cleanly non-zero
    outside = tmp_path / "outside_catalog.md"
    outside.write_text("original", encoding="utf-8")
    catalog_path.unlink()
    catalog_path.symlink_to(outside)
    with pytest.raises(ValueError, match="Symlink"):
        reg.atomic_write_text(catalog_path, "overwritten", allowed_root=repo / "docs" / "url-manifests")
    assert reg.main(["sync-baseline", "--render-catalog"], repo_root=repo) != 0
    assert outside.read_text(encoding="utf-8") == "original"


# ---------------------------------------------------------------------------
# 8. Gate 2 Security, Ordering, Multi-Partition Merge, Parity, & Audit Regressions
# ---------------------------------------------------------------------------


def test_ssrf_ipv6_translation_whitespace_linesep_and_fallback_shorthand(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ext = _ext()
    reg = _reg()

    tricky_urls = [
        "http://[::127.0.0.1]/",
        "http://[::169.254.169.254]/",
        "http://[::ffff:0:127.0.0.1]/",
        "http://[::ffff:0:169.254.169.254]/",
        "http://[64:ff9b::127.0.0.1]/",
        "http://[64:ff9b::169.254.169.254]/",
        "http://[64:ff9b:1::127.0.0.1]/",
        "https://docs.cloud.google.com /foo",
        "https://docs.cloud.google.com/foo\u2028bar",
        "https://docs.cloud.google.com/foo\u2029bar",
        "http://[fe80::1%25eth0]/",
        "http://[2001:db8::1%eth0]/",
        "http://0177.0.0.1/",
        "http://2130706433/",
        "http://127.1/",
    ]
    for bad in tricky_urls:
        with pytest.raises(ValueError, match="."):
            ext.validate_public_http_url(bad, resolve_dns=False)
        with pytest.raises(ValueError, match="."):
            reg._validate_public_http_url_fallback(bad, resolve_dns=False)

    # DNS AAAA returning deprecated RFC 4291 IPv4-compatible IPv6 ::127.0.0.1 rejected
    _mock_public_dns(monkeypatch, "::127.0.0.1")
    with pytest.raises(ValueError, match="."):
        ext.validate_public_http_url("https://compat.example.com/", resolve_dns=True)
    with pytest.raises(ValueError, match="."):
        reg._validate_public_http_url_fallback("https://compat.example.com/", resolve_dns=True)

    # Genuine public global IPv6 literal passes both primary and fallback validators
    assert ext.validate_public_http_url("https://[2606:4700:4700::1111]/", resolve_dns=False) == (
        "https://[2606:4700:4700::1111]/"
    )
    assert reg._validate_public_http_url_fallback("https://[2606:4700:4700::1111]/", resolve_dns=False) == (
        "https://[2606:4700:4700::1111]/"
    )


def test_check_drift_extractor_failure_triggers_partial_crawl_not_mass_drop(tmp_path: Path) -> None:
    reg = _reg()
    baseline = [f"https://docs.example.com/fail/p{i}" for i in range(30)]
    repo = _setup_fake_repo(
        tmp_path,
        suites=[
            _make_suite(
                "fail-exit1",
                manifest_path="docs/url-manifests/fail1.json",
                partitions=[_make_partition("P1", UUID_1, baseline_url_count=30)],
            ),
            _make_suite(
                "fail-timeout124",
                manifest_path="docs/url-manifests/fail124.json",
                partitions=[_make_partition("P1", UUID_2, baseline_url_count=30)],
            ),
        ],
        manifests={
            "docs/url-manifests/fail1.json": _make_manifest(baseline),
            "docs/url-manifests/fail124.json": _make_manifest(baseline),
        },
    )

    probes_called: list[str] = []

    def _probe(url: str) -> tuple[int, str | None]:
        probes_called.append(url)
        return (404, None)

    t0 = datetime(2026, 12, 9, 16, 0, 0, tzinfo=timezone.utc)
    assert (
        _invoke_check_drift(
            reg,
            ["--suite", "fail-exit1"],
            repo_root=repo,
            crawl_fn=lambda t, s, d: {"urls": [], "returncode": 1, "stderr": "extractor error"},
            probe_fn=_probe,
            now_fn=lambda: t0,
        )
        == 0
    )
    assert probes_called == []
    _, rep1 = _latest_report_json(repo, scope="fail-exit1")
    assert rep1["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "partial-crawl-retry"

    t1 = t0 + timedelta(minutes=1)
    assert (
        _invoke_check_drift(
            reg,
            ["--suite", "fail-timeout124"],
            repo_root=repo,
            crawl_fn=lambda t, s, d: {"urls": [], "returncode": 124, "stderr": "timed out", "spider_timed_out": True},
            probe_fn=_probe,
            now_fn=lambda: t1,
        )
        == 0
    )
    assert probes_called == []
    _, rep124 = _latest_report_json(repo, scope="fail-timeout124")
    assert rep124["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "partial-crawl-retry"


def test_check_drift_multi_partition_same_run_merge_suite_ids(tmp_path: Path) -> None:
    reg = _reg()

    ms_p1_base = [f"https://docs.cloud.google.com/managed-spark/docs/guide-{i}" for i in range(10)]
    ms_p2_base = [f"https://docs.cloud.google.com/managed-spark/docs/reference/rest/v1/op-{i}" for i in range(10)]
    lh_own = [f"https://docs.cloud.google.com/lakehouse/docs/page-{i}" for i in range(10)]
    lh_base = [*ms_p1_base, *lh_own]

    new_p1_url = "https://docs.cloud.google.com/managed-spark/docs/new-guide"
    new_p2_url = "https://docs.cloud.google.com/managed-spark/docs/reference/rest/v1/new-op"

    suites = [
        _make_suite(
            "managed-spark",
            name="Managed Spark",
            manifest_path="docs/url-manifests/managed-spark.json",
            partition_routing="semantic_classifier",
            crawl_targets=[
                {"url": "https://docs.cloud.google.com/managed-spark/docs/", "path_prefix": "/managed-spark/docs/"}
            ],
            partitions=[
                _make_partition("P1", UUID_1, baseline_url_count=len(ms_p1_base)),
                _make_partition("P2", UUID_2, baseline_url_count=len(ms_p2_base)),
            ],
        ),
        _make_suite(
            "spark-lakehouse",
            name="Spark Lakehouse",
            crawl_profile="composite",
            manifest_path="docs/url-manifests/spark-lakehouse.json",
            baseline_source="top_level_urls",
            merge_suite_ids=["managed-spark:P1"],
            crawl_targets=[
                {"url": "https://docs.cloud.google.com/lakehouse/docs/", "path_prefix": "/lakehouse/docs/"}
            ],
            partitions=[_make_partition("P1", UUID_3, baseline_url_count=len(lh_base))],
        ),
    ]
    repo = _setup_fake_repo(
        tmp_path,
        suites=suites,
        manifests={
            "docs/url-manifests/managed-spark.json": _make_manifest(
                [*ms_p1_base, *ms_p2_base],
                partitions=[
                    {"partition_id": "P1", "partition_index": 1, "url_count": len(ms_p1_base), "urls": ms_p1_base},
                    {"partition_id": "P2", "partition_index": 2, "url_count": len(ms_p2_base), "urls": ms_p2_base},
                ],
            ),
            "docs/url-manifests/spark-lakehouse.json": _make_manifest(lh_base),
        },
    )

    crawl_counts: dict[str, int] = {}

    def _crawl(target: dict[str, Any], suite: dict[str, Any], tmp_dir: Path) -> dict[str, Any]:
        del target, tmp_dir
        sid = suite["suite_id"]
        crawl_counts[sid] = crawl_counts.get(sid, 0) + 1
        if sid == "managed-spark":
            return {"urls": [*ms_p1_base, *ms_p2_base, new_p1_url, new_p2_url]}
        return {"urls": list(lh_own)}

    rc = _invoke_check_drift(
        reg,
        ["--suite", "managed-spark", "--suite", "spark-lakehouse"],
        repo_root=repo,
        crawl_fn=_crawl,
        probe_fn=lambda u: (200, None),
        now_fn=lambda: datetime(2026, 12, 9, 17, 0, 0, tzinfo=timezone.utc),
    )
    assert rc == 0
    assert crawl_counts == {"managed-spark": 1, "spark-lakehouse": 1}
    _, rep = _latest_report_json(repo)
    lh_rep = next(s for s in rep["suites_checked"] if s["suite_id"] == "spark-lakehouse")
    assert new_p1_url in lh_rep["net_new"]
    assert new_p2_url not in lh_rep["net_new"]


def test_gate2_security_validation_sanitization_merge_depth_and_cli_exit_regressions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ext = _ext()
    reg = _reg()

    # 1. Discovery-less hub_only=True rejected; paired with use_sitemap=True accepted
    errs_hub = reg.validate_crawl_target(
        {"url": "https://docs.example.com/a/", "hub_only": True},
        repo_root=tmp_path,
    )
    assert errs_hub
    errs_hub_ok = reg.validate_crawl_target(
        {"url": "https://docs.example.com/a/", "hub_only": True, "use_sitemap": True},
        repo_root=tmp_path,
    )
    assert errs_hub_ok == []

    # 2. NaN / Inf rejected on wait
    for bad_wait in (float("nan"), float("inf"), float("-inf")):
        errs_wait = reg.validate_crawl_target(
            {"url": "https://docs.example.com/a/", "wait": bad_wait},
            repo_root=tmp_path,
        )
        assert errs_wait

    # 3. partitions[*].title with control chars or > 300 chars rejected (DG-2)
    base_manifest = {"docs/url-manifests/alpha-docs-urls.json": _make_manifest(["https://docs.example.com/alpha-docs/a"])}
    for idx, bad_title in enumerate(("Bad\u202eTitle", "Bad\nTitle", "T" * 301)):
        repo_t = _setup_fake_repo(
            tmp_path / f"bad_title_{idx}",
            suites=[_make_suite("alpha-docs", partitions=[_make_partition("P1", UUID_1, title=bad_title)])],
            manifests=base_manifest,
        )
        assert reg.main(["validate"], repo_root=repo_t) != 0

    # 4. Bare trailing # rejected on validate_gchat_webhook_url
    with pytest.raises(ValueError):
        reg.validate_gchat_webhook_url(SYNTH_GCHAT_WEBHOOK + "#", resolve_dns=False)

    # 5. sanitize_url_for_report strips Zl/Zp and whitespace
    cleaned_url = reg.sanitize_url_for_report("https://docs.example.com/a b\u2028c\u2029d\t\r\ne")
    for ch in (" ", "\t", "\r", "\n", "\u2028", "\u2029"):
        assert ch not in cleaned_url

    # 6. run_notify strips bidi/Cc/Cf/Zl/Zp from .notify.txt body (DG-2)
    repo_n = _setup_fake_repo(
        tmp_path / "notify_clean",
        suites=[_make_suite("alpha-docs")],
        manifests=base_manifest,
    )
    plans_dir = repo_n / "docs" / "url-manifests" / "refresh-plans"
    dirty_notify = plans_dir / "2026-12-09-180000-alpha.notify.txt"
    dirty_notify.write_text("Line1\u202ebidi\x07bell\u2028sep1\u2029sep2\nLine2\n", encoding="utf-8")
    capsys.readouterr()
    assert reg.main(["notify", "--report", str(dirty_notify), "--channel", "stdout-digest"], repo_root=repo_n) == 0
    notify_out = capsys.readouterr().out
    for ch in ("\u202e", "\x07", "\u2028", "\u2029"):
        assert ch not in notify_out

    # 7. harvest_github_repo_urls skips rel_path with control/whitespace chars or > 2048-char blob URL (DG-3)
    tree_file = tmp_path / "dirty_tree.json"
    tree_file.write_text(
        json.dumps(
            {
                "default_branch": "main",
                "truncated": False,
                "tree": [
                    {"path": "README.md", "type": "blob", "size": 100},
                    {"path": "docs/has space.md", "type": "blob", "size": 100},
                    {"path": "docs/bad\nname.md", "type": "blob", "size": 100},
                    {"path": "docs/bad\u202efile.md", "type": "blob", "size": 100},
                    {"path": "docs/" + ("a" * 2040) + ".md", "type": "blob", "size": 100},
                ],
            }
        ),
        encoding="utf-8",
    )
    gh_urls, _ = ext.harvest_github_repo_urls("org/demo", tree_file=str(tree_file))
    assert gh_urls == [
        "https://github.com/org/demo",
        "https://github.com/org/demo/blob/main/README.md",
    ]

    # 8. _resolve_merge_urls succeeds on 5-edge chain and raises ValueError on 6-edge chain
    uuids = [UUID_1, UUID_2, UUID_3, UUID_4, UUID_5, UUID_6, UUID_7]
    chain_suites: list[dict[str, Any]] = []
    chain_manifests: dict[str, dict[str, Any]] = {}
    for i in range(7):
        sid = f"m{i}"
        mrel = f"docs/url-manifests/{sid}.json"
        chain_manifests[mrel] = _make_manifest([f"https://docs.example.com/{sid}/p"])
        chain_suites.append(
            _make_suite(
                sid,
                manifest_path=mrel,
                merge_suite_ids=[f"m{i + 1}"] if i < 6 else [],
                partitions=[_make_partition("P1", uuids[i])],
            )
        )
    repo_chain = _setup_fake_repo(tmp_path / "merge_chain", suites=chain_suites, manifests=chain_manifests)
    by_id = {s["suite_id"]: s for s in chain_suites}
    # 5-edge chain: m1 -> m2 -> m3 -> m4 -> m5 -> m6 (5 edges) succeeds
    resolved_5 = reg._resolve_merge_urls(
        by_id["m1"],
        suites_by_id=by_id,
        same_run_discovered={},
        repo_root=repo_chain,
    )
    assert "https://docs.example.com/m6/p" in resolved_5
    # 6-edge chain: m0 -> m1 -> m2 -> m3 -> m4 -> m5 -> m6 (6 edges) raises ValueError
    with pytest.raises(ValueError):
        reg._resolve_merge_urls(
            by_id["m0"],
            suites_by_id=by_id,
            same_run_discovered={},
            repo_root=repo_chain,
        )

    # 9. Clean non-zero exit codes (no uncaught exceptions) on bad --registry and non-object JSON notify
    assert reg.main(["lookup", "--registry", "/etc/passwd"], repo_root=repo_n) != 0
    assert reg.main(["audit-live", "--registry", "/etc/passwd"], repo_root=repo_n) != 0
    assert reg.main(["set-skip", "--suite", "alpha-docs", "--enable", "--registry", "/etc/passwd"], repo_root=repo_n) != 0
    assert reg.main(["sync-baseline", "--render-catalog", "--registry", "/etc/passwd"], repo_root=repo_n) != 0

    arr_json = plans_dir / "2026-12-09-180001-array.json"
    arr_json.write_text("[1, 2, 3]\n", encoding="utf-8")
    assert reg.main(["notify", "--report", str(arr_json), "--channel", "stdout-digest"], repo_root=repo_n) != 0

    # 10. check-drift --dry-run with invalid crawl_target returns exit 2 cleanly with ERROR: on stderr
    repo_bad_dry = _setup_fake_repo(
        tmp_path / "bad_dry",
        suites=[
            _make_suite(
                "bad-target",
                manifest_path="docs/url-manifests/bad.json",
                crawl_targets=[{"url": "http://127.0.0.1/admin", "path_prefix": "/"}],
            )
        ],
        manifests={"docs/url-manifests/bad.json": _make_manifest(["https://docs.example.com/bad/a"])},
    )
    bad_reg_path = repo_bad_dry / "docs" / "url-manifests" / "notebooklm-registry.json"
    capsys.readouterr()
    rc_bad_dry = reg.main(
        ["check-drift", "--suite", "bad-target", "--dry-run", "--registry", str(bad_reg_path)],
        repo_root=repo_bad_dry,
    )
    assert rc_bad_dry == 2
    assert "ERROR:" in capsys.readouterr().err


def test_verify_live_rules_parity_and_audit_live(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    reg = _reg()

    # 1. --verify-live with explicit --suite overrides occupancy via live_sources_fn
    urls = [f"https://docs.example.com/live/p{i}" for i in range(10)]
    repo = _setup_fake_repo(
        tmp_path / "verify_live",
        suites=[
            _make_suite(
                "live-suite",
                manifest_path="docs/url-manifests/live.json",
                partitions=[_make_partition("P1", UUID_1, max_sources=500, baseline_url_count=10)],
            )
        ],
        manifests={"docs/url-manifests/live.json": _make_manifest(urls)},
    )
    rc_live = _invoke_check_drift(
        reg,
        ["--suite", "live-suite", "--verify-live"],
        repo_root=repo,
        crawl_fn=lambda t, s, d: {"urls": [*urls, "https://docs.example.com/live/new-one"]},
        probe_fn=lambda u: (200, None),
        live_sources_fn=lambda nid: {"ready_count": 500, "urls": list(urls)},
        now_fn=lambda: datetime(2026, 12, 9, 19, 0, 0, tzinfo=timezone.utc),
    )
    assert rc_live == 0
    _, rep_live = _latest_report_json(repo, scope="live-suite")
    assert rep_live["suites_checked"][0]["delta_summary"]["notebooklm_decision"] == "create-overflow-or-rebalance"

    # 2. validate --check-rules-parity: pre-M4 split rules vs post-M4 slim rule
    repo_pre = _setup_fake_repo(
        tmp_path / "parity_pre",
        suites=[
            _make_suite(
                "s1",
                manifest_path="docs/url-manifests/s1.json",
                partitions=[
                    _make_partition("P1", UUID_1, description="Partition 1 desc"),
                    _make_partition("P2", UUID_2, description="Partition 2 desc"),
                ],
            )
        ],
        manifests={"docs/url-manifests/s1.json": _make_manifest(["https://docs.example.com/s1/a"])},
    )
    rules_pre = repo_pre / ".gemini" / "rules"
    rules_pre.mkdir(parents=True)
    (rules_pre / "02-grounding-and-notebooklm.md").write_text(
        f"| P1 | Title 1 | `{UUID_1}` | 10 | Inline source ref {UUID_8} ignored |\n",
        encoding="utf-8",
    )
    (rules_pre / "02b-extra-notebooklm.md").write_text(
        f"| P2 | Title 2 | `{UUID_2}` | 10 | Guides |\n",
        encoding="utf-8",
    )
    assert reg.main(["validate", "--check-rules-parity"], repo_root=repo_pre) == 0

    # Adding an unmapped table-cell UUID in 02b fails pre-M4 parity
    (rules_pre / "02b-extra-notebooklm.md").write_text(
        f"| P2 | Title 2 | `{UUID_2}` | 10 | Guides |\n| P3 | Missing | `{UUID_3}` | 5 | Missing |\n",
        encoding="utf-8",
    )
    assert reg.main(["validate", "--check-rules-parity"], repo_root=repo_pre) != 0

    # Post-M4 slim rule (02b deleted) checked against monkeypatched synthetic governance UUIDs
    (rules_pre / "02b-extra-notebooklm.md").unlink()
    monkeypatch.setattr(reg, "REQUIRED_POST_M4_GOVERNANCE_UUIDS", (UUID_1, UUID_2))
    (rules_pre / "02-grounding-and-notebooklm.md").write_text(
        f"Slim rule mentioning {UUID_1} and {UUID_2}.\n",
        encoding="utf-8",
    )
    assert reg.main(["validate", "--check-rules-parity"], repo_root=repo_pre) == 0

    (rules_pre / "02-grounding-and-notebooklm.md").write_text(
        f"Slim rule missing second UUID ({UUID_1} only).\n",
        encoding="utf-8",
    )
    assert reg.main(["validate", "--check-rules-parity"], repo_root=repo_pre) != 0

    # 3. run_audit_live via mocked notebooklm subprocess (read-only and --write-unmanaged)
    repo_audit = _setup_fake_repo(
        tmp_path / "audit_live",
        suites=[
            _make_suite(
                "s1",
                manifest_path="docs/url-manifests/s1.json",
                partitions=[
                    _make_partition("P1", UUID_1),
                    _make_partition("P2", UUID_2),
                ],
            )
        ],
        manifests={"docs/url-manifests/s1.json": _make_manifest(["https://docs.example.com/s1/a"])},
    )

    def _fake_subprocess_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        del kwargs
        if "auth" in cmd:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"status": "ok", "checks": {"token_fetch": True}}), stderr=""
            )
        if "list" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps(
                    {
                        "notebooks": [
                            {"id": UUID_1, "title": "Tracked P1", "source_count": 5},
                            {"id": UUID_UNMANAGED, "title": "Scratchpad", "source_count": 3},
                        ]
                    }
                ),
                stderr="",
            )
        raise AssertionError(f"Unexpected subprocess command: {cmd}")

    monkeypatch.setattr(reg.shutil, "which", lambda name: "/usr/bin/notebooklm" if name == "notebooklm" else None)
    monkeypatch.setattr(subprocess, "run", _fake_subprocess_run)
    capsys.readouterr()
    assert reg.main(["audit-live"], repo_root=repo_audit) == 0
    audit_out = capsys.readouterr().out
    assert UUID_UNMANAGED in audit_out
    assert UUID_2 in audit_out  # missing tracked UUID reported
    reg_after_ro = json.loads(
        (repo_audit / "docs" / "url-manifests" / "notebooklm-registry.json").read_text(encoding="utf-8")
    )
    assert reg_after_ro["unmanaged_notebooks"] == []

    # With --write-unmanaged, appends UUID_UNMANAGED with blank description
    assert reg.main(["audit-live", "--write-unmanaged"], repo_root=repo_audit) == 0
    reg_after_wr = json.loads(
        (repo_audit / "docs" / "url-manifests" / "notebooklm-registry.json").read_text(encoding="utf-8")
    )
    assert len(reg_after_wr["unmanaged_notebooks"]) == 1
    assert reg_after_wr["unmanaged_notebooks"][0]["notebook_id"] == UUID_UNMANAGED
    assert reg_after_wr["unmanaged_notebooks"][0]["description"] == ""

    # Unhealthy auth returns non-zero cleanly
    def _unhealthy_auth(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        del kwargs
        return subprocess.CompletedProcess(
            cmd, 0, stdout=json.dumps({"status": "expired", "checks": {"token_fetch": False}}), stderr=""
        )

    monkeypatch.setattr(subprocess, "run", _unhealthy_auth)
    assert reg.main(["audit-live"], repo_root=repo_audit) != 0


def test_trailing_slash_baseline_alignment_prevents_false_drift(tmp_path: Path) -> None:
    """Exact trailing-slash counterparts align to baseline_set without false drift."""
    reg = _reg()
    baseline = [
        "https://docs.example.com/portal",
        "https://docs.example.com/portal/guide/",
        "https://docs.example.com/portal/ref",
    ]
    repo = _setup_fake_repo(
        tmp_path / "slash_align",
        suites=[_make_suite("slash-suite", manifest_path="docs/url-manifests/slash-suite-urls.json")],
        manifests={"docs/url-manifests/slash-suite-urls.json": _make_manifest(baseline)},
    )
    # Crawled URLs flip trailing slashes on root and guide, keep ref unchanged
    discovered = [
        "https://docs.example.com/portal/",
        "https://docs.example.com/portal/guide",
        "https://docs.example.com/portal/ref",
    ]
    rc = _invoke_check_drift(
        reg,
        ["--suite", "slash-suite"],
        repo_root=repo,
        crawl_fn=lambda t, s, d: {"urls": discovered},
        probe_fn=lambda u: (200, None),
        now_fn=lambda: datetime(2026, 12, 10, 4, 0, 0, tzinfo=timezone.utc),
    )
    assert rc == 0
    reports = sorted((repo / "docs" / "url-manifests" / "refresh-plans").glob("2026-*.json"))
    assert len(reports) == 1
    rep = json.loads(reports[0].read_text(encoding="utf-8"))
    srep = rep["suites_checked"][0]
    assert srep["delta_summary"]["notebooklm_decision"] == "no-change"
    assert srep["net_new"] == []
    assert srep["still_live_unlinked"] == []
    assert srep["baseline_recall"] == 1.0


def test_local_registry_validation_and_zero_skill_bytecode() -> None:
    reg_path = REPO_ROOT / "docs" / "url-manifests" / "notebooklm-registry.json"
    if not reg_path.is_file():
        pytest.skip(f"Local git-ignored NotebookLM registry not present in clone: {reg_path}")

    reg = _reg()
    assert reg.main(["validate"], repo_root=REPO_ROOT) == 0

    skill_dir = resolve_harness_path("skills", "wget-url-extractor", skip_if_missing=True)
    pyc_or_cache = [
        p for p in skill_dir.rglob("*") if p.name == "__pycache__" or p.suffix == ".pyc"
    ]
    assert pyc_or_cache == []


load_tests = make_unittest_loader(__file__)
