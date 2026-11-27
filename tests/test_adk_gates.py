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
"""Unit tests for Phase 0 ADK verification gates, static guards, script runner, and supporting tools."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.conftest import make_unittest_loader, resolve_harness_path
from tools import (
    adk_lesson_diff,
    check_adk_snippets,
    check_retired_models,
    run_workshop_scripts,
    verify_workshop,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

ERI_HEADER = (
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n"
    "# SPDX-License-Identifier: Apache-2.0\n"
    "#\n"
    "# Licensed under the Apache License, Version 2.0 (the \"License\");\n"
    "# you may not use this file except in compliance with the License.\n"
    "\n"
)


def _make_lesson_readme(
    *,
    title: str = "Hello Agent",
    extra_walkthrough: str = "",
    extra_run: str = "",
    extra_body: str = "",
    include_license: bool = True,
    total_lines: int = 160,
) -> str:
    sections = [
        f"# {title}",
        "",
        "## 🎯 Why This Matters",
        "Learners build a clear, minimal TheLook analyst agent without hidden scaffolding.",
        "",
        "## 📋 Learning Objectives",
        "- Configure a declarative ADK agent cleanly.",
        "",
        "## 🧠 Intuition First",
        "An agent wraps a model, instructions, and typed tools into an explicit execution loop.",
        "",
        "## 🏗️ Architecture",
        "The user prompt enters the root agent and invokes tools deterministically.",
        "",
        "## 🔄 What Changed",
        "<!-- adk-lesson-diff:start -->",
        "```diff",
        "--- /dev/null",
        "+++ m01_demo/l01_1_hello/agent.py",
        "@@ -0,0 +1 @@",
        "+root_agent = object()",
        "```",
        "<!-- adk-lesson-diff:end -->",
        "",
        "## 🔍 Code Walkthrough",
        extra_walkthrough
        or "```python\n# illustrative\nroot_agent = Agent(name='hello')\n```",
        "",
        "## ▶️ Run It",
        extra_run or "```bash\nuv run python demo.py --offline\n```",
        "",
        "## 🧪 Break-It",
        "Remove a required argument to verify schema validation fails fast.",
        "",
        "## 💰 Cost & Cleanup",
        "Offline mode incurs \\$0.00. Live runs respect max_llm_calls and teardown.",
        "",
        "## ✏️ Exercise",
        "Implement the helper inside `exercise.py` and compare against `solution.py`.",
        "",
        "## 🔗 Builds On",
        "Builds directly on module setup and prepares the next lesson.",
        "",
        "## 📚 Official Documentation",
        "- [LLM Agents](https://adk.dev/agents/llm-agents/)",
        "",
        "## 🚀 Go Deeper",
        "- [Agents Guide](../../../../learning/16-agents-and-tool-use/README.md)",
    ]
    if extra_body:
        sections.extend(["", extra_body])
    if include_license:
        sections.extend(
            [
                "",
                "## 📜 License",
                "Copyright 2026 Eri Santos. Licensed under Apache-2.0.",
            ]
        )
    while len(sections) < total_lines:
        sections.append(f"Detailed walkthrough note line {len(sections) + 1} explaining the agent behavior.")
    return "\n".join(sections) + "\n"


def _make_marp_slides(slide_count: int = 10, total_lines: int = 145) -> str:
    lines = [
        "---",
        "marp: true",
        "theme: default",
        "paginate: true",
        "---",
        "",
        "# Slide 1 — Overview",
        "",
    ]
    for idx in range(2, slide_count + 1):
        lines.extend(["---", "", f"## Slide {idx}", f"Key concept bullet for slide {idx}.", ""])
    while len(lines) < total_lines:
        lines.append(f"Speaker notes detail line {len(lines) + 1}.")
    return "\n".join(lines) + "\n"


def _make_gold_adk_workshop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    slug: str = "google-adk-basics",
    include_web_app: bool = False,
) -> tuple[Path, list[Path]]:
    """Build a synthetic ADK workshop that passes all 13 `check_adk_gold_standard()` checks."""
    repo_root = tmp_path / "repo"
    learning_target = repo_root / "learning" / "16-agents-and-tool-use"
    learning_target.mkdir(parents=True, exist_ok=True)
    (learning_target / "README.md").write_text("# Agents\n", encoding="utf-8")

    wdir = repo_root / "workshops" / slug
    wdir.mkdir(parents=True, exist_ok=True)

    is_agentcli = slug == "google-adk-agentcli"
    capstone_name = "l01_2_capstone"
    web_dir_name = "studio" if slug == "google-adk-advanced" else ("console" if is_agentcli else None)
    web_port = 8086 if slug == "google-adk-advanced" else (8087 if is_agentcli else None)
    web_test_rel = (
        "tests/test_studio.py"
        if slug == "google-adk-advanced"
        else ("tests/test_console.py" if is_agentcli else None)
    )

    scaled_profiles = dict(verify_workshop.ADK_WORKSHOP_PROFILES)
    scaled_profiles[slug] = {
        "profile": "agentcli" if is_agentcli else "standard",
        "hubs": {"lectures": 1, "architectures": 2, "cheatsheets": 1, "slides": 1},
        "min_modules": 1,
        "min_lessons": 2,
        "capstones": frozenset({capstone_name}),
        "web_app_dir": web_dir_name if (include_web_app or web_dir_name is not None) else None,
        "web_app_port": web_port,
        "web_app_test": web_test_rel,
    }
    monkeypatch.setattr(verify_workshop, "ADK_WORKSHOP_PROFILES", scaled_profiles)

    scaled_stubs = dict(verify_workshop.ADK_LEGACY_STUB_DIRS)
    stub_rel = "modules/module_00_legacy" if is_agentcli else "simple_agent_00"
    scaled_stubs[slug] = (stub_rel,)
    monkeypatch.setattr(verify_workshop, "ADK_LEGACY_STUB_DIRS", scaled_stubs)

    # Root README + INSTRUCTOR_GUIDE
    (wdir / "README.md").write_text(
        f"# {slug}\n\n## License\n\nCopyright 2026 Eri Santos. Licensed under Apache-2.0.\n",
        encoding="utf-8",
    )
    (wdir / "INSTRUCTOR_GUIDE.md").write_text(
        "# Instructor Guide\n" + "\n".join(f"Guide line {i}" for i in range(225)) + "\n",
        encoding="utf-8",
    )

    # Reference Hubs
    for hub, files_spec in [
        ("lectures", [("01_foundations.md", 455)]),
        ("architectures", [("00_overview.md", 155), ("01_runtime.md", 145)]),
        ("cheatsheets", [("01_api.md", 125)]),
    ]:
        hdir = wdir / hub
        hdir.mkdir(parents=True, exist_ok=True)
        links = []
        for fname, nlines in files_spec:
            (hdir / fname).write_text(
                f"# {fname}\n" + "\n".join(f"Content line {i}" for i in range(nlines)) + "\n",
                encoding="utf-8",
            )
            links.append(f"- [{fname}]({fname})")
        (hdir / "README.md").write_text(f"# {hub}\n\n" + "\n".join(links) + "\n", encoding="utf-8")

    sdir = wdir / "slides"
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "01_deck.md").write_text(_make_marp_slides(10, 145), encoding="utf-8")
    (sdir / "README.md").write_text("# Slides\n\n- [Deck 1](01_deck.md)\n", encoding="utf-8")

    # Manifest + references/README.md
    manifest_url = "https://adk.dev/agents/llm-agents/"
    (wdir / "data").mkdir(parents=True, exist_ok=True)
    (wdir / "data" / "adk_docs_urls.json").write_text(
        json.dumps({"urls": [manifest_url]}, indent=2) + "\n",
        encoding="utf-8",
    )
    (wdir / "references").mkdir(parents=True, exist_ok=True)
    (wdir / "references" / "README.md").write_text(
        f"# References\n\n- [LLM Agents]({manifest_url})\n",
        encoding="utf-8",
    )

    # Curriculum module + 2 lessons
    mod_dir = wdir / "m01_demo"
    mod_dir.mkdir(parents=True, exist_ok=True)
    (mod_dir / "README.md").write_text(
        "# Module 01\n" + "\n".join(f"Module overview line {i}" for i in range(105)) + "\n",
        encoding="utf-8",
    )

    for lname in ("l01_1_hello", capstone_name):
        ldir = mod_dir / lname
        ldir.mkdir(parents=True, exist_ok=True)
        if not is_agentcli:
            (ldir / "__init__.py").write_text(ERI_HEADER + "from . import agent\n", encoding="utf-8")
            (ldir / "agent.py").write_text(
                ERI_HEADER + '"""Minimal lesson agent."""\n\nroot_agent = {"name": "hello"}\n',
                encoding="utf-8",
            )
        (ldir / "demo.py").write_text(ERI_HEADER + 'print("ok")\n', encoding="utf-8")
        (ldir / "exercise.py").write_text(ERI_HEADER + 'raise NotImplementedError("TODO")\n', encoding="utf-8")
        (ldir / "solution.py").write_text(ERI_HEADER + 'print("solved")\n', encoding="utf-8")
        (ldir / "offline_script.json").write_text(json.dumps({"turns": []}) + "\n", encoding="utf-8")
        if lname == capstone_name:
            (ldir / "grade.py").write_text(ERI_HEADER + 'print("PASS")\n', encoding="utf-8")
        (ldir / "README.md").write_text(_make_lesson_readme(title=lname), encoding="utf-8")

    # Moved-to stub directory
    stub_dir = wdir / stub_rel
    stub_dir.mkdir(parents=True, exist_ok=True)
    rel_target = "../../m01_demo/l01_1_hello/README.md" if "/" in stub_rel else "../m01_demo/l01_1_hello/README.md"
    (stub_dir / "README.md").write_text(
        f"# Moved\n\nThis lesson moved to [l01_1_hello]({rel_target}).\n",
        encoding="utf-8",
    )

    # Agentcli reference_app + eval dataset
    if is_agentcli:
        ref_pkg = wdir / "reference_app" / "app"
        ref_pkg.mkdir(parents=True, exist_ok=True)
        (ref_pkg / "agent.py").write_text(ERI_HEADER + 'root_agent = {"name": "ref"}\n', encoding="utf-8")
        eval_dir = wdir / "reference_app" / "tests" / "eval"
        eval_dir.mkdir(parents=True, exist_ok=True)
        (eval_dir / "thelook_eval.json").write_text(
            json.dumps(
                {
                    "eval_cases": [{"prompt": "Top products?"}],
                    "metrics_to_run": ["TOOL_USE_QUALITY", "FINAL_RESPONSE_QUALITY"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    # Web app (studio/ or console/)
    if web_dir_name and web_test_rel:
        app_dir = wdir / web_dir_name
        app_dir.mkdir(parents=True, exist_ok=True)
        (app_dir / "app.py").write_text(
            ERI_HEADER
            + f'def serve() -> None:\n    uvicorn_run(app, host="127.0.0.1", port={web_port})\n',
            encoding="utf-8",
        )
        (app_dir / "index.html").write_text(
            '<div role="alert" class="status-banner">Ready</div>\n',
            encoding="utf-8",
        )
        test_path = wdir / web_test_rel
        test_path.parent.mkdir(parents=True, exist_ok=True)
        (test_path).write_text(ERI_HEADER + "def test_placeholder() -> None:\n    assert True\n", encoding="utf-8")

    monkeypatch.setattr(verify_workshop, "check_adk_agent_loader", lambda *_a, **_kw: [])
    tracked = sorted(p for p in wdir.rglob("*") if p.is_file())
    return wdir, tracked


# ---------------------------------------------------------------------------
# 1. Static Guards (incl. Mandatory Negative Fixture #5: COPY .env)
# ---------------------------------------------------------------------------


def test_static_guards_new_hygiene_patterns(tmp_path: Path) -> None:
    clean_py = tmp_path / "demo.py"
    clean_py.write_text(ERI_HEADER + 'PROJECT = "your-gcp-project-id"\n', encoding="utf-8")
    clean_md = tmp_path / "README.md"
    clean_md.write_text(
        "# App\n\nUse `https://demo.corp.example.com` and bind `--host 127.0.0.1`.\n"
        "Cloud Run reserves `/healthz`, so expose `/health` instead.\n",
        encoding="utf-8",
    )
    clean_df = tmp_path / "Dockerfile"
    clean_df.write_text(
        "FROM python:3.12-slim\n"
        "COPY .env.example /app/.env.example\n"
        "HEALTHCHECK CMD curl -f http://localhost:8080/health || exit 1\n",
        encoding="utf-8",
    )
    assert verify_workshop.check_workshop_static_guards([clean_py, clean_md, clean_df]) == []

    # Mandatory Negative Fixture #5: Dockerfile COPY .env and wildcard COPY .env*
    bad_df = tmp_path / "Dockerfile.bad"
    bad_df.write_text("FROM python:3.12-slim\nCOPY .env ./.env\n", encoding="utf-8")
    errs_env = verify_workshop.check_workshop_static_guards([bad_df])
    assert any("COPY .env" in e for e in errs_env), errs_env

    bad_df_glob = tmp_path / "Dockerfile.glob"
    bad_df_glob.write_text("FROM python:3.12-slim\nCOPY .env* /app/\n", encoding="utf-8")
    errs_env_glob = verify_workshop.check_workshop_static_guards([bad_df_glob])
    assert any("COPY .env" in e for e in errs_env_glob), errs_env_glob

    # Dockerfile /healthz
    bad_df_hz = tmp_path / "app.dockerfile"
    bad_df_hz.write_text("HEALTHCHECK CMD curl -f http://localhost:8080/healthz\n", encoding="utf-8")
    errs_df_hz = verify_workshop.check_workshop_static_guards([bad_df_hz])
    assert any("/healthz" in e for e in errs_df_hz), errs_df_hz

    # Personal project IDs (dynamically constructed to keep git grep at 0)
    personal_proj_a = "sample-" + "prj-" + "dev"
    personal_proj_b = "eri" + "-bq-" + "work"
    for proj in (personal_proj_a, personal_proj_b):
        f = tmp_path / f"cfg_{proj}.yaml"
        f.write_text(f"project_id: {proj}\n", encoding="utf-8")
        errs = verify_workshop.check_workshop_static_guards([f])
        assert any("Personal GCP Project ID Guard" in e for e in errs), errs

    # Hardcoded 12-digit project number (synthetic, dynamically assembled)
    synthetic_proj_num = "1234" + "5678" + "9012"
    bad_num = tmp_path / "deploy.yaml"
    bad_num.write_text(f"name: projects/{synthetic_proj_num}/locations/global/apps/foo\n", encoding="utf-8")
    assert any("12-digit GCP Project Number" in e for e in verify_workshop.check_workshop_static_guards([bad_num]))

    # .corp hostname (non-example, synthetic, dynamically assembled)
    synthetic_corp_host = "demo.internal." + "corp"
    bad_corp = tmp_path / "host.yaml"
    bad_corp.write_text(f"endpoint: https://{synthetic_corp_host}/api\n", encoding="utf-8")
    assert any("Internal Corporate Marker" in e for e in verify_workshop.check_workshop_static_guards([bad_corp]))

    # README --host 0.0.0.0 and non-Dockerfile @app.get("/healthz") respect strict_runtime_hygiene
    bad_md = tmp_path / "bad_readme.md"
    bad_md.write_text("Run `uv run uvicorn app:app --host 0.0.0.0 --port 8000`.\n", encoding="utf-8")
    bad_py = tmp_path / "server.py"
    bad_py.write_text('@app.get("/healthz")\ndef health(): return {"ok": True}\n', encoding="utf-8")

    assert verify_workshop.check_workshop_static_guards([bad_md, bad_py], strict_runtime_hygiene=False) == []
    strict_errs = verify_workshop.check_workshop_static_guards([bad_md, bad_py], strict_runtime_hygiene=True)
    assert any("Local Server Host Guard" in e for e in strict_errs), strict_errs
    assert any("Cloud Run Reserved Health Path" in e for e in strict_errs), strict_errs


# ---------------------------------------------------------------------------
# 2. License Headers (Mandatory Negative Fixture #1)
# ---------------------------------------------------------------------------


def test_check_adk_license_headers_negative_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, tracked = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-basics")
    lesson_dirs = verify_workshop._iter_adk_lesson_dirs(wdir)
    assert verify_workshop.check_adk_license_headers(wdir, tracked, lesson_dirs) == []

    # Mandatory Negative Fixture #1: .py missing Eri Santos Apache-2.0 header
    bad_py = wdir / "m01_demo" / "l01_1_hello" / "demo.py"
    bad_py.write_text('print("missing license header")\n', encoding="utf-8")
    errs_py = verify_workshop.check_adk_license_headers(wdir, tracked, lesson_dirs)
    assert any("Missing required Eri Santos copyright line" in e for e in errs_py), errs_py
    assert any("Apache-2.0" in e for e in errs_py), errs_py

    # Restore .py, remove ## License from lesson README.md
    bad_py.write_text(ERI_HEADER + 'print("ok")\n', encoding="utf-8")
    bad_rm = wdir / "m01_demo" / "l01_1_hello" / "README.md"
    bad_rm.write_text(_make_lesson_readme(include_license=False), encoding="utf-8")
    errs_rm = verify_workshop.check_adk_license_headers(wdir, tracked, lesson_dirs)
    assert any("Missing '## License' section" in e for e in errs_rm), errs_rm


# ---------------------------------------------------------------------------
# 3. Folder Naming Invariant (Mandatory Negative Fixture #2: 01_1_bad_name)
# ---------------------------------------------------------------------------


def test_check_adk_folder_names_digit_leading_negative_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, _ = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-basics")
    assert verify_workshop.check_adk_folder_names("google-adk-basics", wdir) == []

    # Mandatory Negative Fixture #2: digit-leading lesson folder, top-level digit folder, and dot folder
    (wdir / "m01_demo" / "01_1_bad_name").mkdir()
    (wdir / "01_1_bad_name").mkdir()
    (wdir / "m01_demo" / "01.1_bad").mkdir()

    errs = verify_workshop.check_adk_folder_names("google-adk-basics", wdir)
    joined = "\n".join(errs)
    assert "01_1_bad_name" in joined
    assert "01.1_bad" in joined
    assert len(errs) == 3


# ---------------------------------------------------------------------------
# 4. Web App Safety (Mandatory Negative Fixture #3: alert() / confirm() / prompt())
# ---------------------------------------------------------------------------


def test_check_adk_web_app_safety_native_dialog_negative_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, _ = _make_gold_adk_workshop(
        tmp_path, monkeypatch, slug="google-adk-advanced", include_web_app=True
    )
    assert verify_workshop.check_adk_web_app_safety("google-adk-advanced", wdir) == []

    # Mandatory Negative Fixture #3: alert(, window.confirm(, prompt(, and host="0.0.0.0"
    (wdir / "studio" / "index.html").write_text(
        "<script>alert('hi'); window.confirm('ok?'); prompt('name');</script>\n",
        encoding="utf-8",
    )
    (wdir / "studio" / "app.py").write_text(
        ERI_HEADER + 'uvicorn.run(app, host="0.0.0.0", port=8086)\n',
        encoding="utf-8",
    )
    errs = verify_workshop.check_adk_web_app_safety("google-adk-advanced", wdir)
    joined = "\n".join(errs)
    assert "Prohibited native browser dialog" in joined
    assert "alert(" in joined
    assert "Prohibited web server bind host='0.0.0.0'" in joined

    # Also verify console/ in google-adk-agentcli (including globalThis.alert and self.confirm)
    wdir_cli, _ = _make_gold_adk_workshop(
        tmp_path / "cli", monkeypatch, slug="google-adk-agentcli", include_web_app=True
    )
    assert verify_workshop.check_adk_web_app_safety("google-adk-agentcli", wdir_cli) == []
    (wdir_cli / "console" / "app.js").write_text(
        'function notify() {\n  globalThis.alert("hi");\n  self.confirm("delete?");\n}\n',
        encoding="utf-8",
    )
    cli_errs = verify_workshop.check_adk_web_app_safety("google-adk-agentcli", wdir_cli)
    cli_joined = "\n".join(cli_errs)
    assert "globalThis.alert(" in cli_joined, cli_errs
    assert "self.confirm(" in cli_joined, cli_errs

    # Env-fallback bind host="0.0.0.0" caught; safe env-fallback + Python self.confirm() allowed
    (wdir / "studio" / "index.html").write_text("<main>ok</main>\n", encoding="utf-8")
    (wdir / "studio" / "app.py").write_text(
        ERI_HEADER + 'import os\nuvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=8086)\n',
        encoding="utf-8",
    )
    env_errs = verify_workshop.check_adk_web_app_safety("google-adk-advanced", wdir)
    assert any("Prohibited web server bind host='0.0.0.0'" in e for e in env_errs), env_errs

    (wdir / "studio" / "app.py").write_text(
        ERI_HEADER
        + 'import os\nclass Handler:\n    def run(self):\n        return self.confirm()\n'
        + 'uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=8086)\n',
        encoding="utf-8",
    )
    assert verify_workshop.check_adk_web_app_safety("google-adk-advanced", wdir) == []


# ---------------------------------------------------------------------------
# 5. ADK Citation Markers (Mandatory Negative Fixture #4: [1328])
# ---------------------------------------------------------------------------


def test_check_adk_citation_markers_negative_fixture() -> None:
    clean_md = (
        "# Lesson\n\n"
        "Inline code `[1328]`, link [2026](https://example.com), and math $x_{[1328]} = 1$.\n"
        "```text\n"
        "Quoted citation [1328] inside a code fence is ignored.\n"
        "```\n"
    )
    assert verify_workshop.check_adk_citation_markers(clean_md, "clean.md") == []

    # Mandatory Negative Fixture #4: raw [1328] and comma-separated [1328, 1329] citation markers
    bad_md = "# Lesson\n\nADK supports modular sessions [1328], artifacts [206], and memory [1328, 1329].\n"
    errs = verify_workshop.check_adk_citation_markers(bad_md, "workshops/google-adk-basics/README.md")
    assert len(errs) == 3
    assert "[1328]" in errs[0]
    assert "[206]" in errs[1]
    assert "[1328, 1329]" in errs[2]

    # Verify apache-spark-ml is NOT subject to check_adk_citation_markers via static guards
    assert not verify_workshop.is_adk_gold_standard("apache-spark-ml", force=True)


# ---------------------------------------------------------------------------
# 6. ADK_GOLD_STANDARD Flag & Force Override
# ---------------------------------------------------------------------------


def test_adk_gold_standard_flag_and_force_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slugs = (
        "google-adk-basics",
        "google-adk-intermediate",
        "google-adk-advanced",
        "google-adk-agentcli",
    )
    for slug in slugs:
        assert isinstance(verify_workshop.ADK_GOLD_STANDARD[slug], bool)
        monkeypatch.setitem(verify_workshop.ADK_GOLD_STANDARD, slug, False)
        assert verify_workshop.is_adk_gold_standard(slug) is False
        assert verify_workshop.is_adk_gold_standard(slug, force=True) is True
        assert verify_workshop.ADK_GOLD_STANDARD[slug] is False

    monkeypatch.setenv("ADK_FORCE_GOLD_STANDARD", "1")
    assert verify_workshop.is_adk_gold_standard("google-adk-basics") is True
    assert verify_workshop.ADK_GOLD_STANDARD["google-adk-basics"] is False
    monkeypatch.delenv("ADK_FORCE_GOLD_STANDARD", raising=False)

    # Un-upgraded synthetic basics workshop passes when flag=False & force=False,
    # fails when force=True or flag=True.
    fake_repo = tmp_path / "repo"
    ws = fake_repo / "workshops" / "google-adk-basics"
    ws.mkdir(parents=True)
    (ws / "README.md").write_text("# Legacy Basics\n", encoding="utf-8")
    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: "workshops/google-adk-basics/README.md\n",
    )
    assert verify_workshop.verify_single_workshop("google-adk-basics", skip_scripts=True) is True
    assert (
        verify_workshop.verify_single_workshop(
            "google-adk-basics", skip_scripts=True, force_adk_gold_standard=True
        )
        is False
    )
    monkeypatch.setitem(verify_workshop.ADK_GOLD_STANDARD, "google-adk-basics", True)
    assert verify_workshop.is_adk_gold_standard("google-adk-basics") is True
    assert verify_workshop.verify_single_workshop("google-adk-basics", skip_scripts=True) is False


# ---------------------------------------------------------------------------
# 7. Hubs, Marp Slides, Instructor Guide & Module README Minimums
# ---------------------------------------------------------------------------


def test_adk_hubs_and_line_minimums(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, tracked = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-basics")
    assert verify_workshop.check_adk_gold_standard("google-adk-basics", wdir, tracked) == []

    # Short lecture (<450 lines)
    (wdir / "lectures" / "01_foundations.md").write_text("# Short\n" * 10, encoding="utf-8")
    assert any("Lecture depth violation" in e for e in verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir))

    # Missing slides/README.md and <10 slides + missing Marp frontmatter
    (wdir / "slides" / "README.md").unlink()
    (wdir / "slides" / "01_deck.md").write_text("# Plain slide\n" * 145, encoding="utf-8")
    errs_slides = verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir)
    assert any("Missing hub index README.md in 'slides/'" in e for e in errs_slides)
    assert any("Missing Marp YAML frontmatter" in e for e in errs_slides)

    # Valid frontmatter but only 3 slides (<10)
    (wdir / "slides" / "01_deck.md").write_text(_make_marp_slides(slide_count=3, total_lines=145), encoding="utf-8")
    errs_slide_cnt = verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir)
    assert any("< 10 minimum" in e for e in errs_slide_cnt)

    # Short INSTRUCTOR_GUIDE.md (<220) and short module README.md (<100)
    (wdir / "INSTRUCTOR_GUIDE.md").write_text("# Short guide\n" * 20, encoding="utf-8")
    (wdir / "m01_demo" / "README.md").write_text("# Short module\n" * 20, encoding="utf-8")
    errs_depth = verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir)
    assert any("INSTRUCTOR_GUIDE.md depth violation" in e for e in errs_depth)
    assert any("Module README.md depth violation" in e for e in errs_depth)


# ---------------------------------------------------------------------------
# 8. Bundle Completeness & agent.py Simplicity Budget
# ---------------------------------------------------------------------------


def test_adk_bundle_completeness_and_simplicity_budget(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, _ = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-basics")
    lesson_dirs = verify_workshop._iter_adk_lesson_dirs(wdir)
    assert verify_workshop.check_adk_bundles_and_simplicity("google-adk-basics", wdir, lesson_dirs) == []

    # Missing offline_script.json
    l1 = wdir / "m01_demo" / "l01_1_hello"
    (l1 / "offline_script.json").unlink()
    errs = verify_workshop.check_adk_bundles_and_simplicity("google-adk-basics", wdir, lesson_dirs)
    assert any("offline_script.json" in e for e in errs)
    (l1 / "offline_script.json").write_text('{"turns": []}\n', encoding="utf-8")

    # 61 logical lines in standard agent.py (docstrings & comments excluded)
    sixty_one = ERI_HEADER + '"""Docstring\nspanning lines.\n"""\n' + "".join(f"x_{i} = {i}\n" for i in range(61))
    assert verify_workshop.count_python_logical_lines(sixty_one) == 61
    (l1 / "agent.py").write_text(sixty_one, encoding="utf-8")
    errs_61 = verify_workshop.check_adk_bundles_and_simplicity("google-adk-basics", wdir, lesson_dirs)
    assert any("Simplicity budget violation (61 logical lines > 60 max)" in e for e in errs_61)

    # try/except and ADK_OFFLINE branch in agent.py
    (l1 / "agent.py").write_text(
        ERI_HEADER + 'import os\ntry:\n    flag = os.getenv("ADK_OFFLINE")\nexcept Exception:\n    flag = None\n',
        encoding="utf-8",
    )
    errs_try = verify_workshop.check_adk_bundles_and_simplicity("google-adk-basics", wdir, lesson_dirs)
    assert any("Prohibited try/except" in e for e in errs_try)
    assert any("ADK_OFFLINE" in e for e in errs_try)

    # from adk_lab import offline, fakes in agent.py
    (l1 / "agent.py").write_text(
        ERI_HEADER + "from adk_lab import offline, fakes\n",
        encoding="utf-8",
    )
    errs_from = verify_workshop.check_adk_bundles_and_simplicity("google-adk-basics", wdir, lesson_dirs)
    assert any("adk_lab.offline" in e for e in errs_from), errs_from
    assert any("adk_lab.fakes" in e for e in errs_from), errs_from

    # Short lesson README (<150) & missing required section
    (l1 / "README.md").write_text("# Short\n\n## Why This Matters\nShort.\n", encoding="utf-8")
    errs_rm = verify_workshop.check_adk_bundles_and_simplicity("google-adk-basics", wdir, lesson_dirs)
    assert any("Lesson README depth violation" in e for e in errs_rm)
    assert any("Missing required lesson section '## Break-It'" in e for e in errs_rm)

    # Agentcli: valid reference_app without per-lesson agent.py; adding per-lesson agent.py fails
    wdir_cli, _ = _make_gold_adk_workshop(tmp_path / "cli", monkeypatch, slug="google-adk-agentcli")
    cli_lessons = verify_workshop._iter_adk_lesson_dirs(wdir_cli)
    assert verify_workshop.check_adk_bundles_and_simplicity("google-adk-agentcli", wdir_cli, cli_lessons) == []
    (wdir_cli / "m01_demo" / "l01_1_hello" / "agent.py").write_text(ERI_HEADER + "root_agent = 1\n", encoding="utf-8")
    errs_cli = verify_workshop.check_adk_bundles_and_simplicity("google-adk-agentcli", wdir_cli, cli_lessons)
    assert any("Per-lesson agent.py is prohibited" in e for e in errs_cli)


# ---------------------------------------------------------------------------
# 9. Anti-Fake & Correctness AST Lint
# ---------------------------------------------------------------------------


def test_adk_anti_fake_and_correctness_ast_lint(tmp_path: Path) -> None:
    clean_src = (
        "def inspect(event):\n"
        "    if callable(event.is_final_response) and event.is_final_response():\n"
        "        return getattr(event, 'is_final_response', None)\n"
        "    return None\n"
    )
    assert verify_workshop.check_adk_python_ast(clean_src, "clean.py", is_lesson_file=True) == []

    bad_src = (
        "import sys\n"
        "sys.path.insert(0, '../google-adk-shared')\n"
        "has_api_key = True\n"
        "class SimulatedGateway:\n"
        "    pass\n"
        "def run(event):\n"
        "    try:\n"
        "        if event.is_final_response:\n"
        "            return 'done'\n"
        "    except Exception:\n"
        "        print('Simulated fallback response')\n"
    )
    errs = verify_workshop.check_adk_python_ast(bad_src, "bad.py", is_lesson_file=True)
    joined = "\n".join(errs)
    assert "has_api_key = True" in joined
    assert "simulated fallback inside except handler" in joined
    assert "SimulatedGateway" in joined
    assert "sys.path.insert" in joined
    assert "Uncalled 'is_final_response'" in joined

    # Also caught in lesson README Python fence via check_adk_snippets
    ldir = tmp_path / "l01_1_bad"
    ldir.mkdir()
    (ldir / "README.md").write_text(
        "# Lesson\n\n```python\nif event.is_final_response:\n    print('bug')\n```\n",
        encoding="utf-8",
    )
    snip_errs = check_adk_snippets.check_lesson_dir(ldir)
    assert any("Uncalled 'is_final_response'" in e for e in snip_errs), snip_errs

    # Simulated fallback returned as literal string or dict payload inside except handler is caught
    bad_ret_str = "def f():\n    try:\n        return 1\n    except Exception:\n        return '[Simulated] fallback'\n"
    bad_ret_dict = "def f():\n    try:\n        return 1\n    except Exception:\n        return {'mode': 'simulated'}\n"
    ok_raise = (
        "def f():\n    try:\n        return 1\n    except Exception as exc:\n"
        "        raise RuntimeError('Simulation requires --offline') from exc\n"
    )
    assert any(
        "simulated fallback inside except handler" in e
        for e in verify_workshop.check_adk_python_ast(bad_ret_str, "ret_str.py", is_lesson_file=True)
    )
    assert any(
        "simulated fallback inside except handler" in e
        for e in verify_workshop.check_adk_python_ast(bad_ret_dict, "ret_dict.py", is_lesson_file=True)
    )
    assert verify_workshop.check_adk_python_ast(ok_raise, "ok_raise.py", is_lesson_file=True) == []


# ---------------------------------------------------------------------------
# 10. Generalized Math Intuition Guard & Link-Text Alignment
# ---------------------------------------------------------------------------


def test_adk_math_intuition_guard_and_link_alignment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, tracked = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-basics")
    rm = wdir / "m01_demo" / "l01_1_hello" / "README.md"

    # Passes within budget when relative learning/ link exists
    rm.write_text(
        _make_lesson_readme(extra_body="Cost budget uses $k = 60$ and $$C = p \\cdot t$$."),
        encoding="utf-8",
    )
    assert verify_workshop.check_adk_math_intuition_guards([rm]) == []

    # Fails when formula exists without relative learning/ link
    rm_no_link = wdir / "m01_demo" / "l01_2_capstone" / "README.md"
    rm_no_link.write_text("# Capstone\n\nUses $k = 60$ without a relative link.\n", encoding="utf-8")
    errs_nolink = verify_workshop.check_adk_math_intuition_guards([rm_no_link])
    assert any("ADK math intuition guard violation" in e and "without a relative link" in e for e in errs_nolink)

    # Fails when >4 display blocks
    five_blocks = "\n\n".join(f"$$x_{i} = y_{i}$$" for i in range(5))
    rm.write_text(_make_lesson_readme(extra_body=five_blocks), encoding="utf-8")
    errs_disp = verify_workshop.check_adk_math_intuition_guards([rm])
    assert any("5 display math blocks exceeds budget 4" in e for e in errs_disp)

    # Link-text alignment catches URL mismatch & root link with specific topic label
    rm.write_text(
        _make_lesson_readme(
            extra_body=(
                "- [https://adk.dev/evaluation/](https://adk.dev/)\n"
                "- [Evaluation](https://adk.dev/)\n"
                "- [ADK Documentation](https://adk.dev/)\n"
            )
        ),
        encoding="utf-8",
    )
    link_errs = verify_workshop._check_adk_snippets_and_links(wdir, tracked, [])
    assert any("Link-text URL mismatch" in e for e in link_errs), link_errs
    assert any("Specific topic label 'Evaluation'" in e for e in link_errs), link_errs
    assert not any("ADK Documentation" in e for e in link_errs), link_errs


# ---------------------------------------------------------------------------
# 11. URL Manifest, Moved-To Stubs & AgentLoader
# ---------------------------------------------------------------------------


def test_adk_url_manifest_stubs_and_agent_loader(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, tracked = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-basics")
    assert verify_workshop._check_adk_url_manifest(wdir, tracked) == []
    assert verify_workshop.check_adk_moved_stubs("google-adk-basics", wdir) == []

    # Missing URL in references/README.md
    (wdir / "references" / "README.md").write_text("# References\n\nEmpty.\n", encoding="utf-8")
    manifest_errs = verify_workshop._check_adk_url_manifest(wdir, tracked)
    assert any("references/README.md" in e for e in manifest_errs), manifest_errs

    # Stub dir with leftover agent.py
    stub = wdir / "simple_agent_00"
    (stub / "agent.py").write_text(ERI_HEADER + "x = 1\n", encoding="utf-8")
    stub_errs = verify_workshop.check_adk_moved_stubs("google-adk-basics", wdir)
    assert any("must contain only ['README.md']" in e for e in stub_errs), stub_errs
    (stub / "agent.py").unlink()

    # Stub dir with broken link
    (stub / "README.md").write_text("# Moved\n\nSee [Broken](../missing_dir/README.md).\n", encoding="utf-8")
    broken_stub_errs = verify_workshop.check_adk_moved_stubs("google-adk-basics", wdir)
    assert any("relative Markdown link resolving on disk" in e for e in broken_stub_errs), broken_stub_errs

    # AgentLoader subprocess wrapper handling pass vs leaked hub / failure
    monkeypatch.undo()
    lesson_dirs = verify_workshop._iter_adk_lesson_dirs(wdir)

    def _fake_ok_run(*_a: object, **_kw: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=["py"], returncode=0, stdout='{"errors": []}\n', stderr="")

    monkeypatch.setattr(verify_workshop.subprocess, "run", _fake_ok_run)
    assert verify_workshop.check_adk_agent_loader("google-adk-basics", wdir, lesson_dirs) == []

    def _fake_bad_run(*_a: object, **_kw: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=["py"],
            returncode=0,
            stdout='{"errors": ["leaked non-lesson directory \'lectures\'", "failed loading \'m01_demo.l01_1_hello\'"]}\n',
            stderr="",
        )

    monkeypatch.setattr(verify_workshop.subprocess, "run", _fake_bad_run)
    loader_errs = verify_workshop.check_adk_agent_loader("google-adk-basics", wdir, lesson_dirs)
    assert len(loader_errs) == 2
    assert "lectures" in loader_errs[0]


# ---------------------------------------------------------------------------
# 12. Agentcli CLI Flags & Eval Schema
# ---------------------------------------------------------------------------


def test_agentcli_cli_flags_and_eval_schema(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wdir, tracked = _make_gold_adk_workshop(tmp_path, monkeypatch, slug="google-adk-agentcli")
    assert verify_workshop.check_agentcli_cli_and_eval_schema(wdir, tracked) == []

    # Inject bad CLI flags & fictional SQL table
    bad_cmd = wdir / "m01_demo" / "l01_1_hello" / "README.md"
    bad_cmd.write_text(
        "agents-cli deploy cloudrun --registration-mode a2a --trace_to_cloud\n",
        encoding="utf-8",
    )
    bad_sql = wdir / "m01_demo" / "l01_1_hello" / "query.sql"
    bad_sql.write_text("SELECT * FROM agent_runs;\n", encoding="utf-8")
    # Inject bad eval JSON with legacy trajectory_match and missing eval_cases
    eval_file = wdir / "reference_app" / "tests" / "eval" / "thelook_eval.json"
    eval_file.write_text(json.dumps({"metrics": ["trajectory_match"]}), encoding="utf-8")

    tracked_updated = sorted(p for p in wdir.rglob("*") if p.is_file())
    errs = verify_workshop.check_agentcli_cli_and_eval_schema(wdir, tracked_updated)
    joined = "\n".join(errs)
    assert "deprecated positional deploy target" in joined
    assert "--registration-mode" in joined
    assert "--trace_to_cloud" in joined
    assert "agent_runs" in joined
    assert "trajectory_match" in joined
    assert "eval_cases" in joined


# ---------------------------------------------------------------------------
# 13. Gate 6 Deprecation Allowlist Transition & Serialized --live-gcp Smoke
# ---------------------------------------------------------------------------


def test_gate6_deprecation_allowlist_and_live_gcp_smoke(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_repo = tmp_path / "repo"
    ws = fake_repo / "workshops" / "google-adk-intermediate"
    ws.mkdir(parents=True)
    (ws / "README.md").write_text("# Intermediate\n", encoding="utf-8")
    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: "workshops/google-adk-intermediate/README.md\n",
    )

    def _make_report(scripts_with_warnings: list[tuple[str, list[str]]]) -> dict[str, object]:
        return {
            "workshop": "google-adk-intermediate",
            "python": sys.executable,
            "total_scripts": len(scripts_with_warnings),
            "counts": {"PASS": len(scripts_with_warnings), "EXERCISE_STUB": 0, "FAIL": 0, "TIMEOUT": 0},
            "lesson_deprecation_warnings": sum(len(w) for _, w in scripts_with_warnings),
            "results": [
                {
                    "script": s,
                    "args": [],
                    "status": "PASS",
                    "returncode": 0,
                    "elapsed_sec": 0.01,
                    "deprecation_warnings": w,
                    "output_tail": "",
                }
                for s, w in scripts_with_warnings
            ],
        }

    # Legacy mode (ADK_GOLD_STANDARD False): allows legacy 3 folders
    monkeypatch.setitem(verify_workshop.ADK_GOLD_STANDARD, "google-adk-intermediate", False)
    legacy_rep = _make_report(
        [
            ("workshops/google-adk-intermediate/sequential_agent_00/agent_noweb.py", ["SequentialAgent deprecated"]),
            ("workshops/google-adk-intermediate/parallel_agent_00_googlesearch_outputkey/agent_noweb.py", ["ParallelAgent deprecated"]),
            ("workshops/google-adk-intermediate/loop_agent_00_deprecated/agent_noweb.py", ["LoopAgent deprecated"]),
        ]
    )
    monkeypatch.setattr(run_workshop_scripts, "run_workshop", lambda *_a, **_kw: legacy_rep)
    assert verify_workshop.verify_single_workshop("google-adk-intermediate", skip_scripts=False) is True

    # Gold mode (force_adk_gold_standard=True): transitions allowlist to m90_* appendix
    monkeypatch.setattr(verify_workshop, "check_adk_gold_standard", lambda *_a, **_kw: [])
    gold_rep = _make_report(
        [
            ("workshops/google-adk-intermediate/m90_appendix_legacy_agent_migration/l90_1_sequential_agent/demo.py", ["SequentialAgent deprecated"]),
            ("workshops/google-adk-intermediate/m90_appendix_legacy_agent_migration/l90_2_parallel_agent/demo.py", ["ParallelAgent deprecated"]),
            ("workshops/google-adk-intermediate/m90_appendix_legacy_agent_migration/l90_3_loop_agent/demo.py", ["LoopAgent deprecated"]),
        ]
    )
    monkeypatch.setattr(run_workshop_scripts, "run_workshop", lambda *_a, **_kw: gold_rep)
    assert (
        verify_workshop.verify_single_workshop(
            "google-adk-intermediate", skip_scripts=False, force_adk_gold_standard=True
        )
        is True
    )

    # Fails if one of the 3 m90_* appendix lessons does not emit DeprecationWarning
    missing_one_rep = _make_report(
        [
            ("workshops/google-adk-intermediate/m90_appendix_legacy_agent_migration/l90_1_sequential_agent/demo.py", ["SequentialAgent deprecated"]),
            ("workshops/google-adk-intermediate/m90_appendix_legacy_agent_migration/l90_2_parallel_agent/demo.py", ["ParallelAgent deprecated"]),
            ("workshops/google-adk-intermediate/m90_appendix_legacy_agent_migration/l90_3_loop_agent/demo.py", []),
        ]
    )
    monkeypatch.setattr(run_workshop_scripts, "run_workshop", lambda *_a, **_kw: missing_one_rep)
    assert (
        verify_workshop.verify_single_workshop(
            "google-adk-intermediate", skip_scripts=False, force_adk_gold_standard=True
        )
        is False
    )

    # Fails on unexpected non-appendix deprecation or VertexAiCodeExecutor deprecation
    bad_exec_rep = _make_report(
        [
            ("workshops/google-adk-intermediate/m01_mod/l01_1_lesson/demo.py", ["VertexAiCodeExecutor deprecated"]),
        ]
    )
    monkeypatch.setattr(run_workshop_scripts, "run_workshop", lambda *_a, **_kw: bad_exec_rep)
    assert (
        verify_workshop.verify_single_workshop(
            "google-adk-intermediate", skip_scripts=False, force_adk_gold_standard=True
        )
        is False
    )

    # Serialized --live-gcp smoke runner
    smoke_ws = tmp_path / "live_ws"
    (smoke_ws / "tests").mkdir(parents=True)
    demo_dir = smoke_ws / "m01_demo" / "l01_1_hello"
    demo_dir.mkdir(parents=True)
    (demo_dir / "demo.py").write_text('print("live ok")\n', encoding="utf-8")
    (smoke_ws / "tests" / "live_smoke.txt").write_text("# comment\nm01_demo/l01_1_hello\n", encoding="utf-8")

    seen_calls: list[tuple[list[str], dict[str, str]]] = []

    def _fake_live_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen_calls.append((cmd, dict(kwargs["env"])))  # type: ignore[arg-type]
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="ok\n", stderr="")

    monkeypatch.setattr(verify_workshop.subprocess, "run", _fake_live_run)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-live-project-123")
    monkeypatch.setenv("ADK_OFFLINE", "1")
    monkeypatch.delenv("ADK_LAB_LEDGER_PATH", raising=False)
    ok, results = verify_workshop.run_adk_live_smoke("google-adk-basics", smoke_ws)
    assert ok is True
    assert len(results) == 1
    assert "--offline" not in seen_calls[0][0]
    assert "ADK_OFFLINE" not in seen_calls[0][1]
    assert seen_calls[0][1]["GOOGLE_GENAI_USE_ENTERPRISE"] == "TRUE"
    assert seen_calls[0][1]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "false"
    assert seen_calls[0][1]["ADK_LAB_LEDGER_PATH"] == str(smoke_ws.resolve() / ".adk_lab_state.json")

    # Preserves explicit ADK_LAB_LEDGER_PATH caller override
    custom_ledger = str(tmp_path / "custom_ledger.json")
    monkeypatch.setenv("ADK_LAB_LEDGER_PATH", custom_ledger)
    ok_custom, _ = verify_workshop.run_adk_live_smoke("google-adk-basics", smoke_ws)
    assert ok_custom is True
    assert seen_calls[1][1]["ADK_LAB_LEDGER_PATH"] == custom_ledger

    # Rejects optional Spanner lesson on live_smoke.txt by default
    spanner_dir = smoke_ws / "m04_data" / verify_workshop.ADK_SPANNER_OPTIONAL_LESSON
    spanner_dir.mkdir(parents=True)
    (spanner_dir / "demo.py").write_text('print("spanner")\n', encoding="utf-8")
    (smoke_ws / "tests" / "live_smoke.txt").write_text(
        f"m04_data/{verify_workshop.ADK_SPANNER_OPTIONAL_LESSON}\n",
        encoding="utf-8",
    )
    ok_spanner, _ = verify_workshop.run_adk_live_smoke("google-adk-advanced", smoke_ws)
    assert ok_spanner is False


# ---------------------------------------------------------------------------
# 14. run_workshop_scripts ADK Discovery, Exclusions & Ledger Isolation
# ---------------------------------------------------------------------------


def test_run_workshop_scripts_adk_discovery_and_exclusions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_repo = tmp_path / "repo"
    wdir = fake_repo / "workshops" / "google-adk-advanced"
    monkeypatch.setattr(run_workshop_scripts, "REPO_ROOT", fake_repo)

    files = [
        "workshops/google-adk-advanced/m01_mod/l01_1_new/demo.py",
        "workshops/google-adk-advanced/m01_mod/l01_1_new/solution.py",
        "workshops/google-adk-advanced/m01_mod/l01_1_new/grade.py",
        "workshops/google-adk-advanced/m01_mod/l01_1_new/exercise.py",
        "workshops/google-adk-advanced/m00_setup/verify_environment.py",
        "workshops/google-adk-advanced/legacy_dir/agent_noweb.py",
        "workshops/google-adk-advanced/legacy_dir/solution.py",
        "workshops/google-adk-advanced/adk_lab/demo.py",
        "workshops/google-adk-advanced/studio/demo.py",
        "workshops/google-adk-advanced/console/demo.py",
        "workshops/google-adk-advanced/reference_app/demo.py",
        "workshops/google-adk-advanced/infra/demo.py",
        "workshops/google-adk-advanced/tests/demo.py",
    ]
    for rel in files:
        p = fake_repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('print("ok")\n', encoding="utf-8")

    monkeypatch.setattr(
        run_workshop_scripts.subprocess,
        "check_output",
        lambda *_a, **_kw: "\n".join(files),
    )
    items = run_workshop_scripts.discover_scripts(wdir)
    by_rel = {p.relative_to(fake_repo).as_posix(): (args, allow_ni) for p, args, allow_ni in items}

    assert by_rel["workshops/google-adk-advanced/m01_mod/l01_1_new/demo.py"] == (["--offline"], False)
    assert by_rel["workshops/google-adk-advanced/m01_mod/l01_1_new/solution.py"] == (["--offline"], False)
    assert by_rel["workshops/google-adk-advanced/m01_mod/l01_1_new/grade.py"] == (["--offline"], False)
    assert by_rel["workshops/google-adk-advanced/m01_mod/l01_1_new/exercise.py"] == ([], True)
    assert by_rel["workshops/google-adk-advanced/m00_setup/verify_environment.py"] == (["--offline"], False)
    assert by_rel["workshops/google-adk-advanced/legacy_dir/agent_noweb.py"] == ([], False)
    assert by_rel["workshops/google-adk-advanced/legacy_dir/solution.py"] == ([], False)
    for excluded in ("adk_lab", "studio", "console", "reference_app", "infra", "tests"):
        assert f"workshops/google-adk-advanced/{excluded}/demo.py" not in by_rel

    # Ephemeral ADK_LAB_LEDGER_PATH isolation and cleanup (including .lock)
    monkeypatch.delenv("ADK_LAB_LEDGER_PATH", raising=False)
    ledger_probe = fake_repo / "workshops" / "google-adk-basics" / "m01_demo" / "l01_1_hello" / "demo.py"
    ledger_probe.parent.mkdir(parents=True, exist_ok=True)
    record_file = tmp_path / "captured_ledger_path.txt"
    ledger_probe.write_text(
        "import os, pathlib\n"
        "lp = os.environ['ADK_LAB_LEDGER_PATH']\n"
        f"pathlib.Path({str(record_file)!r}).write_text(lp, encoding='utf-8')\n"
        "pathlib.Path(lp + '.lock').write_text('lock', encoding='utf-8')\n",
        encoding="utf-8",
    )
    res = run_workshop_scripts.run_one(sys.executable, ledger_probe, [], False, timeout_sec=15)
    assert res["status"] == "PASS"
    captured_path = Path(record_file.read_text(encoding="utf-8").strip())
    assert not captured_path.exists()
    assert not Path(f"{captured_path}.lock").exists()


# ---------------------------------------------------------------------------
# 15. Retired Model Display Names & adk_link_map.json True Deep Links
# ---------------------------------------------------------------------------


def test_retired_models_display_names_and_adk_link_map_deep_links(tmp_path: Path) -> None:
    prose = tmp_path / "notes.md"
    disp_25_flash = "Gemini" + " 2.5 Flash"
    disp_25_pro_lower = "gemini" + " 2.5 pro"
    disp_20_flash = "Gemini" + " 2.0 Flash"
    disp_15_pro = "Gemini" + " 1.5 Pro"
    disp_15_flash = "Gemini" + " 1.5 Flash"
    prose.write_text(
        f"Legacy models: {disp_25_flash}, {disp_25_pro_lower}, {disp_20_flash}, "
        f"{disp_15_pro}, {disp_15_flash}.\n",
        encoding="utf-8",
    )

    # Default mode ignores display names (zero non-ADK regression)
    default_pats = check_retired_models.load_retired_models()
    assert check_retired_models.scan_file(prose, default_pats) == []

    # Opt-in mode catches all display names case-insensitively (single file and external dir)
    full_pats = check_retired_models.load_retired_models(include_display_names=True)
    hits = check_retired_models.scan_file(prose, full_pats, case_insensitive=True)
    assert len(hits) == 1
    assert disp_25_flash in hits[0][1]
    assert check_retired_models.main(["--include-display-names", str(prose)]) == 1
    assert check_retired_models.main([str(prose)]) == 0
    assert check_retired_models.main(["--include-display-names", str(tmp_path)]) == 1
    assert check_retired_models.main([str(tmp_path)]) == 0

    # Verify every target in tools/adk_link_map.json is a true deep link (no root or coarse parent remaps)
    link_map = json.loads((REPO_ROOT / "tools" / "adk_link_map.json").read_text(encoding="utf-8"))
    assert len(link_map) == 36
    assert "https://adk.dev/mcp/" not in link_map
    coarse_parents = {
        "https://adk.dev/",
        "https://adk.dev/agents/",
        "https://adk.dev/tools-custom/",
        "https://adk.dev/sessions/",
        "https://adk.dev/workflows/",
        "https://adk.dev/a2a/",
        "https://adk.dev/events/",
    }
    for src_url, dst_url in link_map.items():
        assert dst_url.startswith("https://adk.dev/"), f"Non-adk target for {src_url}: {dst_url}"
        assert dst_url not in coarse_parents, f"Coarse parent remap for {src_url}: {dst_url}"


# ---------------------------------------------------------------------------
# 16. adk_lesson_diff.py & check_adk_snippets.py
# ---------------------------------------------------------------------------


def test_adk_lesson_diff_and_check_adk_snippets(tmp_path: Path) -> None:
    wdir = tmp_path / "google-adk-basics"
    l1 = wdir / "m01_demo" / "l01_1_hello"
    l2 = wdir / "m01_demo" / "l01_2_tools"
    l1.mkdir(parents=True)
    l2.mkdir(parents=True)

    (l1 / "agent.py").write_text(
        ERI_HEADER + 'from google.adk.agents import Agent\nroot_agent = Agent(name="hello")\n',
        encoding="utf-8",
    )
    (l1 / "demo.py").write_text(ERI_HEADER + 'print("ok")\n', encoding="utf-8")
    (l1 / "root_agent.yaml").write_text("name: hello\nmodel: gemini-3.1-flash-lite-preview\n", encoding="utf-8")
    (l1 / "README.md").write_text(
        "# Lesson 1\n\n## What Changed\n\nInitial agent.\n\n"
        "## Code Walkthrough\n\n"
        "```python\nfrom google.adk.agents import Agent\nroot_agent = Agent(name='hello')\n```\n\n"
        "```yaml\nname: hello\nmodel: gemini-3.1-flash-lite-preview\n```\n\n"
        "## Run It\n\n```bash\nuv run python demo.py --offline\n```\n",
        encoding="utf-8",
    )

    (l2 / "agent.py").write_text(
        ERI_HEADER + 'from google.adk.agents import Agent\ndef greet(): return "hi"\nroot_agent = Agent(name="tools", tools=[greet])\n',
        encoding="utf-8",
    )
    (l2 / "demo.py").write_text(ERI_HEADER + 'print("ok")\n', encoding="utf-8")
    (l2 / "README.md").write_text(
        "# Lesson 2\n\n## What Changed\n\nAdded tool.\n\n"
        "## Code Walkthrough\n\n```python\ndef greet():\n    return 'hi'\n```\n\n"
        "## Run It\n\n```bash\nuv run python demo.py --offline\n```\n",
        encoding="utf-8",
    )

    # adk_lesson_diff: --write populates anchored diffs and is idempotent; --check passes then fails on drift
    assert adk_lesson_diff.main(["--workshop", str(wdir), "--write"]) == 0
    snap_1 = (l2 / "README.md").read_text(encoding="utf-8")
    assert adk_lesson_diff.main(["--workshop", str(wdir), "--write"]) == 0
    assert (l2 / "README.md").read_text(encoding="utf-8") == snap_1
    assert adk_lesson_diff.main(["--workshop", str(wdir), "--check"]) == 0

    # check_adk_snippets: clean lessons pass before mutating agent.py
    assert check_adk_snippets.check_workshop_snippets(wdir) == []
    assert check_adk_snippets.main([str(wdir)]) == 0

    # Edit l2/agent.py without regenerating -> --check fails
    (l2 / "agent.py").write_text(
        ERI_HEADER + 'from google.adk.agents import Agent\nroot_agent = Agent(name="drifted")\n',
        encoding="utf-8",
    )
    assert adk_lesson_diff.main(["--workshop", str(wdir), "--check"]) == 1

    # Inject snippet drift: nonexistent class, stale agent_noweb.py, forbidden YAML module: key, uncalled is_final_response
    (l1 / "README.md").write_text(
        "# Lesson 1\n\n"
        "## Code Walkthrough\n\n"
        "```python\nclass GhostClass:\n    pass\nif event.is_final_response:\n    pass\n```\n\n"
        "```yaml\ntools:\n  - name: lookup\n    module: bad.module\n```\n\n"
        "## Run It\n\n```bash\nuv run python agent_noweb.py\n```\n",
        encoding="utf-8",
    )
    errs = check_adk_snippets.check_lesson_dir(l1, workshop_dir=wdir)
    joined = "\n".join(errs)
    assert "GhostClass" in joined
    assert "Uncalled 'is_final_response'" in joined
    assert "Forbidden YAML 'module:' key" in joined
    assert "agent_noweb.py" in joined
    assert check_adk_snippets.main([str(l1)]) == 1

    # Forbidden YAML tools[].module is also caught outside ## Code Walkthrough (e.g. ## Architecture)
    (l1 / "README.md").write_text(
        "# Lesson 1\n\n"
        "## Architecture\n\n"
        "```yaml\ntools:\n  - name: lookup\n    module: bad.module\n```\n",
        encoding="utf-8",
    )
    arch_errs = check_adk_snippets.check_lesson_dir(l1, workshop_dir=wdir)
    assert any("Forbidden YAML 'module:' key" in e for e in arch_errs), arch_errs

    # Numeric sorting orders l01_10_* after l01_2_* and unclosed/orphaned markers are rejected
    num_ws = tmp_path / "numeric_ws"
    for lname in ("l01_1_a", "l01_2_b", "l01_10_j"):
        ldir = num_ws / "m01_demo" / lname
        ldir.mkdir(parents=True)
        (ldir / "agent.py").write_text(
            ERI_HEADER + f'from google.adk.agents import Agent\nroot_agent = Agent(name="{lname}")\n',
            encoding="utf-8",
        )
        (ldir / "README.md").write_text(
            f"# {lname}\n\n## What Changed\n\nDetails.\n",
            encoding="utf-8",
        )
    discovered = adk_lesson_diff._discover_agent_lessons(num_ws)
    assert [ld.name for _, ld in discovered] == ["l01_1_a", "l01_2_b", "l01_10_j"]

    unclosed_rm = num_ws / "m01_demo" / "l01_1_a" / "README.md"
    unclosed_rm.write_text(
        "# l01_1_a\n\n## What Changed\n\n<!-- adk-lesson-diff:start -->\n```diff\n+x\n```\n",
        encoding="utf-8",
    )
    unclosed_errs = adk_lesson_diff.check_workshop_diffs(num_ws)
    assert any("Unclosed" in e for e in unclosed_errs), unclosed_errs
    assert adk_lesson_diff.main(["--workshop", str(num_ws), "--write"]) == 1
    assert unclosed_rm.read_text(encoding="utf-8").count(adk_lesson_diff.DIFF_START_MARKER) == 1


# ---------------------------------------------------------------------------
# 17. Nested Lesson Helpers, Infra Bootstrap/Teardown & ADK Scaffolder Regressions
# ---------------------------------------------------------------------------


def _load_module_from_path(module_name: str, file_path: Path) -> object:
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_nested_lesson_helper_and_infra_cli_regressions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Nested helper package inside lesson gets full Check 5 is_lesson=True lint
    wdir, tracked = _make_gold_adk_workshop(tmp_path / "ws", monkeypatch, slug="google-adk-basics")
    helper_py = wdir / "m01_demo" / "l01_1_hello" / "helpers" / "fake_client.py"
    helper_py.parent.mkdir(parents=True)
    helper_py.write_text(ERI_HEADER + "class FakeBackend:\n    pass\n", encoding="utf-8")
    nested_errs = verify_workshop.check_adk_gold_standard(
        "google-adk-basics", wdir, [*tracked, helper_py], run_agent_loader=False
    )
    assert any("FakeBackend" in e for e in nested_errs), nested_errs

    # bootstrap.py: placeholder masking, .env region fallback, and pre/post-apply API verification
    boot = _load_module_from_path(
        "test_basics_bootstrap", REPO_ROOT / "workshops" / "google-adk-basics" / "infra" / "bootstrap.py"
    )
    for ph in ("your_project_id", "YOUR_PROJECT_ID", "project-id", "todo", "changeme", "<your-project-id>"):
        assert boot._mask_project_id(ph) == "my-project-id"  # type: ignore[attr-defined]
        assert boot._is_placeholder_project(ph) is True  # type: ignore[attr-defined]

    fake_ws = tmp_path / "boot_ws"
    fake_ws.mkdir()
    (fake_ws / ".env").write_text('export GOOGLE_CLOUD_LOCATION="europe-west4"\n', encoding="utf-8")
    monkeypatch.setattr(boot, "WORKSHOP_DIR", fake_ws)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "real-demo-proj-99")
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    resolved_proj, resolved_region = boot._resolve_project_and_region("", "")  # type: ignore[attr-defined]
    assert resolved_proj == "real-demo-proj-99"
    assert resolved_region == "europe-west4"
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-east1")
    _, env_override_region = boot._resolve_project_and_region("", "")  # type: ignore[attr-defined]
    assert env_override_region == "us-east1"

    preflight_calls: list[bool] = []
    tf_cmds: list[list[str]] = []

    def _fake_preflight(_p: str, _r: str, *, check_live_apis: bool = False) -> None:
        preflight_calls.append(check_live_apis)

    with monkeypatch.context() as mp:
        mp.setattr(boot, "_run_preflight", _fake_preflight)
        mp.setattr(boot.subprocess, "run", lambda cmd, **_kw: tf_cmds.append(list(cmd)))
        assert boot.main(["--project-id", "real-demo-proj-99", "--apply"]) == 0  # type: ignore[attr-defined]
        assert preflight_calls == [False]
        assert len(tf_cmds) == 2

        preflight_calls.clear()
        tf_cmds.clear()
        assert boot.main(["--project-id", "real-demo-proj-99", "--apply", "--verify-apis"]) == 0  # type: ignore[attr-defined]
        assert preflight_calls == [False, True]
        assert len(tf_cmds) == 2

    # teardown.py: combines --owner and --workshop filters cleanly
    ledger_file = tmp_path / "shared_ledger.json"
    ledger_file.write_text(
        json.dumps(
            {
                "version": 1,
                "resources": [
                    {
                        "kind": "bq_table",
                        "resource_id": "demo-proj.adk_workshop.t1",
                        "owner_tag": "lesson_a",
                        "workshop": "google-adk-basics",
                        "status": "ACTIVE",
                        "metadata": {},
                    },
                    {
                        "kind": "bq_table",
                        "resource_id": "demo-proj.adk_workshop.t2",
                        "owner_tag": "lesson_a",
                        "workshop": "google-adk-advanced",
                        "status": "ACTIVE",
                        "metadata": {},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    td_script = REPO_ROOT / "workshops" / "google-adk-basics" / "infra" / "teardown.py"
    td_res = subprocess.run(
        [
            sys.executable,
            "-B",
            str(td_script),
            "--owner",
            "lesson_a",
            "--workshop",
            "google-adk-basics",
            "--ledger",
            str(ledger_file),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    json_payload = td_res.stdout[td_res.stdout.index("{") :]
    td_data = json.loads(json_payload)
    matched = td_data.get("deleted", td_data.get("planned_teardown", []))
    assert len(matched) == 1
    assert td_data["owner_tag"] == "lesson_a"
    assert td_data["workshop"] == "google-adk-basics"


def test_adk_scaffolder_profile_regressions(tmp_path: Path) -> None:
    scaff = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=True
    )
    subprocess.run(
        [
            sys.executable,
            "-B",
            str(scaff),
            "--profile",
            "adk",
            "--slug",
            "google-adk-smoke",
            "--title",
            "Smoke ADK",
            "--output-root",
            str(tmp_path),
        ],
        check=True,
    )
    wdir = tmp_path / "google-adk-smoke"
    env_txt = (wdir / ".env.example").read_text(encoding="utf-8")
    assert "EMBEDDING_MODEL=gemini-embedding-2" in env_txt
    assert "GEMINI_EMBEDDING_MODEL" not in env_txt
    assert adk_lesson_diff.check_workshop_diffs(wdir) == []
    assert check_adk_snippets.check_workshop_snippets(wdir) == []
    help_out = subprocess.run(
        [sys.executable, "-B", str(wdir / "infra" / "bootstrap.py"), "--help"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "--dry-run" in help_out
    assert "--apply" in help_out
    assert "--verify-apis" in help_out


def test_track4_tools_edge_case_hardening(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify M5 Track 4 hardening across check_adk_snippets, adk_lesson_diff, and verify_workshop."""
    # Note 2: inline & multi-line flow/block YAML tools[].module caught with and without PyYAML; safe YAML allowed
    bad_yaml_cases = (
        ("inline_flow_basic", "name: analyst\ntools: [{name: search, module: my_pkg.tools}]\n", 1),
        ("inline_nested_brackets", "tools: [{args: [1, 2], module: bad}]\n", 0),
        ("inline_deep_brackets", "tools: [{args: {nested: [1, [2, 3]]}, module: bad}]\n", 0),
        ("inline_double_quoted_key", 'tools: [{"module": "bad"}]\n', 0),
        ("inline_double_quoted_nospace", 'tools: [{"module":"bad"}]\n', 0),
        ("inline_single_quoted_key", "tools: [{'module': 'bad'}]\n", 0),
        ("inline_hash_in_quoted_val", 'tools: [{name: "foo#bar", "module": "bad"}]\n', 0),
        ("inline_escaped_quote_val", 'tools: [{name: "a\\"b#c", "module": "bad"}]\n', 0),
        ("block_double_quoted_dash", 'tools:\n  - "module": bad\n', 1),
        ("block_single_quoted_dash", "tools:\n  - 'module': bad\n", 1),
        ("block_double_quoted_indented", 'tools:\n  - name: lookup\n    "module": bad\n', 2),
        ("block_single_quoted_indented", "tools:\n  - name: lookup\n    'module': bad\n", 2),
        ("block_flow_item_nested_quoted", 'tools:\n  - {args: [1, 2], "module": "bad"}\n', 1),
        ("multiline_flow_quoted", 'tools: [\n  {"module": "bad"}\n]\n', 1),
        ("multiline_flow_nested_quoted", 'tools: [\n  {args: [1, 2], "module": "bad"}\n]\n', 1),
        (
            "multiline_flow_split_object_quoted",
            'tools: [\n  {\n    name: search,\n    "module": "bad"\n  }\n]\n',
            3,
        ),
    )
    safe_yaml_cases = (
        ("inline_valid_load_artifacts", "name: analyst\ntools: [{name: load_artifacts}]\n"),
        ("inline_comment_after_list", "tools: [{name: load_artifacts}]  # not module: foo\n"),
        ("inline_comment_empty_list", "tools: []  # module: bad\n"),
        ("inline_quoted_val_module", 'tools: [{name: load_artifacts, description: "see module: foo"}]\n'),
        ("inline_quoted_val_brace_module", 'tools: [{name: load_artifacts, note: "{module: fake}"}]\n'),
        ("inline_hyphenated_key", "tools: [{my-module: foo}]\n"),
        ("inline_nested_args_module", "tools: [{name: load_artifacts, args: {module: analytics}}]\n"),
        ("block_comment_module", "tools:\n  - name: load_artifacts  # module: bad\n"),
        ("block_comment_brace_module", "tools:\n  - name: load_artifacts  # {module: bad}\n"),
        (
            "block_quoted_val_brace_module",
            'tools:\n  - name: load_artifacts\n    description: "Do not use {module: foo}"\n',
        ),
        ("block_nested_args_module", "tools:\n  - name: lookup\n    args:\n      module: analytics\n"),
        ("block_scalar_module_text", "tools:\n  - name: lookup\n    description: |\n      module: not_a_key\n"),
        (
            "sibling_dash_after_closed_flow",
            "agents:\n  - name: a\n    tools: [{name: load_artifacts}]\n  - module: unrelated\n",
        ),
        ("mcp_mapping_tools", "tools:\n  top_categories:\n    kind: bigquery-sql\n    module: analytics\n"),
    )
    ldir = tmp_path / "l01_1_flow"
    ldir.mkdir()
    for force_no_yaml in (False, True):
        with monkeypatch.context() as mp:
            if force_no_yaml:
                mp.setattr(check_adk_snippets, "yaml", None)
            for label, snippet, expected_line in bad_yaml_cases:
                assert check_adk_snippets._find_forbidden_tool_module_line(snippet) == expected_line, (
                    label,
                    force_no_yaml,
                )
                (ldir / "README.md").write_text(f"# Lesson\n\n```yaml\n{snippet}```\n", encoding="utf-8")
                flow_errs = check_adk_snippets.check_lesson_dir(ldir)
                assert any("Forbidden YAML 'module:' key" in e for e in flow_errs), (label, force_no_yaml, flow_errs)
            for label, snippet in safe_yaml_cases:
                assert check_adk_snippets._find_forbidden_tool_module_line(snippet) is None, (label, force_no_yaml)
                (ldir / "README.md").write_text(f"# Lesson\n\n```yaml\n{snippet}```\n", encoding="utf-8")
                assert check_adk_snippets.check_lesson_dir(ldir) == [], (label, force_no_yaml)

    # Note 3: duplicate start/end markers after valid pair rejected in both --check and --write
    dup_ws = tmp_path / "dup_diff_ws"
    dup_l1 = dup_ws / "m01_demo" / "l01_1_hello"
    dup_l1.mkdir(parents=True)
    (dup_l1 / "agent.py").write_text(ERI_HEADER + "root_agent = 1\n", encoding="utf-8")
    (dup_l1 / "README.md").write_text("# L1\n\n## What Changed\n\nInitial.\n", encoding="utf-8")
    assert adk_lesson_diff.main(["--workshop", str(dup_ws), "--write"]) == 0
    valid_readme = (dup_l1 / "README.md").read_text(encoding="utf-8")
    assert adk_lesson_diff.main(["--workshop", str(dup_ws), "--check"]) == 0

    for label, stray in (
        ("dup_start", f"\n{adk_lesson_diff.DIFF_START_MARKER}\n"),
        ("dup_end", f"\n{adk_lesson_diff.DIFF_END_MARKER}\n"),
    ):
        (dup_l1 / "README.md").write_text(valid_readme + stray, encoding="utf-8")
        errs = adk_lesson_diff.check_workshop_diffs(dup_ws)
        assert any("Duplicate" in e for e in errs), (label, errs)
        assert adk_lesson_diff.main(["--workshop", str(dup_ws), "--write"]) == 1

    (dup_l1 / "README.md").write_text(valid_readme, encoding="utf-8")
    assert adk_lesson_diff.main(["--workshop", str(dup_ws), "--check"]) == 0

    # Note 4: dict-key simulated, yield, augassign in except + import adk_lab attribute access in agent.py
    for src in (
        "def f():\n    try:\n        return 1\n    except Exception:\n        return {'simulated': True}\n",
        "def f():\n    try:\n        yield 1\n    except Exception:\n        yield '[Simulated]'\n",
        "def f():\n    out = ''\n    try:\n        out += 'ok'\n    except Exception:\n        out += '[Simulated]'\n",
    ):
        ast_errs = verify_workshop.check_adk_python_ast(src, "exotic.py", is_lesson_file=True)
        assert any("simulated fallback inside except handler" in e for e in ast_errs), (src, ast_errs)

    clean_exotic = (
        "def f():\n    out = ''\n    try:\n        yield 'ok'\n    except Exception as exc:\n"
        "        raise RuntimeError('Simulation requires --offline') from exc\n"
    )
    assert verify_workshop.check_adk_python_ast(clean_exotic, "clean.py", is_lesson_file=True) == []

    agent_bad_attr = tmp_path / "agent_bad_attr.py"
    agent_bad_attr.write_text(
        ERI_HEADER + "import adk_lab as lab\nx = lab.offline\ny = lab.fakes\n",
        encoding="utf-8",
    )
    attr_errs = verify_workshop._check_agent_py_simplicity(agent_bad_attr, max_logical_lines=60)
    assert any("adk_lab.offline" in e for e in attr_errs), attr_errs
    assert any("adk_lab.fakes" in e for e in attr_errs), attr_errs

    agent_ok_attr = tmp_path / "agent_ok_attr.py"
    agent_ok_attr.write_text(ERI_HEADER + "import adk_lab\nx = adk_lab.config\n", encoding="utf-8")
    assert verify_workshop._check_agent_py_simplicity(agent_ok_attr, max_logical_lines=60) == []

    # Note 1: local/module var host bindings and BoolOp(Or) left-unsafe vs safe bindings
    wdir_web, _ = _make_gold_adk_workshop(
        tmp_path / "web_note1", monkeypatch, slug="google-adk-advanced", include_web_app=True
    )
    app_py = wdir_web / "studio" / "app.py"
    for bad_body in (
        'import os\ndef serve():\n    host = os.getenv("HOST", "0.0.0.0")\n    uvicorn.run(app, host=host)\n',
        'import os\ndef serve():\n    host = os.environ.get("HOST") or "0.0.0.0"\n    uvicorn.run(app, host=host)\n',
        'BAD_HOST = "0.0.0.0"\ndef serve():\n    uvicorn.run(app, host=BAD_HOST)\n',
        'def serve():\n    uvicorn.run(app, host="0.0.0.0" or "127.0.0.1")\n',
        'BAD_DEF = "0.0.0.0"\nparser.add_argument("--host", default=BAD_DEF)\n',
    ):
        app_py.write_text(ERI_HEADER + bad_body, encoding="utf-8")
        web_errs = verify_workshop.check_adk_web_app_safety("google-adk-advanced", wdir_web)
        assert any("0.0.0.0" in e for e in web_errs), (bad_body, web_errs)

    app_py.write_text(
        ERI_HEADER
        + 'import os\nSTUDIO_HOST = "127.0.0.1"\n'
        + 'def serve():\n'
        + '    h = os.getenv("HOST", "").strip() or STUDIO_HOST\n'
        + '    parser.add_argument("--host", default=STUDIO_HOST)\n'
        + '    uvicorn.run(app, host=h, port=8086)\n',
        encoding="utf-8",
    )
    assert verify_workshop.check_adk_web_app_safety("google-adk-advanced", wdir_web) == []


# ---------------------------------------------------------------------------
# 18. Tier 5 Adversarial Static Security & Hygiene Gate Tests (GAP-C1-03)
# ---------------------------------------------------------------------------


def test_adv_static_guards_catch_generic_goog_corp_emails_and_shortlinks(tmp_path: Path) -> None:
    """GAP-C1-03: INTERNAL_CORP_MARKER_GUARD_RE must catch *.goog, *.c.googlers.com, corp emails, and shortlinks with 0 FP on public URLs."""
    # Dynamically constructed synthetic corp markers so the test file itself stays clean
    positives = (
        ("generic_goog_mirror", "https://pypi-mirror.pkg." + "g" + "oog/simple"),
        ("airlock_goog", "https://airlock-proxy." + "uplink." + "g" + "oog/simple"),
        ("two_label_goog_url", "https://internal-mirror." + "g" + "oog/wheels"),
        ("hyphen_id_goog", "https://foo.bar-id." + "g" + "oog/simple"),
        ("hyphen_cloud_goog", "https://foo.my-cloud." + "g" + "oog/simple"),
        ("hyphen_vertexai_goog", "https://foo.my-vertexai." + "g" + "oog/simple"),
        ("cloudtop_host", "https://workstation-01.c." + "googlers" + ".com/api"),
        ("corp_google_host", "https://foo." + "corp." + "google" + ".com/docs"),
        ("bare_corp_google_host", "https://" + "corp." + "google" + ".com/internal"),
        ("corp_email_google", "Contact owner@" + "google" + ".com for access"),
        ("corp_email_googlers", "Contact owner@" + "googlers" + ".com for access"),
        ("shortlink_go_bare", "See " + "go" + "/adk-internal-design for details"),
        ("shortlink_go_url", "See https://" + "go" + "/adk-internal-design"),
        ("shortlink_bug", "Tracked in " + "b" + "/123456789"),
        ("shortlink_cl", "Reviewed in " + "cl" + "/987654321"),
    )
    for label, line in positives:
        f = tmp_path / f"bad_{label}.md"
        f.write_text(f"# Note\n\n{line}\n", encoding="utf-8")
        errs = verify_workshop.check_workshop_static_guards([f])
        assert any("Internal Corporate Marker" in e for e in errs), (label, line, errs)

    # Verify O(N) linear-time ReDoS resilience (< 0.5s) on 100KB pathological inputs
    for label, payload in (
        ("100k_dots", "a." * 50_000),
        ("100k_dashes", "a-" * 50_000),
        ("100k_dashes_goog", "a-" * 50_000 + ".g" + "oog"),
        ("100k_email_chars", "a.b_c+d-" * 12_500),
    ):
        t0 = time.perf_counter()
        assert verify_workshop.INTERNAL_CORP_MARKER_GUARD_RE.search(payload) is None, label
        elapsed = time.perf_counter() - t0
        assert elapsed < 0.5, f"{label} ReDoS regression: elapsed={elapsed:.3f}s >= 0.5s"

    # GAP-C1-03-R3: Verify check_workshop_static_guards (including PERSONAL_PROJECT_GUARD_RE) stays linear (< 0.5s) on 100KB hyphenated lines
    redos_file = tmp_path / "redos_100k_dashes.txt"
    redos_file.write_text("a-" * 50_000 + "\n" + "a-" * 50_000 + "prj-x\n", encoding="utf-8")
    t0 = time.perf_counter()
    assert verify_workshop.check_workshop_static_guards([redos_file]) == []
    elapsed_guard = time.perf_counter() - t0
    assert elapsed_guard < 0.5, f"check_workshop_static_guards 100KB hyphen ReDoS: {elapsed_guard:.3f}s >= 0.5s"

    # Confirm personal project markers (including hyphen-prefixed Argolis buckets/resources) trigger while generic placeholder stays clean
    for label, bad_proj in (
        ("prj_dev", "project = my-" + "prj-" + "dev"),
        ("prj_dev_bucket", "gs://bucket-my-" + "prj-" + "dev"),
        ("argolis_proj", "project = " + "eri-" + "bq-" + "work"),
        ("argolis_bucket_hyphen", "gs://adk-bucket-" + "eri-" + "bq-" + "work"),
        ("argolis_region_hyphen", "us-central1-" + "eri-" + "bq-" + "work"),
    ):
        pf = tmp_path / f"bad_proj_{label}.md"
        pf.write_text(f"# Config\n\n{bad_proj}\n", encoding="utf-8")
        p_errs = verify_workshop.check_workshop_static_guards([pf])
        assert any("Personal GCP Project ID Guard" in e for e in p_errs), (label, p_errs)

    # Public URLs, public GCP .goog trust/serving domains, placeholder project IDs, and non-shortlink prose must produce 0 FP
    clean_md = tmp_path / "clean_public_docs.md"
    clean_md.write_text(
        "# Public References\n\n"
        "- [Cloud Go Docs](https://docs.cloud.google.com/go/docs)\n"
        "- [GitHub Go SDK](https://github.com/googleapis/google-cloud-go/go/bigquery)\n"
        "- [Go Package Registry](https://pkg.go.dev/cloud.google.com/go/bigquery)\n"
        "- GCS object path: `gs://my-bucket/b/file.parquet` and `gs://my-bucket/b/123456/part-0.parquet`\n"
        "- Public SPIFFE principal: `principal://agents.global.org-123.system.id.goog/resources/agents/a`\n"
        "- Public GKE pool: `my-project-id.svc.id.goog`\n"
        "- Public Vertex endpoint: `https://12345.us-central1.prediction.vertexai.goog`\n"
        "- Example corp domain: `https://demo.corp.example.com`\n"
        "- Placeholder GCP project: `your-gcp-project-id`\n"
        "- Language comparison: Go/Python SDK parity and diff header `+++ b/workshops/demo/README.md`\n",
        encoding="utf-8",
    )
    assert verify_workshop.check_workshop_static_guards([clean_md]) == []


def test_adv_verify_workshop_redos_resilience_100kb(tmp_path: Path) -> None:
    """GAP-C1-03-R4-A/B: Static healthz and Markdown/HTML/backtick gates must stay linear (< 0.5s) on 100KB adversarial inputs."""
    # 1. CLOUD_RUN_HEALTHZ_GUARD_RE positive/negative parity
    healthz_positives = (
        '@app.get("/healthz")',
        "@router.post('/healthz')",
        "https://my-service.run.app/healthz",
        "http://127.0.0.1:8080/healthz",
        "GET /healthz HTTP/1.1",
        'path: "/healthz"',
        "path: /healthz",
        "HEALTHCHECK CMD curl -f http://localhost:8080/healthz",
        "HEALTHCHECK --interval=30s CMD wget -qO- /healthz",
    )
    for sample in healthz_positives:
        assert verify_workshop.CLOUD_RUN_HEALTHZ_GUARD_RE.search(sample) is not None, sample

    healthz_negatives = (
        '@app.get("/health")',
        "https://my-service.run.app/health",
        "https://my-service.run.app/healthz2",
        "GET /health HTTP/1.1",
        "HEALTHCHECK CMD curl -f http://localhost:8080/health",
    )
    for sample in healthz_negatives:
        assert verify_workshop.CLOUD_RUN_HEALTHZ_GUARD_RE.search(sample) is None, sample

    # 2. GAP-C1-03-R4-A: 100KB end-to-end check_workshop_static_guards on http://, https://, HEALTHCHECK repeats
    for label, line in (
        ("http_100k", "http://" * 14_285),
        ("https_100k", "https://" * 12_500),
        ("healthcheck_100k", "HEALTHCHECK " * 8_333),
        ("healthcheck_nospace_100k", "HEALTHCHECK" * 9_090),
    ):
        fp = tmp_path / f"{label}.py"
        fp.write_text(line + "\n", encoding="utf-8")
        t0 = time.perf_counter()
        assert verify_workshop.check_workshop_static_guards([fp]) == []
        dt = time.perf_counter() - t0
        assert dt < 0.5, f"GAP-C1-03-R4-A ReDoS on {label}: {dt:.4f}s >= 0.5s"

    # 3. GAP-C1-03-R4-B: 100KB Markdown/HTML/link-dest/backtick regexes & end-to-end callers
    md_payloads = (
        ("link_open_100k", "[a](" * 25_000),
        ("link_empty_open_100k", "[](" * 33_333),
        ("link_angle_100k", "[a](<x" * 16_666),
        ("link_parens_100k", "[a](x()" * 14_285),
        ("link_dbl_brack_100k", "[[a]" * 25_000),
        ("link_nest_brack_100k", "[a[]" * 25_000),
        ("link_dest_open_100k", "](" * 50_000),
        ("html_comment_100k", "<!--" * 25_000),
        ("html_a_100k", "<a " * 33_333),
        ("valid_links_100k", "[a](b)" * 16_666),
        ("backtick_widths_100k", " ".join("`" * w for w in range(3, 153)) + " " + "` " * 44_000),
    )
    for label, payload in md_payloads:
        md_file = tmp_path / f"{label}.md"
        md_file.write_text(payload + "\n", encoding="utf-8")
        t0 = time.perf_counter()
        assert verify_workshop._check_adk_snippets_and_links(tmp_path, [md_file], []) == []
        assert verify_workshop.check_adk_citation_markers(payload, str(md_file)) == []
        verify_workshop.count_spark_markdown_math(payload)
        list(verify_workshop._SPARK_MD_LINK_TARGET_RE.finditer(payload))
        list(verify_workshop._SPARK_HTML_HREF_RE.finditer(payload))
        dt = time.perf_counter() - t0
        assert dt < 0.5, f"GAP-C1-03-R4-B ReDoS on {label}: {dt:.4f}s >= 0.5s"

    # 4. Parity check: backtick-labelled relative learning/ links still resolve after inline-code stripping
    backtick_link_md = "See [`learning/00-math-for-ai/`](../../../../learning/00-math-for-ai/README.md) for derivations.\n"
    cleaned = verify_workshop._strip_code_and_escaped_dollars(backtick_link_md)
    assert verify_workshop._has_relative_learning_link(cleaned, tmp_path / "README.md") is True


def test_adv_retired_models_scans_dockerfile_terraform_html_js(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GAP-C1-03: check_retired_models and verify_workshop Gate 1 must scan Dockerfile*, .tf, .tfvars, .html, .js, .ts."""
    retired_flash = "gemini-" + "2.5-" + "flash"
    retired_pro = "gemini-" + "2.5-" + "pro"
    retired_20 = "gemini-" + "2.0-" + "flash"

    probe_dir = tmp_path / "ext_probe"
    probe_dir.mkdir()
    sample_files = {
        "Dockerfile": f"FROM python:3.12-slim\nENV GEMINI_MODEL={retired_flash}\n",
        "Dockerfile.prod": f"FROM python:3.12-slim\nENV GEMINI_MODEL={retired_pro}\n",
        "Dockerfile-prod": f"FROM python:3.12-slim\nENV GEMINI_MODEL={retired_flash}\n",
        "worker.dockerfile": f"FROM python:3.12-slim\nENV GEMINI_MODEL={retired_20}\n",
        "main.tf": f'variable "model" {{ default = "{retired_flash}" }}\n',
        "prod.tfvars": f'model = "{retired_pro}"\n',
        "index.html": f"<p>Model: {retired_20}</p>\n",
        "app.js": f'const MODEL = "{retired_flash}";\n',
        "client.ts": f'export const MODEL: string = "{retired_pro}";\n',
    }
    for fname, content in sample_files.items():
        (probe_dir / fname).write_text(content, encoding="utf-8")

    discovered = {p.name for p in check_retired_models.list_candidate_files([str(probe_dir)])}
    assert discovered == set(sample_files.keys()), discovered

    patterns = check_retired_models.load_retired_models()
    findings = check_retired_models.scan_files(
        check_retired_models.list_candidate_files([str(probe_dir)]), patterns
    )
    assert len(findings) == len(sample_files), findings
    assert check_retired_models.main([str(probe_dir)]) == 1

    # Also confirm verify_workshop static guards treat Dockerfile-prod as a Dockerfile
    bad_df_hyphen = tmp_path / "Dockerfile-prod"
    bad_df_hyphen.write_text("FROM python:3.12-slim\nCOPY .env /app/.env\n", encoding="utf-8")
    df_errs = verify_workshop.check_workshop_static_guards([bad_df_hyphen])
    assert any("Dockerfile Secret Copy Guard" in e for e in df_errs), df_errs

    # Also verify verify_workshop.verify_single_workshop Gate 1 catches retired models in Dockerfile & .tf
    fake_repo = tmp_path / "repo_gate1"
    ws = fake_repo / "workshops" / "google-adk-basics"
    ws.mkdir(parents=True)
    (ws / "README.md").write_text("# Basics\n", encoding="utf-8")
    (ws / "Dockerfile").write_text(f"FROM python:3.12-slim\nENV MODEL={retired_flash}\n", encoding="utf-8")
    (ws / "main.tf").write_text('variable "m" { default = "gemini-3.8-flash" }\n', encoding="utf-8")
    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setitem(verify_workshop.ADK_GOLD_STANDARD, "google-adk-basics", False)
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: (
            "workshops/google-adk-basics/README.md\n"
            "workshops/google-adk-basics/Dockerfile\n"
            "workshops/google-adk-basics/main.tf\n"
        ),
    )
    assert verify_workshop.verify_single_workshop("google-adk-basics", skip_scripts=True) is False

    # Fix Dockerfile -> now only main.tf has a retired model -> still fails Gate 1
    (ws / "Dockerfile").write_text("FROM python:3.12-slim\nENV MODEL=gemini-3.8-flash\n", encoding="utf-8")
    (ws / "main.tf").write_text(f'variable "m" {{ default = "{retired_pro}" }}\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("google-adk-basics", skip_scripts=True) is False

    # Fix main.tf -> passes Gate 1 cleanly
    (ws / "main.tf").write_text('variable "m" { default = "gemini-3.8-flash" }\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("google-adk-basics", skip_scripts=True) is True


def test_adv_check_adk_snippets_hyphenated_directory_and_tool_redos_100kb(tmp_path: Path) -> None:
    """GAP-C1-R5-01 + Proactive Sweep: validate hyphenated --directory scripts and guarantee O(N) 100KB runtime."""
    ws = tmp_path / "google-adk-basics"
    ldir = ws / "m01_demo" / "l01_1_demo"
    ldir.mkdir(parents=True)
    (ldir / "agent.py").write_text("root_agent = None\n", encoding="utf-8")
    (ldir / "demo.py").write_text("print('ok')\n", encoding="utf-8")

    # 1. Positive: real script referenced via hyphenated `uv run --directory` passes cleanly
    valid_cmds = (
        "uv run --directory workshops/google-adk-basics python m01_demo/l01_1_demo/demo.py --offline\n"
        "uv run --no-sync --directory workshops/google-adk-basics python3 -B m01_demo/l01_1_demo/demo.py --offline\n"
        "uv run --directory=workshops/google-adk-basics python -W ignore m01_demo/l01_1_demo/demo.py\n"
        "ADK_OFFLINE=1 uv run --directory workshops/google-adk-basics python m01_demo/l01_1_demo/demo.py\n"
    )
    (ldir / "README.md").write_text(f"# Demo\n\n## Run It\n\n```bash\n{valid_cmds}```\n", encoding="utf-8")
    assert check_adk_snippets.check_lesson_dir(ldir, workshop_dir=ws) == []

    # 2. Negative: missing script under hyphenated `uv run --directory` MUST be caught (all flag shapes)
    broken_cmds = (
        "uv run --directory workshops/google-adk-basics python m01_demo/l01_1_demo/DOES_NOT_EXIST.py --offline",
        "uv run --no-sync --directory workshops/google-adk-basics python3 -B m01_demo/l01_1_demo/DOES_NOT_EXIST.py demo.py",
        "uv run --directory=workshops/google-adk-basics python -W ignore m01_demo/l01_1_demo/DOES_NOT_EXIST.py",
        "ADK_OFFLINE=1 uv run --directory workshops/google-adk-basics python m01_demo/l01_1_demo/DOES_NOT_EXIST.py",
    )
    for cmd in broken_cmds:
        (ldir / "README.md").write_text(f"# Demo\n\n## Run It\n\n```bash\n{cmd}\n```\n", encoding="utf-8")
        errs = check_adk_snippets.check_lesson_dir(ldir, workshop_dir=ws)
        assert any("DOES_NOT_EXIST.py" in e for e in errs), (cmd, errs)

    # 3. UVICORN_A2A_BAD_RE positive/negative parity
    for bad_uvicorn in (
        "uvicorn agent:a2a_app",
        "uv run uvicorn --host 127.0.0.1 --port 8001 agent:a2a_app",
        "uvicorn foo:app && uvicorn --port 8001 agent:a2a_app",
    ):
        assert check_adk_snippets.UVICORN_A2A_BAD_RE.search(bad_uvicorn) is not None, bad_uvicorn
    for ok_uvicorn in (
        "uvicorn studio.app:app --host 127.0.0.1 --port 8086",
        "uvicorn agent:root_agent",
    ):
        assert check_adk_snippets.UVICORN_A2A_BAD_RE.search(ok_uvicorn) is None, ok_uvicorn

    # 4. 100KB ReDoS resilience (< 0.5s) end-to-end inside check_adk_snippets AND verify_workshop._check_adk_snippets_and_links
    for label, bash_line in (
        ("env_semi_100k", "A=1; " * 20_000),
        ("env_space_100k", "A=1 " * 25_000),
        ("uv_flags_100k", "uv run " + "--a b " * 16_000),
        ("py_flags_100k", "python " + "-a b " * 20_000),
        ("uvicorn_100k", "uvicorn " * 12_500),
    ):
        (ldir / "README.md").write_text(
            f"# Demo\n\n## Run It\n\n```bash\n{bash_line}\n```\n",
            encoding="utf-8",
        )
        t0 = time.perf_counter()
        assert check_adk_snippets.check_lesson_dir(ldir, workshop_dir=ws) == []
        assert verify_workshop._check_adk_snippets_and_links(ws, [ldir / "README.md"], [ldir]) == []
        dt = time.perf_counter() - t0
        assert dt < 0.5, f"GAP-C1-R5-01 ReDoS on {label}: {dt:.4f}s >= 0.5s"

    # 5. Proactive sweep parity + 100KB ReDoS resilience for run_workshop_scripts & adk_lesson_diff
    warn_line = "workshops/google-adk-intermediate/m90/l90_1/demo.py:12: DeprecationWarning: legacy agent"
    m_warn = run_workshop_scripts.DEPRECATION_RE.search(f"  {warn_line}\n")
    assert m_warn is not None and m_warn.group(1) == warn_line
    for label, payload in (("dep_dots_100k", "a." * 50_000), ("dep_colons_100k", "a:1:" * 25_000)):
        t0 = time.perf_counter()
        assert list(run_workshop_scripts.DEPRECATION_RE.finditer(payload)) == []
        dt = time.perf_counter() - t0
        assert dt < 0.5, f"DEPRECATION_RE ReDoS on {label}: {dt:.4f}s >= 0.5s"

    assert adk_lesson_diff.WHAT_CHANGED_HEADING_RE.match("## What Changed From l01_1") is not None
    diff_sample = "```diff\n--- a/agent.py\n+++ b/agent.py\n+x = 1\n```"
    m_diff = adk_lesson_diff.DIFF_FENCE_RE.search(diff_sample)
    assert m_diff is not None and "+x = 1" in m_diff.group(1)
    for label, pat, payload in (
        ("what_changed_spaces_100k", adk_lesson_diff.WHAT_CHANGED_HEADING_RE, "##" + " " * 100_000),
        ("diff_fence_sp_100k", adk_lesson_diff.DIFF_FENCE_RE, " ```diff\n" * 11_111),
        ("diff_fence_nl_100k", adk_lesson_diff.DIFF_FENCE_RE, "```diff\n" * 12_500),
    ):
        t0 = time.perf_counter()
        assert pat.search(payload) is None
        dt = time.perf_counter() - t0
        assert dt < 0.5, f"adk_lesson_diff ReDoS on {label}: {dt:.4f}s >= 0.5s"


def test_adv_marp_frontmatter_redos_100kb_and_single_line_yaml_parity(tmp_path: Path) -> None:
    """GAP-C1-R8-01: Marp YAML frontmatter check must be O(N) at 100KB and reject invalid multiline YAML."""
    wdir = tmp_path / "google-adk-basics"
    slides_dir = wdir / "slides"
    slides_dir.mkdir(parents=True)
    deck = slides_dir / "deck.md"
    slide_body = "".join(f"# Slide {i}\n\n---\n" for i in range(50))
    expected_keys = ("marp: true", "theme: default", "paginate: true")

    # 1. 100KB blank-line and whitespace-padded Marp frontmatter completes in < 0.5s with all 3 missing keys
    for label, fm_payload in (
        ("newlines_100k", "\n" * 100_000),
        ("space_newlines_100k", " \n" * 50_000),
        ("spaces_100k", " " * 100_000 + "\n"),
        ("key_prefix_spaces_100k", "marp" + " " * 100_000 + "\n"),
    ):
        deck.write_text(f"---\n{fm_payload}---\n{slide_body}", encoding="utf-8")
        t0 = time.perf_counter()
        errs = verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir)
        dt = time.perf_counter() - t0
        marp_errs = [e for e in errs if "Marp frontmatter missing" in e]
        assert dt < 0.5, f"GAP-C1-R8-01 ReDoS on {label}: {dt:.4f}s >= 0.5s"
        assert len(marp_errs) == 3, (label, marp_errs)
        for key in expected_keys:
            assert any(f"'{key}'" in e for e in marp_errs), (label, key, marp_errs)

    # 2. Invalid multiline YAML splitting keys/colons/values across newlines MUST be rejected (3 errors)
    deck.write_text(
        f"---\nmarp\n:\ntrue\ntheme\n:\ndefault\npaginate\n:\ntrue\n---\n{slide_body}",
        encoding="utf-8",
    )
    multiline_errs = [
        e
        for e in verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir)
        if "Marp frontmatter missing" in e
    ]
    assert len(multiline_errs) == 3, multiline_errs
    for key in expected_keys:
        assert any(f"'{key}'" in e for e in multiline_errs), (key, multiline_errs)

    # 3. Valid single-line Marp YAML (leading/trailing spaces & tabs, spaces around ':', LF and CRLF) passes cleanly
    valid_variants = (
        ("canonical_lf", "---\nmarp: true\ntheme: default\npaginate: true\n---\n" + slide_body, False),
        (
            "horizontal_ws_lf",
            "---\n  marp \t:\t true  \n\ttheme :  default\t\n \t paginate\t :\t true \t\n---\n" + slide_body,
            False,
        ),
        (
            "horizontal_ws_crlf",
            "---\r\n  marp : true \r\n\ttheme\t:\tdefault\t\r\npaginate : true  \r\n---\r\n"
            + slide_body.replace("\n", "\r\n"),
            True,
        ),
    )
    for label, content, write_raw_bytes in valid_variants:
        if write_raw_bytes:
            deck.write_bytes(content.encode("utf-8"))
        else:
            deck.write_text(content, encoding="utf-8")
        marp_errs = [
            e
            for e in verify_workshop._check_adk_hubs_and_structure("google-adk-basics", wdir)
            if "Marp frontmatter" in e
        ]
        assert marp_errs == [], (label, marp_errs)


load_tests = make_unittest_loader(__file__)
