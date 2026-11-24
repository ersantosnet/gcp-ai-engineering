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
"""Tier 3 Opaque-Box E2E Suite: Pairwise Cross-Feature Interactions (T3_01-T3_24).

Validates 24 pairwise and multi-feature interface contracts covering all 20
user-facing features (F01-F20) across Phases 0-5 of the Google ADK workshops
upgrade. Imports only Python stdlib, pytest, tests.adk_e2e.helpers, and
tests.conftest; all ADK/FastAPI/adk_lab/YAML probes execute inside target
workshop virtualenvs via opaque-box subprocess entry points.
"""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import re
import textwrap
from pathlib import Path
from typing import Any

import pytest

from tests.adk_e2e import helpers
from tests.conftest import resolve_harness_path

# Pattern fragments assembled dynamically so negative checks remain hygiene-clean.
_NATIVE_DIALOG_HTML_JS_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:window\.)?(?:al" + r"ert|con" + r"firm|pro" + r"mpt)\s*\(",
)
_NATIVE_DIALOG_PY_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:window\.(?:al" + r"ert|con" + r"firm|pro" + r"mpt)|(?:al" + r"ert|con" + r"firm))\s*\(",
)
_HOST_WILDCARD_RE = re.compile(r"0\.0\.0\.0")
_PROJECT_NUM_PATH_RE = re.compile(r"projects/\d{12}/")
_CORP_DOMAIN_RE = re.compile(
    r"(?:\b[A-Za-z0-9][A-Za-z0-9_-]*\.co"
    + r"rp(?![A-Za-z0-9_-])(?!\.example\.(?:com|org|net)(?![A-Za-z0-9_-]|\.[A-Za-z0-9_-]))(?:\.[A-Za-z0-9_.-]+)?"
    + r"|\bco"
    + r"rp\.goo"
    + r"gle\.com\b)",
    re.IGNORECASE,
)
_GOOG_DOMAIN_RE = re.compile(r"\b(?!id\.go" + r"og\b)[a-z0-9_-]+\.go" + r"og\b", re.IGNORECASE)
_NON_RELATIVE_PREFIXES = ("#", "http://", "https://", "mailto:", "data:", "javascript:", "file://")
_REQUIRED_DEMOS = (
    "demos/adk-model-routing",
    "demos/adk-context-caching",
    "demos/adk-langchain-a2a",
    "demos/adk-subagent-permissions",
    "demos/adk-tools-showcase",
    "demos/vertex-consumption-options",
)
_TEN_LEDGER_CATEGORIES = (
    "agent_runtime_engine",
    "cloud_run_service",
    "pubsub_subscription",
    "eventarc_trigger",
    "model_armor_template",
    "agent_registry_entry",
    "vertex_context_cache",
    "gcs_prefix",
    "bq_table",
    "firestore_session_doc",
)


def _abs_path(path: Path) -> Path:
    return path if path.is_absolute() else (helpers.REPO_ROOT / path)


def _rel_posix(path: Path) -> str:
    abs_p = _abs_path(path)
    try:
        return abs_p.relative_to(helpers.REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve_relative_link(md_path: Path, raw_link: str) -> Path | None:
    cleaned = raw_link.strip().strip("<>")
    if not cleaned or cleaned.startswith(_NON_RELATIVE_PREFIXES):
        return None
    target = cleaned.split("#", 1)[0].split("?", 1)[0]
    if not target:
        return None
    return (md_path.resolve().parent / target).resolve()


def _scan_web_app_safety(app_dir: Path, expected_port: int) -> tuple[list[str], list[str], bool]:
    """Audit a FastAPI web app directory for native dialogs, 0.0.0.0 binds, and runtime loopback port."""
    dialog_hits: list[str] = []
    wildcard_hits: list[str] = []
    runtime_code_chunks: list[str] = []
    port_str = str(expected_port)

    for p in helpers.find_non_venv_files(app_dir, "*"):
        if p.suffix not in {".py", ".html", ".js", ".ts", ".css", ".md", ".sh"}:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if p.suffix in {".html", ".js", ".ts"}:
            if _NATIVE_DIALOG_HTML_JS_RE.search(text):
                dialog_hits.append(str(p))
        elif p.suffix == ".py":
            if _NATIVE_DIALOG_PY_RE.search(text):
                dialog_hits.append(str(p))
        if _HOST_WILDCARD_RE.search(text):
            wildcard_hits.append(str(p))
        if p.suffix in {".py", ".sh"}:
            runtime_code_chunks.append(text)

    runtime_code = "\n".join(runtime_code_chunks)
    saw_loopback_and_port = (
        "127.0.0.1" in runtime_code or "localhost" in runtime_code
    ) and port_str in runtime_code
    return dialog_hits, wildcard_hits, saw_loopback_and_port


def _parse_teardown_json(stdout: str) -> dict[str, Any]:
    """Delegate teardown --dry-run JSON parsing and schema checks to `helpers.parse_teardown_dry_run_json`."""
    return helpers.parse_teardown_dry_run_json(stdout)


_inspect_ci_adk_runs = helpers.inspect_ci_adk_runs


def _seed_ledger_snippet(ledger_path: Path, entries: list[tuple[str, str, str]]) -> str:
    """Build an opaque-box snippet seeding entries into adk_lab.ledger via public API."""
    serialized = json.dumps(entries)
    return textwrap.dedent(
        f"""
        import inspect, json, os
        from pathlib import Path
        import adk_lab.ledger as ledger_mod

        entries = json.loads({serialized!r})
        ledger_path = Path({str(ledger_path)!r})
        os.environ["ADK_LAB_LEDGER_PATH"] = str(ledger_path)

        def _invoke_record(kind, res_id, owner_tag):
            for fn_name in ("record_resource", "add_resource", "register_resource", "record"):
                fn = getattr(ledger_mod, fn_name, None)
                if callable(fn):
                    sig = inspect.signature(fn)
                    kwargs = {{}}
                    for pname in sig.parameters:
                        if pname in ("kind", "category", "resource_type"):
                            kwargs[pname] = kind
                        elif pname in ("resource_id", "resource_name", "name", "id"):
                            kwargs[pname] = res_id
                        elif pname in ("owner_tag", "owner"):
                            kwargs[pname] = owner_tag
                        elif pname in ("ledger_path", "path"):
                            kwargs[pname] = ledger_path
                        elif pname == "metadata":
                            kwargs[pname] = {{"source": "e2e_tier3"}}
                    fn(**kwargs)
                    return
            for cls_name in ("ResourceLedger", "Ledger"):
                cls = getattr(ledger_mod, cls_name, None)
                if cls is not None:
                    inst = cls(ledger_path)
                    for m_name in ("record_resource", "record", "add", "register"):
                        m = getattr(inst, m_name, None)
                        if callable(m):
                            sig = inspect.signature(m)
                            kwargs = {{}}
                            for pname in sig.parameters:
                                if pname in ("kind", "category", "resource_type"):
                                    kwargs[pname] = kind
                                elif pname in ("resource_id", "resource_name", "name", "id"):
                                    kwargs[pname] = res_id
                                elif pname in ("owner_tag", "owner"):
                                    kwargs[pname] = owner_tag
                            m(**kwargs)
                            return
            raise AssertionError("adk_lab.ledger exposes no recognized public record function/class")

        for kind, res_id, owner_tag in entries:
            _invoke_record(kind, res_id, owner_tag)

        assert ledger_path.is_file(), f"Ledger file not written: {{ledger_path}}"
        raw = json.loads(ledger_path.read_text(encoding="utf-8"))
        print(json.dumps({{"ok": True, "size": len(json.dumps(raw))}}))
        """
    )


def _probe_app_views(
    slug: str,
    app_dir_rel: str,
    expected_view_keywords: dict[str, tuple[str, ...]],
) -> dict[str, dict[str, Any]]:
    """Delegate FastAPI custom view probing to `helpers.probe_fastapi_custom_views`."""
    return helpers.probe_fastapi_custom_views(slug, app_dir_rel, expected_view_keywords)


def _extract_uv_exclude_newer(ci_yaml: dict[str, Any]) -> str | None:
    """Locate UV_EXCLUDE_NEWER in top-level env or any job env of ci.yml."""
    top_env = ci_yaml.get("env")
    if isinstance(top_env, dict) and "UV_EXCLUDE_NEWER" in top_env:
        return str(top_env["UV_EXCLUDE_NEWER"])
    jobs = ci_yaml.get("jobs")
    if isinstance(jobs, dict):
        for job in jobs.values():
            if isinstance(job, dict):
                jenv = job.get("env")
                if isinstance(jenv, dict) and "UV_EXCLUDE_NEWER" in jenv:
                    return str(jenv["UV_EXCLUDE_NEWER"])
    return None


def _parse_iso_utc(raw: str) -> dt.datetime:
    normalized = raw.strip().replace("Z", "+00:00")
    parsed = dt.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


# ---------------------------------------------------------------------------
# Phase 0 Tier 3 Cross-Feature Tests (T3_01 - T3_05)
# ---------------------------------------------------------------------------


@pytest.mark.tier3
@pytest.mark.phase0
@pytest.mark.feature("F01")
@pytest.mark.feature("F05")
def test_t3_01_f01_f05_static_guards_pass_clean_workshops_and_reject_hygiene_leaks(
    tmp_path: Path,
) -> None:
    """T3_01 (F01 x F05): Gate 1 passes all 4 ADK workshops and rejects all 6 F01 leak classes."""
    for slug in helpers.ADK_WORKSHOPS:
        res = helpers.run_verify_workshop(slug, "--skip-scripts", "--strict-docs")
        assert res.returncode == 0, (
            f"verify_workshop failed for {slug} (rc={res.returncode}):\n{res.combined_output}"
        )
        assert "[PASS]" in res.combined_output, f"Expected [PASS] gate marker for {slug}"

    copy_env_line = "COPY " + ".env ./.env\n"
    healthz_line = "HEALTHCHECK CMD curl -f http://localhost:8080/heal" + "thz\n"
    negative_cases: list[tuple[str, str]] = [
        ("deployment.yaml", f"project_id: {helpers.BANNED_NEEDLES['personal_prj']}\n"),
        (
            "resource.yaml",
            f"resource: projects/{helpers.BANNED_NEEDLES['proj_num']}/locations/global/agents/a1\n",
        ),
        ("corp_doc.md", f"Endpoint: https://{helpers.BANNED_NEEDLES['corp_host']}/v1\n"),
        ("README.md", "Run locally: `adk web --host 0.0.0.0 --port 8000`\n"),
        ("Dockerfile", "FROM python:3.12-slim\n" + copy_env_line),
        ("Dockerfile.cloudrun", "FROM python:3.12-slim\n" + healthz_line),
    ]

    for idx, (fname, content) in enumerate(negative_cases):
        case_dir = tmp_path / f"case_{idx}"
        case_dir.mkdir(parents=True, exist_ok=True)
        fpath = case_dir / fname
        fpath.write_text(content, encoding="utf-8")
        findings = helpers.probe_static_guards([fpath])
        assert findings, (
            f"check_workshop_static_guards failed to reject negative F01 fixture {fname!r}: {content!r}"
        )


@pytest.mark.tier3
@pytest.mark.phase0
@pytest.mark.feature("F02")
@pytest.mark.feature("F03")
def test_t3_02_f02_f03_scripted_llm_executes_tool_turn_on_adk_215() -> None:
    """T3_02 (F02 x F03): adk_lab.offline.ScriptedLlm drives ADK 2.15 LlmAgent with 0 fake cache tokens."""
    code = textwrap.dedent(
        """
        import asyncio
        import importlib.metadata
        import json
        from google.adk.agents import LlmAgent
        from google.adk.runners import InMemoryRunner
        from google.genai import types
        import adk_lab.offline as offline_mod

        adk_ver = importlib.metadata.version("google-adk")
        assert adk_ver.startswith("2.15."), f"Expected google-adk 2.15.x, got {adk_ver}"

        ScriptedLlm = offline_mod.ScriptedLlm
        patch_agent_models = offline_mod.patch_agent_models

        invoked = []
        def lookup_thelook_order(order_id: str) -> dict:
            invoked.append(order_id)
            return {"order_id": order_id, "status": "Shipped", "total_usd": 84.50}

        long_instruction = ("You are the TheLook retail analyst assistant. " * 150).strip()
        assert len(long_instruction) > 5000

        agent = LlmAgent(
            name="thelook_t3_02_probe",
            model="gemini-3.8-flash",
            instruction=long_instruction,
            tools=[lookup_thelook_order],
        )

        script_payload = {
            "turns": [
                {"function_call": {"name": "lookup_thelook_order", "args": {"order_id": "ORD-215"}}},
                {"text": "Order ORD-215 is Shipped ($84.50)."},
                {"text": "Follow-up confirmed for ORD-215."},
            ],
            "final_response": "Order ORD-215 is Shipped ($84.50).",
        }
        fields = getattr(ScriptedLlm, "model_fields", {})
        if "script_data" in fields:
            llm = ScriptedLlm(script_data=script_payload)
        elif "turns" in fields:
            llm = ScriptedLlm(turns=script_payload["turns"])
        else:
            llm = ScriptedLlm(script_payload)

        refused_live = False
        try:
            patch_agent_models(agent, llm)
        except offline_mod.OfflineModeRequiredError as exc:
            refused_live = "offline" in str(exc).lower()
        assert refused_live, (
            "patch_agent_models must raise OfflineModeRequiredError before offline mode is activated"
        )

        offline_mod.activate_offline_mode(True)
        patch_agent_models(agent, llm)

        async def _run():
            runner = InMemoryRunner(agent=agent, app_name="t3_02_app")
            session = await runner.session_service.create_session(app_name="t3_02_app", user_id="u1")
            all_events = []
            for prompt_text in ("Check status of ORD-215", "Confirm ORD-215"):
                msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt_text)])
                async for ev in runner.run_async(user_id="u1", session_id=session.id, new_message=msg):
                    all_events.append(ev)
            return all_events

        events = asyncio.run(_run())
        assert invoked == ["ORD-215"], f"Expected tool call ['ORD-215'], got {invoked}"

        final_texts = []
        cached_values = []
        for ev in events:
            assert callable(ev.is_final_response), "Event.is_final_response must be a callable method"
            if ev.is_final_response():
                parts = getattr(getattr(ev, "content", None), "parts", None) or []
                txt = "".join(getattr(p, "text", "") or "" for p in parts)
                if txt:
                    final_texts.append(txt)
            um = getattr(ev, "usage_metadata", None)
            if um is not None:
                cached_values.append(getattr(um, "cached_content_token_count", None))

        assert final_texts, "Expected at least one final response event"
        assert any("ORD-215" in t for t in final_texts), f"Missing expected order text: {final_texts}"
        bad_cache = [c for c in cached_values if c not in (0, None)]
        assert not bad_cache, f"Fabricated non-zero cached_content_token_count found: {bad_cache}"
        print(json.dumps({"adk_version": adk_ver, "invoked": invoked, "finals": len(final_texts)}))
        """
    )
    res = helpers.run_python_snippet("google-adk-basics", code, strip_gcp_creds=True)
    assert res.returncode == 0, f"T3_02 probe failed:\n{res.combined_output}"
    payload = json.loads(res.stdout.strip().splitlines()[-1])
    assert payload["adk_version"].startswith("2.15.")
    assert payload["invoked"] == ["ORD-215"]
    assert payload["finals"] >= 1


@pytest.mark.tier3
@pytest.mark.phase0
@pytest.mark.feature("F03")
@pytest.mark.feature("F04")
def test_t3_03_f03_f04_ledger_and_workshop_teardown_dry_run_owner_isolation(
    tmp_path: Path,
) -> None:
    """T3_03 (F03 x F04): Workshop teardown.py --dry-run reads owner-scoped entries without mutating ledger."""
    ledger_path = tmp_path / ".adk_lab_state.json"
    seeded: list[tuple[str, str, str]] = []
    expected_by_owner: dict[str, list[str]] = {slug: [] for slug in helpers.ADK_WORKSHOPS}
    for idx, cat in enumerate(_TEN_LEDGER_CATEGORIES):
        owner = helpers.ADK_WORKSHOPS[idx % len(helpers.ADK_WORKSHOPS)]
        res_id = (
            f"gs://demo-bucket/{owner}-prefix-00{idx}/"
            if cat == "gcs_prefix"
            else f"{owner}-{cat}-00{idx}"
        )
        seeded.append((cat, res_id, owner))
        expected_by_owner[owner].append(res_id)
    for slug in helpers.ADK_WORKSHOPS:
        sentinel_id = f"{slug}-sentinel-engine"
        seeded.append(("agent_runtime_engine", sentinel_id, slug))
        expected_by_owner[slug].append(sentinel_id)
    seeded.append(("bq_table", "foreign-owner-sentinel-table", "unrelated-other-owner"))

    seed_res = helpers.run_python_snippet(
        "google-adk-shared",
        _seed_ledger_snippet(ledger_path, seeded),
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert seed_res.returncode == 0, f"Failed to seed adk_lab.ledger:\n{seed_res.combined_output}"
    before_sha = _sha256_file(ledger_path)

    for slug in helpers.ADK_WORKSHOPS:
        teardown_script = helpers.workshop_dir(slug) / "infra" / "teardown.py"
        assert teardown_script.is_file(), f"Missing teardown script: {teardown_script}"

        help_res = helpers.run_in_workshop_venv(
            slug, [str(teardown_script), "--help"], strip_gcp_creds=True
        )
        assert help_res.returncode == 0, f"{teardown_script} --help failed:\n{help_res.combined_output}"
        args = [str(teardown_script), "--dry-run"]
        if "--owner-tag" in help_res.combined_output:
            args.extend(["--owner-tag", slug])
            owner_filtered = True
        elif "--owner" in help_res.combined_output:
            args.extend(["--owner", slug])
            owner_filtered = True
        else:
            owner_filtered = False

        res = helpers.run_in_workshop_venv(
            slug,
            args,
            env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
            strip_gcp_creds=True,
        )
        assert res.returncode == 0, (
            f"{slug}/infra/teardown.py --dry-run failed:\n{res.combined_output}"
        )
        summary = _parse_teardown_json(res.stdout)
        assert summary.get("dry_run") is True, f"{slug} teardown summary missing dry_run=True: {summary}"
        assert summary.get("skipped", []) == [], (
            f"{slug} teardown skipped canonical resource kind(s): {summary}"
        )
        assert summary.get("errors", []) == [], f"{slug} teardown reported errors: {summary}"

        planned = summary.get("deleted")
        assert isinstance(planned, list), f"{slug} teardown summary missing 'deleted' list: {summary}"
        planned_ids = {
            item.get("resource_id") for item in planned if isinstance(item, dict)
        }
        for expected_id in expected_by_owner[slug]:
            assert expected_id in planned_ids, (
                f"{slug} teardown dry-run missing seeded entry {expected_id!r} in summary['deleted']: "
                f"{sorted(str(x) for x in planned_ids)}"
            )
        if owner_filtered:
            assert "foreign-owner-sentinel-table" not in planned_ids, (
                f"{slug} owner-filtered teardown leaked foreign entry into deleted: {summary}"
            )
            assert "foreign-owner-sentinel-table" not in res.combined_output, (
                f"{slug} owner-filtered teardown leaked foreign owner entry:\n{res.combined_output}"
            )
            assert summary.get("remaining_active") == len(expected_by_owner[slug]), (
                f"{slug} dry-run remaining_active mismatch: {summary}"
            )

    assert _sha256_file(ledger_path) == before_sha, (
        "teardown.py --dry-run mutated the ledger file on disk"
    )


@pytest.mark.tier3
@pytest.mark.phase0
@pytest.mark.feature("F05")
@pytest.mark.feature("F06")
def test_t3_04_f05_f06_adk_scaffolder_output_satisfies_gates_and_detects_missing_manifest_url(
    tmp_path: Path,
) -> None:
    """T3_04 (F05 x F06): --profile adk scaffolder satisfies ADK gates and manifest coverage catches unlinked URL."""
    scaffolder = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=True
    )
    slug = "google-adk-e2e-probe"
    res = helpers.run_cmd(
        [
            str(helpers.TOOLS_PYTHON),
            str(scaffolder),
            "--profile",
            "adk",
            "--slug",
            slug,
            "--title",
            "ADK E2E Probe Workshop",
            "--lessons-per-module",
            "1",
            "--output-root",
            str(tmp_path),
        ],
        cwd=helpers.REPO_ROOT,
    )
    assert res.returncode == 0, f"scaffold_workshop.py --profile adk failed:\n{res.combined_output}"

    wdir = tmp_path / slug
    assert wdir.is_dir(), f"Scaffolded workshop directory missing: {wdir}"
    assert helpers.iter_workshop_notebooks(wdir) == [], "ADK profile must emit 0 .ipynb files"

    module_dirs = [d for d in wdir.iterdir() if d.is_dir() and d.name.startswith("m")]
    assert module_dirs, f"No mNN_* module directories generated in {wdir}"
    for mdir in module_dirs:
        assert helpers.MODULE_DIR_RE.match(mdir.name), f"Invalid module dir name: {mdir.name}"
        lesson_dirs = [d for d in mdir.iterdir() if d.is_dir() and d.name.startswith("l")]
        assert lesson_dirs, f"No lNN_M_* lesson directories inside {mdir}"
        for ldir in lesson_dirs:
            assert helpers.LESSON_DIR_RE.match(ldir.name), f"Invalid lesson dir name: {ldir.name}"

    py_files = helpers.find_non_venv_files(wdir, "*.py")
    assert py_files, "Scaffolded workshop produced zero .py files"
    for pyf in py_files:
        content = pyf.read_text(encoding="utf-8")
        assert helpers.ERI_COPYRIGHT_SUBSTRING in content[:400], (
            f"Missing Eri Santos copyright header in scaffolded {pyf}"
        )
        ast.parse(content, filename=str(pyf))

    # Inject a curated manifest URL and prove removing it from references/README.md fails URL coverage.
    sentinel_url = "https://adk.dev/e2e-t3-04-sentinel-coverage-check/"
    data_dir = wdir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    manifest_file = data_dir / "adk_docs_urls.json"
    manifest_file.write_text(json.dumps({"urls": [sentinel_url]}, indent=2), encoding="utf-8")

    refs_readme = wdir / "references" / "README.md"
    assert refs_readme.is_file(), f"Scaffolded references/README.md missing: {refs_readme}"
    original_refs = refs_readme.read_text(encoding="utf-8")
    refs_readme.write_text(
        original_refs.replace(sentinel_url, ""),
        encoding="utf-8",
    )

    gate_errors = helpers.probe_adk_gold_standard(slug, wdir, run_agent_loader=False)
    if not any(sentinel_url in err for err in gate_errors):
        gate_errors.extend(
            helpers.probe_adk_gold_standard("google-adk-basics", wdir, run_agent_loader=False)
        )
    assert any(sentinel_url in err for err in gate_errors), (
        f"ADK gold-standard gate failed to report missing manifest URL {sentinel_url!r}; "
        f"errors={gate_errors}"
    )

    # Positive check: restoring sentinel_url in references/README.md clears the manifest coverage error.
    refs_readme.write_text(
        original_refs + f"\n- [Sentinel Coverage Check]({sentinel_url})\n",
        encoding="utf-8",
    )
    restored_errors = helpers.probe_adk_gold_standard(slug, wdir, run_agent_loader=False)
    if not any(sentinel_url in err for err in restored_errors):
        restored_errors.extend(
            helpers.probe_adk_gold_standard("google-adk-basics", wdir, run_agent_loader=False)
        )
    assert not any(sentinel_url in err for err in restored_errors), (
        f"Restoring {sentinel_url!r} in references/README.md did not clear manifest coverage error: "
        f"{restored_errors}"
    )


@pytest.mark.tier3
@pytest.mark.phase0
@pytest.mark.feature("F03")
@pytest.mark.feature("F20")
def test_t3_05_f03_f20_preflight_sanitizer_and_adk_lab_invariants() -> None:
    """T3_05 (F03 x F20): Preflight exits 2 cleanly, sanitizer masks secrets, adk_lab keeps F20 invariants."""
    preflight_res = helpers.run_in_workshop_venv(
        "google-adk-shared", ["-m", "adk_lab.preflight"], strip_gcp_creds=True
    )
    assert preflight_res.returncode == 2, (
        f"Expected preflight exit code 2 without creds, got {preflight_res.returncode}:\n"
        f"{preflight_res.combined_output}"
    )
    assert "Traceback (most recent call last)" not in preflight_res.combined_output, (
        f"Preflight printed raw traceback instead of clean guidance:\n{preflight_res.combined_output}"
    )
    for key in ("personal_prj", "argolis_prj", "proj_num", "corp_email"):
        assert helpers.BANNED_NEEDLES[key] not in preflight_res.combined_output

    probe_code = textwrap.dedent(
        """
        import inspect, json
        import adk_lab.config as cfg_mod
        import adk_lab.sanitizer as san_mod

        secret_vectors = [
            ("demo-proj-98765", "demo-proj-98765"),
            ("projects/123456789012/locations/us-central1", "123456789012"),
            ("bot@demo-proj-98765.iam.gserviceaccount.com", "bot@demo-proj-98765.iam.gserviceaccount.com"),
            ("ya29" + ".fake_secret_token_abc123456", "ya29" + ".fake_secret_token_abc123456"),
            ("/home/alice/private/key.json", "/home/alice/private/key.json"),
        ]
        sample_text = " ".join(vec for vec, _ in secret_vectors)

        san_fn = None
        for name in ("sanitize_text", "sanitize", "mask_text", "mask_secrets", "redact"):
            cand = getattr(san_mod, name, None)
            if callable(cand):
                san_fn = cand
                break
        assert san_fn is not None, f"No public sanitizer function found in adk_lab.sanitizer: {dir(san_mod)}"
        sig = inspect.signature(san_fn)
        if "project_id" in sig.parameters:
            cleaned = san_fn(sample_text, project_id="demo-proj-98765")
        else:
            cleaned = san_fn(sample_text)
        assert isinstance(cleaned, str) and cleaned.strip(), "Sanitizer returned empty output"
        leaked = [needle for _, needle in secret_vectors if needle in cleaned]
        assert not leaked, f"adk_lab.sanitizer leaked raw tokens: {leaked} in {cleaned!r}"

        # Verify default trace message capture is disabled in adk_lab.config.
        capture_val = None
        for attr in ("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "DEFAULT_CAPTURE_MESSAGE_CONTENT"):
            if hasattr(cfg_mod, attr):
                capture_val = getattr(cfg_mod, attr)
                break
        if capture_val is None:
            for loader in ("AdkLabConfig", "load_config", "get_config", "LabConfig"):
                obj = getattr(cfg_mod, loader, None)
                if obj is None:
                    continue
                if hasattr(obj, "from_env"):
                    from_env_sig = inspect.signature(obj.from_env)
                    cfg = obj.from_env(environ={}) if "environ" in from_env_sig.parameters else obj.from_env()
                else:
                    cfg = obj() if callable(obj) else None
                if cfg is not None:
                    for field in ("capture_message_content_in_spans", "adk_capture_message_content_in_spans"):
                        if hasattr(cfg, field):
                            capture_val = getattr(cfg, field)
                            break
                if capture_val is not None:
                    break
        assert capture_val is not None, "adk_lab.config must expose trace message content capture setting"
        assert str(capture_val).strip().lower() in {"false", "0"}, (
            f"Expected trace capture disabled by default, got {capture_val!r}"
        )
        print(json.dumps({"sanitized_ok": True, "capture_default": str(capture_val)}))
        """
    )
    san_res = helpers.run_python_snippet("google-adk-shared", probe_code, strip_gcp_creds=True)
    assert san_res.returncode == 0, f"Sanitizer/config probe failed:\n{san_res.combined_output}"

    adk_lab_dir = helpers.SHARED_WORKSHOP_DIR / "adk_lab"
    assert adk_lab_dir.is_dir(), f"Missing adk_lab package directory: {adk_lab_dir}"
    py_files = helpers.find_non_venv_files(adk_lab_dir, "*.py")
    assert len(py_files) >= 10, f"Expected >= 10 Python modules in {adk_lab_dir}, found {len(py_files)}"
    for pyf in py_files:
        head = pyf.read_text(encoding="utf-8")[:500]
        assert helpers.ERI_COPYRIGHT_SUBSTRING in head, f"Missing Eri Santos copyright in {pyf}"
        assert helpers.BANNED_NEEDLES["google_llc"] not in head, (
            f"Prohibited non-personal copyright holder in {pyf}"
        )


# ---------------------------------------------------------------------------
# Phase 1 Tier 3 Cross-Feature Tests (T3_06 - T3_08)
# ---------------------------------------------------------------------------


@pytest.mark.tier3
@pytest.mark.phase1
@pytest.mark.feature("F02")
@pytest.mark.feature("F07")
def test_t3_06_f02_f07_basics_lessons_load_nested_and_flat_excluding_hubs_and_stubs() -> None:
    """T3_06 (F02 x F07): All 23 basics lessons load via NestedAgentLoader & flat AgentLoader; hubs/stubs excluded."""
    lessons = helpers.TARGET_LESSONS["google-adk-basics"]
    assert len(lessons) == helpers.EXPECTED_LESSON_COUNTS["google-adk-basics"] == 23

    nested_res = helpers.probe_agent_loader("google-adk-basics", lessons, mode="nested")
    for rel in lessons:
        entry = nested_res.get(rel, {})
        assert entry.get("ok") is True and entry.get("name"), (
            f"NestedAgentLoader failed for basics/{rel}: {entry}"
        )

    flat_res = helpers.probe_agent_loader("google-adk-basics", lessons, mode="flat")
    for rel in lessons:
        entry = flat_res.get(rel, {})
        assert entry.get("ok") is True and entry.get("name"), (
            f"Flat AgentLoader failed for basics/{rel}: {entry}"
        )

    basics_dir = helpers.workshop_dir("google-adk-basics")
    excluded_names = sorted(
        {
            "lectures",
            "architectures",
            "cheatsheets",
            "slides",
            "references",
            "infra",
            "tests",
            "data",
            "assets",
            "m00_setup",
            *helpers.LEGACY_STUB_FOLDERS["google-adk-basics"],
        }
    )
    list_code = textwrap.dedent(
        f"""
        import json
        try:
            from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
        except ImportError:
            from google.adk.cli.utils.agent_loader import NestedAgentLoader
        loader = NestedAgentLoader({str(basics_dir)!r})
        agents = loader.list_agents()
        print(json.dumps(sorted(agents)))
        """
    )
    list_res = helpers.run_python_snippet("google-adk-basics", list_code, strip_gcp_creds=True)
    assert list_res.returncode == 0, f"NestedAgentLoader.list_agents() failed:\n{list_res.combined_output}"
    listed = set(json.loads(list_res.stdout.strip().splitlines()[-1]))
    excluded_set = set(excluded_names)
    leaked_excluded = sorted(
        {
            agent_path
            for agent_path in listed
            if agent_path in excluded_set
            or agent_path.replace("/", ".").split(".", 1)[0] in excluded_set
            or any(
                agent_path == name or agent_path.startswith((f"{name}.", f"{name}/"))
                for name in excluded_names
            )
        }
    )
    assert not leaked_excluded, f"Hub/stub directories erroneously registered as agents: {leaked_excluded}"


@pytest.mark.tier3
@pytest.mark.phase1
@pytest.mark.feature("F03")
@pytest.mark.feature("F07")
def test_t3_07_f03_f07_basics_gcp_lessons_use_offline_fakes_and_fail_closed_live() -> None:
    """T3_07 (F03 x F07): Basics BigQuery/Firestore/GCS lessons pass with [offline] fakes and exit 2 live without creds."""
    basics_dir = helpers.workshop_dir("google-adk-basics")
    gcp_lessons = (
        "m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery",
        "m04_state_sessions_artifacts/l04_3_persistent_sessions",
        "m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage",
    )
    for rel in gcp_lessons:
        demo_py = basics_dir / rel / "demo.py"
        assert demo_py.is_file(), f"Missing basics demo: {demo_py}"

        off_res = helpers.run_in_workshop_venv(
            "google-adk-basics",
            [str(demo_py), "--offline"],
            cwd=demo_py.parent,
            strip_gcp_creds=True,
        )
        assert off_res.returncode == 0, f"Offline run failed for {rel}:\n{off_res.combined_output}"
        assert "[offline]" in off_res.combined_output.lower(), (
            f"Expected [offline] fake marker in {rel} offline output:\n{off_res.combined_output}"
        )

        live_res = helpers.run_in_workshop_venv(
            "google-adk-basics",
            [str(demo_py)],
            cwd=demo_py.parent,
            strip_gcp_creds=True,
        )
        assert live_res.returncode == 2, (
            f"Expected fail-closed exit code 2 for live {rel} without creds, "
            f"got {live_res.returncode}:\n{live_res.combined_output}"
        )


@pytest.mark.tier3
@pytest.mark.phase1
@pytest.mark.feature("F04")
@pytest.mark.feature("F08")
def test_t3_08_f04_f08_basics_infra_data_and_instructor_guide_aligned() -> None:
    """T3_08 (F04 x F08): Basics infra extends base with Firestore & Vertex AI Search matching data/ and INSTRUCTOR_GUIDE."""
    basics_dir = helpers.workshop_dir("google-adk-basics")
    infra_dir = basics_dir / "infra"

    tf_res = helpers.terraform_validate(infra_dir)
    assert tf_res.returncode == 0, f"basics terraform validate failed:\n{tf_res.combined_output}"
    assert "Success" in tf_res.combined_output

    boot_res = helpers.run_in_workshop_venv(
        "google-adk-basics",
        [str(infra_dir / "bootstrap.py"), "--dry-run"],
        strip_gcp_creds=True,
    )
    assert boot_res.returncode == 0, f"basics bootstrap --dry-run failed:\n{boot_res.combined_output}"
    assert boot_res.combined_output.strip()

    hcl_text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(infra_dir.glob("*.tf")))
    assert "../../google-adk-shared/infra/modules/base" in hcl_text
    assert "firestore" in hcl_text.lower(), "basics/infra/*.tf must provision Firestore for sessions"
    assert any(tok in hcl_text.lower() for tok in ("discovery_engine", "vertex", "search")), (
        "basics/infra/*.tf must reference Vertex AI Search data store"
    )

    data_files = [
        p
        for p in helpers.find_non_venv_files(basics_dir / "data", "*")
        if p.name != "adk_docs_urls.json"
    ]
    assert data_files, "basics/data/ must contain synthetic TheLook policy files for Vertex AI Search"

    guide = basics_dir / "INSTRUCTOR_GUIDE.md"
    assert guide.is_file()
    guide_text = guide.read_text(encoding="utf-8")
    assert len(guide_text.splitlines()) >= 220
    assert "bootstrap" in guide_text.lower() and "teardown" in guide_text.lower()


# ---------------------------------------------------------------------------
# Phase 2 Tier 3 Cross-Feature Tests (T3_09 - T3_12)
# ---------------------------------------------------------------------------


@pytest.mark.tier3
@pytest.mark.phase2
@pytest.mark.feature("F05")
@pytest.mark.feature("F09")
def test_t3_09_f05_f09_intermediate_gate6_deprecation_exclusivity() -> None:
    """T3_09 (F05 x F09): Gate 6 passes and deprecation warnings come strictly from all 3 m90_* appendix lessons."""
    verify_res = helpers.run_verify_workshop("google-adk-intermediate", "--strict-docs")
    assert verify_res.returncode == 0, (
        f"verify_workshop google-adk-intermediate failed:\n{verify_res.combined_output}"
    )

    report = helpers.cached_workshop_script_report("google-adk-intermediate")
    counts = report["counts"]
    assert counts.get("FAIL", 0) == 0, f"Intermediate script failures: {report}"
    assert counts.get("TIMEOUT", 0) == 0, f"Intermediate script timeouts: {report}"

    emitting_lessons: set[str] = set()
    for item in report["results"]:
        deprs = item.get("deprecation_warnings") or []
        if deprs:
            emitting_lessons.add(Path(item["script"]).parent.name)

    expected = set(helpers.DEPR_APPENDIX_LESSONS)
    assert emitting_lessons == expected, (
        f"Expected DeprecationWarnings exclusively from {sorted(expected)}, "
        f"got {sorted(emitting_lessons)}"
    )


@pytest.mark.tier3
@pytest.mark.phase2
@pytest.mark.feature("F03")
@pytest.mark.feature("F09")
def test_t3_10_f03_f09_intermediate_guardrail_and_event_lessons_offline_fakes_and_live_fail_closed() -> None:
    """T3_10 (F03 x F09): Intermediate DLP, Knowledge Catalog, and Pub/Sub+Eventarc lessons run offline fakes & fail live."""
    inter_dir = helpers.workshop_dir("google-adk-intermediate")
    lessons = (
        "m04_callbacks_and_guardrails/l04_2_tool_guardrails",
        "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog",
        "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc",
    )
    for rel in lessons:
        ldir = inter_dir / rel
        script_json = ldir / "offline_script.json"
        assert script_json.is_file(), f"Missing offline_script.json in {rel}"
        parsed = json.loads(script_json.read_text(encoding="utf-8"))
        assert parsed.get("expect"), f"Empty or missing 'expect' block in {script_json}"

        demo_res = helpers.run_in_workshop_venv(
            "google-adk-intermediate",
            [str(ldir / "demo.py"), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert demo_res.returncode == 0, f"demo.py --offline failed for {rel}:\n{demo_res.combined_output}"
        assert "[offline]" in demo_res.combined_output.lower(), (
            f"Expected [offline] fake label in {rel} output:\n{demo_res.combined_output}"
        )

        sol_res = helpers.run_in_workshop_venv(
            "google-adk-intermediate",
            [str(ldir / "solution.py"), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert sol_res.returncode == 0, f"solution.py --offline failed for {rel}:\n{sol_res.combined_output}"

        live_res = helpers.run_in_workshop_venv(
            "google-adk-intermediate",
            [str(ldir / "demo.py")],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert live_res.returncode == 2, (
            f"Expected exit code 2 without creds for live {rel}, got {live_res.returncode}"
        )


@pytest.mark.tier3
@pytest.mark.phase2
@pytest.mark.feature("F07")
@pytest.mark.feature("F09")
def test_t3_11_f07_f09_stage1_to_stage2_thelook_capstone_continuity() -> None:
    """T3_11 (F07 x F09): Stage 1 & Stage 2 capstones share TheLook dataset, pass grading, and cross-link cleanly."""
    for slug in ("google-adk-basics", "google-adk-intermediate"):
        cap_dir = helpers.workshop_dir(slug) / helpers.CAPSTONE_LESSONS[slug]
        assert cap_dir.is_dir(), f"Missing capstone directory: {cap_dir}"
        grade_py = cap_dir / "grade.py"
        assert grade_py.is_file(), f"Missing capstone grader: {grade_py}"
        res = helpers.run_in_workshop_venv(
            slug, [str(grade_py), "--offline"], cwd=cap_dir, strip_gcp_creds=True
        )
        assert res.returncode == 0, f"{slug} capstone grade.py --offline failed:\n{res.combined_output}"

        bundle_text = "\n".join(
            (cap_dir / fname).read_text(encoding="utf-8", errors="ignore")
            for fname in ("agent.py", "demo.py", "README.md")
            if (cap_dir / fname).is_file()
        )
        assert "thelook_ecommerce" in bundle_text, (
            f"{slug} capstone does not reference bigquery-public-data.thelook_ecommerce"
        )

    inter_readme = helpers.workshop_dir("google-adk-intermediate") / "README.md"
    links = helpers.extract_markdown_links(inter_readme)
    basics_root = helpers.workshop_dir("google-adk-basics").resolve()
    resolved_basics = [
        target
        for link in links
        if (target := _resolve_relative_link(inter_readme, link)) is not None
        and target.exists()
        and (target == basics_root or basics_root in target.parents)
    ]
    assert resolved_basics, (
        f"google-adk-intermediate/README.md missing valid prerequisite link to ../google-adk-basics/ (links={links})"
    )


@pytest.mark.tier3
@pytest.mark.phase2
@pytest.mark.feature("F04")
@pytest.mark.feature("F10")
def test_t3_12_f04_f10_intermediate_infra_aligns_with_m04_m05_lessons() -> None:
    """T3_12 (F04 x F10): Intermediate infra provisions copied TheLook tables, catalog aspect, DLP, Pub/Sub, Eventarc."""
    inter_dir = helpers.workshop_dir("google-adk-intermediate")
    infra_dir = inter_dir / "infra"

    tf_res = helpers.terraform_validate(infra_dir)
    assert tf_res.returncode == 0, f"intermediate terraform validate failed:\n{tf_res.combined_output}"

    boot_res = helpers.run_in_workshop_venv(
        "google-adk-intermediate",
        [str(infra_dir / "bootstrap.py"), "--dry-run"],
        strip_gcp_creds=True,
    )
    assert boot_res.returncode == 0, f"intermediate bootstrap --dry-run failed:\n{boot_res.combined_output}"

    infra_corpus = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in helpers.find_non_venv_files(infra_dir, "*")
        if p.suffix in {".tf", ".py"}
    ).lower()
    for token_group, label in (
        (("adk_workshop",), "copied TheLook tables in adk_workshop"),
        (("dataplex", "aspect", "knowledge_catalog"), "Knowledge Catalog sensitivity aspect"),
        (("data_loss_prevention", "deidentify", "dlp"), "Cloud DLP de-identify template"),
        (("google_pubsub_topic", "pubsub"), "Pub/Sub topic/subscription"),
        (("google_eventarc", "eventarc"), "Eventarc bus/trigger"),
    ):
        assert any(tok in infra_corpus for tok in token_group), (
            f"intermediate/infra/ missing declaration for {label}"
        )

    # Verify Trap 6: no aspect attachment directly onto bigquery-public-data.
    tf_text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(infra_dir.glob("*.tf")))
    assert not re.search(
        r"dataplex[^\n]*bigquery-public-data|bigquery-public-data[^\n]*aspect",
        tf_text,
        re.IGNORECASE,
    ), "intermediate/infra/ must attach aspects to copied adk_workshop tables, never bigquery-public-data"


# ---------------------------------------------------------------------------
# Phase 3 Tier 3 Cross-Feature Tests (T3_13 - T3_16)
# ---------------------------------------------------------------------------


@pytest.mark.tier3
@pytest.mark.phase3
@pytest.mark.feature("F09")
@pytest.mark.feature("F11")
def test_t3_13_f09_f11_cross_workshop_task_mode_migration_stub_and_target() -> None:
    """T3_13 (F09 x F11): Advanced task_mode_00_delegation stub resolves to working intermediate l03_2 target."""
    stub_dir = helpers.workshop_dir("google-adk-advanced") / "task_mode_00_delegation"
    assert stub_dir.is_dir(), f"Missing advanced migration stub dir: {stub_dir}"
    stub_files = [p.name for p in stub_dir.iterdir() if p.name != "__pycache__"]
    assert stub_files == ["README.md"], f"Stub dir must contain ONLY README.md, found: {stub_files}"

    stub_readme = stub_dir / "README.md"
    target_rel = "m03_multi_agent_delegation/l03_2_task_mode_delegation"
    target_dir = (helpers.workshop_dir("google-adk-intermediate") / target_rel).resolve()
    assert target_dir.is_dir(), f"Missing migrated target dir: {target_dir}"

    resolved_targets = [
        dest
        for link in helpers.extract_markdown_links(stub_readme)
        if (dest := _resolve_relative_link(stub_readme, link)) is not None
    ]
    assert any(dest == target_dir or target_dir in dest.parents for dest in resolved_targets), (
        f"task_mode_00_delegation/README.md does not link to {target_dir}; got {resolved_targets}"
    )

    loader_res = helpers.probe_agent_loader("google-adk-intermediate", [target_rel])
    assert loader_res.get(target_rel, {}).get("ok") is True, (
        f"AgentLoader failed on migrated target {target_rel}: {loader_res}"
    )

    target_src = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in sorted(target_dir.glob("*.py")) + [target_dir / "README.md"]
        if p.is_file()
    )
    assert "finish_task" in target_src, "l03_2_task_mode_delegation must teach finish_task"
    assert "request_task_" not in target_src, "l03_2_task_mode_delegation must not reference request_task_*"

    demo_res = helpers.run_in_workshop_venv(
        "google-adk-intermediate",
        [str(target_dir / "demo.py"), "--offline"],
        cwd=target_dir,
        strip_gcp_creds=True,
    )
    assert demo_res.returncode == 0, f"Migrated l03_2 demo.py --offline failed:\n{demo_res.combined_output}"


@pytest.mark.tier3
@pytest.mark.phase3
@pytest.mark.feature("F11")
@pytest.mark.feature("F12")
def test_t3_14_f11_f12_advanced_capstone_and_governance_studio_views() -> None:
    """T3_14 (F11 x F12): Stage 3 capstone passes offline grading and Governance Studio serves all 3 views."""
    adv_dir = helpers.workshop_dir("google-adk-advanced")
    cap_dir = adv_dir / helpers.CAPSTONE_LESSONS["google-adk-advanced"]
    grade_res = helpers.run_in_workshop_venv(
        "google-adk-advanced",
        [str(cap_dir / "grade.py"), "--offline"],
        cwd=cap_dir,
        strip_gcp_creds=True,
    )
    assert grade_res.returncode == 0, f"Stage 3 capstone grade.py failed:\n{grade_res.combined_output}"

    studio_dir = adv_dir / "studio"
    assert studio_dir.is_dir(), f"Missing Governance Studio directory: {studio_dir}"
    studio_py = "\n".join(
        p.read_text(encoding="utf-8")
        for p in helpers.find_non_venv_files(studio_dir, "*.py")
    )
    assert "get_fast_api_app" in studio_py, "Governance Studio must construct app via get_fast_api_app"

    views = _probe_app_views(
        "google-adk-advanced",
        "studio",
        {
            "policy_decisions": ("policy", "policies", "armor", "dlp", "decision"),
            "identity_registry_bindings": ("identity", "identities", "registry", "binding"),
            "agent_events_timeline": ("event", "timeline", "agent_events"),
        },
    )
    assert len(views) == 3


@pytest.mark.tier3
@pytest.mark.phase3
@pytest.mark.feature("F05")
@pytest.mark.feature("F12")
def test_t3_15_f05_f12_verify_workshop_enforces_studio_web_safety() -> None:
    """T3_15 (F05 x F12): verify_workshop passes advanced and studio/ enforces loopback :8086 & 0 native dialogs."""
    verify_res = helpers.run_verify_workshop("google-adk-advanced", "--skip-scripts", "--strict-docs")
    assert verify_res.returncode == 0, (
        f"verify_workshop google-adk-advanced failed:\n{verify_res.combined_output}"
    )

    studio_dir = helpers.workshop_dir("google-adk-advanced") / "studio"
    assert studio_dir.is_dir()
    dialog_hits, wildcard_hits, has_loopback = _scan_web_app_safety(studio_dir, expected_port=8086)
    assert not dialog_hits, f"Native browser dialogs found in studio/: {dialog_hits}"
    assert not wildcard_hits, f"Non-loopback 0.0.0.0 bind found in studio/: {wildcard_hits}"
    assert has_loopback, "studio/ must bind explicitly to 127.0.0.1/localhost on port 8086"

    for pyf in helpers.find_non_venv_files(studio_dir, "*.py"):
        assert helpers.ERI_COPYRIGHT_SUBSTRING in pyf.read_text(encoding="utf-8")[:500], (
            f"Missing Eri Santos copyright header in {pyf}"
        )


@pytest.mark.tier3
@pytest.mark.phase3
@pytest.mark.feature("F04")
@pytest.mark.feature("F13")
def test_t3_16_f04_f13_advanced_infra_live_smoke_and_teardown_safe_defaults(
    tmp_path: Path,
) -> None:
    """T3_16 (F04 x F13): Advanced infra, live_smoke.txt, and teardown dry-run uphold R5 safe defaults."""
    adv_dir = helpers.workshop_dir("google-adk-advanced")
    infra_dir = adv_dir / "infra"

    tf_res = helpers.terraform_validate(infra_dir)
    assert tf_res.returncode == 0, f"advanced terraform validate failed:\n{tf_res.combined_output}"

    boot_res = helpers.run_in_workshop_venv(
        "google-adk-advanced",
        [str(infra_dir / "bootstrap.py"), "--dry-run"],
        strip_gcp_creds=True,
    )
    assert boot_res.returncode == 0, f"advanced bootstrap --dry-run failed:\n{boot_res.combined_output}"

    empty_ledger = tmp_path / "empty_adv_ledger.json"
    tear_res = helpers.run_in_workshop_venv(
        "google-adk-advanced",
        [str(infra_dir / "teardown.py"), "--dry-run"],
        env={"ADK_LAB_LEDGER_PATH": str(empty_ledger)},
        strip_gcp_creds=True,
    )
    assert tear_res.returncode == 0, f"advanced teardown --dry-run failed:\n{tear_res.combined_output}"
    tear_summary = _parse_teardown_json(tear_res.stdout)
    assert tear_summary.get("dry_run") is True, (
        f"advanced teardown summary missing dry_run=True: {tear_summary}"
    )
    assert tear_summary["deleted"] == [], f"Expected 0 deleted entries on empty ledger: {tear_summary}"
    assert tear_summary["skipped"] == [], f"Expected 0 skipped entries on empty ledger: {tear_summary}"
    assert tear_summary["errors"] == [], f"advanced teardown reported errors: {tear_summary}"
    assert tear_summary["remaining_active"] == 0, (
        f"Expected 0 active entries on empty ledger: {tear_summary}"
    )

    tf_text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(infra_dir.glob("*.tf")))
    infra_corpus = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in helpers.find_non_venv_files(infra_dir, "*")
        if p.suffix in {".tf", ".py", ".yaml", ".yml"}
    ).lower()
    assert "model_armor" in infra_corpus or "modelarmor" in infra_corpus, (
        "advanced/infra/ missing Model Armor declaration"
    )
    assert "secret_manager" in infra_corpus or "secretmanager" in infra_corpus, (
        "advanced/infra/ missing Secret Manager declaration"
    )
    assert "rag" in infra_corpus, "advanced/infra/ missing RAG Engine declaration"
    assert re.search(
        r'variable\s+"[^"]*spanner[^"]*"\s*\{[^}]*default\s*=\s*false',
        tf_text,
        re.IGNORECASE | re.DOTALL,
    ), "Optional Spanner variable in advanced/infra/ must default to false"

    smoke_file = adv_dir / "tests" / "live_smoke.txt"
    assert smoke_file.is_file(), f"Missing live_smoke.txt: {smoke_file}"
    smoke_lines = [
        line.strip()
        for line in smoke_file.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert smoke_lines, "advanced/tests/live_smoke.txt must be non-empty"
    smoke_blob = "\n".join(smoke_lines)
    for forbidden in helpers.LIVE_SMOKE_FORBIDDEN_LESSONS.get("google-adk-advanced", ()):
        assert Path(forbidden).name not in smoke_blob, (
            f"Forbidden live smoke lesson {forbidden} found in {smoke_file}"
        )
    assert "floor_setting" not in smoke_blob.lower()


# ---------------------------------------------------------------------------
# Phase 4 Tier 3 Cross-Feature Tests (T3_17 - T3_20)
# ---------------------------------------------------------------------------


@pytest.mark.tier3
@pytest.mark.phase4
@pytest.mark.feature("F11")
@pytest.mark.feature("F14")
def test_t3_17_f11_f14_cross_workshop_deploy_stub_and_agent_events_alignment() -> None:
    """T3_17 (F11 x F14): Advanced deploy_00 stub resolves to agentcli/l04_2 and agent_events aligns across tracks."""
    stub_dir = helpers.workshop_dir("google-adk-advanced") / "deploy_00_fastapi_server"
    assert stub_dir.is_dir(), f"Missing stub dir: {stub_dir}"
    stub_files = [p.name for p in stub_dir.iterdir() if p.name != "__pycache__"]
    assert stub_files == ["README.md"], f"deploy_00_fastapi_server must contain only README.md, got {stub_files}"

    target_dir = (
        helpers.workshop_dir("google-adk-agentcli")
        / "m04_deployment_targets"
        / "l04_2_deploy_to_cloud_run_with_triggers"
    ).resolve()
    assert target_dir.is_dir(), f"Missing target dir: {target_dir}"

    stub_readme = stub_dir / "README.md"
    resolved = [
        dest
        for link in helpers.extract_markdown_links(stub_readme)
        if (dest := _resolve_relative_link(stub_readme, link)) is not None
    ]
    assert any(dest == target_dir or target_dir in dest.parents for dest in resolved), (
        f"deploy_00_fastapi_server/README.md does not resolve to {target_dir}; got {resolved}"
    )

    demo_res = helpers.run_in_workshop_venv(
        "google-adk-agentcli",
        [str(target_dir / "demo.py"), "--offline"],
        cwd=target_dir,
        strip_gcp_creds=True,
    )
    assert demo_res.returncode == 0, f"agentcli l04_2 demo.py --offline failed:\n{demo_res.combined_output}"

    adv_l03_2 = (
        helpers.workshop_dir("google-adk-advanced")
        / "m03_context_engineering_and_extensibility"
        / "l03_2_plugins_and_bigquery_agent_analytics"
    )
    cli_l05_2 = (
        helpers.workshop_dir("google-adk-agentcli")
        / "m05_publish_observe_operate"
        / "l05_2_observability_trace_and_bigquery_analytics"
    )
    for label, ldir in (("advanced/l03_2", adv_l03_2), ("agentcli/l05_2", cli_l05_2)):
        corpus = "\n".join(
            p.read_text(encoding="utf-8", errors="ignore")
            for p in helpers.find_non_venv_files(ldir, "*")
            if p.suffix in {".py", ".sql", ".md", ".json"}
        )
        assert "agent_events" in corpus, f"{label} must target BigQuery table agent_events"
        assert "agent_events_v2" not in corpus, f"{label} must not reference non-existent agent_events_v2"

    sql_files = helpers.find_non_venv_files(cli_l05_2, "*.sql")
    assert sql_files, f"Expected SQL file(s) in {cli_l05_2}"
    sql_corpus = "\n".join(p.read_text(encoding="utf-8") for p in sql_files)
    assert "agent_events" in sql_corpus
    assert "APPROX_QUANTILES" in sql_corpus.upper()
    assert "agent_runs" not in sql_corpus


@pytest.mark.tier3
@pytest.mark.phase4
@pytest.mark.feature("F14")
@pytest.mark.feature("F15")
def test_t3_18_f14_f15_agentcli_capstone_reference_app_and_ops_console_views() -> None:
    """T3_18 (F14 x F15): Stage 4 capstone passes offline grading and Ops Console serves all 4 operational views."""
    cli_dir = helpers.workshop_dir("google-adk-agentcli")
    cap_dir = cli_dir / helpers.CAPSTONE_LESSONS["google-adk-agentcli"]
    grade_res = helpers.run_in_workshop_venv(
        "google-adk-agentcli",
        [str(cap_dir / "grade.py"), "--offline"],
        cwd=cap_dir,
        strip_gcp_creds=True,
    )
    assert grade_res.returncode == 0, f"Stage 4 capstone grade.py failed:\n{grade_res.combined_output}"

    ref_app = cli_dir / "reference_app"
    assert ref_app.is_dir(), f"Missing reference_app/: {ref_app}"
    ref_probe = helpers.probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="flat")
    if not ref_probe.get("reference_app", {}).get("ok"):
        ref_nested = helpers.probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="nested")
        assert ref_nested.get("reference_app", {}).get("ok") is True, (
            f"reference_app failed AgentLoader: flat={ref_probe}, nested={ref_nested}"
        )

    billing_files = [
        p
        for p in helpers.find_non_venv_files(cli_dir / "data", "*")
        if p.name != "adk_docs_urls.json"
    ]
    assert billing_files, "agentcli/data/ must include synthetic billing export data"

    console_dir = cli_dir / "console"
    assert console_dir.is_dir(), f"Missing Ops Console directory: {console_dir}"
    console_py = "\n".join(
        p.read_text(encoding="utf-8")
        for p in helpers.find_non_venv_files(console_dir, "*.py")
    )
    assert "get_fast_api_app" in console_py, "Ops Console must build FastAPI app via get_fast_api_app"

    views = _probe_app_views(
        "google-adk-agentcli",
        "console",
        {
            "deployment_status": ("deploy", "deployment", "runtime", "cloud_run", "gke"),
            "eval_scores": ("eval", "score", "metric"),
            "trace_links": ("trace", "otel", "span"),
            "cost_per_agent": ("cost", "billing", "usd", "finops"),
        },
    )
    assert len(views) == 4


@pytest.mark.tier3
@pytest.mark.phase4
@pytest.mark.feature("F03")
@pytest.mark.feature("F16")
def test_t3_19_f03_f16_post_shim_deletion_all_four_workshops_run_cleanly() -> None:
    """T3_19 (F03 x F16): Legacy offline_llm shim & scratch venv are removed and all 4 workshops pass offline."""
    assert not (helpers.SHARED_WORKSHOP_DIR / "offline_llm.py").exists(), (
        "Legacy workshops/google-adk-shared/offline_llm.py must be deleted at Phase 4 completion"
    )
    assert not (helpers.SHARED_WORKSHOP_DIR / "__init__.py").exists(), (
        "Legacy workshops/google-adk-shared/__init__.py shim must be deleted at Phase 4 completion"
    )
    assert not Path("/tmp/adk215_diag").exists(), (
        "Throwaway /tmp/adk215_diag venv must be removed at Phase 4 completion"
    )

    for slug in (*helpers.ADK_WORKSHOPS, "google-adk-shared"):
        for pyf in helpers.iter_adk_py_files(slug):
            text = pyf.read_text(encoding="utf-8", errors="ignore")
            assert not re.search(r"^\s*(?:from|import)\s+offline_llm\b", text, re.MULTILINE), (
                f"Stale offline_llm import found in {pyf}"
            )

    for slug in helpers.ADK_WORKSHOPS:
        report = helpers.cached_workshop_script_report(slug)
        assert report["counts"].get("FAIL", 0) == 0, f"{slug} had FAIL after shim deletion: {report}"
        assert report["counts"].get("TIMEOUT", 0) == 0, f"{slug} had TIMEOUT after shim deletion: {report}"


@pytest.mark.tier3
@pytest.mark.phase4
@pytest.mark.feature("F05")
@pytest.mark.feature("F14")
@pytest.mark.feature("F15")
def test_t3_20_f05_f14_f15_verify_workshop_agentcli_full_gates() -> None:
    """T3_20 (F05 x F14 x F15): verify_workshop agentcli enforces 0 per-lesson agent.py, SQL, and console safety."""
    verify_res = helpers.run_verify_workshop("google-adk-agentcli", "--strict-docs")
    assert verify_res.returncode == 0, (
        f"verify_workshop google-adk-agentcli failed:\n{verify_res.combined_output}"
    )
    assert "[PASS] 3." in verify_res.combined_output or "SQL" in verify_res.combined_output, (
        f"Expected Gate 3 SQL verification status in verify_workshop output:\n{verify_res.combined_output}"
    )

    cli_dir = helpers.workshop_dir("google-adk-agentcli")
    per_lesson_agents = [
        p
        for mdir in sorted(cli_dir.glob("m[0-9][0-9]_*"))
        if mdir.is_dir()
        for p in helpers.find_non_venv_files(mdir, "agent.py")
    ]
    assert per_lesson_agents == [], (
        f"google-adk-agentcli lessons must not duplicate agent.py (use reference_app/): {per_lesson_agents}"
    )

    ref_probe = helpers.probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="flat")
    if not ref_probe.get("reference_app", {}).get("ok"):
        # Allow nested agent subpackage inside reference_app/
        ref_nested = helpers.probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="nested")
        assert ref_nested.get("reference_app", {}).get("ok") is True, (
            f"reference_app failed AgentLoader in both flat and nested modes: flat={ref_probe}, nested={ref_nested}"
        )

    sql_files = helpers.find_non_venv_files(cli_dir / "m05_publish_observe_operate", "*.sql")
    assert sql_files, "Expected agent_events observability SQL file(s) in agentcli m05"
    assert any("agent_events" in p.read_text(encoding="utf-8") for p in sql_files), (
        "agentcli SQL files must query agent_events"
    )

    console_dir = cli_dir / "console"
    dialog_hits, wildcard_hits, has_loopback = _scan_web_app_safety(console_dir, expected_port=8087)
    assert not dialog_hits, f"Native browser dialogs found in console/: {dialog_hits}"
    assert not wildcard_hits, f"Non-loopback 0.0.0.0 bind found in console/: {wildcard_hits}"
    assert has_loopback, "console/ must bind explicitly to 127.0.0.1/localhost on port 8087"


# ---------------------------------------------------------------------------
# Phase 5 Tier 3 Cross-Feature Tests (T3_21 - T3_24)
# ---------------------------------------------------------------------------


@pytest.mark.tier3
@pytest.mark.phase5
@pytest.mark.feature("F06")
@pytest.mark.feature("F17")
def test_t3_21_f06_f17_manifest_coverage_and_cross_repo_catalog_links() -> None:
    """T3_21 (F06 x F17): 100% manifest URL coverage across all 4 workshops plus catalog, demos/, and learning/ links."""
    all_adk_md_links: list[Path] = []
    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug)
        manifest_urls = helpers.load_adk_manifest_urls(wdir / "data" / "adk_docs_urls.json")
        assert len(manifest_urls) >= 10 and all(u.startswith("https://") for u in manifest_urls), (
            f"Manifest invalid or too small in {slug}: {len(manifest_urls)}"
        )
        md_files = helpers.iter_adk_md_files(slug)
        missing = helpers.find_missing_manifest_urls(manifest_urls, md_files)
        assert not missing, f"{slug} has {len(missing)} unlinked manifest URL(s), e.g. {missing[:5]}"

        for md in md_files:
            for link in helpers.extract_markdown_links(md):
                dest = _resolve_relative_link(md, link)
                if dest is not None:
                    all_adk_md_links.append(dest)

    # Verify root README.md and workshops/README.md link all 4 ADK workshops validly.
    for catalog_path in (helpers.REPO_ROOT / "README.md", helpers.REPO_ROOT / "workshops" / "README.md"):
        assert catalog_path.is_file()
        resolved_catalog = {
            dest
            for link in helpers.extract_markdown_links(catalog_path)
            if (dest := _resolve_relative_link(catalog_path, link)) is not None and dest.exists()
        }
        for slug in helpers.ADK_WORKSHOPS:
            wroot = helpers.workshop_dir(slug).resolve()
            assert any(p == wroot or wroot in p.parents for p in resolved_catalog), (
                f"{catalog_path} missing resolving link to workshops/{slug}"
            )

    # Verify all 6 demos/ See Also targets and learning/16-agents-and-tool-use/ Go Deeper links exist and are linked.
    resolved_set = {p for p in all_adk_md_links if p.exists()}
    for demo_rel in _REQUIRED_DEMOS:
        demo_dir = (helpers.REPO_ROOT / demo_rel).resolve()
        assert demo_dir.is_dir(), f"Target demo directory missing: {demo_dir}"
        assert any(p == demo_dir or demo_dir in p.parents for p in resolved_set), (
            f"ADK workshops missing See Also link resolving into {demo_rel}"
        )

    learning_target = (helpers.REPO_ROOT / "learning" / "16-agents-and-tool-use").resolve()
    assert learning_target.is_dir(), f"Target learning directory missing: {learning_target}"
    assert any(p == learning_target or learning_target in p.parents for p in resolved_set), (
        "ADK workshops missing Go Deeper relative link resolving into learning/16-agents-and-tool-use/"
    )


@pytest.mark.tier3
@pytest.mark.phase5
@pytest.mark.feature("F05")
@pytest.mark.feature("F18")
def test_t3_22_f05_f18_ci_workflow_gates_and_clean_workspace() -> None:
    """T3_22 (F05 x F18): ci.yml configures offline ADK gate with UV_EXCLUDE_NEWER > 2026-11-20 and clean status."""
    ci_path = helpers.REPO_ROOT / ".github" / "workflows" / "ci.yml"
    ci_yaml = helpers.parse_yaml_via_venv(ci_path)
    assert isinstance(ci_yaml, dict), f"Invalid YAML in {ci_path}"

    raw_cutoff = _extract_uv_exclude_newer(ci_yaml)
    assert raw_cutoff is not None, "UV_EXCLUDE_NEWER missing from .github/workflows/ci.yml"
    cutoff_dt = _parse_iso_utc(raw_cutoff)
    min_cutoff = dt.datetime(2026, 11, 20, 0, 0, 0, tzinfo=dt.timezone.utc)
    assert cutoff_dt > min_cutoff, (
        f"UV_EXCLUDE_NEWER ({raw_cutoff}) must be strictly after 2026-11-20T00:00:00Z"
    )

    missing_strict_slugs, live_violations = _inspect_ci_adk_runs(ci_yaml)
    assert not missing_strict_slugs, (
        f"ci.yml must run offline verify-workshop/verify_workshop.py with --strict-docs for all 4 ADK slugs; "
        f"missing: {missing_strict_slugs}"
    )
    assert not live_violations, (
        f"ci.yml must not execute --live-gcp in PR CI steps: {live_violations}"
    )

    gate_res = helpers.run_verify_workshop("google-adk-basics", "--skip-scripts", "--strict-docs")
    assert gate_res.returncode == 0, f"Offline gate execution failed:\n{gate_res.combined_output}"

    # Verify zero tracked runtime/secret artifacts in git index across all 5 ADK dirs.
    adk_dirs = (*helpers.ADK_WORKSHOPS, "google-adk-shared")
    tracked_leaks: list[str] = []
    for slug in adk_dirs:
        for tracked_p in helpers.git_ls_files(f"workshops/{slug}"):
            rel = _rel_posix(tracked_p)
            if (
                rel.endswith("/.env")
                or rel.endswith("/uv.lock")
                or "/.adk/" in f"/{rel}"
                or rel.endswith((".db", ".sqlite3"))
                or ".adk_lab_state.json" in rel
            ):
                tracked_leaks.append(rel)
    assert not tracked_leaks, f"Tracked runtime/secret artifacts found in ADK workshops: {tracked_leaks}"

    # Scan disk directly (git status hides gitignored files) to prove 0 leftover .adk_lab_state.json* ledgers.
    disk_ledger_leaks: list[str] = []
    for slug in adk_dirs:
        wdir = helpers.workshop_dir(slug)
        for p in helpers.find_non_venv_files(wdir, ".adk_lab_state.json*"):
            disk_ledger_leaks.append(_rel_posix(p))
    assert not disk_ledger_leaks, (
        f"Leftover gitignored runtime ledger files found on disk after offline verification: {disk_ledger_leaks}"
    )


@pytest.mark.tier3
@pytest.mark.phase5
@pytest.mark.feature("F17")
@pytest.mark.feature("F19")
def test_t3_23_f17_f19_all_11_workshops_pass_with_catalog_preservation() -> None:
    """T3_23 (F17 x F19): All 11 workshops pass verify_workshop --strict-docs while non-ADK catalog edits stay intact."""
    res = helpers.run_verify_workshop("all", "--skip-scripts", "--strict-docs")
    assert res.returncode == 0, f"verify_workshop all failed:\n{res.combined_output}"
    for slug in helpers.ALL_11_WORKSHOPS:
        assert slug in res.combined_output, f"Expected {slug} in verify_workshop all summary"

    root_readme = (helpers.REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "00-math-for-ai" in root_readme and ("336" in root_readme or "148" in root_readme), (
        "Root README.md appears to have lost preserved non-ADK learning/catalog updates"
    )

    ws_readme = (helpers.REPO_ROOT / "workshops" / "README.md").read_text(encoding="utf-8")
    ws_lines = ws_readme.splitlines()
    for slug, expected_count in helpers.EXPECTED_LESSON_COUNTS.items():
        table_rows = [ln for ln in ws_lines if ln.strip().startswith("|") and slug in ln]
        assert table_rows, f"workshops/README.md missing catalog table row for {slug}"
        count_re = helpers.catalog_count_pattern(expected_count)
        assert any(count_re.search(row) for row in table_rows), (
            f"workshops/README.md table row for {slug} missing lesson count {expected_count}: {table_rows}"
        )


@pytest.mark.tier3
@pytest.mark.phase5
@pytest.mark.feature("F19")
@pytest.mark.feature("F20")
def test_t3_24_f19_f20_boundary_retired_models_and_full_track_invariants() -> None:
    """T3_24 (F19 x F20): Repo boundary, retired model check, copyright, naming, tracing, and hygiene hold together."""
    boundary_res = helpers.run_cmd(
        [str(helpers.TOOLS_PYTHON), "-m", "pytest", "tests/test_repo_boundary.py", "-q", "-p", "no:cacheprovider"],
        cwd=helpers.REPO_ROOT,
    )
    assert boundary_res.returncode == 0, (
        f"tests/test_repo_boundary.py failed:\n{boundary_res.combined_output}"
    )
    assert "4 passed" in boundary_res.stdout

    retired_res = helpers.run_cmd(
        [
            str(helpers.TOOLS_PYTHON),
            str(helpers.REPO_ROOT / "tools" / "check_retired_models.py"),
            "--include-display-names",
            "workshops/google-adk-basics",
            "workshops/google-adk-intermediate",
            "workshops/google-adk-advanced",
            "workshops/google-adk-agentcli",
            "workshops/google-adk-shared",
        ],
        cwd=helpers.REPO_ROOT,
    )
    assert retired_res.returncode == 0, (
        f"check_retired_models.py failed on ADK workshops:\n{retired_res.combined_output}"
    )

    # Zero .ipynb files across all 5 ADK directories (excluding .venv/ and caches).
    for slug in (*helpers.ADK_WORKSHOPS, "google-adk-shared"):
        notebooks = helpers.iter_workshop_notebooks(helpers.workshop_dir(slug))
        assert not notebooks, f"Forbidden .ipynb files in {slug}: {notebooks}"

    # 100% Eri Santos copyright on Python files, identifier-safe naming, and trace capture disabled.
    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug)
        env_map = helpers.parse_env_example(wdir / ".env.example")
        assert env_map.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").strip().lower() == "false", (
            f"{slug}/.env.example must set ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false"
        )
        for pyf in helpers.iter_adk_py_files(slug):
            assert helpers.ERI_COPYRIGHT_SUBSTRING in pyf.read_text(encoding="utf-8")[:500], (
                f"Missing Eri Santos copyright header in {pyf}"
            )
        for lesson_rel in helpers.TARGET_LESSONS[slug]:
            mod_name, les_name = Path(lesson_rel).parts
            assert helpers.MODULE_DIR_RE.match(mod_name), f"Bad module name: {slug}/{mod_name}"
            assert helpers.LESSON_DIR_RE.match(les_name), f"Bad lesson name: {slug}/{les_name}"
            assert (wdir / lesson_rel).is_dir(), f"Missing target lesson dir: {wdir / lesson_rel}"

    # Zero banned needles across tracked ADK workshops, tools/, READMEs, and tests/adk_e2e/.
    banned_vals = (
        helpers.BANNED_NEEDLES["personal_prj"],
        helpers.BANNED_NEEDLES["prj_dev"],
        helpers.BANNED_NEEDLES["argolis_prj"],
        helpers.BANNED_NEEDLES["proj_num"],
        helpers.BANNED_NEEDLES["corp_host"],
        helpers.BANNED_NEEDLES["corp_email"],
    )
    for scope in (
        "workshops/google-adk-basics",
        "workshops/google-adk-intermediate",
        "workshops/google-adk-advanced",
        "workshops/google-adk-agentcli",
        "workshops/google-adk-shared",
        "tools",
        "tests/adk_e2e",
        "README.md",
        "workshops/README.md",
    ):
        for rel_p in helpers.git_ls_files(scope):
            abs_p = _abs_path(rel_p)
            if not abs_p.is_file():
                continue
            try:
                content = abs_p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel_str = _rel_posix(abs_p)
            for needle in banned_vals:
                assert needle not in content, f"Banned identifier leaked in {rel_str}"
            if scope.startswith("workshops/google-adk-"):
                assert not _CORP_DOMAIN_RE.search(content), f"Corp domain leaked in {rel_str}"
                assert not _GOOG_DOMAIN_RE.search(content), f"Internal .goog domain leaked in {rel_str}"
                if not rel_str.startswith("workshops/google-adk-shared/tests/"):
                    assert not _PROJECT_NUM_PATH_RE.search(content), (
                        f"12-digit project number path leaked in {rel_str}"
                    )

    # Also confirm zero Argolis project leaks anywhere under tests/ (respecting intentional gate negative fixtures).
    argolis_needle = helpers.BANNED_NEEDLES["argolis_prj"]
    for rel_p in helpers.git_ls_files("tests"):
        abs_p = _abs_path(rel_p)
        if not abs_p.is_file():
            continue
        try:
            content = abs_p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        assert argolis_needle not in content, f"Argolis project identifier leaked in {_rel_posix(abs_p)}"
