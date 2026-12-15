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
"""Smoke and security-boundary tests for the workspace NotebookLM CLI shims.

Replaces the full registry test suite moved to `notebooklm-hub-kit/tests/` (`Q3`).
Offline shim checks run whenever `.gemini/skills/wget-url-extractor/` is present;
live launcher smoke tests skip cleanly when `~/.local/bin/nlm-hub` is absent so
external CI clones pass without installing the standalone CLI.
"""

from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import make_unittest_loader, resolve_harness_path

_FORBIDDEN_LITERALS: tuple[tuple[str, str], ...] = (
    ("corp_email_domain", "@" + "google" + ".com"),
    ("workstation_abs_prefix", "/" + "usr/" + "local/" + "google/"),
    ("overlay_dir", "battle" + "-" + "overlays"),
    ("google_llc_copyright", "Copyright " + "2026 " + "Google " + "LLC"),
)

_UNAUTHORIZED_SUBCOMMANDS: tuple[str, ...] = (
    "sync",
    "sync-docs",
    "tag-unregistered",
    "untag-unregistered",
    "init-hub",
    "import-legacy",
    "link-repo",
    "unlink-repo",
    "join",
    "backup",
    "register",
    "profiles",
    "where",
    "doctor",
    "docs",
    "check-status",
    "render-catalog",
    "extract",
    "--profile",
)


def _registry_shim() -> Path:
    return resolve_harness_path(
        "skills", "wget-url-extractor", "scripts", "notebooklm_registry.py", skip_if_missing=True
    )


def _extract_shim() -> Path:
    return resolve_harness_path(
        "skills", "wget-url-extractor", "scripts", "extract_urls_wget.py", skip_if_missing=True
    )


def _isolated_env(fake_home: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in {"PATH", "LANG", "LC_ALL", "TZ"}}
    env["HOME"] = str(fake_home)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _write_fake_launcher(fake_home: Path, *, mode: int = 0o700) -> Path:
    launcher = fake_home / ".local" / "bin" / "nlm-hub"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "print(json.dumps(sys.argv[1:]))\n",
        encoding="utf-8",
    )
    os.chmod(launcher, mode)
    return launcher


def test_shims_hygiene_license_and_zero_bytecode() -> None:
    reg_shim = _registry_shim()
    ext_shim = _extract_shim()
    skill_dir = reg_shim.parent.parent

    for shim in (reg_shim, ext_shim):
        st = os.lstat(shim)
        assert stat.S_ISREG(st.st_mode), f"Shim must be a regular non-symlink file: {shim}"
        text = shim.read_text(encoding="utf-8")
        assert "Copyright 2026 Eri Santos" in text
        assert "SPDX-License-Identifier: Apache-2.0" in text
        assert "sys.dont_write_bytecode = True" in text
        for label, needle in _FORBIDDEN_LITERALS:
            assert needle not in text, f"Forbidden literal ({label}) found in {shim}"

    assert not (reg_shim.parent / "__pycache__").exists()
    assert list(skill_dir.rglob("*.pyc")) == []


def test_registry_shim_rejects_empty_argv_with_exit_2(tmp_path: Path) -> None:
    reg_shim = _registry_shim()
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(reg_shim)],
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "usage:" in proc.stderr.lower()
    assert "lookup" in proc.stderr


@pytest.mark.parametrize("subcmd", _UNAUTHORIZED_SUBCOMMANDS)
def test_registry_shim_rejects_unauthorized_subcommands(tmp_path: Path, subcmd: str) -> None:
    reg_shim = _registry_shim()
    _write_fake_launcher(tmp_path)
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(reg_shim), subcmd],
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "not allowed" in proc.stderr.lower()


def test_registry_shim_rejects_extra_args_after_help(tmp_path: Path) -> None:
    reg_shim = _registry_shim()
    _write_fake_launcher(tmp_path)
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(reg_shim), "--help", "sync"],
        env=_isolated_env(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2


def test_shims_fail_closed_on_missing_symlink_or_writable_launcher(tmp_path: Path) -> None:
    reg_shim = _registry_shim()
    ext_shim = _extract_shim()
    env = _isolated_env(tmp_path)

    # 1. Missing launcher
    for shim, args in ((reg_shim, ["lookup", "--topic", "test"]), (ext_shim, ["--help"])):
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-B", str(shim), *args],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 1
        assert "install.py --target cli" in proc.stderr

    # 2. Symlink launcher refused
    real_target = tmp_path / "real_launcher"
    real_target.write_text("#!/bin/sh\necho hijacked\n", encoding="utf-8")
    os.chmod(real_target, 0o700)
    launcher = tmp_path / ".local" / "bin" / "nlm-hub"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.symlink_to(real_target)
    for shim, args in ((reg_shim, ["lookup", "--topic", "test"]), (ext_shim, ["--help"])):
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-B", str(shim), *args],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 1
        assert "symlink" in proc.stderr.lower()

    # 3. Group/world-writable launcher refused
    launcher.unlink()
    _write_fake_launcher(tmp_path, mode=0o777)
    for shim, args in ((reg_shim, ["lookup", "--topic", "test"]), (ext_shim, ["--help"])):
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-B", str(shim), *args],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 1
        assert "writable" in proc.stderr.lower()


def test_shims_forward_expected_argv_and_extract_lazy_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg_shim = _registry_shim()
    ext_shim = _extract_shim()
    _write_fake_launcher(tmp_path, mode=0o700)
    env = _isolated_env(tmp_path)

    reg_proc = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(reg_shim), "lookup", "--topic", "bigquery"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(reg_proc.stdout) == ["lookup", "--topic", "bigquery"]

    ext_proc = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(ext_shim), "--url", "https://example.com"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(ext_proc.stdout) == ["extract", "--url", "https://example.com"]

    # Verify lazy module re-export from pinned ~/.local/share/notebooklm-hub/scripts/extract_urls_wget.py
    pinned_script = tmp_path / ".local" / "share" / "notebooklm-hub" / "scripts" / "extract_urls_wget.py"
    pinned_script.parent.mkdir(parents=True, exist_ok=True)
    pinned_script.write_text(
        "def sentinel_symbol(value: str) -> str:\n    return f'ok:{value}'\n",
        encoding="utf-8",
    )
    os.chmod(pinned_script, 0o600)
    monkeypatch.setenv("HOME", str(tmp_path))

    prev_dont_write = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("_test_extract_shim_mod", ext_shim)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert mod.sentinel_symbol("hub") == "ok:hub"
    finally:
        sys.dont_write_bytecode = prev_dont_write

    assert not (pinned_script.parent / "__pycache__").exists()
    assert not (ext_shim.parent / "__pycache__").exists()


def test_live_installed_launcher_help_smoke() -> None:
    reg_shim = _registry_shim()
    ext_shim = _extract_shim()
    launcher = Path.home() / ".local" / "bin" / "nlm-hub"
    if not launcher.is_file():
        pytest.skip(f"Standalone nlm-hub CLI not installed at {launcher}")

    reg_help = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(reg_shim), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert reg_help.returncode == 0, reg_help.stderr

    ext_help = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(ext_shim), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ext_help.returncode == 0, ext_help.stderr


def test_live_installed_launcher_lookup_parity() -> None:
    reg_shim = _registry_shim()
    launcher = Path.home() / ".local" / "bin" / "nlm-hub"
    if not launcher.is_file():
        pytest.skip(f"Standalone nlm-hub CLI not installed at {launcher}")

    where_proc = subprocess.run(  # noqa: S603
        [str(launcher), "where"],
        capture_output=True,
        text=True,
        check=False,
    )
    if where_proc.returncode != 0:
        pytest.skip("No active NotebookLM Hub configured in this environment")

    direct = subprocess.run(  # noqa: S603
        [str(launcher), "lookup", "--topic", "bigquery"],
        capture_output=True,
        text=True,
        check=True,
    )
    via_shim = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(reg_shim), "lookup", "--topic", "bigquery"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert via_shim.stdout == direct.stdout


load_tests = make_unittest_loader(__file__)
