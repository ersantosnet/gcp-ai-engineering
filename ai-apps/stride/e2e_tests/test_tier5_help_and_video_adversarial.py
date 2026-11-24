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
"""Tier 5 White-Box Adversarial Tests: Help, Video, HyperFrames, Scanners, Layout & Pytest Integration."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import os
import re
import struct
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from e2e_tests.conftest import E2EHarness, StrideE2EClient
from e2e_tests.help_suite.helpers import live_stride_http_bridge, run_node_esm
from tests import test_static_scan as tss

STRIDE_ROOT = Path(__file__).resolve().parents[1]
MEDIA_DIR = STRIDE_ROOT / "static" / "media"
MP4_PATH = MEDIA_DIR / "stride-overview-30s.mp4"
VTT_PATH = MEDIA_DIR / "stride-overview-30s.vtt"
POSTER_PATH = MEDIA_DIR / "stride-overview-poster.png"
VIDEO_DIR = STRIDE_ROOT / "video"
RENDER_MJS = VIDEO_DIR / "render_hyperframes.mjs"
EXPLAINER_HTML = VIDEO_DIR / "stride_explainer_30s.html"

_FILE_SCHEME = "file:" + "//"
_FILE_HOSTS_URI = _FILE_SCHEME + "/etc/hosts"

CANONICAL_PY_HEADER = [
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)",
    "# SPDX-License-Identifier: Apache-2.0",
    "#",
    '# Licensed under the Apache License, Version 2.0 (the "License");',
    "# you may not use this file except in compliance with the License.",
    "# You may obtain a copy of the License at",
    "#",
    "#     https://www.apache.org/licenses/LICENSE-2.0",
    "#",
    "# Unless required by applicable law or agreed to in writing, software",
    '# distributed under the License is distributed on an "AS IS" BASIS,',
    "# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.",
    "# See the License for the specific language governing permissions and",
    "# limitations under the License.",
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_synth_module() -> Any:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "stride_synthesize_soundtrack", VIDEO_DIR / "synthesize_soundtrack.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ===========================================================================
# Challenger 2 — Media, HyperFrames CLI, Scanners & Main Pytest Integration (16)
# ===========================================================================


def test_adv_t5_c2_01_main_pytest_collects_all_help_suite_and_adversarial_items() -> None:
    """Verify bare pytest integrates all 110 Help E2E functions without suite duplication."""
    pyproject = tomllib.loads((STRIDE_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_opts = pyproject["tool"]["pytest"]["ini_options"]
    assert pytest_opts["testpaths"] == ["tests", "e2e_tests"]
    assert "python_files" not in pytest_opts

    reexport_path = STRIDE_ROOT / "e2e_tests" / "test_help_and_video_e2e.py"
    assert reexport_path.is_file(), "Missing e2e_tests/test_help_and_video_e2e.py collector"

    expected_names: list[str] = []
    for mod_file in sorted((STRIDE_ROOT / "e2e_tests" / "help_suite").glob("suite_tier*.py")):
        tree = ast.parse(mod_file.read_text(encoding="utf-8"))
        expected_names.extend(
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    assert len(expected_names) >= 110
    assert len(expected_names) == len(set(expected_names))

    reexport_tree = ast.parse(reexport_path.read_text(encoding="utf-8"))
    imported_names: set[str] = set()
    dunder_all: list[str] = []
    for node in reexport_tree.body:
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
            "e2e_tests.help_suite.suite_tier"
        ):
            for alias in node.names:
                assert alias.name != "*", "Wildcard F403 re-exports are forbidden"
                imported_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    assert isinstance(node.value, (ast.List, ast.Tuple))
                    dunder_all = [
                        elt.value
                        for elt in node.value.elts
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                    ]

    assert imported_names == set(expected_names)
    assert dunder_all == sorted(expected_names)


def test_adv_t5_c2_02_render_hyperframes_cli_help_exits_zero_without_touching_media() -> None:
    """Ensure --help / -h prints usage and exits 0 without launching Chromium or touching media."""
    mp4_before = (MP4_PATH.stat().st_mtime_ns, _sha256(MP4_PATH))
    poster_before = (POSTER_PATH.stat().st_mtime_ns, _sha256(POSTER_PATH))
    env = {**os.environ, "CHROMIUM_BIN": "/bin/false"}

    for flag in ("--help", "-h"):
        proc = subprocess.run(
            ["node", str(RENDER_MJS), flag],
            cwd=STRIDE_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert proc.returncode == 0, f"{flag} exited {proc.returncode}: {proc.stderr}"
        assert "usage:" in proc.stdout.lower()

    assert (MP4_PATH.stat().st_mtime_ns, _sha256(MP4_PATH)) == mp4_before
    assert (POSTER_PATH.stat().st_mtime_ns, _sha256(POSTER_PATH)) == poster_before


def test_adv_t5_c2_03_render_hyperframes_cli_rejects_unknown_and_missing_value_flags() -> None:
    """Ensure unknown CLI flags and flag-swallowing missing values fail fast with exit code 2."""
    mp4_hash_before = _sha256(MP4_PATH)
    env = {**os.environ, "CHROMIUM_BIN": "/bin/false"}

    bad_invocations = [
        ["--unknown-flag"],
        ["--mp4", "--fps", "30"],
        ["--poster"],
        ["--workers", "abc"],
        ["--duration", "-5"],
        ["--fps", "0"],
        ["--crf", "99"],
        ["--poster-time", "-1"],
    ]
    for argv in bad_invocations:
        proc = subprocess.run(
            ["node", str(RENDER_MJS), *argv],
            cwd=STRIDE_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert proc.returncode == 2, (
            f"Expected CLI usage exit code 2 for {argv}, got {proc.returncode}: {proc.stderr}"
        )
        assert proc.stderr.strip(), f"Expected descriptive error on stderr for {argv}"

    assert _sha256(MP4_PATH) == mp4_hash_before


def test_adv_t5_c2_04_render_hyperframes_rejects_invalid_options_before_side_effects(
    tmp_path: Path,
) -> None:
    """Verify renderHyperframes validates numeric bounds and explicit --wav before creating dirs."""
    never_dir = tmp_path / "must_not_be_created"
    res = run_node_esm(
        r"""
        import { pathToFileURL } from "node:url";

        const strideRoot = PAYLOAD.strideRoot;
        const neverDir = PAYLOAD.neverDir;
        process.env.CHROMIUM_BIN = "/bin/false";
        const { renderHyperframes } = await import(
          pathToFileURL(path.join(strideRoot, "video", "render_hyperframes.mjs")).href
        );
        const htmlPath = path.join(strideRoot, "video", "stride_explainer_30s.html");
        const base = {
          html: htmlPath,
          mp4: path.join(neverDir, "out.mp4"),
          poster: path.join(neverDir, "out.png"),
        };

        const badCases = [
          { ...base, duration: 0 },
          { ...base, duration: -3 },
          { ...base, fps: 0 },
          { ...base, fps: Number.NaN },
          { ...base, workers: 0 },
          { ...base, workers: Number.NaN },
          { ...base, crf: -1 },
          { ...base, crf: 52 },
          { ...base, posterTime: -0.5 },
          { ...base, duration: 10, posterTime: 12 },
          { ...base, wav: path.join(neverDir, "missing.wav") },
        ];

        const rejected = [];
        for (const opts of badCases) {
          let failed = false;
          try {
            await renderHyperframes(opts);
          } catch (err) {
            failed = true;
            rejected.push(String(err.message || err));
          }
          if (!failed) {
            throw new Error("Accepted invalid options: " + JSON.stringify(opts));
          }
        }
        emitResult({
          rejectedCount: rejected.length,
          dirCreated: fs.existsSync(neverDir),
        });
        """,
        payload={"strideRoot": str(STRIDE_ROOT), "neverDir": str(never_dir)},
    )
    assert res["rejectedCount"] == 11
    assert res["dirCreated"] is False


def test_adv_t5_c2_05_render_hyperframes_exported_verifiers_and_clean_room_seek_driver() -> None:
    """Unit-test exported PNG/MP4 verifiers and deterministic clean-room GSAP seek driver."""
    res = run_node_esm(
        r"""
        import { pathToFileURL } from "node:url";

        const strideRoot = PAYLOAD.strideRoot;
        const mod = await import(
          pathToFileURL(path.join(strideRoot, "video", "render_hyperframes.mjs")).href
        );
        for (const fnName of [
          "parseArgs",
          "verifyRgbaPngBytes",
          "verifyMp4FastStartBoxes",
          "installCleanRoomGsap",
          "installPageSeekDriver",
        ]) {
          if (typeof mod[fnName] !== "function") {
            throw new Error(`Missing exported function ${fnName} on render_hyperframes.mjs`);
          }
        }

        const livePng = fs.readFileSync(
          path.join(strideRoot, "static", "media", "stride-overview-poster.png")
        );
        const pngInfo = mod.verifyRgbaPngBytes(livePng, 1080, 1920);

        const rgbMutated = Buffer.from(livePng);
        rgbMutated[25] = 2;
        let rgbRejected = false;
        try {
          mod.verifyRgbaPngBytes(rgbMutated, 1080, 1920);
        } catch {
          rgbRejected = true;
        }

        const ftyp = Buffer.alloc(20);
        ftyp.writeUInt32BE(20, 0);
        ftyp.write("ftypisom", 4, "ascii");
        const mdat = Buffer.alloc(16);
        mdat.writeUInt32BE(16, 0);
        mdat.write("mdat", 4, "ascii");
        const moov = Buffer.alloc(16);
        moov.writeUInt32BE(16, 0);
        moov.write("moov", 4, "ascii");
        let nonFastStartRejected = false;
        try {
          mod.verifyMp4FastStartBoxes(Buffer.concat([ftyp, mdat, moov]));
        } catch {
          nonFastStartRejected = true;
        }

        function attachStyleBag(node) {
          const bag = new Map();
          const styleObj = {
            getPropertyValue(k) {
              return bag.get(String(k)) || "";
            },
            setProperty(k, v) {
              const s = String(v);
              bag.set(String(k), s);
              styleObj[String(k)] = s;
            },
          };
          node.style = styleObj;
          return node;
        }

        const doc = createMemoryDocument();
        const comp = attachStyleBag(
          el(
            "div",
            {
              id: "composition",
              attrs: {
                "data-composition-id": "stride-overview-30s",
                "data-width": "1080",
                "data-height": "1920",
              },
            },
            [],
            doc
          )
        );
        const clip = attachStyleBag(
          el(
            "div",
            {
              id: "clip-beat-1",
              className: "clip",
              attrs: { "data-start": "0", "data-duration": "4" },
            },
            [],
            doc
          )
        );
        const box = attachStyleBag(el("div", { id: "probe-box" }, [], doc));
        clip.appendChild(box);
        comp.appendChild(clip);
        doc.body.appendChild(comp);

        const sandbox = {
          window: null,
          globalThis: null,
          document: doc,
          Element: box.constructor,
          getComputedStyle: (node) => node.style,
          Math,
          Number,
          String,
          Array,
          Object,
          Map,
          Set,
          WeakMap,
          Promise,
          parseFloat,
          parseInt,
          performance: { now: () => 0 },
          requestAnimationFrame: () => 0,
        };
        sandbox.window = sandbox;
        sandbox.globalThis = sandbox;
        vm.createContext(sandbox);
        vm.runInContext(`(${mod.installCleanRoomGsap.toString()})();`, sandbox);

        const tl = sandbox.window.gsap.timeline();
        tl.fromTo(box, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 2 }, 0);
        sandbox.window.__timelines = { "stride-overview-30s": tl };
        const driverInfo = vm.runInContext(`(${mod.installPageSeekDriver.toString()})();`, sandbox);

        await sandbox.window.__strideSeekToTime(0);
        const op0 = Number(box.style.getPropertyValue("opacity"));
        const vis0 = clip.style.visibility;
        await sandbox.window.__strideSeekToTime(1);
        const op1 = Number(box.style.getPropertyValue("opacity"));
        await sandbox.window.__strideSeekToTime(2);
        const op2 = Number(box.style.getPropertyValue("opacity"));
        await sandbox.window.__strideSeekToTime(5);
        const vis5 = clip.style.visibility;

        emitResult({
          pngInfo,
          rgbRejected,
          nonFastStartRejected,
          driverInfo,
          op0,
          op1,
          op2,
          vis0,
          vis5,
        });
        """,
        payload={"strideRoot": str(STRIDE_ROOT)},
    )
    assert res["pngInfo"] == {"width": 1080, "height": 1920, "bitDepth": 8, "colorType": 6}
    assert res["rgbRejected"] is True
    assert res["nonFastStartRejected"] is True
    assert res["driverInfo"]["compId"] == "stride-overview-30s"
    assert res["driverInfo"]["clipCount"] == 1
    assert res["op0"] == pytest.approx(0.0, abs=1e-3)
    assert 0.1 < res["op1"] < 0.99
    assert res["op2"] == pytest.approx(1.0, abs=1e-3)
    assert res["vis0"] == "visible"
    assert res["vis5"] == "hidden"


def test_adv_t5_c2_06_scan_vtt_captions_rejects_malformed_cues_and_unsafe_markup() -> None:
    """Ensure scan_vtt_captions enforces W3C cue grammar, monotonic timing, and tag safety."""
    assert (
        tss.scan_vtt_captions(
            "static/media/stride-overview-30s.vtt",
            VTT_PATH.read_text(encoding="utf-8"),
        )
        == []
    )

    invalid_payloads = {
        "comment_arrow_zero_cues": "WEBVTT\n\n<!-- HTML comment arrow -->\n",
        "missing_header_blank_line": "WEBVTT\n00:00.000 --> 00:04.000\nMissing blank line\n",
        "inverted_timestamps": "WEBVTT\n\n1\n00:10.000 --> 00:04.000\nEnd before start\n",
        "equal_zero_duration_cue": "WEBVTT\n\n1\n00:05.000 --> 00:05.000\nZero length\n",
        "non_monotonic_cues": (
            "WEBVTT\n\n1\n00:08.000 --> 00:12.000\nFirst\n\n"
            "2\n00:03.000 --> 00:06.000\nBackwards start\n"
        ),
        "seconds_out_of_range": "WEBVTT\n\n1\n00:00.000 --> 00:75.000\nInvalid seconds\n",
        "empty_cue_text": "WEBVTT\n\n1\n00:00.000 --> 00:04.000\n\n",
        "embedded_img_tag": 'WEBVTT\n\n1\n00:00.000 --> 00:04.000\n<img src="/x.png">Hi\n',
        "embedded_svg_onload": "WEBVTT\n\n1\n00:00.000 --> 00:04.000\n<svg onload=alert(1)>\n",
        "bom_prefixed": "\ufeffWEBVTT\n\n1\n00:00.000 --> 00:04.000\nBOM header\n",
        "file_scheme_leak": f"WEBVTT\n\n1\n00:00.000 --> 00:04.000\nSee {_FILE_HOSTS_URI}\n",
    }
    for label, payload in invalid_payloads.items():
        violations = tss.scan_vtt_captions(f"adv_{label}.vtt", payload)
        assert violations, f"scan_vtt_captions falsely accepted {label}"


def test_adv_t5_c2_07_validate_mp4_bytes_enforces_faststart_moov_before_mdat_and_bounds() -> None:
    """Ensure validate_mp4_bytes rejects moov-less stubs, mdat-before-moov, and >5 MB blobs."""
    assert tss.validate_mp4_bytes("live stride-overview-30s.mp4", MP4_PATH.read_bytes()) == []

    ftyp = struct.pack(">I4s4sI4s", 20, b"ftyp", b"isom", 512, b"isom")
    moov = struct.pack(">I4s8s", 16, b"moov", b"\x00" * 8)
    mdat = struct.pack(">I4s8s", 16, b"mdat", b"\x00" * 8)
    assert tss.validate_mp4_bytes("synthetic valid faststart", ftyp + moov + mdat) == []

    invalid_blobs = {
        "ftyp_only_stub": ftyp,
        "mdat_before_moov": ftyp + mdat + moov,
        "missing_mdat": ftyp + moov,
        "truncated_box_size": ftyp + struct.pack(">I4s", 9999, b"moov"),
        "bad_ftyp_size_4": struct.pack(">I4s4s", 4, b"ftyp", b"isom") + moov + mdat,
        "oversized_5mb_plus_1": (
            ftyp
            + moov
            + struct.pack(">I4s", tss.MAX_MP4_BYTES, b"mdat")
            + (b"\x00" * (tss.MAX_MP4_BYTES - 8))
        ),
    }
    for label, blob in invalid_blobs.items():
        errors = tss.validate_mp4_bytes(label, blob)
        assert errors, f"validate_mp4_bytes falsely accepted {label}"


def test_adv_t5_c2_08_static_inventory_requires_all_media_assets_and_scans_video_sources() -> None:
    """Verify unconditional media inventory, 33-entry SW precache, and clean video/ sources."""
    assert MP4_PATH.is_file() and MP4_PATH.stat().st_size > 50_000
    assert VTT_PATH.is_file() and not VTT_PATH.read_bytes().startswith(b"\xef\xbb\xbf")
    assert POSTER_PATH.is_file()
    assert (
        tss.validate_rgba_png_bytes("poster", POSTER_PATH.read_bytes(), expected_size=(1080, 1920))
        == []
    )

    sw_urls = tss._extract_sw_precache_urls((STRIDE_ROOT / "static" / "sw.js").read_text("utf-8"))
    assert len(sw_urls) == tss.EXPECTED_PRECACHE_COUNT == 33
    assert "/static/media/stride-overview-30s.vtt" in sw_urls
    assert "/static/media/stride-overview-poster.png" in sw_urls
    assert all(not u.endswith(".mp4") for u in sw_urls)

    for src_path in sorted(VIDEO_DIR.iterdir()):
        if src_path.is_file() and src_path.suffix in {".html", ".mjs", ".py"}:
            rel = str(src_path.relative_to(STRIDE_ROOT))
            assert tss._scan_boundary_leaks(rel, src_path.read_text(encoding="utf-8")) == []


def test_adv_t5_c2_09_live_bff_mp4_range_206_416_poster_rgba_and_vtt_strict_csp(
    anon_client: StrideE2EClient,
    make_harness: Callable[..., E2EHarness],
) -> None:
    """Verify live BFF serves MP4 200/206/416, RGBA poster, and VTT with strict security headers."""
    full_resp = anon_client.get("/static/media/stride-overview-30s.mp4")
    assert full_resp.status_code == 200
    assert tss.validate_csp_header(full_resp.headers.get("content-security-policy", "")) == []
    assert full_resp.headers.get("x-content-type-options") == "nosniff"
    assert full_resp.headers.get("x-frame-options") == "DENY"
    total_len = len(full_resp.content)

    prod_harness = make_harness(
        app_env="production",
        local_dev_auth=False,
        env_overrides={"PUBLIC_BASE_URL": "https://stride.example.com"},
    )
    prod_https = prod_harness.make_actor(scheme="https")
    range_resp = prod_https.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=0-1023"},
    )
    assert range_resp.status_code == 206
    assert range_resp.headers["content-range"] == f"bytes 0-1023/{total_len}"
    assert range_resp.headers.get("accept-ranges") == "bytes"
    assert len(range_resp.content) == 1024
    assert range_resp.content == full_resp.content[:1024]
    assert tss.validate_csp_header(range_resp.headers.get("content-security-policy", "")) == []
    assert range_resp.headers.get("x-content-type-options") == "nosniff"
    assert range_resp.headers.get("x-frame-options") == "DENY"
    assert range_resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    bad_range = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": f"bytes={total_len + 1000}-{total_len + 2000}"},
    )
    assert bad_range.status_code == 416
    assert tss.validate_csp_header(bad_range.headers.get("content-security-policy", "")) == []

    poster_resp = anon_client.get("/static/media/stride-overview-poster.png")
    assert poster_resp.status_code == 200
    assert tss.validate_csp_header(poster_resp.headers.get("content-security-policy", "")) == []
    assert (
        tss.validate_rgba_png_bytes("HTTP poster", poster_resp.content, expected_size=(1080, 1920))
        == []
    )

    vtt_resp = anon_client.get("/static/media/stride-overview-30s.vtt")
    assert vtt_resp.status_code == 200
    assert not vtt_resp.content.startswith(b"\xef\xbb\xbf")
    assert tss.validate_csp_header(vtt_resp.headers.get("content-security-policy", "")) == []


def test_adv_t5_c2_10_synthesize_soundtrack_cli_help_precedence_and_directory_error(
    tmp_path: Path,
) -> None:
    """Verify synthesize_soundtrack CLI handles --help, bad flags, precedence, and dir paths."""
    synth = _load_synth_module()

    help_out = io.StringIO()
    with contextlib.redirect_stdout(help_out), pytest.raises(SystemExit) as help_exc:
        synth.parse_args(["--help"])
    assert help_exc.value.code == 0
    assert "usage:" in help_out.getvalue().lower()

    with contextlib.redirect_stderr(io.StringIO()), pytest.raises(SystemExit) as bad_exc:
        synth.parse_args(["--unknown-option"])
    assert bad_exc.value.code == 2

    pos = tmp_path / "positional.wav"
    opt = tmp_path / "override.wav"
    assert synth.parse_args([str(pos)]) == pos
    assert synth.parse_args([str(pos), "-o", str(opt)]) == opt
    assert synth.parse_args([]).name == "stride_overview_30s.wav"

    for invalid_target in ("", "   ", str(tmp_path)):
        with contextlib.redirect_stderr(io.StringIO()), pytest.raises(SystemExit) as dir_exc:
            synth.main(["-o", invalid_target])
        assert dir_exc.value.code == 2


def test_adv_t5_c2_11_synthesize_soundtrack_dsp_nyquist_fallback_and_mix_bounds() -> None:
    """Exercise Nyquist partial skip, generic N-oscillator loop, and _mix_event pan/bound guards."""
    synth = _load_synth_module()
    cache: dict[Any, list[float]] = {}

    stem = synth._get_pitch_stem(cache, "ep", 3000.0, 8000)
    assert len(stem) > 0
    assert all(abs(x) < 5.0 for x in stem)
    assert synth._get_pitch_stem(cache, "ep", 3000.0, 8000) is stem

    left = [0.0] * 320
    right = [0.0] * 320
    synth._mix_event(
        left,
        right,
        cache,
        rate_hz=8000,
        max_frames=320,
        start_s=5.0,
        duration_s=0.1,
        instrument="ep",
        freq_hz=3000.0,
        gain=0.5,
        pan=0.0,
    )
    synth._mix_event(
        left,
        right,
        cache,
        rate_hz=8000,
        max_frames=320,
        start_s=0.0,
        duration_s=0.0,
        instrument="ep",
        freq_hz=3000.0,
        gain=0.5,
        pan=0.0,
    )
    assert left == [0.0] * 320 and right == [0.0] * 320

    synth._mix_event(
        left,
        right,
        cache,
        rate_hz=8000,
        max_frames=320,
        start_s=0.0,
        duration_s=0.02,
        instrument="ep",
        freq_hz=3000.0,
        gain=0.6,
        pan=-5.0,
    )
    assert any(abs(v) > 1e-6 for v in left)
    assert all(abs(v) < 1e-9 for v in right)


def test_adv_t5_c2_12_help_article_watch_in_video_buttons_seek_all_8_chapters_and_guard_play() -> None:
    """Verify every article's 'Watch in 30s video' button seeks video, syncs chips, and guards play()."""
    res = run_node_esm(
        r"""
        import { HELP_ARTICLES } from "./data/help_articles.js";
        import { renderHelpView } from "./views/help.js";

        const doc = createMemoryDocument();
        const panel = el("section", { id: "panel-help" }, [], doc);
        doc.body.appendChild(panel);
        renderHelpView(panel, { doc });

        const video = doc.getElementById("stride-help-video");
        let playCount = 0;
        video.play = () => {
          playCount += 1;
          return Promise.reject(new Error("Simulated iOS autoplay rejection"));
        };

        const results = [];
        for (const article of HELP_ARTICLES) {
          const details = doc.getElementById(`help-article-${article.id}`);
          const btn = details.querySelector(".help-article-video-btn");
          btn.click();
          await Promise.resolve();
          const activeChips = panel
            .querySelectorAll(".help-chapter-chip")
            .filter((c) => c.getAttribute("aria-pressed") === "true");
          const rawChipSec =
            activeChips[0]?.getAttribute("data-chapter-seconds") ??
            activeChips[0]?.dataset?.chapterSeconds ??
            0;
          results.push({
            id: article.id,
            expectedSec: Number(article.videoChapterSeconds),
            actualSec: video.currentTime,
            activeChipCount: activeChips.length,
            activeChipStart: Number(rawChipSec),
            captionText: doc.getElementById("help-active-chapter-caption").textContent,
          });
        }
        emitResult({ count: results.length, playCount, results });
        """
    )
    assert res["count"] == 9
    assert res["playCount"] == 9
    for row in res["results"]:
        assert row["actualSec"] == pytest.approx(row["expectedSec"])
        assert row["activeChipCount"] == 1
        assert row["activeChipStart"] == pytest.approx(row["expectedSec"])
        assert len(row["captionText"].strip()) >= 20


def test_adv_t5_c2_13_all_four_activity_kinds_in_today_and_quick_log_sheet_keep_zero_pill_clutter() -> None:
    """Mount duration, count, yes_no, and avoid activities and verify 0 ? leaks in .pill-row."""
    res = run_node_esm(
        r"""
        import { renderTodayView } from "./views/today.js";
        import { openQuickLogSheet } from "./ui/sheet.js";

        const doc = createMemoryDocument();
        const cToday = el("section", { id: "panel-today" }, [], doc);
        const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
        doc.body.appendChild(cToday);
        doc.body.appendChild(sheet);

        const activities = [
          { activity_id: "a1", title: "Write", category_id: "c1", kind: "duration", daily_target: 60, quick_increments: [15, 30], minimum_version: "2m outline" },
          { activity_id: "a2", title: "Water", category_id: "c1", kind: "count", daily_target: 8, quick_increments: [1, 2], minimum_version: "1 glass" },
          { activity_id: "a3", title: "Stretch", category_id: "c1", kind: "yes_no", daily_target: 1, minimum_version: "2 breaths" },
          { activity_id: "a4", title: "No Sugar", category_id: "c1", kind: "avoid", daily_target: 1, minimum_version: "Herbal tea" },
        ];
        renderTodayView(cToday, {
          data: {
            local_date: "2026-11-22",
            hard_task: { task_id: "t1", title: "Tax prep", estimated_minutes: 30 },
            activities,
            tasks: [{ task_id: "t1", title: "Tax prep", category_id: "c1", status: "todo" }],
          },
          state: {},
          actions: {},
          doc,
        });
        openQuickLogSheet({
          activities,
          categories: [{ category_id: "c1", name: "Core", color: "#2F66D0" }],
          localDate: "2026-11-22",
        }, doc);

        const modeActionCounts = [];
        const pillRows = sheet.querySelectorAll(".pill-row");
        for (const actBtn of pillRows[0].querySelectorAll("button")) {
          actBtn.click();
          modeActionCounts.push(sheet.querySelectorAll(".pill-row").at(-1).querySelectorAll("button").length);
        }
        pillRows[1].querySelectorAll("button")[0].click();
        modeActionCounts.push(sheet.querySelectorAll(".pill-row").at(-1).querySelectorAll("button").length);

        const pillTipLeaks = doc
          .querySelectorAll(".pill-row")
          .reduce((n, r) => n + r.querySelectorAll(".help-tip-anchor").length, 0);
        const todayTopics = cToday
          .querySelectorAll(".help-tip-anchor")
          .map((a) => a.getAttribute("data-help-topic"))
          .sort();
        const sheetTopics = sheet
          .querySelectorAll(".help-tip-anchor")
          .map((a) => a.getAttribute("data-help-topic"));

        emitResult({ modeActionCounts, pillTipLeaks, todayTopics, sheetTopics });
        """
    )
    assert res["pillTipLeaks"] == 0
    assert all(c >= 2 for c in res["modeActionCounts"])
    assert res["todayTopics"] == [
        "discipline-score",
        "hard-task-timer",
        "pace-and-catch-up",
        "quick-logging",
    ]
    assert res["sheetTopics"] == ["quick-logging"]


def test_adv_t5_c2_14_empty_and_null_views_render_exact_help_topic_sets_not_vacuous_subsets() -> None:
    """Assert exact help-tip topic lists across empty/null Today, Plan, Goals, Family, and Me."""
    res = run_node_esm(
        r"""
        import { renderTodayView } from "./views/today.js";
        import { renderPlanView } from "./views/plan.js";
        import { renderGoalsView } from "./views/goals.js";
        import { renderFamilyView } from "./views/family.js";
        import { renderMeView } from "./views/me.js";

        const doc = createMemoryDocument();
        const sections = ["today", "plan", "goals", "family", "me"].map((k) => {
          const s = el("section", { id: `empty-${k}` }, [], doc);
          doc.body.appendChild(s);
          return s;
        });
        renderTodayView(sections[0], {
          data: { local_date: "2026-11-22", hard_task: null, activities: [], tasks: [] },
          state: {},
          actions: {},
          doc,
        });
        renderPlanView(sections[1], {
          data: { capacity_strip: [], categories: [], activities: [] },
          state: {},
          actions: {},
          doc,
        });
        renderGoalsView(sections[2], { data: { goals: [] }, state: {}, actions: {}, doc });
        renderFamilyView(sections[3], { data: { household: null }, state: {}, actions: {}, doc });
        renderMeView(sections[4], { data: { user: {}, categories: [] }, actions: {}, doc });

        const topicsOf = (s) =>
          s.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")).sort();
        const allIds = doc.querySelectorAll("[id]").map((n) => n.id);
        emitResult({
          today: topicsOf(sections[0]),
          plan: topicsOf(sections[1]),
          goals: topicsOf(sections[2]),
          family: topicsOf(sections[3]),
          me: topicsOf(sections[4]),
          totalIds: allIds.length,
          uniqueIds: new Set(allIds).size,
        });
        """
    )
    assert res["today"] == [
        "discipline-score",
        "hard-task-timer",
        "pace-and-catch-up",
        "quick-logging",
    ]
    assert res["plan"] == [
        "capacity-strip",
        "cue-stack-and-swap",
        "master-time-budget",
        "sunday-weekly-review",
    ]
    assert res["goals"] == ["identity-and-plateau", "outcome-metrics"]
    assert res["family"] == ["task-requests"]
    assert res["me"] == ["points-freezes-sharing"]
    assert res["totalIds"] == res["uniqueIds"]


def test_adv_t5_c2_15_unauthenticated_sign_in_help_round_trip_strictly_restores_auth_gate(
    anon_client: StrideE2EClient,
) -> None:
    """Strictly verify unauthenticated Sign-In -> #help-open-btn -> #help-back-btn without vacuous ifs."""
    unauth_html = anon_client.get("/").text
    with live_stride_http_bridge(anon_client) as anon_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            const fetchedPaths = [];
            installBridgeFetch(PAYLOAD.baseUrl);
            const origFetch = globalThis.fetch;
            globalThis.fetch = async (url, init) => {
              fetchedPaths.push(String(url));
              return origFetch(url, init);
            };
            await bootStrideApp(doc, win);
            await flushAsync();

            const helpBtn = doc.getElementById("help-open-btn");
            const viewRoot = doc.getElementById("view-root");
            const primaryNav = doc.getElementById("primary-nav");

            const beforeClick = {
              signInTitle: doc.getElementById("app-page-title").textContent,
              helpBtnExists: Boolean(helpBtn),
              helpBtnVisible: Boolean(helpBtn && !isElementHidden(helpBtn)),
              navHidden: Boolean(primaryNav && isElementHidden(primaryNav)),
              videoAbsentBefore: doc.getElementById("stride-help-video") === null,
            };

            helpBtn.click();
            await flushAsync();

            const videoEl = doc.getElementById("stride-help-video");
            const backBtn = doc.getElementById("help-back-btn");
            const inHelp = {
              helpTitle: doc.getElementById("app-page-title").textContent,
              navStillHidden: Boolean(primaryNav && isElementHidden(primaryNav)),
              videoMounted: Boolean(videoEl),
              articleCount: viewRoot.querySelectorAll(".help-article-card").length,
              backBtnExists: Boolean(backBtn),
            };

            backBtn.click();
            await flushAsync();

            const afterBack = {
              restoredTitle: doc.getElementById("app-page-title").textContent,
              videoUnmountedAfterBack: doc.getElementById("stride-help-video") === null,
              navStillHidden: Boolean(primaryNav && isElementHidden(primaryNav)),
              todayFetches: fetchedPaths.filter((p) => p.includes("/api/today")).length,
            };
            emitResult({ beforeClick, inHelp, afterBack });
            """,
            payload={"baseUrl": anon_url, "html": unauth_html},
        )
    assert res["beforeClick"] == {
        "signInTitle": "Sign in to Stride",
        "helpBtnExists": True,
        "helpBtnVisible": True,
        "navHidden": True,
        "videoAbsentBefore": True,
    }
    assert res["inHelp"] == {
        "helpTitle": "Help & 30s Video Guide",
        "navStillHidden": True,
        "videoMounted": True,
        "articleCount": 9,
        "backBtnExists": True,
    }
    assert res["afterBack"] == {
        "restoredTitle": "Sign in to Stride",
        "videoUnmountedAfterBack": True,
        "navStillHidden": True,
        "todayFetches": 0,
    }


def test_adv_t5_c2_16_all_stride_files_enforce_canonical_apache_header_and_readme_accuracy() -> None:
    """Verify 14-line Eri Santos Apache-2.0 headers, zero file-scheme URIs, and accurate README counts."""
    skip_dirs = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
    py_files = sorted(
        p for p in STRIDE_ROOT.rglob("*.py") if not (set(p.parts) & skip_dirs)
    )
    assert len(py_files) >= 54
    for p in py_files:
        lines = p.read_text(encoding="utf-8").splitlines()
        assert lines[:14] == CANONICAL_PY_HEADER, f"Non-canonical 14-line header in {p}"

    for p in sorted(STRIDE_ROOT.rglob("*")):
        if not p.is_file() or (set(p.parts) & skip_dirs):
            continue
        if p.suffix.lower() in {".png", ".mp4", ".wav", ".ico", ".woff2"}:
            continue
        # Skip gitignored local SQLite artifacts (e.g. stride_dev.db created by `python -m stride.main`).
        if p.suffix.lower() in {".db", ".sqlite", ".sqlite3"} or p.name.endswith(
            ("-wal", "-shm", "-journal")
        ):
            continue
        txt = p.read_text(encoding="utf-8")
        assert _FILE_SCHEME not in txt, f"Forbidden literal file-scheme URI in {p}"
        if p.suffix in {".js", ".mjs", ".css"} or p == EXPLAINER_HTML:
            head = "\n".join(txt.splitlines()[:5])
            assert "Copyright 2026 Eri Santos" in head, f"Missing personal copyright in {p}"
            assert "SPDX-License-Identifier: Apache-2.0" in head, f"Missing SPDX tag in {p}"

    readme_txt = (STRIDE_ROOT / "README.md").read_text(encoding="utf-8")
    assert "140 test functions / 144 collected items" not in readme_txt, (
        "Stale pre-M4 E2E test count comment remains in ai-apps/stride/README.md"
    )


# ===========================================================================
# Challenger 1 — Dual-Backend Live Activity Kinds, Self-Loop & Dev-Login
# Recovery, Media Verb/Range Matrix, and 375px Chromium Formula Layout (4)
# ===========================================================================


def test_adv_live_four_activity_kinds_pill_rows_and_quick_log_sheet_zero_tooltips(
    dual_backend_harness: E2EHarness,
) -> None:
    """Seed all 4 activity kinds on SQLite & Firestore, round-trip POST /api/log, and assert 0 pill-row tooltips."""
    dual_backend_harness.clock.set_local("2026-11-22", "11:00", "UTC")
    actor = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cats = actor.category_map()
    core_cat_id = cats["Core work"]["category_id"]
    self_cat_id = cats["Self-improvement"]["category_id"]

    seeded_specs = [
        {
            "title": "Deep focus sprint",
            "category_id": core_cat_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30, 60],
            "minimum_version": "2-min outline",
        },
        {
            "title": "Hydration glasses",
            "category_id": self_cat_id,
            "kind": "count",
            "daily_target": 8,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [1, 2],
            "minimum_version": "1 sip",
        },
        {
            "title": "Morning mobility",
            "category_id": self_cat_id,
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "2 shoulder rolls",
        },
        {
            "title": "Zero doomscrolling",
            "category_id": self_cat_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "Phone in hallway",
        },
    ]
    created_ids: dict[str, str] = {}
    for spec in seeded_specs:
        resp = actor.post("/api/plan/activities", json=spec)
        assert resp.status_code == 200, resp.text
        created_ids[spec["kind"]] = resp.json()["activity"]["activity_id"]

    today_payload = actor.get("/api/today").json()
    me_payload = actor.get("/api/me").json()
    assert {a["kind"] for a in today_payload["activities"]} >= {
        "duration",
        "count",
        "yes_no",
        "avoid",
    }

    with live_stride_http_bridge(actor) as bridge_url:
        probe = run_node_esm(
            r"""
            import { renderTodayView } from "./views/today.js";
            import { openQuickLogSheet } from "./ui/sheet.js";
            import { makeIdempotencyKey } from "./api.js";

            installBridgeFetch(PAYLOAD.baseUrl);
            const doc = createMemoryDocument();
            const todaySection = el("section", { id: "panel-today" }, [], doc);
            const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
            doc.body.appendChild(todaySection);
            doc.body.appendChild(sheet);

            const submittedPayloads = [];
            async function submitLiveLog(wire) {
              const body = { ...wire };
              delete body.title;
              if (!body.idempotency_key) {
                body.idempotency_key = makeIdempotencyKey("t5");
              }
              const res = await fetch("/api/log", {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  "X-CSRF-Token": PAYLOAD.csrfToken,
                },
                body: JSON.stringify(body),
              });
              if (!res.ok) {
                throw new Error(`POST /api/log failed (${res.status}): ${await res.text()}`);
              }
              const json = await res.json();
              submittedPayloads.push({ wire: body, status: res.status, points: json.points_awarded });
            }

            const pendingPromises = [];
            renderTodayView(todaySection, {
              data: PAYLOAD.today,
              state: {},
              actions: {
                onQuickLog: (p) => {
                  pendingPromises.push(submitLiveLog(p));
                },
              },
              doc,
            });

            openQuickLogSheet(
              {
                activities: PAYLOAD.today.activities,
                categories: PAYLOAD.me.categories,
                localDate: PAYLOAD.today.local_date,
                onSubmitLog: (p) => {
                  pendingPromises.push(submitLiveLog(p));
                },
              },
              doc
            );

            const allTodayButtons = todaySection
              .querySelectorAll(".pill-row")
              .flatMap((row) => row.querySelectorAll("button"));
            const allTodayBtnTexts = allTodayButtons.map((b) => b.textContent.trim());

            const allSheetBtnTexts = [];
            const sheetActivityChips = sheet.querySelectorAll(".pill-row")[0]?.querySelectorAll("button") || [];
            for (const chip of sheetActivityChips) {
              chip.click();
              const actionBtns =
                sheet
                  .querySelectorAll(".pill-row")
                  .at(-1)
                  ?.querySelectorAll("button") || [];
              for (const b of actionBtns) {
                allSheetBtnTexts.push(b.textContent.trim());
              }
            }

            const activityCards = todaySection.querySelectorAll(".activity-card");
            const countCard = activityCards.find((c) => c.textContent.includes("Hydration glasses"));
            const yesNoCard = activityCards.find((c) => c.textContent.includes("Morning mobility"));
            const countPlusOneBtn = countCard
              ?.querySelectorAll("button")
              .find((b) => b.textContent.trim() === "+1");
            const yesNoDoneBtn = yesNoCard
              ?.querySelectorAll("button")
              .find((b) => b.textContent.trim() === "Done");

            if (!countPlusOneBtn || !yesNoDoneBtn) {
              throw new Error(
                "Missing +1 or Done pill buttons in rendered Today view: " +
                  JSON.stringify(allTodayBtnTexts)
              );
            }
            countPlusOneBtn.click();
            yesNoDoneBtn.click();
            await Promise.all(pendingPromises);

            const pillTooltipLeaks = doc
              .querySelectorAll(".pill-row")
              .reduce(
                (acc, row) =>
                  acc +
                  row.querySelectorAll(".help-tip-btn").length +
                  row.querySelectorAll(".help-tip-anchor").length,
                0
              );

            emitResult({
              allTodayBtnTexts,
              allSheetBtnTexts,
              submittedCount: submittedPayloads.length,
              pillTooltipLeaks,
            });
            """,
            payload={
                "baseUrl": bridge_url,
                "csrfToken": actor.csrf_token,
                "today": today_payload,
                "me": me_payload,
            },
        )

    assert probe["pillTooltipLeaks"] == 0
    assert probe["submittedCount"] == 2
    btn_texts = set(probe["allTodayBtnTexts"])
    sheet_btn_texts = set(probe["allSheetBtnTexts"])
    assert {"+15 min", "+1", "Done", "Kept", "Log slip"}.issubset(btn_texts)
    assert {"+15 min", "+1 count", "Done", "Kept today", "Log slip"}.issubset(sheet_btn_texts)
    assert any(t.startswith("2-min:") for t in btn_texts)

    refreshed = actor.get("/api/today").json()
    by_id = {a["activity_id"]: a for a in refreshed["activities"]}
    assert by_id[created_ids["count"]]["logged_today_count"] == 1
    assert by_id[created_ids["yes_no"]]["is_met_today"] is True
    assert by_id[created_ids["yes_no"]]["today_outcome"] == "done"


def test_adv_unauthenticated_repeat_help_open_back_and_dev_login_recovery(
    e2e_harness: E2EHarness,
) -> None:
    """Verify anonymous double #help-open-btn, corrupted previousTab='help' Back guard, and dev-login recovery."""
    e2e_harness.clock.set_local("2026-11-22", "09:30", "UTC")
    actor = e2e_harness.make_actor(scheme="http")
    shell_html = actor.get("/").text

    with live_stride_http_bridge(actor) as bridge_url:
        res = run_node_esm(
            r"""
            const { bootStrideApp } = await import("./main.js");
            const { appStore } = await import("./store.js");

            const doc = hydrateHtmlFromString(PAYLOAD.html);
            const win = createMockWindow();
            installBridgeFetch(PAYLOAD.baseUrl);

            await bootStrideApp(doc, win);
            await flushAsync();

            const helpOpenBtn = doc.getElementById("help-open-btn");
            const primaryNav = doc.getElementById("primary-nav");
            const titleEl = doc.getElementById("app-page-title");

            helpOpenBtn.click();
            await flushAsync();
            helpOpenBtn.click();
            await flushAsync();

            const afterDoubleOpen = {
              title: titleEl.textContent,
              navHidden: isElementHidden(primaryNav),
              activeTab: appStore.getState().activeTab,
              previousTab: appStore.getState().previousTab,
            };

            appStore.setState({ previousTab: "help" });
            const backBtn = doc.getElementById("help-back-btn");
            backBtn.click();
            await flushAsync();

            const afterCorruptedBack = {
              title: titleEl.textContent,
              navHidden: isElementHidden(primaryNav),
              activeTab: appStore.getState().activeTab,
              videoUnmounted: doc.getElementById("stride-help-video") === null,
            };

            const anaBtn = doc.querySelector('[data-user-id="user_ana"]');
            if (!anaBtn) {
              throw new Error("Expected [data-user-id='user_ana'] dev persona button on Sign-In view");
            }
            anaBtn.click();
            await flushAsync(12);

            const afterDevLogin = {
              authenticated: appStore.getState().authenticated,
              activeTab: appStore.getState().activeTab,
              navHidden: isElementHidden(primaryNav),
              title: titleEl.textContent,
            };

            emitResult({ afterDoubleOpen, afterCorruptedBack, afterDevLogin });
            """,
            payload={"baseUrl": bridge_url, "html": shell_html},
        )

    assert res["afterDoubleOpen"] == {
        "title": "Help & 30s Video Guide",
        "navHidden": True,
        "activeTab": "help",
        "previousTab": "today",
    }
    assert res["afterCorruptedBack"] == {
        "title": "Sign in to Stride",
        "navHidden": True,
        "activeTab": "today",
        "videoUnmounted": True,
    }
    assert res["afterDevLogin"]["authenticated"] is True
    assert res["afterDevLogin"]["activeTab"] == "today"
    assert res["afterDevLogin"]["navHidden"] is False
    assert res["afterDevLogin"]["title"] not in {"Sign in to Stride", "Help & 30s Video Guide"}
    assert "Nov" in res["afterDevLogin"]["title"] or "2026" in res["afterDevLogin"]["title"]


def test_adv_bff_media_range_206_416_options_head_405_security_headers(
    anon_client: StrideE2EClient,
) -> None:
    """Verify GET 200, Range 206, Range 416, OPTIONS 204, and HEAD 405 headers across all 3 media assets."""
    media_routes = (
        "/static/media/stride-overview-30s.mp4",
        "/static/media/stride-overview-30s.vtt",
        "/static/media/stride-overview-poster.png",
    )
    for route in media_routes:
        get_resp = anon_client.get(route)
        assert get_resp.status_code == 200, f"GET {route} failed: {get_resp.status_code}"
        total_len = len(get_resp.content)
        assert total_len > 256
        csp_get = get_resp.headers.get("content-security-policy", "")
        assert "media-src 'self'" in csp_get
        assert tss.validate_csp_header(csp_get) == []
        assert get_resp.headers.get("x-content-type-options") == "nosniff"

        end_byte = min(1023, total_len - 1)
        range_resp = anon_client.get(route, headers={"Range": f"bytes=0-{end_byte}"})
        assert range_resp.status_code == 206
        assert range_resp.headers["content-range"] == f"bytes 0-{end_byte}/{total_len}"
        assert len(range_resp.content) == end_byte + 1
        assert range_resp.content == get_resp.content[: end_byte + 1]
        assert tss.validate_csp_header(range_resp.headers.get("content-security-policy", "")) == []
        assert range_resp.headers.get("x-content-type-options") == "nosniff"

        bad_range = anon_client.get(
            route,
            headers={"Range": "bytes=99999999-100000000"},
        )
        assert bad_range.status_code == 416
        assert tss.validate_csp_header(bad_range.headers.get("content-security-policy", "")) == []
        assert bad_range.headers.get("x-content-type-options") == "nosniff"

        opt_resp = anon_client.request("OPTIONS", route)
        assert opt_resp.status_code == 204
        assert opt_resp.headers.get("allow") == "GET, POST, OPTIONS"
        assert "no-store" not in opt_resp.headers.get("cache-control", "").lower()
        assert tss.validate_csp_header(opt_resp.headers.get("content-security-policy", "")) == []
        assert opt_resp.headers.get("x-content-type-options") == "nosniff"

        head_resp = anon_client.request("HEAD", route)
        assert head_resp.status_code == 405
        assert head_resp.headers.get("allow") == "GET, POST, OPTIONS"
        assert tss.validate_csp_header(head_resp.headers.get("content-security-policy", "")) == []
        assert head_resp.headers.get("x-content-type-options") == "nosniff"


def test_adv_help_formula_box_375px_wrapping_all_guides_expanded(
    anon_client: StrideE2EClient,
    tmp_path: Path,
) -> None:
    """Verify .help-formula-box CSS rules and 375x812 headless Chromium layout with all 8 guides open."""
    views_css = (STRIDE_ROOT / "static" / "css" / "views.css").read_text(encoding="utf-8")
    box_match = re.search(r"\.help-formula-box\s*\{([^}]*)\}", views_css)
    copy_match = re.search(r"\.help-formula-box__copy\s*\{([^}]*)\}", views_css)
    assert box_match is not None, "Missing .help-formula-box rule in static/css/views.css"
    assert copy_match is not None, "Missing .help-formula-box__copy rule in static/css/views.css"
    assert re.search(r"min-width\s*:\s*0\b", box_match.group(1)), (
        ".help-formula-box must set min-width: 0"
    )
    assert re.search(r"min-width\s*:\s*0\b", copy_match.group(1)), (
        ".help-formula-box__copy must set min-width: 0"
    )
    assert re.search(r"overflow-wrap\s*:\s*(?:anywhere|break-word)\b", copy_match.group(1)), (
        ".help-formula-box__copy must set overflow-wrap: anywhere|break-word"
    )

    with live_stride_http_bridge(anon_client) as bridge_url:
        metrics = run_node_esm(
            r"""
            import { spawn } from "node:child_process";
            import os from "node:os";

            async function findChromium() {
              const homes = new Set([os.homedir()]);
              try {
                if (os.userInfo().homedir) homes.add(os.userInfo().homedir);
              } catch {}
              const roots = [];
              if (process.env.PLAYWRIGHT_BROWSERS_PATH) {
                roots.push(process.env.PLAYWRIGHT_BROWSERS_PATH);
              }
              for (const h of homes) {
                if (h) roots.push(path.join(h, ".cache", "ms-playwright"));
              }
              for (const root of roots) {
                const entries = await fs.promises.readdir(root).catch(() => []);
                const shells = entries
                  .filter((e) => e.startsWith("chromium_headless_shell-"))
                  .sort()
                  .reverse();
                for (const d of shells) {
                  const bin = path.join(
                    root,
                    d,
                    "chrome-headless-shell-linux64",
                    "chrome-headless-shell"
                  );
                  if (fs.existsSync(bin)) return bin;
                }
              }
              for (const sysBin of ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"]) {
                if (fs.existsSync(sysBin)) return sysBin;
              }
              throw new Error("Could not locate chrome-headless-shell for 375x812 layout test");
            }

              function connectCdp(wsUrl) {
              return new Promise((resolve, reject) => {
                const ws = new WebSocket(wsUrl);
                let seq = 1;
                const pending = new Map();
                const events = new Map();
                ws.addEventListener("message", (ev) => {
                  const msg = JSON.parse(String(ev.data));
                  if (msg.id && pending.has(msg.id)) {
                    const p = pending.get(msg.id);
                    pending.delete(msg.id);
                    if (msg.error) p.reject(new Error(JSON.stringify(msg.error)));
                    else p.resolve(msg.result);
                  } else if (msg.method && events.has(msg.method)) {
                    for (const fn of [...events.get(msg.method)]) fn(msg);
                  }
                });
                ws.addEventListener("error", (err) => reject(err));
                ws.addEventListener("open", () => {
                  resolve({
                    send(method, params = {}, sessionId = undefined) {
                      const id = seq++;
                      return new Promise((res, rej) => {
                        pending.set(id, { resolve: res, reject: rej });
                        const payload = sessionId
                          ? { id, method, params, sessionId }
                          : { id, method, params };
                        ws.send(JSON.stringify(payload));
                      });
                    },
                    once(method) {
                      return new Promise((res) => {
                        const list = events.get(method) || [];
                        const handler = (m) => {
                          const idx = list.indexOf(handler);
                          if (idx >= 0) list.splice(idx, 1);
                          res(m);
                        };
                        list.push(handler);
                        events.set(method, list);
                      });
                    },
                    close() {
                      try { ws.close(); } catch {}
                    },
                  });
                });
              });
            }

            const chromiumBin = await findChromium();
            const userDataDir = path.join(PAYLOAD.tmpDir, "cdp-profile");
            const homeDir = path.join(PAYLOAD.tmpDir, "cdp-home");
            fs.mkdirSync(userDataDir, { recursive: true });
            fs.mkdirSync(homeDir, { recursive: true });

            const chromeProc = spawn(
              chromiumBin,
              [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--hide-scrollbars",
                "--window-size=375,812",
                "--remote-debugging-port=0",
                `--user-data-dir=${userDataDir}`,
                "about:blank",
              ],
              {
                env: {
                  ...process.env,
                  HOME: homeDir,
                  XDG_CONFIG_HOME: homeDir,
                  XDG_CACHE_HOME: homeDir,
                  XDG_RUNTIME_DIR: homeDir,
                },
                stdio: ["ignore", "pipe", "pipe"],
              }
            );

            let cdp = null;
            try {
              const wsUrl = await new Promise((resolve, reject) => {
                let buf = "";
                const timer = setTimeout(
                  () => reject(new Error("Timed out launching chrome-headless-shell: " + buf)),
                  12000
                );
                chromeProc.stderr.on("data", (chunk) => {
                  buf += chunk.toString("utf8");
                  const m = /DevTools listening on (ws:\/\/[^\s]+)/.exec(buf);
                  if (m) {
                    clearTimeout(timer);
                    resolve(m[1]);
                  }
                });
                chromeProc.on("exit", (code) => {
                  clearTimeout(timer);
                  reject(new Error(`chrome-headless-shell exited early (${code}): ${buf}`));
                });
              });

              cdp = await connectCdp(wsUrl);
              const { targetId } = await cdp.send("Target.createTarget", {
                url: "about:blank",
              });
              const { sessionId } = await cdp.send("Target.attachToTarget", {
                targetId,
                flatten: true,
              });
              await cdp.send("Page.enable", {}, sessionId);
              await cdp.send("Runtime.enable", {}, sessionId);
              await cdp.send(
                "Emulation.setDeviceMetricsOverride",
                { width: 375, height: 812, deviceScaleFactor: 2, mobile: true },
                sessionId
              );
              const loaded = cdp.once("Page.loadEventFired");
              await cdp.send(
                "Page.navigate",
                { url: `${PAYLOAD.baseUrl}/prototype.html` },
                sessionId
              );
              await loaded;

              const evalResult = await cdp.send(
                "Runtime.evaluate",
                {
                  awaitPromise: true,
                  returnByValue: true,
                  expression: `
                    (async () => {
                      const deadline = Date.now() + 8000;
                      while (Date.now() < deadline) {
                        if (
                          document.readyState === "complete" &&
                          document.getElementById("help-open-btn") &&
                          document.querySelectorAll("#view-root *").length > 0
                        ) {
                          break;
                        }
                        await new Promise((r) => setTimeout(r, 25));
                      }
                      document.getElementById("help-open-btn").click();
                      await new Promise((r) => setTimeout(r, 80));

                      const cards = Array.from(document.querySelectorAll("details.help-article-card"));
                      for (const d of cards) {
                        d.open = true;
                      }
                      const unbroken90 =
                        "100×(w₁·d₁/D₁+w₂·d₂/D₂+w₃·d₃/D₃+w₄·d₄/D₄)/(w₁+w₂+w₃+w₄)=94.28571428571429_unbroken_token_90";
                      const copies = Array.from(document.querySelectorAll(".help-formula-box__copy"));
                      for (const c of copies) {
                        c.textContent = unbroken90;
                      }
                      void document.body.offsetHeight;
                      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));

                      return {
                        cardCount: cards.length,
                        copyCount: copies.length,
                        docScrollWidth: document.documentElement.scrollWidth,
                        viewportWidth: window.innerWidth,
                        boxes: copies.map((c, idx) => ({
                          idx,
                          clientWidth: c.clientWidth,
                          scrollWidth: c.scrollWidth,
                        })),
                      };
                    })()
                  `,
                },
                sessionId
              );
              emitResult(evalResult.result.value);
            } finally {
              if (cdp) cdp.close();
              try {
                chromeProc.kill("SIGKILL");
              } catch {}
              await new Promise((resolve) => {
                if (chromeProc.exitCode !== null || chromeProc.signalCode !== null) {
                  resolve();
                } else {
                  chromeProc.once("close", () => resolve());
                  setTimeout(resolve, 2000);
                }
              });
            }
            """,
            payload={"baseUrl": bridge_url, "tmpDir": str(tmp_path)},
            timeout=35,
        )

    assert metrics["cardCount"] == 9
    assert metrics["copyCount"] == 9
    assert metrics["viewportWidth"] == 375
    assert metrics["docScrollWidth"] <= 375, (
        f"375px viewport overflowed horizontally: docScrollWidth={metrics['docScrollWidth']}"
    )
    for box in metrics["boxes"]:
        assert box["clientWidth"] > 0
        assert box["scrollWidth"] <= box["clientWidth"], (
            f"Formula box #{box['idx']} overflowed: {box}"
        )
