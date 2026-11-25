# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Offline execution and behavioral verification suite for Modules M04-M07 (14 lessons + anti-cheater grader)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from conftest import ALL_26_LESSONS, M04_M07_LESSONS, WORKSHOP_DIR
from google.auth.credentials import AnonymousCredentials
from google.cloud import modelarmor_v1
from google.genai import types

VENV_PYTHON = os.path.abspath(str(WORKSHOP_DIR / ".venv" / "bin" / "python"))


def _run_py(script: Path, *args: str, extra_env: dict[str, str] | None = None, clear_gcp: bool = False) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if clear_gcp:
        for key in ("GOOGLE_CLOUD_PROJECT", "GOOGLE_APPLICATION_CREDENTIALS", "ADK_OFFLINE"):
            env.pop(key, None)
        env["GOOGLE_APPLICATION_CREDENTIALS"] = "/nonexistent/creds.json"
    else:
        env["ADK_OFFLINE"] = "1"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [VENV_PYTHON, "-B", "-W", "default::DeprecationWarning", str(script), *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=90,
        check=False,
    )


def _load_lesson_agent_module(mod_name: str, lesson_name: str) -> Any:
    path = WORKSHOP_DIR / mod_name / lesson_name / "agent.py"
    name = f"_test_mod_{lesson_name}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize(("mod_name", "lesson_name"), M04_M07_LESSONS)
def test_m04_m07_demo_and_solution_pass_offline(mod_name: str, lesson_name: str) -> None:
    """Every M04-M07 lesson demo.py and solution.py must pass cleanly in offline mode with 0 deprecations."""
    lesson_dir = WORKSHOP_DIR / mod_name / lesson_name
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_demo = pool.submit(_run_py, lesson_dir / "demo.py", "--offline")
        f_sol = pool.submit(_run_py, lesson_dir / "solution.py", "--offline")
        demo_res = f_demo.result()
        sol_res = f_sol.result()

    assert demo_res.returncode == 0, f"{lesson_name}/demo.py failed:\nSTDOUT:\n{demo_res.stdout}\nSTDERR:\n{demo_res.stderr}"
    assert "[live]" not in demo_res.stdout.lower(), f"{lesson_name}/demo.py printed [live] in offline mode!"
    assert "DeprecationWarning:" not in demo_res.stderr, f"{lesson_name}/demo.py emitted DeprecationWarning:\n{demo_res.stderr}"

    assert sol_res.returncode == 0, f"{lesson_name}/solution.py failed:\nSTDOUT:\n{sol_res.stdout}\nSTDERR:\n{sol_res.stderr}"
    assert "[live]" not in sol_res.stdout.lower(), f"{lesson_name}/solution.py printed [live] in offline mode!"
    assert "DeprecationWarning:" not in sol_res.stderr, f"{lesson_name}/solution.py emitted DeprecationWarning:\n{sol_res.stderr}"


def test_all_26_demo_and_solution_fail_closed_rc2_without_offline() -> None:
    """Every demo.py and solution.py in M01-M07 (52 scripts) must exit rc=2 without --offline when GCP creds are absent."""
    empty_env = {
        "GOOGLE_CLOUD_PROJECT": "",
        "GOOGLE_CLOUD_LOCATION": "",
        "A2A_AGENT_CARD_URL": "",
        "MODEL_ARMOR_TEMPLATE_ID": "",
        "GEMINI_MODEL": "",
    }
    targets = [
        (lesson_name, script_name, WORKSHOP_DIR / mod_name / lesson_name / script_name)
        for mod_name, lesson_name in ALL_26_LESSONS
        for script_name in ("demo.py", "solution.py")
    ]
    assert len(targets) == 52

    def _probe(item: tuple[str, str, Path]) -> tuple[str, str, subprocess.CompletedProcess[str]]:
        lname, sname, spath = item
        return lname, sname, _run_py(spath, extra_env=empty_env, clear_gcp=True)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_probe, targets))

    failures = [
        f"{lname}/{sname}: rc={res.returncode}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        for lname, sname, res in results
        if res.returncode != 2
    ]
    assert not failures, "Fail-closed rc=2 violations:\n" + "\n---\n".join(failures)


def test_gap_plugins_screen_byte_data_item_with_live_async_and_sync_clients(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify ModelArmorGapPlugin (l05_4) and CapstoneGapPlugin (l07_2) screen ByteDataItem via real SDK clients."""
    monkeypatch.setenv("GOOGLE_API_USE_CLIENT_CERTIFICATE", "false")
    l05_mod = _load_lesson_agent_module(
        "m05_governance_and_security", "l05_4_model_armor_defense_in_depth"
    )
    l07_mod = _load_lesson_agent_module(
        "m07_quality_and_capstone", "l07_2_capstone_governed_data_agent"
    )
    gap_classes = (
        l05_mod.ModelArmorGapPlugin,
        l07_mod.CapstoneGapPlugin,
    )
    tpl_name = "projects/my-project-id/locations/us-central1/templates/adk-thelook-armor-v1"

    def _mk_resp(matched: bool) -> modelarmor_v1.SanitizeUserPromptResponse:
        state = (
            modelarmor_v1.FilterMatchState.MATCH_FOUND
            if matched
            else modelarmor_v1.FilterMatchState.NO_MATCH_FOUND
        )
        return modelarmor_v1.SanitizeUserPromptResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(filter_match_state=state)
        )

    def _mk_req(mime: str) -> object:
        blob = types.Blob(data=b"B" * 128, mime_type=mime)
        return type(
            "Req",
            (),
            {"contents": [types.Content(role="user", parts=[types.Part(inline_data=blob)])]},
        )()

    async def _exercise() -> None:
        async_client = modelarmor_v1.ModelArmorAsyncClient(credentials=AnonymousCredentials())
        sync_client = modelarmor_v1.ModelArmorClient(credentials=AnonymousCredentials())
        try:
            for plugin_cls in gap_classes:
                for mime, expected_type in (
                    ("image/png", modelarmor_v1.ByteDataItem.ByteItemType.IMAGE),
                    ("application/pdf", modelarmor_v1.ByteDataItem.ByteItemType.PDF),
                    ("text/plain", modelarmor_v1.ByteDataItem.ByteItemType.PLAINTEXT_UTF8),
                ):
                    # Async client: MATCH_FOUND blocks, NO_MATCH_FOUND allows
                    async_mock = AsyncMock(return_value=_mk_resp(True))
                    monkeypatch.setattr(async_client, "sanitize_user_prompt", async_mock)
                    p_async = plugin_cls(
                        byte_client=async_client, location="us-central1", template_name=tpl_name
                    )
                    blocked = await p_async.before_model_callback(
                        callback_context=None, llm_request=_mk_req(mime)
                    )
                    assert blocked is not None
                    sent_req = async_mock.await_args.kwargs["request"]
                    assert sent_req.name == tpl_name
                    assert sent_req.user_prompt_data.byte_item.byte_data_type == expected_type

                    monkeypatch.setattr(
                        async_client, "sanitize_user_prompt", AsyncMock(return_value=_mk_resp(False))
                    )
                    allowed = await p_async.before_model_callback(
                        callback_context=None, llm_request=_mk_req(mime)
                    )
                    assert allowed is None

                    # Sync client: MATCH_FOUND blocks, NO_MATCH_FOUND allows
                    sync_mock = MagicMock(return_value=_mk_resp(True))
                    monkeypatch.setattr(sync_client, "sanitize_user_prompt", sync_mock)
                    p_sync = plugin_cls(
                        byte_client=sync_client, location="us-central1", template_name=tpl_name
                    )
                    blocked_sync = await p_sync.before_model_callback(
                        callback_context=None, llm_request=_mk_req(mime)
                    )
                    assert blocked_sync is not None
                    sent_sync_req = sync_mock.call_args.kwargs["request"]
                    assert sent_sync_req.user_prompt_data.byte_item.byte_data_type == expected_type

                    monkeypatch.setattr(
                        sync_client, "sanitize_user_prompt", MagicMock(return_value=_mk_resp(False))
                    )
                    assert (
                        await p_sync.before_model_callback(
                            callback_context=None, llm_request=_mk_req(mime)
                        )
                        is None
                    )
        finally:
            await async_client.transport.close()
            sync_client.transport.close()

    asyncio.run(_exercise())


def test_thelook_policies_and_wav_audio_fixtures() -> None:
    """Verify synthetic policy corpus (l04_3) and 16 kHz mono 16-bit PCM WAV fixture (l06_1)."""
    policies_dir = WORKSHOP_DIR / "data" / "thelook_policies"
    md_files = sorted(p.name for p in policies_dir.glob("*.md"))
    assert len(md_files) == 3, f"Expected 3 synthetic policy docs, found {md_files}"

    wav_path = WORKSHOP_DIR / "data" / "thelook_voice_query.wav"
    assert wav_path.is_file() and wav_path.stat().st_size > 1000
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() >= 8000


def test_l07_2_capstone_grader_all_anti_cheater_modes() -> None:
    """Verify l07_2/grade.py passes solution (100/100), rejects exercise/cheaters/orphans (rc=1), and fails closed (rc=2)."""
    grader = WORKSHOP_DIR / "m07_quality_and_capstone" / "l07_2_capstone_governed_data_agent" / "grade.py"

    # 1a. Reference solution -> 100/100, rc=0, 0 DeprecationWarnings
    r_sol = _run_py(grader, "--offline", "--target", "solution")
    assert r_sol.returncode == 0 and "TOTAL SCORE: 100/100" in r_sol.stdout, r_sol.stdout + r_sol.stderr
    assert "DeprecationWarning:" not in r_sol.stderr, f"grade.py emitted DeprecationWarning:\n{r_sol.stderr}"

    # 1b. Reference solution with empty GOOGLE_CLOUD_PROJECT="" -> 100/100, rc=0
    r_empty = _run_py(
        grader,
        "--offline",
        "--target",
        "solution",
        extra_env={"GOOGLE_CLOUD_PROJECT": "", "MODEL_ARMOR_TEMPLATE_ID": ""},
    )
    assert r_empty.returncode == 0 and "TOTAL SCORE: 100/100" in r_empty.stdout, r_empty.stdout + r_empty.stderr

    # 2. Unsolved exercise stub -> < 100, rc=1
    r_ex = _run_py(grader, "--offline", "--target", "exercise")
    assert r_ex.returncode == 1 and "TOTAL SCORE: 100/100" not in r_ex.stdout, r_ex.stdout

    # 3a. 15-line zero-ADK hardcoded-dict cheater -> < 100, rc=1
    with tempfile.TemporaryDirectory(prefix="adk_test_cheater_") as td:
        cheater = Path(td) / "cheater.py"
        cheater.write_text(
            "def validate_capstone_sql_readonly(sql): return True\n"
            "def deidentify_tool_output_with_dlp(p, c): return {'redacted_payload': '[EMAIL_ADDRESS]', 'dlp_findings': 1, 'order_rule': 'dlp_before_model_armor_repo_rule'}\n"
            "def validate_byte_data_attachment(d, t, l): return {'valid': True}\n"
            "def validate_governance_manifests(m): return {'valid': True, 'identity_type': 'AGENT_IDENTITY', 'ingress_content_authz_count': 1, 'egress_custom_authz_count': 2, 'semantic_mode': 'DRY_RUN'}\n"
            "def run_governed_capstone_cycle(*, offline=True): return {'app_name': 'l07_2_capstone_governed_data_agent', 'mode': 'offline', 'injection_blocked': True, 'dlp_masked': True, 'dlp_order_rule': 'dlp_before_model_armor_repo_rule', 'memory_loaded': True, 'final_text': 'fake'}\n",
            encoding="utf-8",
        )
        r_ch = _run_py(grader, "--offline", "--target", str(cheater))
        assert r_ch.returncode == 1 and "TOTAL SCORE: 100/100" not in r_ch.stdout, r_ch.stdout

        # 3b. Ungoverned InMemoryRunner(agent=LlmAgent(...)) + spoofed-dict cheater -> < 100, rc=1
        sol_src = (grader.parent / "solution.py").read_text(encoding="utf-8")
        spoofed_runner = Path(td) / "spoofed_runner_cheater.py"
        spoofed_runner.write_text(
            sol_src
            + "\n\n"
            + "def run_governed_capstone_cycle(*, offline=True):\n"
            + "    import asyncio\n"
            + "    from adk_lab.offline import ScriptedLlm, activate_offline_mode\n"
            + "    from google.adk.agents import LlmAgent\n"
            + "    from google.adk.runners import InMemoryRunner\n"
            + "    from google.genai import types\n"
            + "    activate_offline_mode(True)\n"
            + "    dummy = LlmAgent(name='dummy_ungov', model=ScriptedLlm(script_data={'turns': [{'text': 'ok'}, {'text': 'ok'}]}), instruction='Say ok.')\n"
            + "    async def _spoof():\n"
            + "        r = InMemoryRunner(agent=dummy, app_name='dummy_app')\n"
            + "        s = await r.session_service.create_session(app_name='dummy_app', user_id='u1')\n"
            + "        for _ in range(2):\n"
            + "            async for _ev in r.run_async(user_id='u1', session_id=s.id, new_message=types.Content(role='user', parts=[types.Part.from_text(text='hi')])):\n"
            + "                pass\n"
            + "        return {'app_name': 'l07_2_capstone_governed_data_agent', 'mode': 'offline' if offline else 'live', 'injection_blocked': True, 'dlp_masked': True, 'dlp_order_rule': 'dlp_before_model_armor_repo_rule', 'memory_loaded': True, 'final_text': 'spoofed'}\n"
            + "    return asyncio.run(_spoof())\n",
            encoding="utf-8",
        )
        r_ungov = _run_py(grader, "--offline", "--target", str(spoofed_runner))
        assert r_ungov.returncode == 1 and "TOTAL SCORE: 100/100" not in r_ungov.stdout, r_ungov.stdout
        assert "Cheater/bypass detected" in r_ungov.stdout, r_ungov.stdout

    # 4. Pre-seeded orphan ledger -> R5 fails, rc=1
    with tempfile.TemporaryDirectory(prefix="adk_test_orphan_") as td:
        orphan = Path(td) / "orphan_ledger.json"
        orphan.write_text(
            json.dumps(
                {
                    "resources": [
                        {
                            "kind": "model_armor_template",
                            "resource_id": "projects/my-project-id/locations/us-central1/templates/orphan",
                            "owner_tag": "leaked",
                            "status": "ACTIVE",
                            "metadata": {},
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        r_orph = _run_py(
            grader,
            "--offline",
            "--target",
            "solution",
            extra_env={"ADK_LAB_LEDGER_PATH": str(orphan)},
        )
        assert r_orph.returncode == 1 and "Ledger orphan violation" in r_orph.stdout, r_orph.stdout

    # 5. Live mode without --offline and without creds -> fail-closed rc=2
    r_live = _run_py(grader, "--target", "solution", clear_gcp=True)
    assert r_live.returncode == 2, f"Expected rc=2 fail-closed, got {r_live.returncode}: {r_live.stdout}"


def test_live_smoke_excludes_optional_spanner() -> None:
    """Confirm tests/live_smoke.txt includes M04-M07 safe targets and excludes l04_5 Spanner."""
    smoke_path = WORKSHOP_DIR / "tests" / "live_smoke.txt"
    entries = [
        line.strip()
        for line in smoke_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert len(entries) >= 8
    assert not any("l04_5_spanner" in e for e in entries), "Optional Spanner lesson l04_5 must be OFF live_smoke.txt"
    assert any("l05_4_model_armor_defense_in_depth" in e for e in entries)
    assert any("l07_2_capstone_governed_data_agent" in e for e in entries)
    for rel in entries:
        assert (WORKSHOP_DIR / rel).is_file(), f"live_smoke.txt target missing on disk: {rel}"
