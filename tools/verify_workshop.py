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
"""Unified Workshop Verification Entrypoint (`tools/verify_workshop.py`).

Usage:
  python3 tools/verify_workshop.py <workshop-name|all> [--all] [--skip-scripts] [--strict-docs] [--live-gcp]
  uv run --project tools verify-workshop <workshop-name|all>
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import ipaddress
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tokenize
import urllib.parse
from collections.abc import Iterator, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import (  # noqa: E402, RUF100
    bq_dry_run,
    check_adk_snippets,
    check_links,
    check_markdown,
    check_notebooks,
    check_retired_models,
    run_workshop_scripts,
)

WORKSHOP_NAMES = [
    "agent-platform-mlops",
    "ai-native-harness-engineering",
    "apache-spark-ml",
    "bigquery-ai-ml-bigframes",
    "bigquery-graph",
    "gcp-lakehouse-architecture",
    "knowledge-catalog-conversational-ai",
    "machine-learning",
    "model-armor",
    "open-knowledge-format",
    "google-adk-basics",
    "google-adk-intermediate",
    "google-adk-advanced",
    "google-adk-agentcli",
]
ALL_WORKSHOPS = WORKSHOP_NAMES

SPARK_LESSON_MOD_RE = re.compile(r"^(?!00)\d{2}[_-]")
SPARK_LESSON_DIR_RE = re.compile(r"^\d{2}(?:[._-]\d+)?[_-]")
SPARK_URL_RE = re.compile(r"https://spark\.apache\.org/docs/latest/[^\s\)\]#\"'<>`,;|]+")
BQ_AI_URL_RE = re.compile(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]#\"'<>`,;|]+")
BQ_AI_HUB_MINIMUMS: tuple[tuple[str, int], ...] = (
    ("lectures", 9),
    ("architectures", 10),
    ("cheatsheets", 7),
    ("slides", 3),
)
LAKEHOUSE_URL_RE = re.compile(
    r"https://docs\.cloud\.google\.com/lakehouse/docs(?:/[^\s\)\]#\"'<>`,;|]*)?"
)
LAKEHOUSE_HUB_MINIMUMS: tuple[tuple[str, int], ...] = (
    ("lectures", 10),
    ("architectures", 11),
    ("cheatsheets", 9),
    ("slides", 4),
)
KC_AI_URL_RE = re.compile(
    r"https://docs\.cloud\.google\.com/knowledge-catalog/[^\s\)\]#\"'<>`,;|]+"
)
KC_AI_HUB_MINIMUMS: tuple[tuple[str, int], ...] = (
    ("lectures", 9),
    ("architectures", 10),
    ("cheatsheets", 7),
    ("slides", 3),
)
OKF_DOC_URL_RE = re.compile(
    r"https://(?:okf\.md(?:/[^\s\)\]#\"'<>`,;|]*)?|github\.com/open-knowledge-format/open-knowledge-format(?:/[^\s\)\]#\"'<>`,;|]*)?)"
)
OKF_KC_DOC_URL_RE = re.compile(
    r"https://docs\.cloud\.google\.com/knowledge-catalog(?:/[^\s\)\]#\"'<>`,;|]*)?"
)
OKF_HUB_MINIMUMS: tuple[tuple[str, int], ...] = (
    ("lectures", 7),
    ("architectures", 8),
    ("cheatsheets", 6),
    ("slides", 3),
)
OKF_UNPINNED_NPX_RE = re.compile(
    r"(?:^|[;&|]\s*|[!`\"'\s])npx\s+(?:(?:--yes|-y)\s+)*(?![^\s;|&\"'`]+@\d+\.\d+\.\d+)[^\s;|&\"'`]+"
)
OKF_CURL_PIPE_SH_RE = re.compile(
    r"\b(?:curl|wget)\b[^|\n]*\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b",
    re.IGNORECASE,
)
OKF_NODE_CLI_BINS: frozenset[str] = frozenset({"npx", "npm", "node", "bun", "kcmd"})
OKF_SHELL_BINS: frozenset[str] = frozenset({"sh", "bash", "zsh", "dash", "ash", "ksh"})
OKF_SHELL_NODE_CLI_RE = re.compile(
    r"(?:^|[;&|]\s*|(?:[^\s;|&\"']*/)?env(?:\s+[A-Za-z_][A-Za-z0-9_]*=[^\s;|&]+|\s+-[A-Za-z]+)*\s+)"
    r"(?:[^\s;|&\"']*/)?(?:npx|npm|node|bun|kcmd)\b",
    re.IGNORECASE,
)
LAKEHOUSE_EXCLUDED_PRODUCT_RE = re.compile(
    r"(?:\bBigQuery\s+" + "Omni" + r"\b|\bCloud\s+Data\s+" + "Fusion" + r"\b|\bCD" + "AP" + r"\b)",
    re.IGNORECASE,
)
BQ_AI_BANNED_CLASS_PREFIXES: tuple[str, ...] = ("Simulated", "Fake", "Mock", "Stub")
BQ_AI_BANNED_FUNC_PREFIXES: tuple[str, ...] = (
    "simulate_",
    "_simulate_",
    "fake_",
    "_fake_",
    "mock_",
    "_mock_",
    "stub_",
    "_stub_",
)
BQ_AI_BANNED_IMPORT_PREFIXES: tuple[str, ...] = (
    "studio.preview_fixtures",
    "preview_fixtures",
    "bq_ai_lab.fakes",
)
BQ_AI_UNSAFE_DOM_RE = re.compile(
    r"(?:\.(?:innerHTML|outerHTML)\b|\b(?:document\.write|insertAdjacentHTML|eval)\s*\()"
)
BQ_AI_STUDIO_HEALTHZ_RE = re.compile(
    r"""(?:@(?:[A-Za-z_]\w*)\.(?:get|post|put|delete|patch|route|api_route)\(\s*["']/healthz\b|["']/healthz["'])"""
)
_JS_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
SPARK_LESSON_DISPLAY_MATH_BUDGET = 4
SPARK_LESSON_HEAVY_INLINE_BUDGET = 14
SPARK_HEAVY_INLINE_MAX_LEN = 27
SPARK_HEAVY_INLINE_MATH_TOKENS: tuple[str, ...] = (
    r"\frac",
    r"\sum",
    r"\prod",
    r"\int",
    r"\sqrt",
    r"\partial",
    r"\nabla",
    r"\mathbb",
    r"\Vert",
    r"\lVert",
)

ADK_GOLD_STANDARD: dict[str, bool] = {
    "google-adk-basics": True,
    "google-adk-intermediate": True,
    "google-adk-advanced": True,
    "google-adk-agentcli": True,
}

ADK_MODULE_DIR_RE = re.compile(r"^m\d{2}_[a-z0-9_]+$")
ADK_CURRICULUM_MODULE_RE = re.compile(r"^m(?!00_)\d{2}_[a-z0-9_]+$")
ADK_LESSON_DIR_RE = re.compile(r"^l\d{2}_\d+_[a-z0-9_]+$")

ADK_WORKSHOP_PROFILES: dict[str, dict[str, object]] = {
    "google-adk-basics": {
        "profile": "standard",
        "hubs": {"lectures": 6, "architectures": 7, "cheatsheets": 6, "slides": 3},
        "min_modules": 6,
        "min_lessons": 23,
        "capstones": frozenset({"l06_4_capstone_thelook_analyst"}),
        "web_app_dir": None,
        "web_app_port": None,
        "web_app_test": None,
    },
    "google-adk-intermediate": {
        "profile": "standard",
        "hubs": {"lectures": 6, "architectures": 7, "cheatsheets": 6, "slides": 3},
        "min_modules": 7,  # m01..m06 + m90_appendix_legacy_agent_migration
        "min_lessons": 25,
        "capstones": frozenset({"l06_1_daily_kpi_workflow"}),
        "web_app_dir": None,
        "web_app_port": None,
        "web_app_test": None,
    },
    "google-adk-advanced": {
        "profile": "standard",
        "hubs": {"lectures": 7, "architectures": 8, "cheatsheets": 7, "slides": 3},
        "min_modules": 7,
        "min_lessons": 26,
        "capstones": frozenset({"l07_2_capstone_governed_data_agent"}),
        "web_app_dir": "studio",
        "web_app_port": 8086,
        "web_app_test": "tests/test_studio.py",
    },
    "google-adk-agentcli": {
        "profile": "agentcli",
        "hubs": {"lectures": 5, "architectures": 6, "cheatsheets": 5, "slides": 3},
        "min_modules": 5,
        "min_lessons": 16,
        "capstones": frozenset({"l05_5_capstone_production_ops_console"}),
        "web_app_dir": "console",
        "web_app_port": 8087,
        "web_app_test": "tests/test_console.py",
    },
}

ADK_LEGACY_STUB_DIRS: dict[str, tuple[str, ...]] = {
    "google-adk-basics": (
        "artifacts_00_session_artifacts",
        "config_00_generation_params",
        "config_01_declarative_yaml",
        "instruction_00_dynamic_callable",
        "mcp_server_00_custom",
        "mcp_server_01_remote_sse",
        "mcp_server_02_remote_streamablehttp",
        "schema_00_output",
        "schema_01_input",
        "schema_02_input_output",
        "sessions_00_database",
        "simple_agent_00",
        "simple_agent_01_noweb",
        "state_00_session_state",
        "tools_00_functiontool",
        "tools_01_agenttool",
        "tools_02_builtin_search",
        "tools_03_code_execution",
    ),
    "google-adk-intermediate": (
        "actions_00_event_actions",
        "callbacks_00_lifecycle",
        "callbacks_01_tool_guardrails",
        "callbacks_02_model_guardrails_cache",
        "hitl_00_tool_confirmation",
        "loop_agent_00_deprecated",
        "loop_agent_01_workflow",
        "parallel_agent_00_googlesearch_outputkey",
        "parallel_agent_01_workflow",
        "routing_00_transfer_to_agent",
        "sequential_agent_00",
        "sequential_agent_00_workflow",
        "tools_04_long_running_async",
        "tools_05_parallel_tool_calling",
        "workflow_00_conditional_branching",
    ),
    "google-adk-advanced": (
        "a2a_00_server",
        "a2a_01_client",
        "a2ui_00_generative_ui",
        "agent_platform_00_gemini_enterprise",
        "ambient_00_event_triggers",
        "context_00_caching_and_compaction",
        "custom_agent_00_base_agent",
        "deploy_00_fastapi_server",
        "evaluation_00_agent_evaluator",
        "governance_00_gateway_and_policies",
        "hitl_01_payload_confirmation",
        "live_00_audio_voice_streaming",
        "mcp_00_client_toolset",
        "mcp_01_server",
        "memory_00_long_term_memory",
        "openapi_00_rest_toolset",
        "plugins_00_global_plugins",
        "sandbox_00_agent_sandbox",
        "security_00_model_armor",
        "sessions_00_database_persistence",
        "skills_00_skill_toolset",
        "task_mode_00_delegation",
        "workflow_01_complex_graph_suspension",
    ),
    "google-adk-agentcli": (
        "modules/module_00_skills_onboarding",
        "modules/module_01_scaffold_prototype",
        "modules/module_02_dev_inner_loop",
        "modules/module_03_eval_quality_flywheel",
        "modules/module_04_scaffold_enhance",
        "modules/module_05_deploy_agent_runtime",
        "modules/module_05_deploy_cloud_run",
        "modules/module_06_publish_enterprise",
        "modules/module_07_observability_telemetry",
    ),
}

ADK_ALLOWED_TOP_LEVEL_DIRS: frozenset[str] = frozenset(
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
        "studio",
        "console",
        "reference_app",
        "modules",
        ".adk",
        ".terraform",
    }
)

LEGACY_INTERMEDIATE_DEPR_FOLDERS: frozenset[str] = frozenset(
    {
        "sequential_agent_00",
        "parallel_agent_00_googlesearch_outputkey",
        "loop_agent_00_deprecated",
    }
)
GOLD_INTERMEDIATE_DEPR_PATHS: frozenset[str] = frozenset(
    {
        "m90_appendix_legacy_agent_migration/l90_1_sequential_agent",
        "m90_appendix_legacy_agent_migration/l90_2_parallel_agent",
        "m90_appendix_legacy_agent_migration/l90_3_loop_agent",
    }
)


def is_adk_gold_standard(wname: str, force: bool = False) -> bool:
    """Return True when ADK gold-standard verification gates are active for `wname`."""
    if wname not in ADK_GOLD_STANDARD:
        return False
    if force or os.environ.get("ADK_FORCE_GOLD_STANDARD", "").strip().lower() in {"1", "true", "yes"}:
        return True
    return bool(ADK_GOLD_STANDARD[wname])



def _parse_ipv4_part(part: str) -> int | None:
    if not part:
        return None
    if part.startswith(("0x", "0X")) and len(part) > 2:
        try:
            return int(part, 16)
        except ValueError:
            return None
    if part.startswith(("0o", "0O")) and len(part) > 2:
        try:
            return int(part, 8)
        except ValueError:
            return None
    if len(part) > 1 and part[0] == "0" and all("0" <= c <= "7" for c in part):
        return int(part, 8)
    if part.isdigit() and (len(part) == 1 or part[0] != "0"):
        return int(part, 10)
    return None


def _parse_inet_aton_ipv4(host: str) -> ipaddress.IPv4Address | None:
    parts = host.split(".")
    if not (1 <= len(parts) <= 4):
        return None
    nums: list[int] = []
    for part in parts:
        parsed = _parse_ipv4_part(part)
        if parsed is None:
            return None
        nums.append(parsed)
    val: int | None = None
    if len(nums) == 1 and 0 <= nums[0] <= 0xFFFFFFFF:
        val = nums[0]
    elif len(nums) == 2 and 0 <= nums[0] <= 0xFF and 0 <= nums[1] <= 0xFFFFFF:
        val = (nums[0] << 24) | nums[1]
    elif len(nums) == 3 and 0 <= nums[0] <= 0xFF and 0 <= nums[1] <= 0xFF and 0 <= nums[2] <= 0xFFFF:
        val = (nums[0] << 24) | (nums[1] << 16) | nums[2]
    elif len(nums) == 4 and all(0 <= x <= 0xFF for x in nums):
        val = (nums[0] << 24) | (nums[1] << 16) | (nums[2] << 8) | nums[3]
    return ipaddress.IPv4Address(val) if val is not None else None


def _is_loopback_or_unspecified_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip_obj.is_loopback or ip_obj.is_unspecified:
        return True
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    if mapped is not None and (mapped.is_loopback or mapped.is_unspecified):
        return True
    sixtofour = getattr(ip_obj, "sixtofour", None)
    if sixtofour is not None and (sixtofour.is_loopback or sixtofour.is_unspecified):
        return True
    teredo = getattr(ip_obj, "teredo", None)
    if teredo is not None and any(
        t is not None and (t.is_loopback or t.is_unspecified) for t in teredo
    ):
        return True
    if isinstance(ip_obj, ipaddress.IPv6Address):
        ip_int = int(ip_obj)
        high_96 = ip_int >> 32
        if (high_96 == 0 and ip_int > 1) or high_96 == 0xFFFF0000:
            compat_v4 = ipaddress.IPv4Address(ip_int & 0xFFFFFFFF)
            if compat_v4.is_loopback or compat_v4.is_unspecified:
                return True
    return False


def _is_forbidden_sc_remote(
    val_norm: str,
    remote_prefixes: tuple[str, ...],
    *,
    is_truncated: bool = False,
) -> bool:
    val_norm = re.sub(r"[\s\x00-\x1f\x7f]+", "", val_norm)
    if val_norm.startswith(remote_prefixes):
        return True
    if not val_norm.startswith("sc://"):
        return False
    rest_raw = val_norm.removeprefix("sc://")
    is_trunc = is_truncated or rest_raw.endswith("...")
    rest = rest_raw.removesuffix("...")
    has_post_host_delim = any(ch in rest for ch in "/?#;]") or (
        not rest.startswith("[") and ":" in rest.rsplit("@", 1)[-1]
    )
    if is_trunc and not has_post_host_delim:
        return False
    authority = re.split(r"[/?#;]", rest, maxsplit=1)[0]
    host_port = authority.rsplit("@", 1)[-1]
    if host_port.startswith("["):
        if "]" not in host_port:
            return False
        candidate_host = host_port[1 : host_port.index("]")]
    else:
        try:
            candidate_host = urllib.parse.urlsplit(f"sc://{authority}").hostname or ""
        except ValueError:
            candidate_host = host_port.split(":", 1)[0]
    host_clean = candidate_host.rstrip(".")
    if host_clean in {"localhost", "localhost.localdomain"} or host_clean.endswith(".localhost"):
        return True
    ip_str = candidate_host.split("%", 1)[0]
    if not ip_str:
        return False
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        if host_port.startswith("["):
            return False
        v4_obj = _parse_inet_aton_ipv4(ip_str)
        return v4_obj is not None and _is_loopback_or_unspecified_ip(v4_obj)
    return _is_loopback_or_unspecified_ip(ip_obj)


def _extract_ast_str_prefix(
    expr: ast.AST | None,
    *,
    allow_join: bool = False,
) -> tuple[str | None, str]:
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value.strip().lower(), expr.value
    if isinstance(expr, ast.JoinedStr):
        leading: list[str] = []
        truncated = False
        for part in expr.values:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                leading.append(part.value)
            elif (
                isinstance(part, ast.FormattedValue)
                and part.format_spec is None
                and part.conversion == -1
            ):
                sub_norm, sub_disp = _extract_ast_str_prefix(part.value, allow_join=allow_join)
                if sub_norm is not None and not sub_disp.endswith("..."):
                    leading.append(sub_disp)
                else:
                    if sub_disp:
                        leading.append(sub_disp.removesuffix("..."))
                    truncated = True
                    break
            else:
                truncated = True
                break
        prefix = "".join(leading)
        if not prefix and truncated:
            return None, ""
        if truncated:
            return prefix.lstrip().lower(), f"{prefix}..."
        return prefix.strip().lower(), prefix
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        l_norm, l_disp = _extract_ast_str_prefix(expr.left, allow_join=allow_join)
        if l_norm is not None:
            if l_disp.endswith("..."):
                return l_norm, l_disp
            r_norm, r_disp = _extract_ast_str_prefix(expr.right, allow_join=allow_join)
            if r_norm is not None and not r_disp.endswith("..."):
                joined = f"{l_disp}{r_disp}"
                return joined.strip().lower(), joined
            if r_disp:
                joined_p = f"{l_disp}{r_disp.removesuffix('...')}"
                return joined_p.lstrip().lower(), f"{joined_p}..."
            return l_disp.lstrip().lower(), f"{l_disp}..."
    if (
        allow_join
        and isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Attribute)
        and expr.func.attr == "join"
        and isinstance(expr.func.value, ast.Constant)
        and isinstance(expr.func.value.value, str)
        and len(expr.args) == 1
        and not expr.keywords
        and isinstance(expr.args[0], (ast.Tuple, ast.List))
        and expr.args[0].elts
    ):
        sep = expr.func.value.value
        parts_disp: list[str] = []
        for elt in expr.args[0].elts:
            p_norm, p_disp = _extract_ast_str_prefix(elt, allow_join=True)
            if p_norm is None or p_disp.endswith("..."):
                return None, ""
            parts_disp.append(p_disp)
        joined_str = sep.join(parts_disp)
        return joined_str.strip().lower(), joined_str
    return None, ""


def check_spark_cloud_native_ast(source: str, source_ref: str) -> list[str]:
    """Enforce zero non-cloud Spark masters/remotes, SPARK_LOCAL_IP, or local_mode!=False on Distributors."""
    errors: list[str] = []
    try:
        tree = ast.parse(source, filename=source_ref)
    except SyntaxError as exc:
        return [f"{source_ref}: SyntaxError: {exc}"]

    master_prefixes = ("local", "spark://", "mesos://", "k8s://")
    remote_prefixes = (
        "local",
        "spark://",
        "mesos://",
        "k8s://",
        "sc://127.",
        "sc://0.0.0.0",
        "sc://[::]",
        "sc://[::1]",
        "sc://[::ffff:127.",
        "sc://[::ffff:0.0.0.0]",
        "sc://[0:0:0:0:0:0:0:1]",
        "sc://[0:0:0:0:0:0:0:0]",
    )
    master_keys = {"spark.master", "spark:spark.master", "spark_master"}
    remote_keys = {"spark.remote", "spark:spark.remote", "spark_remote"}

    torch_dist_names = {"TorchDistributor"}
    deepspeed_dist_names = {"DeepspeedTorchDistributor", "DeepSpeedTorchDistributor"}
    spark_ctx_names = {"SparkContext", "SQLContext"}
    environ_names = {"environ"}
    putenv_names = {"putenv"}
    dict_names = {"dict"}

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                bound = alias.asname or alias.name
                if alias.name == "TorchDistributor":
                    torch_dist_names.add(bound)
                elif alias.name in {"DeepspeedTorchDistributor", "DeepSpeedTorchDistributor"}:
                    deepspeed_dist_names.add(bound)
                elif alias.name in {"SparkContext", "SQLContext"}:
                    spark_ctx_names.add(bound)
                elif node.module in {"os", "posix"} and alias.name == "environ":
                    environ_names.add(bound)
                elif node.module in {"os", "posix"} and alias.name == "putenv":
                    putenv_names.add(bound)
                elif node.module == "builtins" and alias.name == "dict":
                    dict_names.add(bound)

    def _is_yarn_mode(val_norm: str) -> bool:
        cleaned = re.sub(r"[\s\x00-\x1f\x7f]+", "", val_norm)
        return cleaned == "yarn" or cleaned.startswith(("yarn-", "yarn:"))

    def _is_bad_master(val_norm: str) -> bool:
        cleaned = re.sub(r"[\s\x00-\x1f\x7f]+", "", val_norm)
        return cleaned.startswith(master_prefixes) or _is_yarn_mode(cleaned)

    def _is_bad_remote(val_norm: str, *, is_truncated: bool = False) -> bool:
        return (
            _is_forbidden_sc_remote(val_norm, remote_prefixes, is_truncated=is_truncated)
            or _is_yarn_mode(val_norm)
        )

    def _is_environ_expr(expr: ast.AST | None) -> bool:
        return (isinstance(expr, ast.Name) and expr.id in environ_names) or (
            isinstance(expr, ast.Attribute) and expr.attr == "environ"
        )

    def _check_kv_pair(lineno: int, k_expr: ast.AST | None, v_expr: ast.AST | None) -> None:
        k_norm, k_disp = _extract_ast_str_prefix(k_expr, allow_join=True)
        if k_norm is None:
            return
        v_norm, v_disp = _extract_ast_str_prefix(v_expr, allow_join=True)
        if v_norm is None:
            return
        is_master_k = k_norm in master_keys or k_norm.endswith(":spark.master")
        is_remote_k = k_norm in remote_keys or k_norm.endswith(":spark.remote")
        if (is_master_k and _is_bad_master(v_norm)) or (
            is_remote_k and _is_bad_remote(v_norm, is_truncated=v_disp.endswith("..."))
        ):
            errors.append(f"{source_ref}:{lineno}: Prohibited {k_disp or k_norm}='{v_disp}'")

    def _check_env_kv(lineno: int, k_expr: ast.AST | None, v_expr: ast.AST | None) -> None:
        k_norm, k_disp = _extract_ast_str_prefix(k_expr, allow_join=True)
        if k_norm is None:
            return
        if k_norm == "spark_local_ip":
            errors.append(f"{source_ref}:{lineno}: Prohibited 'SPARK_LOCAL_IP' reference")
            return
        if k_norm in {"spark_remote", "master", "spark_master"}:
            v_norm, v_disp = _extract_ast_str_prefix(v_expr, allow_join=True)
            if v_norm is not None and _is_bad_remote(v_norm, is_truncated=v_disp.endswith("...")):
                errors.append(f"{source_ref}:{lineno}: Prohibited {k_disp or k_norm.upper()}='{v_disp}'")
            return
        _check_kv_pair(lineno, k_expr, v_expr)

    def _iter_kv_items(container: ast.AST | None) -> Iterator[tuple[ast.AST | None, ast.AST | None]]:
        if isinstance(container, ast.Dict):
            yield from zip(container.keys, container.values, strict=False)
        elif isinstance(container, (ast.List, ast.Tuple, ast.Set)):
            for elt in container.elts:
                if isinstance(elt, (ast.Tuple, ast.List)) and len(elt.elts) == 2:
                    yield elt.elts[0], elt.elts[1]
        elif isinstance(container, ast.Call):
            fn_name = (
                container.func.id
                if isinstance(container.func, ast.Name)
                else (container.func.attr if isinstance(container.func, ast.Attribute) else None)
            )
            if fn_name in dict_names:
                if container.args:
                    yield from _iter_kv_items(container.args[0])
                for kw in container.keywords:
                    if kw.arg:
                        yield ast.Constant(kw.arg), kw.value
                    else:
                        yield from _iter_kv_items(kw.value)
            elif (
                fn_name == "zip"
                and len(container.args) == 2
                and isinstance(container.args[0], (ast.List, ast.Tuple))
                and isinstance(container.args[1], (ast.List, ast.Tuple))
            ):
                yield from zip(container.args[0].elts, container.args[1].elts, strict=False)

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value.strip().lower() == "spark_local_ip":
                errors.append(f"{source_ref}:{node.lineno}: Prohibited 'SPARK_LOCAL_IP' reference")
        elif isinstance(node, (ast.BinOp, ast.JoinedStr)):
            s_norm, s_disp = _extract_ast_str_prefix(node, allow_join=False)
            if s_norm == "spark_local_ip" and not s_disp.endswith("..."):
                errors.append(f"{source_ref}:{node.lineno}: Prohibited 'SPARK_LOCAL_IP' reference")

        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Subscript) and _is_environ_expr(tgt.value):
                    _check_env_kv(node.lineno, tgt.slice, node.value)
                elif isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(
                    node.value, (ast.Tuple, ast.List)
                ):
                    for sub_t, sub_v in zip(tgt.elts, node.value.elts, strict=False):
                        if isinstance(sub_t, ast.Subscript) and _is_environ_expr(sub_t.value):
                            _check_env_kv(node.lineno, sub_t.slice, sub_v)
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Subscript)
            and _is_environ_expr(node.target.value)
            and node.value is not None
        ):
            _check_env_kv(node.lineno, node.target.slice, node.value)
        elif (
            isinstance(node, ast.AugAssign)
            and isinstance(node.op, ast.BitOr)
            and _is_environ_expr(node.target)
        ):
            for k_e, v_e in _iter_kv_items(node.value):
                _check_env_kv(node.lineno, k_e, v_e)

        if isinstance(node, ast.Dict):
            for d_key, d_val in zip(node.keys, node.values, strict=False):
                _check_kv_pair(node.lineno, d_key, d_val)

        if isinstance(node, ast.Call):
            kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            callee = (
                node.func.id
                if isinstance(node.func, ast.Name)
                else (node.func.attr if isinstance(node.func, ast.Attribute) else None)
            )
            if isinstance(node.func, ast.Attribute) and _is_environ_expr(node.func.value):
                env_attr = node.func.attr
                if env_attr in {"setdefault", "__setitem__"}:
                    k_e = node.args[0] if len(node.args) >= 1 else kw_map.get("key")
                    val_kw = kw_map.get("default") if env_attr == "setdefault" else kw_map.get("value")
                    v_e = node.args[1] if len(node.args) >= 2 else val_kw
                    _check_env_kv(node.lineno, k_e, v_e)
                elif env_attr == "update":
                    if node.args:
                        for k_e, v_e in _iter_kv_items(node.args[0]):
                            _check_env_kv(node.lineno, k_e, v_e)
                    for kw in node.keywords:
                        if kw.arg:
                            _check_env_kv(node.lineno, ast.Constant(kw.arg), kw.value)
                        else:
                            for k_e, v_e in _iter_kv_items(kw.value):
                                _check_env_kv(node.lineno, k_e, v_e)
            elif (isinstance(node.func, ast.Name) and node.func.id in putenv_names) or (
                isinstance(node.func, ast.Attribute) and node.func.attr in {"putenv", "setenv"}
            ):
                k_e = node.args[0] if len(node.args) >= 1 else (kw_map.get("name") or kw_map.get("key"))
                v_e = node.args[1] if len(node.args) >= 2 else kw_map.get("value")
                _check_env_kv(node.lineno, k_e, v_e)

            if callee in dict_names:
                for k_e, v_e in _iter_kv_items(node):
                    _check_kv_pair(node.lineno, k_e, v_e)

            if isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr in {"master", "setMaster"}:
                    m_expr = node.args[0] if node.args else (kw_map.get("master") or kw_map.get("value"))
                    m_norm, m_disp = _extract_ast_str_prefix(m_expr, allow_join=True)
                    if m_norm is not None and _is_bad_master(m_norm):
                        errors.append(f"{source_ref}:{node.lineno}: Prohibited non-cloud Spark master '{m_disp}'")
                elif attr == "remote":
                    r_expr = (
                        node.args[0]
                        if node.args
                        else (kw_map.get("url") or kw_map.get("value") or kw_map.get("remote"))
                    )
                    r_norm, r_disp = _extract_ast_str_prefix(r_expr, allow_join=True)
                    if r_norm is not None and _is_bad_remote(r_norm, is_truncated=r_disp.endswith("...")):
                        errors.append(f"{source_ref}:{node.lineno}: Prohibited non-cloud Spark remote '{r_disp}'")
                elif attr in {"config", "set"}:
                    k_expr = node.args[0] if len(node.args) >= 1 else kw_map.get("key")
                    v_expr = node.args[1] if len(node.args) >= 2 else kw_map.get("value")
                    _check_kv_pair(node.lineno, k_expr, v_expr)
                    map_expr = kw_map.get("map") or (node.args[0] if len(node.args) == 1 else None)
                    if map_expr is not None:
                        for k_e, v_e in _iter_kv_items(map_expr):
                            _check_kv_pair(node.lineno, k_e, v_e)
                elif attr in {"setAll", "configs"}:
                    pairs_expr = (
                        node.args[0]
                        if node.args
                        else (kw_map.get("pairs") or kw_map.get("value") or kw_map.get("map"))
                    )
                    for k_e, v_e in _iter_kv_items(pairs_expr):
                        _check_kv_pair(node.lineno, k_e, v_e)

            for kw in node.keywords:
                if (
                    kw.arg in {"local_mode", "localMode"}
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is True
                ):
                    errors.append(f"{source_ref}:{node.lineno}: Prohibited {kw.arg}=True")
                if kw.arg == "master":
                    kw_norm, kw_disp = _extract_ast_str_prefix(kw.value, allow_join=True)
                    if kw_norm is not None and _is_bad_master(kw_norm):
                        errors.append(f"{source_ref}:{node.lineno}: Prohibited non-cloud Spark master '{kw_disp}'")

            if callee in spark_ctx_names and node.args:
                sc_norm, sc_disp = _extract_ast_str_prefix(node.args[0], allow_join=True)
                if sc_norm is not None and _is_bad_master(sc_norm):
                    errors.append(f"{source_ref}:{node.lineno}: Prohibited non-cloud {callee} master '{sc_disp}'")
            if callee in torch_dist_names:
                lm_val = kw_map.get("local_mode", node.args[1] if len(node.args) >= 2 else None)
                if not (isinstance(lm_val, ast.Constant) and lm_val.value is False):
                    errors.append(
                        f"{source_ref}:{node.lineno}: {callee} must explicitly set local_mode=False"
                    )
            elif callee in deepspeed_dist_names:
                lm_val = kw_map.get(
                    "localMode",
                    kw_map.get("local_mode", node.args[2] if len(node.args) >= 3 else None),
                )
                if not (isinstance(lm_val, ast.Constant) and lm_val.value is False):
                    errors.append(
                        f"{source_ref}:{node.lineno}: {callee} must explicitly set localMode=False"
                    )
    return list(dict.fromkeys(errors))


EXCLUDED_WORKSHOP_DIRS: frozenset[str] = frozenset(
    {
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".ipynb_checkpoints",
        "node_modules",
        ".adk",
        ".terraform",
    }
)
EXCLUDED_WORKSHOP_FILENAMES: frozenset[str] = frozenset({"uv.lock"})

PERSONAL_COPYRIGHT_GUARD_RE = re.compile(
    r"Copyright\s+20\d{2}\s+" + r"Google\s+LLC",
    re.IGNORECASE,
)
INTERNAL_CORP_MARKER_GUARD_RE = re.compile(
    "|".join(
        (
            r"airlock-proxy\." + r"uplink\.goog",
            r"(?<![A-Za-z0-9.-])(?:[a-z0-9-]+\.)+(?!(?:id|vertexai|cloud|pki|translate)\.[g]oog\b)[a-z0-9-]+\.[g]oog\b",
            r"https?://(?!(?:id|vertexai|cloud|pki|translate)\.[g]oog\b)[a-z0-9-]+\.[g]oog\b",
            r"(?<![A-Za-z0-9.-])[a-z0-9-]+(?:\.[a-z0-9-]+)*\.c\.[g]ooglers\.com\b",
            r"(?<![A-Za-z0-9._%+-])[a-z0-9._%+-]+@(?:[g]oogle\.com|[g]ooglers\.com|[a]ltostrat\.com)\b",
            r"(?<![A-Za-z0-9._/-])(?:https?://)?(?-i:[g]o/[A-Za-z0-9][A-Za-z0-9_-]{2,}|[b]/\d{5,}|[c]l/\d{5,})\b",
            r"(?<![A-Za-z0-9.-])(?:[a-z0-9-]+\.)*corp\.[g]oogle\.com\b",
            r"\bmoma\." + r"corp\b",
            r"\bcritique\." + r"corp\b",
            r"internal\s+" + r"Google\s+SME",
            r"(?<![A-Za-z0-9_-])[a-z0-9][a-z0-9_-]*\.corp(?!\.example\.(?:com|org|net)\b)(?:\.[a-z0-9_.-]+)?\b",
        )
    ),
    re.IGNORECASE,
)
PERSONAL_PROJECT_GUARD_RE = re.compile(
    r"(?:(?<![A-Za-z0-9-])[a-z0-9-]*prj-" + r"dev|\b" + r"eri-" + r"bq-" + r"work)\b",
    re.IGNORECASE,
)
PROJECT_NUMBER_PATH_GUARD_RE = re.compile(r"\bprojects/\d{12}(?:/|\b)")
README_HOST_ZERO_GUARD_RE = re.compile(r"--host(?:=|\s+)0\.0\.0\.0\b")
DOCKERFILE_COPY_DOTENV_GUARD_RE = re.compile(
    r"""^\s*(?:ONBUILD\s+)?(?:COPY|ADD)\b[^\n]*(?:^|[\s"'/])\.env(?:\s|$|["'/*?\[]|\.(?!example(?:\s|$|["'])))""",
    re.IGNORECASE,
)
DOCKERFILE_HEALTHZ_GUARD_RE = re.compile(r"/healthz\b")
CLOUD_RUN_HEALTHZ_GUARD_RE = re.compile(
    r"(?:@(?:app|router)\.(?:get|post|route)\(\s*[\"']/healthz\b"
    r"|https?://(?:(?!https?://)[^\s\"'`<>])+/healthz\b"
    r"|\b(?:GET|POST|HEAD)\s+/healthz\b"
    r"|path:\s*[\"']?/healthz\b"
    r"|HEALTHCHECK(?:(?!HEALTHCHECK)[^\n])*/healthz\b)"
)
PROSE_URL_TALLY_GUARD_RE = re.compile(
    r"(?:"
    r"\b\d+\s*/\s*\d+[`*]*(?:\s+[\w.`*,\-&]+){0,8}\s+(?:URLs?|Documentation\s+Index)\b"
    r"|\(\s*`?\d+`?\s+(?:Canonical\s+|Spark\s+ML\s+)?URLs?(?:\s+total)?\s*\)"
    r"|`?\b\d+`?-URL\b(?!`?\s*(?i:Limit|Cap|Scanning)\b)"
    r"|\ball\s+[*`]*\d+[*`]*\s+(?:official|legacy)\b[^\n|]{0,120}?\bURLs?\b"
    r"|\b\d+[*`]*\s+official\s+URLs?\b"
    r")"
)
RULE_E_PEM_ALLOWLIST: frozenset[str] = frozenset(
    {"workshops/gcp-lakehouse-architecture/tests/test_security_redteam.py"}
)
RULE_E_PEM_PRIVATE_KEY_RE = re.compile(
    "-----" + r"BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY" + "-----"
)
RULE_E_SA_TYPE_RE = re.compile(r'\\?"type\\?"\s*:\s*\\?"service_account\\?"')
RULE_E_SA_PRIVATE_KEY_RE = re.compile(r'\\?"private_key(?:_id)?\\?"\s*:')
IGNORED_DATA_PRUNE_DIRS: frozenset[str] = frozenset(
    {"__pycache__", ".pytest_cache", ".ruff_cache", ".ipynb_checkpoints"}
)
IGNORED_DATA_NOISE_FILES: frozenset[str] = frozenset({".DS_Store", "Thumbs.db"})
IGNORED_DATA_NOISE_SUFFIXES: tuple[str, ...] = (".pyc", ".pyo")


def _contains_service_account_key_obj(root: object) -> bool:
    stack: list[object] = [root]
    while stack:
        obj = stack.pop()
        if isinstance(obj, dict):
            if obj.get("type") == "service_account" and (
                "private_key" in obj or "private_key_id" in obj
            ):
                return True
            stack.extend(obj.values())
        elif isinstance(obj, list):
            stack.extend(obj)
    return False


def find_credential_content_violations(
    path: Path,
    *,
    repo_root: Path = REPO_ROOT,
    text: str | None = None,
) -> list[str]:
    """Detect PEM private-key headers and GCP service-account key payloads in UTF-8 files."""
    try:
        rel_posix = path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        rel_posix = path.as_posix()

    if text is None:
        if not path.is_file():
            return []
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return []

    violations: list[str] = []
    if rel_posix not in RULE_E_PEM_ALLOWLIST and RULE_E_PEM_PRIVATE_KEY_RE.search(text):
        violations.append(
            f"{rel_posix}: Rule E credential guard violation (PEM private-key header detected)"
        )

    sa_detected = False
    if path.suffix.lower() == ".json":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if parsed is not None and _contains_service_account_key_obj(parsed):
            sa_detected = True

    if not sa_detected and RULE_E_SA_TYPE_RE.search(text) and RULE_E_SA_PRIVATE_KEY_RE.search(text):
        sa_detected = True

    if sa_detected:
        violations.append(
            f"{rel_posix}: Rule E credential guard violation "
            "(GCP service-account key payload detected)"
        )

    return violations


def check_workshop_ignored_data_fixtures(
    wdir: Path,
    repo_root: Path = REPO_ROOT,
) -> list[str]:
    """Flag files under workshops/<slug>/data/ silently ignored by root .gitignore."""
    if not (repo_root / ".git").exists():
        return []
    data_dir = wdir / "data"
    if not data_dir.is_dir() or data_dir.is_symlink():
        return []

    candidate_rel_paths: list[str] = []
    repo_root_resolved = repo_root.resolve()
    for dirpath, dirnames, filenames in os.walk(data_dir, followlinks=False):
        current_dir = Path(dirpath)
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in IGNORED_DATA_PRUNE_DIRS and not (current_dir / d).is_symlink()
        )
        for filename in sorted(filenames):
            if filename in IGNORED_DATA_NOISE_FILES or filename.endswith(IGNORED_DATA_NOISE_SUFFIXES):
                continue
            entry = current_dir / filename
            if entry.is_symlink():
                continue
            try:
                rel_posix = entry.relative_to(repo_root).as_posix()
            except ValueError:
                try:
                    rel_posix = entry.resolve().relative_to(repo_root_resolved).as_posix()
                except ValueError:
                    continue
            candidate_rel_paths.append(rel_posix)

    if not candidate_rel_paths:
        return []

    stdin_payload = ("\0".join(candidate_rel_paths) + "\0").encode("utf-8")
    proc = subprocess.run(  # noqa: S603, RUF100
        [GIT_BIN, "check-ignore", "-v", "-z", "--stdin"],
        input=stdin_payload,
        cwd=repo_root,
        capture_output=True,
        check=False,
    )
    if proc.returncode == 1:
        return []
    if proc.returncode not in (0, 1):
        stderr_msg = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"git check-ignore failed (exit {proc.returncode}) in {repo_root}: {stderr_msg}"
        )

    raw_out = proc.stdout.decode("utf-8", errors="replace")
    parts = raw_out.split("\0")
    if parts and parts[-1] == "":
        parts.pop()
    if len(parts) % 4 != 0:
        raise RuntimeError(
            f"Unexpected git check-ignore -v -z output ({len(parts)} fields) in {repo_root}"
        )

    errors: list[str] = []
    for idx in range(0, len(parts), 4):
        source, linenum, pattern, pathname = parts[idx : idx + 4]
        if source != ".gitignore" or pattern.startswith("!"):
            continue
        abs_path = repo_root / pathname
        cred_violations = find_credential_content_violations(abs_path, repo_root=repo_root)
        if cred_violations:
            errors.append(
                f"{pathname}: CRITICAL SECURITY — root .gitignore:{linenum} ({pattern!r}) "
                f"matched a file containing credential material ({'; '.join(cred_violations)}). "
                "Delete/remove this file from data/ immediately; NEVER track it or run `git add -f`."
            )
        else:
            errors.append(
                f"{pathname}: root .gitignore:{linenum} ({pattern!r}) ignores a file inside "
                "workshop data/. Remove local generated artifacts, add a scoped rule in the "
                "workshop's local .gitignore, or tighten an overly broad root .gitignore glob "
                "(NEVER run `git add -f` on secrets or credentials)."
            )
    return errors


def _is_excluded_workshop_path(path: Path) -> bool:
    return (
        path.name in EXCLUDED_WORKSHOP_FILENAMES
        or any(part in EXCLUDED_WORKSHOP_DIRS for part in path.parts)
    )


def _is_dockerfile(path: Path) -> bool:
    lower = path.name.lower()
    return (
        lower == "dockerfile"
        or lower.startswith(("dockerfile.", "dockerfile-"))
        or path.suffix.lower() == ".dockerfile"
    )


def check_workshop_static_guards(
    tracked_paths: Sequence[Path],
    *,
    strict_runtime_hygiene: bool = True,
) -> list[str]:
    """Enforce Personal Copyright, Internal Corporate Marker, Project Hygiene, Dockerfile, Credential, and Prose URL Tally guards."""
    errors: list[str] = []
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        errors.extend(find_credential_content_violations(p, repo_root=REPO_ROOT, text=txt))
        is_md = p.suffix == ".md"
        is_df = _is_dockerfile(p)
        check_cr_healthz = strict_runtime_hygiene and p.suffix in {".py", ".md", ".json", ".yaml", ".yml"}
        for lineno, line in enumerate(txt.splitlines(), 1):
            m_copy = PERSONAL_COPYRIGHT_GUARD_RE.search(line)
            if m_copy:
                errors.append(
                    f"{p}:{lineno}: Personal Copyright Guard violation ({m_copy.group(0)!r}); "
                    "use 'Copyright 2026 Eri Santos'"
                )
            m_corp = INTERNAL_CORP_MARKER_GUARD_RE.search(line)
            if m_corp:
                errors.append(
                    f"{p}:{lineno}: Internal Corporate Marker & .goog Guard violation ({m_corp.group(0)!r})"
                )
            m_proj = PERSONAL_PROJECT_GUARD_RE.search(line)
            if m_proj:
                errors.append(
                    f"{p}:{lineno}: Personal GCP Project ID Guard violation ({m_proj.group(0)!r}); "
                    "use a placeholder like 'your-gcp-project-id'"
                )
            m_num = PROJECT_NUMBER_PATH_GUARD_RE.search(line)
            if m_num:
                errors.append(
                    f"{p}:{lineno}: Hardcoded 12-digit GCP Project Number Guard violation ({m_num.group(0)!r})"
                )
            if is_md:
                m_tally = PROSE_URL_TALLY_GUARD_RE.search(line)
                if m_tally:
                    errors.append(
                        f"{p}:{lineno}: Prose URL Tally Guard violation ({m_tally.group(0)!r})"
                    )
                if strict_runtime_hygiene:
                    m_host0 = README_HOST_ZERO_GUARD_RE.search(line)
                    if m_host0:
                        errors.append(
                            f"{p}:{lineno}: Local Server Host Guard violation ({m_host0.group(0)!r}); "
                            "bind 127.0.0.1 instead of 0.0.0.0 in README commands"
                        )
            if is_df:
                m_env = DOCKERFILE_COPY_DOTENV_GUARD_RE.search(line)
                if m_env:
                    errors.append(
                        f"{p}:{lineno}: Dockerfile Secret Copy Guard violation (COPY .env is prohibited)"
                    )
                m_df_hz = DOCKERFILE_HEALTHZ_GUARD_RE.search(line)
                if m_df_hz:
                    errors.append(
                        f"{p}:{lineno}: Dockerfile Reserved Health Path Guard violation ('/healthz'); "
                        "use '/health' for Cloud Run compatibility"
                    )
            if check_cr_healthz:
                m_cr_hz = CLOUD_RUN_HEALTHZ_GUARD_RE.search(line)
                if m_cr_hz:
                    errors.append(
                        f"{p}:{lineno}: Cloud Run Reserved Health Path Guard violation ({m_cr_hz.group(0)!r}); "
                        "use '/health' instead of '/healthz'"
                    )
    return errors


_SPARK_FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
_SPARK_BACKTICK_RUN_RE = re.compile(r"`+")
_SPARK_HTML_COMMENT_RE = re.compile(r"<!--(?:(?!-->|<!--)[\s\S])*?-->")
_SPARK_ESCAPED_DOLLAR_RE = re.compile(r"(?<!\\)\\\$")
_SPARK_SPAN_DOLLAR_RE = re.compile(r"<span>\$</span>", re.IGNORECASE)
_SPARK_DISPLAY_MATH_RE = re.compile(r"\$\$.+?\$\$", re.DOTALL)
_SPARK_INLINE_MATH_RE = re.compile(r"(?<![\\$])\$(?!\$)[^$\n]+?(?<![\\$])\$(?!\$)")
_SPARK_MD_LINK_TARGET_RE = re.compile(
    r"(?<!!)\[[^\[\]\n]*(?:\[[^\[\]\n]*\][^\[\]\n]*)?\]\(\s*(<[^><\n]+>|(?:[^)\s(\n]|\([^)\s(\n]*\))+)(?:\s+[\"'][^\"'\n]*[\"'])?\s*\)"
)
_SPARK_HTML_HREF_RE = re.compile(r"<a\b[^<>]*?\bhref=[\"']([^\"']+)[\"']", re.IGNORECASE)
_SPARK_LINK_DEST_MASK_RE = re.compile(r"\]\(((?:(?!\]\()[^)\n])+)\)")
_NON_RELATIVE_LINK_PREFIXES: tuple[str, ...] = (
    "#",
    "/",
    "http://",
    "https://",
    "mailto:",
    "file://",
    "data:",
    "javascript:",
)


def _strip_fenced_code_blocks(md_text: str) -> str:
    """Remove CommonMark backtick and tilde fenced code blocks (including list-indented fences)."""
    out_lines: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in md_text.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        nl = "\n" if line.endswith("\n") else ""
        if not in_fence:
            m = _SPARK_FENCE_OPEN_RE.match(stripped)
            if m and ("`" not in m.group(2) if m.group(1)[0] == "`" else True):
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                out_lines.append(nl)
                continue
            out_lines.append(line)
        else:
            if re.match(rf"^[ \t]*{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", stripped):
                in_fence = False
            out_lines.append(nl)
    return "".join(out_lines)


def _strip_inline_code_spans(md_text: str) -> str:
    """Remove CommonMark inline backtick code spans in O(N) time while preserving newlines."""
    runs = list(_SPARK_BACKTICK_RUN_RE.finditer(md_text))
    if len(runs) < 2:
        return md_text
    by_width: dict[int, list[int]] = {}
    for i, m in enumerate(runs):
        by_width.setdefault(len(m.group(0)), []).append(i)
    cursor: dict[int, int] = {w: 0 for w in by_width}
    out: list[str] = []
    pos = 0
    idx = 0
    while idx < len(runs):
        open_m = runs[idx]
        if open_m.start() < pos:
            idx += 1
            continue
        width = len(open_m.group(0))
        indices = by_width[width]
        c = cursor[width]
        while c < len(indices) and indices[c] <= idx:
            c += 1
        cursor[width] = c
        if c >= len(indices):
            idx += 1
            continue
        close_idx = indices[c]
        cursor[width] = c + 1
        out.append(md_text[pos : open_m.start()])
        span_body = md_text[open_m.start() : runs[close_idx].end()]
        out.append("\n" * span_body.count("\n"))
        pos = runs[close_idx].end()
        idx = close_idx + 1
    out.append(md_text[pos:])
    return "".join(out)


def _strip_code_and_escaped_dollars(md_text: str) -> str:
    """Strip fenced code blocks, inline code spans, HTML comments, and escaped \\$ literals."""
    no_fences = _strip_fenced_code_blocks(md_text)
    no_code = _strip_inline_code_spans(no_fences)
    no_comments = _SPARK_HTML_COMMENT_RE.sub(
        lambda m: "\n" * m.group(0).count("\n"),
        no_code,
    )
    no_span_dollar = _SPARK_SPAN_DOLLAR_RE.sub("_D", no_comments)
    return _SPARK_ESCAPED_DOLLAR_RE.sub("_D", no_span_dollar)


def _has_relative_learning_link(code_stripped_md: str, readme_path: Path) -> bool:
    """Return True if code_stripped_md contains >=1 relative link resolving into learning/."""
    raw_targets = [m.group(1) for m in _SPARK_MD_LINK_TARGET_RE.finditer(code_stripped_md)]
    raw_targets.extend(m.group(1) for m in _SPARK_HTML_HREF_RE.finditer(code_stripped_md))

    abs_readme = readme_path.resolve()
    ws_indices = [
        i
        for i, part in enumerate(abs_readme.parts)
        if part == "workshops" and i + 4 < len(abs_readme.parts)
    ]
    learning_root: Path | None = (
        Path(*abs_readme.parts[: ws_indices[-1]]) / "learning" if ws_indices else None
    )

    for raw in raw_targets:
        target = raw.strip().strip("<>")
        if not target or target.startswith(_NON_RELATIVE_LINK_PREFIXES):
            continue
        path_only = urllib.parse.unquote(target.split("#", 1)[0].split("?", 1)[0]).strip()
        if not path_only:
            continue
        if learning_root is not None:
            resolved = Path(os.path.normpath(abs_readme.parent / path_only))
            if (resolved == learning_root or learning_root in resolved.parents) and resolved.exists():
                return True
        else:
            norm_rel = posixpath.normpath(path_only)
            parts = [p for p in norm_rel.split("/") if p and p != "."]
            while parts and parts[0] == "..":
                parts.pop(0)
            if parts and parts[0] == "learning":
                return True
    return False


def count_spark_markdown_math(md_text: str) -> tuple[int, int, int]:
    """Return (display_count, inline_count, heavy_inline_count) after stripping code and \\$."""
    cleaned = _strip_code_and_escaped_dollars(md_text)
    masked_urls = _SPARK_LINK_DEST_MASK_RE.sub(
        lambda m: "](" + "U" * len(m.group(1)) + ")",
        cleaned,
    )
    display_blocks = _SPARK_DISPLAY_MATH_RE.findall(masked_urls)
    no_display = _SPARK_DISPLAY_MATH_RE.sub(
        lambda m: "\n" * m.group(0).count("\n"),
        masked_urls,
    )
    inline_spans = _SPARK_INLINE_MATH_RE.findall(no_display)
    heavy_inline = sum(
        1
        for span in inline_spans
        if len(span) > SPARK_HEAVY_INLINE_MAX_LEN
        or any(tok in span for tok in SPARK_HEAVY_INLINE_MATH_TOKENS)
    )
    return len(display_blocks), len(inline_spans), heavy_inline


def _resolve_spark_lesson_readmes(
    targets: Path | str | Sequence[Path | str] | None = None,
) -> list[Path]:
    if targets is None:
        items: list[Path] = [REPO_ROOT / "workshops" / "apache-spark-ml"]
    elif isinstance(targets, (Path, str)):
        items = [Path(targets)]
    else:
        items = [Path(p) for p in targets]

    readmes: list[Path] = []
    for item in items:
        parts = item.resolve().parts
        ws_idx = [i for i, p in enumerate(parts) if p == "workshops" and i + 1 < len(parts)]
        if ws_idx and parts[ws_idx[-1] + 1] != "apache-spark-ml":
            continue
        if item.is_file():
            readmes.append(item)
        elif item.is_dir():
            sub_lessons = sorted(
                d / "README.md"
                for mod_d in item.iterdir()
                if mod_d.is_dir() and SPARK_LESSON_MOD_RE.match(mod_d.name)
                for d in mod_d.iterdir()
                if d.is_dir() and SPARK_LESSON_DIR_RE.match(d.name) and (d / "README.md").is_file()
            )
            if sub_lessons:
                readmes.extend(sub_lessons)
            elif (item / "README.md").is_file():
                readmes.append(item / "README.md")
    return readmes


def _check_lesson_readmes_math_intuition(
    readme_paths: Sequence[Path],
    *,
    guard_label: str,
    display_budget: int = SPARK_LESSON_DISPLAY_MATH_BUDGET,
    heavy_inline_budget: int = SPARK_LESSON_HEAVY_INLINE_BUDGET,
) -> list[str]:
    """Shared intuition-first math budget & relative `learning/` link checker."""
    errors: list[str] = []
    for rm_path in readme_paths:
        try:
            txt = rm_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        cleaned = _strip_code_and_escaped_dollars(txt)
        masked_urls = _SPARK_LINK_DEST_MASK_RE.sub(
            lambda m: "](" + "U" * len(m.group(1)) + ")",
            cleaned,
        )
        display_cnt = len(_SPARK_DISPLAY_MATH_RE.findall(masked_urls))
        no_display = _SPARK_DISPLAY_MATH_RE.sub(
            lambda m: "\n" * m.group(0).count("\n"),
            masked_urls,
        )
        inline_spans = _SPARK_INLINE_MATH_RE.findall(no_display)
        inline_cnt = len(inline_spans)
        heavy_cnt = sum(
            1
            for span in inline_spans
            if len(span) > SPARK_HEAVY_INLINE_MAX_LEN
            or any(tok in span for tok in SPARK_HEAVY_INLINE_MATH_TOKENS)
        )
        if display_cnt > display_budget:
            errors.append(
                f"{rm_path}: {guard_label}: "
                f"{display_cnt} display math blocks exceeds budget {display_budget}"
            )
        if heavy_cnt > heavy_inline_budget:
            errors.append(
                f"{rm_path}: {guard_label}: "
                f"{heavy_cnt} heavy inline math spans exceeds budget {heavy_inline_budget}"
            )
        if (display_cnt > 0 or inline_cnt > 0) and not _has_relative_learning_link(cleaned, rm_path):
            errors.append(
                f"{rm_path}: {guard_label}: "
                f"found {display_cnt} display and {inline_cnt} inline math formula(s) "
                "without a relative link into learning/"
            )
    return errors


def check_spark_math_intuition_guards(
    lesson_paths: Path | str | Sequence[Path | str] | None = None,
    *,
    display_budget: int = SPARK_LESSON_DISPLAY_MATH_BUDGET,
    heavy_inline_budget: int = SPARK_LESSON_HEAVY_INLINE_BUDGET,
) -> list[str]:
    """Enforce Spark ML lesson README formula budgets and relative learning/ links."""
    return _check_lesson_readmes_math_intuition(
        _resolve_spark_lesson_readmes(lesson_paths),
        guard_label="Spark ML math intuition guard violation",
        display_budget=display_budget,
        heavy_inline_budget=heavy_inline_budget,
    )


def check_adk_math_intuition_guards(
    lesson_readmes: Sequence[Path],
    *,
    display_budget: int = SPARK_LESSON_DISPLAY_MATH_BUDGET,
    heavy_inline_budget: int = SPARK_LESSON_HEAVY_INLINE_BUDGET,
) -> list[str]:
    """Enforce generalized intuition-first math budgets on ADK lesson README.md files."""
    return _check_lesson_readmes_math_intuition(
        lesson_readmes,
        guard_label="ADK math intuition guard violation",
        display_budget=display_budget,
        heavy_inline_budget=heavy_inline_budget,
    )


ADK_REQUIRED_COPYRIGHT_LINE = (
    "Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
)
ADK_OFFLINE_BRANCH_TOKENS: tuple[str, ...] = (
    "ADK_OFFLINE",
    "--offline",
    "ScriptedLlm",
    "adk_lab.offline",
    "adk_lab.fakes",
    "offline_llm",
)
ADK_CITATION_MARKER_RE = re.compile(r"(?<!\\)\[(\d{3,4}(?:\s*,\s*\d{3,4})*)\](?!\(|:)")
ADK_MD_LINK_PAIR_RE = re.compile(
    r"(?<!!)\[([^\[\]\n]+)\]\(\s*(<[^><\n]+>|(?:[^)\s(\n]|\([^)\s(\n]*\))+)(?:\s+[\"'][^\"'\n]*[\"'])?\s*\)"
)
ADK_HTTP_URL_RE = re.compile(r"https?://[^\s\)\]'\"<>`,;|]+")
ADK_ALLOWED_ROOT_LABELS: frozenset[str] = frozenset(
    {
        "adk",
        "adk.dev",
        "https://adk.dev",
        "https://adk.dev/",
        "google adk",
        "adk docs",
        "adk documentation",
        "adk home",
        "adk overview",
        "google adk docs",
        "google adk documentation",
        "official adk docs",
        "official adk documentation",
        "agent development kit",
        "agent development kit (adk)",
        "adk 2.x",
        "adk 2.x docs",
        "adk 2.x documentation",
        "adk docs home",
    }
)
ADK_NATIVE_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])(?:(?:window|globalThis|top)\.)?(?:alert|confirm|prompt)\s*\("
)
ADK_WEB_SELF_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])self\.(?:alert|confirm|prompt)\s*\("
)
ADK_SAFE_BIND_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
ADK_AGENTCLI_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "deprecated positional deploy target (use --deployment-target)",
        re.compile(r"\bagents-cli\s+deploy\s+(?:agent-runtime|cloudrun|cloud-run)\b"),
    ),
    (
        "fabricated --registration-mode flag (use --registration-type)",
        re.compile(r"--registration-mode\b"),
    ),
    (
        "fabricated --agent-card flag (use --agent-card-url)",
        re.compile(r"--agent-card\b(?!-url)"),
    ),
    (
        "deprecated --trace_to_cloud flag (use --otel_to_cloud)",
        re.compile(r"--trace_to_cloud\b"),
    ),
    (
        "broken sample repo reference 'anthropics/anthropic-tools'",
        re.compile(r"anthropics/anthropic-tools"),
    ),
)
ADK_AGENTCLI_BAD_SQL_RE = re.compile(r"\bagent_runs\b")
ADK_AGENTCLI_LEGACY_EVAL_KEYS: frozenset[str] = frozenset(
    {"trajectory_match", "semantic_similarity"}
)
ADK_PLACEHOLDER_PROJECTS: frozenset[str] = frozenset(
    {
        "",
        "your_project_id",
        "your-project-id",
        "your-gcp-project-id",
        "your-project",
        "my-project",
        "my-project-id",
        "my-gcp-project-id",
        "project-id",
        "example-project",
        "todo",
        "changeme",
    }
)
ADK_SPANNER_OPTIONAL_LESSON = "l04_5_spanner_operational_data_and_vector_search"
ADK_REQUIRED_LESSON_SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Why This Matters", ("why this matters",)),
    ("Learning Objectives", ("learning objectives",)),
    ("Intuition First", ("intuition first",)),
    ("Architecture", ("architecture",)),
    ("What Changed", ("what changed",)),
    ("Code Walkthrough", ("code walkthrough",)),
    ("Run It", ("run it",)),
    ("Break-It", ("break-it", "break it")),
    ("Exercise", ("exercise",)),
    ("Builds On", ("builds on",)),
    ("Official Documentation", ("official documentation",)),
    ("Go Deeper", ("go deeper",)),
    ("License", ("license",)),
)


def _iter_adk_lesson_dirs(wdir: Path) -> list[Path]:
    """Return sorted curriculum lesson directories `mNN_slug/lNN_M_slug` under `wdir`."""
    if not wdir.is_dir():
        return []
    return sorted(
        ldir
        for mod_d in sorted(wdir.iterdir(), key=lambda p: p.name)
        if mod_d.is_dir() and ADK_CURRICULUM_MODULE_RE.match(mod_d.name)
        for ldir in sorted(mod_d.iterdir(), key=lambda p: p.name)
        if ldir.is_dir() and ADK_LESSON_DIR_RE.match(ldir.name)
    )


def _docstring_line_ranges(tree: ast.AST) -> list[tuple[int, int]]:
    """Return `[(start_lineno, end_lineno), ...]` for module/class/function docstrings."""
    ranges: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            doc_node = node.body[0]
            start = getattr(doc_node, "lineno", 0)
            end = getattr(doc_node, "end_lineno", start) or start
            ranges.append((start, end))
    return ranges


def count_python_logical_lines(source: str) -> int:
    """Count Python logical statement lines via `tokenize.NEWLINE`, excluding docstrings."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return sum(1 for ln in source.splitlines() if ln.strip() and not ln.lstrip().startswith("#"))

    doc_ranges = _docstring_line_ranges(tree)

    def _in_docstring(lineno: int) -> bool:
        return any(start <= lineno <= end for start, end in doc_ranges)

    logical_lines = 0
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.NEWLINE and not _in_docstring(tok.start[0]):
                logical_lines += 1
    except tokenize.TokenError:
        return sum(1 for ln in source.splitlines() if ln.strip() and not ln.lstrip().startswith("#"))
    return logical_lines


def _extract_h2_sections(md_text: str) -> list[tuple[str, str]]:
    """Return `[(heading_text, section_body), ...]` for top-level `## ` headings outside code fences."""
    sections: list[tuple[str, str]] = []
    current_heading: str | None = None
    buf: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in md_text.splitlines():
        stripped = line.rstrip("\r\n")
        if not in_fence:
            m_open = _SPARK_FENCE_OPEN_RE.match(stripped)
            if m_open and ("`" not in m_open.group(2) if m_open.group(1)[0] == "`" else True):
                in_fence = True
                fence_char = m_open.group(1)[0]
                fence_len = len(m_open.group(1))
                if current_heading is not None:
                    buf.append(line)
                continue
            if stripped.startswith("## ") and not stripped.startswith("### "):
                if current_heading is not None:
                    sections.append((current_heading, "\n".join(buf)))
                current_heading = stripped[3:].strip()
                buf = []
                continue
            if current_heading is not None:
                buf.append(line)
        else:
            if re.match(rf"^[ \t]*{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", stripped):
                in_fence = False
            if current_heading is not None:
                buf.append(line)

    if current_heading is not None:
        sections.append((current_heading, "\n".join(buf)))
    return sections


def _check_adk_hubs_and_structure(wname: str, wdir: Path) -> list[str]:
    """ADK Gold Standard Check 1: Reference Hubs, Marp slides, Instructor Guide, and module READMEs."""
    errors: list[str] = []
    profile = ADK_WORKSHOP_PROFILES[wname]
    hubs: dict[str, int] = profile["hubs"]  # type: ignore[assignment]
    min_modules: int = profile["min_modules"]  # type: ignore[assignment]

    for hub_name, min_count in hubs.items():
        hub_dir = wdir / hub_name
        if not hub_dir.is_dir():
            errors.append(f"{hub_dir}: Missing required Reference Hub directory '{hub_name}/'")
            continue
        siblings = sorted(p for p in hub_dir.glob("*.md") if p.name != "README.md")
        if len(siblings) < min_count:
            errors.append(
                f"{hub_dir}: Expected >={min_count} non-README markdown files in '{hub_name}/', found {len(siblings)}"
            )
        index_md = hub_dir / "README.md"
        if not index_md.is_file():
            errors.append(f"{index_md}: Missing hub index README.md in '{hub_name}/'")
        else:
            idx_text = index_md.read_text(encoding="utf-8")
            for sib in siblings:
                if sib.name not in idx_text:
                    errors.append(f"{index_md}: Hub index README.md does not link sibling '{sib.name}'")

        if hub_name == "lectures":
            for sib in siblings:
                cnt = len(sib.read_text(encoding="utf-8").splitlines())
                if cnt < 450:
                    errors.append(f"{sib}: Lecture depth violation ({cnt} < 450 lines)")
        elif hub_name == "architectures":
            overview_files = [p for p in siblings if p.name.startswith("00_")]
            if not overview_files:
                errors.append(f"{hub_dir}: Expected at least one '00_*.md' overview architecture (>=150 lines)")
            for sib in siblings:
                cnt = len(sib.read_text(encoding="utf-8").splitlines())
                min_lines = 150 if sib.name.startswith("00_") else 140
                if cnt < min_lines:
                    errors.append(f"{sib}: Architecture depth violation ({cnt} < {min_lines} lines)")
        elif hub_name == "cheatsheets":
            for sib in siblings:
                cnt = len(sib.read_text(encoding="utf-8").splitlines())
                if cnt < 120:
                    errors.append(f"{sib}: Cheatsheet depth violation ({cnt} < 120 lines)")
        elif hub_name == "slides":
            for sib in siblings:
                raw = sib.read_text(encoding="utf-8")
                lines = raw.splitlines()
                if len(lines) < 140:
                    errors.append(f"{sib}: Slide deck depth violation ({len(lines)} < 140 lines)")
                fm_end_idx = -1
                if lines and lines[0].strip() == "---":
                    for i in range(1, len(lines)):
                        if lines[i].strip() == "---":
                            fm_end_idx = i
                            break
                if fm_end_idx == -1:
                    errors.append(f"{sib}: Missing Marp YAML frontmatter ('--- ... ---')")
                else:
                    fm_text = "\n".join(lines[1:fm_end_idx])
                    for req_key, pat in (
                        ("marp: true", r"(?m)^[ \t]*marp[ \t]*:[ \t]*true[ \t]*$"),
                        ("theme: default", r"(?m)^[ \t]*theme[ \t]*:[ \t]*default[ \t]*$"),
                        ("paginate: true", r"(?m)^[ \t]*paginate[ \t]*:[ \t]*true[ \t]*$"),
                    ):
                        if not re.search(pat, fm_text):
                            errors.append(f"{sib}: Marp frontmatter missing '{req_key}'")
                    body_no_fences = _strip_fenced_code_blocks("\n".join(lines[fm_end_idx + 1 :]))
                    slide_count = 1 + sum(
                        1 for ln in body_no_fences.splitlines() if ln.strip() == "---"
                    )
                    if slide_count < 10:
                        errors.append(f"{sib}: Marp slide deck has {slide_count} slides (< 10 minimum)")

    ref_readme = wdir / "references" / "README.md"
    if not ref_readme.is_file() or not ref_readme.read_text(encoding="utf-8").strip():
        errors.append(f"{ref_readme}: Missing or empty references/README.md")

    instructor_guide = wdir / "INSTRUCTOR_GUIDE.md"
    if not instructor_guide.is_file():
        errors.append(f"{instructor_guide}: Missing INSTRUCTOR_GUIDE.md")
    else:
        ig_lines = len(instructor_guide.read_text(encoding="utf-8").splitlines())
        if ig_lines < 220:
            errors.append(f"{instructor_guide}: INSTRUCTOR_GUIDE.md depth violation ({ig_lines} < 220 lines)")

    mod_dirs = sorted(
        d for d in wdir.iterdir() if d.is_dir() and ADK_CURRICULUM_MODULE_RE.match(d.name)
    )
    if len(mod_dirs) < min_modules:
        errors.append(
            f"{wdir}: Expected >={min_modules} curriculum module directories (mNN_slug), found {len(mod_dirs)}"
        )
    for mod_d in mod_dirs:
        mod_rm = mod_d / "README.md"
        if not mod_rm.is_file():
            errors.append(f"{mod_rm}: Missing module README.md")
        else:
            cnt = len(mod_rm.read_text(encoding="utf-8").splitlines())
            if cnt < 100:
                errors.append(f"{mod_rm}: Module README.md depth violation ({cnt} < 100 lines)")
    return errors


def check_adk_folder_names(wname: str, wdir: Path) -> list[str]:
    """ADK Gold Standard Check 2: Enforce valid Python-identifier `mNN_slug/lNN_M_slug` folder names."""
    errors: list[str] = []
    legacy_top = {s.split("/", 1)[0] for s in ADK_LEGACY_STUB_DIRS.get(wname, ())}
    allowed_top = ADK_ALLOWED_TOP_LEVEL_DIRS | EXCLUDED_WORKSHOP_DIRS | legacy_top

    for child in sorted(wdir.iterdir(), key=lambda p: p.name):
        if not child.is_dir():
            continue
        if child.name in allowed_top:
            continue
        if not ADK_MODULE_DIR_RE.match(child.name) or not child.name.isidentifier():
            errors.append(
                f"{child}: Invalid ADK module directory name '{child.name}'; "
                "must match ^m\\d{2}_[a-z0-9_]+$ and be a valid Python identifier"
            )
            continue
        if ADK_CURRICULUM_MODULE_RE.match(child.name):
            for sub in sorted(child.iterdir(), key=lambda p: p.name):
                if not sub.is_dir() or sub.name in EXCLUDED_WORKSHOP_DIRS:
                    continue
                if not ADK_LESSON_DIR_RE.match(sub.name) or not sub.name.isidentifier():
                    errors.append(
                        f"{sub}: Invalid ADK lesson directory name '{sub.name}'; "
                        "must match ^l\\d{2}_\\d+_[a-z0-9_]+$ and be a valid Python identifier"
                    )
    return errors


def _check_agent_py_simplicity(agent_py: Path, *, max_logical_lines: int) -> list[str]:
    errors: list[str] = []
    src = agent_py.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src, filename=str(agent_py))
    except SyntaxError as exc:
        return [f"{agent_py}: SyntaxError: {exc}"]

    logical_lines = count_python_logical_lines(src)
    if logical_lines > max_logical_lines:
        errors.append(
            f"{agent_py}: Simplicity budget violation ({logical_lines} logical lines > {max_logical_lines} max)"
        )

    doc_nodes: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            doc_nodes.add(id(node.body[0].value))

    adk_lab_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "adk_lab":
                    adk_lab_aliases.add(alias.asname or alias.name)

    try_types: tuple[type[ast.AST], ...] = (
        (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
    )
    for node in ast.walk(tree):
        lineno = getattr(node, "lineno", 1)
        if isinstance(node, try_types):
            errors.append(
                f"{agent_py}:{lineno}: Prohibited try/except block inside lesson agent.py "
                "(keep agent.py declarative and simple)"
            )
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if any(tok in alias.name for tok in ("adk_lab.offline", "adk_lab.fakes", "offline_llm")):
                    errors.append(
                        f"{agent_py}:{lineno}: Prohibited offline import '{alias.name}' inside agent.py"
                    )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if any(tok in mod for tok in ("adk_lab.offline", "adk_lab.fakes", "offline_llm")):
                errors.append(
                    f"{agent_py}:{lineno}: Prohibited offline import from '{mod}' inside agent.py"
                )
            for alias in node.names:
                if alias.name == "ScriptedLlm":
                    errors.append(
                        f"{agent_py}:{lineno}: Prohibited offline symbol 'ScriptedLlm' inside agent.py"
                    )
                elif mod == "adk_lab" and alias.name in {"offline", "fakes"}:
                    errors.append(
                        f"{agent_py}:{lineno}: Prohibited offline import 'adk_lab.{alias.name}' inside agent.py"
                    )
        elif (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in adk_lab_aliases
            and node.attr in {"offline", "fakes"}
        ):
            errors.append(
                f"{agent_py}:{lineno}: Prohibited offline reference 'adk_lab.{node.attr}' inside agent.py"
            )
        elif isinstance(node, ast.Name) and node.id in {"ScriptedLlm", "offline_llm"}:
            errors.append(
                f"{agent_py}:{lineno}: Prohibited offline reference '{node.id}' inside agent.py"
            )
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_nodes:
            for tok in ADK_OFFLINE_BRANCH_TOKENS:
                if tok in node.value:
                    errors.append(
                        f"{agent_py}:{lineno}: Prohibited offline branching token {tok!r} inside agent.py"
                    )
                    break
    return errors


def _init_imports_agent(init_py: Path) -> bool:
    try:
        tree = ast.parse(init_py.read_text(encoding="utf-8"), filename=str(init_py))
    except (OSError, UnicodeDecodeError, SyntaxError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module == "agent" or (node.module and node.module.endswith(".agent")):
                return True
            if any(alias.name == "agent" for alias in node.names):
                return True
        elif isinstance(node, ast.Import) and any(
            alias.name == "agent" or alias.name.endswith(".agent") for alias in node.names
        ):
            return True
    return False


def check_adk_bundles_and_simplicity(
    wname: str,
    wdir: Path,
    lesson_dirs: Sequence[Path],
) -> list[str]:
    """ADK Gold Standard Check 3: Bundle completeness, agent.py simplicity budget, and lesson README sections."""
    errors: list[str] = []
    profile = ADK_WORKSHOP_PROFILES[wname]
    prof_kind: str = profile["profile"]  # type: ignore[assignment]
    min_lessons: int = profile["min_lessons"]  # type: ignore[assignment]
    capstones: frozenset[str] = profile["capstones"]  # type: ignore[assignment]

    if len(lesson_dirs) < min_lessons:
        errors.append(
            f"{wdir}: Expected >={min_lessons} lesson directories in {wname}, found {len(lesson_dirs)}"
        )

    if prof_kind == "agentcli":
        ref_app = wdir / "reference_app"
        if not ref_app.is_dir():
            errors.append(f"{ref_app}: Missing required reference_app/ directory in {wname}")
        else:
            ref_agents = [
                p
                for p in ref_app.rglob("agent.py")
                if not _is_excluded_workshop_path(p)
            ]
            if not ref_agents:
                errors.append(f"{ref_app}: Expected at least one agent.py under reference_app/")

    for ldir in lesson_dirs:
        if prof_kind == "standard":
            required_files = [
                "__init__.py",
                "agent.py",
                "demo.py",
                "exercise.py",
                "solution.py",
                "offline_script.json",
                "README.md",
            ]
        else:
            required_files = [
                "demo.py",
                "exercise.py",
                "solution.py",
                "offline_script.json",
                "README.md",
            ]
            if (ldir / "agent.py").is_file():
                errors.append(
                    f"{ldir / 'agent.py'}: Per-lesson agent.py is prohibited in google-adk-agentcli "
                    "(lessons drive reference_app/)"
                )

        if ldir.name in capstones:
            required_files.append("grade.py")

        for fname in required_files:
            if not (ldir / fname).is_file():
                errors.append(f"{ldir / fname}: Missing required lesson bundle file '{fname}'")

        if prof_kind == "standard":
            init_py = ldir / "__init__.py"
            if init_py.is_file() and not _init_imports_agent(init_py):
                errors.append(f"{init_py}: Lesson __init__.py must import 'agent' (e.g. 'from . import agent')")
            agent_py = ldir / "agent.py"
            if agent_py.is_file():
                max_lines = 150 if ldir.name in capstones else 60
                errors.extend(_check_agent_py_simplicity(agent_py, max_logical_lines=max_lines))

        rm_path = ldir / "README.md"
        if rm_path.is_file():
            rm_text = rm_path.read_text(encoding="utf-8")
            line_cnt = len(rm_text.splitlines())
            if line_cnt < 150:
                errors.append(f"{rm_path}: Lesson README depth violation ({line_cnt} < 150 lines)")
            headings_lower = [h.lower() for h, _ in _extract_h2_sections(rm_text)]
            for label, variants in ADK_REQUIRED_LESSON_SECTIONS:
                if not any(any(v in h for v in variants) for h in headings_lower):
                    errors.append(f"{rm_path}: Missing required lesson section '## {label}'")
            has_cost = any("cost" in h for h in headings_lower)
            has_cleanup = any("cleanup" in h for h in headings_lower)
            if not (has_cost and has_cleanup):
                errors.append(f"{rm_path}: Missing required lesson section covering 'Cost' and 'Cleanup'")

    return errors


def check_adk_license_headers(
    wdir: Path,
    tracked_paths: Sequence[Path],
    lesson_dirs: Sequence[Path],
) -> list[str]:
    """ADK Gold Standard Check 4: Enforce 100% Eri Santos Apache-2.0 headers and README License sections."""
    errors: list[str] = []
    for p in tracked_paths:
        if p.suffix != ".py" or _is_excluded_workshop_path(p) or not p.is_file():
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        head20 = "\n".join(lines[:20])
        head25 = "\n".join(lines[:25])
        if ADK_REQUIRED_COPYRIGHT_LINE not in head20:
            errors.append(
                f"{p}:1: Missing required Eri Santos copyright line in first 20 lines "
                f"({ADK_REQUIRED_COPYRIGHT_LINE!r})"
            )
        if "Apache-2.0" not in head25 and "Apache License, Version 2.0" not in head25:
            errors.append(
                f"{p}:1: Missing 'Apache-2.0' or 'Apache License, Version 2.0' in first 25 lines"
            )

    readme_targets = [wdir / "README.md", *(ldir / "README.md" for ldir in lesson_dirs)]
    for rm in readme_targets:
        if not rm.is_file():
            errors.append(f"{rm}: Missing README.md for License section check")
            continue
        sections = _extract_h2_sections(rm.read_text(encoding="utf-8"))
        lic_bodies = [body for h, body in sections if "license" in h.lower()]
        if not lic_bodies:
            errors.append(f"{rm}: Missing '## License' section")
        else:
            combined_lic = "\n".join(lic_bodies).lower()
            if "eri santos" not in combined_lic or "apache" not in combined_lic:
                errors.append(f"{rm}: '## License' section must mention both 'Eri Santos' and 'Apache'")
    return errors


def _extract_literal_strings(node: ast.AST) -> list[str]:
    parts: list[str] = []
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        parts.append(node.value)
    elif isinstance(node, ast.JoinedStr):
        for val in node.values:
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                parts.append(val.value)
            else:
                parts.extend(_extract_literal_strings(val))
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        parts.extend(_extract_literal_strings(node.left))
        parts.extend(_extract_literal_strings(node.right))
    return parts


def _extract_fallback_strings(expr: ast.AST | None) -> list[str]:
    """Extract literal strings from return/assignment expressions including dicts, lists, and calls."""
    if expr is None:
        return []
    if isinstance(expr, ast.Dict):
        out: list[str] = []
        for key in expr.keys:
            if key is not None:
                out.extend(_extract_fallback_strings(key))
        for val in expr.values:
            out.extend(_extract_fallback_strings(val))
        return out
    if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
        out = []
        for elt in expr.elts:
            out.extend(_extract_fallback_strings(elt))
        return out
    if isinstance(expr, ast.Call):
        out = []
        for arg in expr.args:
            out.extend(_extract_fallback_strings(arg))
        for kw in expr.keywords:
            out.extend(_extract_fallback_strings(kw.value))
        return out
    return _extract_literal_strings(expr)


def check_adk_python_ast(
    source: str,
    source_ref: str,
    *,
    is_lesson_file: bool = False,
) -> list[str]:
    """ADK Gold Standard Check 5: Anti-fake, sys.path, and uncalled `is_final_response` AST lint."""
    errors: list[str] = []
    try:
        tree = ast.parse(source, filename=source_ref)
    except SyntaxError as exc:
        return [f"{source_ref}: SyntaxError: {exc}"]

    parent_map: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parent_map[child] = parent

    sys_aliases: set[str] = {"sys"}
    sys_path_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sys":
                    sys_aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module == "sys":
            for alias in node.names:
                if alias.name == "path":
                    sys_path_aliases.add(alias.asname or alias.name)

    def _is_log_or_print_call(call: ast.Call) -> bool:
        if isinstance(call.func, ast.Name) and call.func.id == "print":
            return True
        if (
            isinstance(call.func, ast.Attribute)
            and call.func.attr in {"debug", "info", "warning", "warn", "error", "critical", "exception", "log"}
        ):
            if isinstance(call.func.value, ast.Name) and (
                "log" in call.func.value.id.lower() or call.func.value.id == "logging"
            ):
                return True
            if isinstance(call.func.value, ast.Attribute) and "log" in call.func.value.attr.lower():
                return True
        return False

    for node in ast.walk(tree):
        lineno = getattr(node, "lineno", 1)

        # (a) has_api_key = True
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Constant) and node.value.value is True:
                for tgt in node.targets:
                    if (isinstance(tgt, ast.Name) and tgt.id.lower() == "has_api_key") or (
                        isinstance(tgt, ast.Attribute) and tgt.attr.lower() == "has_api_key"
                    ):
                        errors.append(
                            f"{source_ref}:{lineno}: Prohibited anti-fake pattern 'has_api_key = True'"
                        )
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.value, ast.Constant)
            and node.value.value is True
        ):
            tgt = node.target
            if (isinstance(tgt, ast.Name) and tgt.id.lower() == "has_api_key") or (
                isinstance(tgt, ast.Attribute) and tgt.attr.lower() == "has_api_key"
            ):
                errors.append(
                    f"{source_ref}:{lineno}: Prohibited anti-fake pattern 'has_api_key = True'"
                )

        # (b) Simulated fallback messages or return/assignment payloads inside except handlers
        if isinstance(node, ast.ExceptHandler):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and _is_log_or_print_call(sub):
                    chunks: list[str] = []
                    for arg in sub.args:
                        chunks.extend(_extract_literal_strings(arg))
                    for kw in sub.keywords:
                        chunks.extend(_extract_literal_strings(kw.value))
                    if "simulat" in " ".join(chunks).lower():
                        sub_line = getattr(sub, "lineno", lineno)
                        errors.append(
                            f"{source_ref}:{sub_line}: Prohibited simulated fallback inside except handler"
                        )
                elif (
                    isinstance(
                        sub,
                        (ast.Return, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Yield, ast.YieldFrom),
                    )
                    and sub.value is not None
                ):
                    chunks = _extract_fallback_strings(sub.value)
                    if "simulat" in " ".join(chunks).lower():
                        sub_line = getattr(sub, "lineno", lineno)
                        errors.append(
                            f"{source_ref}:{sub_line}: Prohibited simulated fallback inside except handler"
                        )

        # (c) Fake/Mock/Simulated class definitions inside lesson files
        if (
            is_lesson_file
            and isinstance(node, ast.ClassDef)
            and node.name.startswith(("Simulated", "Fake", "Mock"))
        ):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited fake/simulated class '{node.name}' in lesson file "
                "(use adk_lab.fakes under --offline instead)"
            )

        # (d) sys.path.insert / sys.path.append inside lesson files
        if (
            is_lesson_file
            and isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"insert", "append"}
        ):
            val = node.func.value
            is_sys_path = (
                isinstance(val, ast.Attribute)
                and val.attr == "path"
                and isinstance(val.value, ast.Name)
                and val.value.id in sys_aliases
            ) or (isinstance(val, ast.Name) and val.id in sys_path_aliases)
            if is_sys_path:
                errors.append(
                    f"{source_ref}:{lineno}: Prohibited 'sys.path.{node.func.attr}' in lesson file "
                    "(import installed 'adk_lab' package instead)"
                )

        # (e) Uncalled is_final_response attribute read
        if isinstance(node, ast.Attribute) and node.attr == "is_final_response":
            parent = parent_map.get(node)
            is_called = isinstance(parent, ast.Call) and parent.func is node
            is_callable_arg = (
                isinstance(parent, ast.Call)
                and isinstance(parent.func, ast.Name)
                and parent.func.id == "callable"
                and node in parent.args
            )
            if not is_called and not is_callable_arg:
                errors.append(
                    f"{source_ref}:{lineno}: Uncalled 'is_final_response' attribute; "
                    "call event.is_final_response() instead"
                )

    return list(dict.fromkeys(errors))


def check_adk_citation_markers(md_text: str, source_ref: str) -> list[str]:
    """ADK Gold Standard Check 6: Reject stray `[NNN]` / `[NNNN]` citation markers in ADK prose."""
    cleaned = _strip_code_and_escaped_dollars(md_text)
    masked_urls = _SPARK_LINK_DEST_MASK_RE.sub(
        lambda m: "](" + "U" * len(m.group(1)) + ")",
        cleaned,
    )
    no_display = _SPARK_DISPLAY_MATH_RE.sub(
        lambda m: "\n" * m.group(0).count("\n"),
        masked_urls,
    )
    no_math = _SPARK_INLINE_MATH_RE.sub(
        lambda m: "\n" * m.group(0).count("\n"),
        no_display,
    )
    errors: list[str] = []
    for lineno, line in enumerate(no_math.splitlines(), 1):
        for m in ADK_CITATION_MARKER_RE.finditer(line):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited raw citation marker {m.group(0)!r} in ADK Markdown prose"
            )
    return errors


def _check_adk_snippets_and_links(
    wdir: Path,
    tracked_paths: Sequence[Path],
    lesson_dirs: Sequence[Path],
) -> list[str]:
    """ADK Gold Standard Check 7: Verify lesson README snippets and Markdown link-text alignment."""
    errors: list[str] = []
    for ldir in lesson_dirs:
        errors.extend(check_adk_snippets.check_lesson_dir(ldir, workshop_dir=wdir))

    for p in tracked_paths:
        if p.suffix != ".md" or _is_excluded_workshop_path(p) or not p.is_file():
            continue
        raw = p.read_text(encoding="utf-8")
        no_fences = _strip_fenced_code_blocks(raw)
        no_comments = _SPARK_HTML_COMMENT_RE.sub(
            lambda m: "\n" * m.group(0).count("\n"),
            no_fences,
        )
        for lineno, line in enumerate(no_comments.splitlines(), 1):
            bt_count = 0
            bt_pos = 0
            for m in ADK_MD_LINK_PAIR_RE.finditer(line):
                # Skip matches inside an odd-parity inline backtick span.
                bt_count += line.count("`", bt_pos, m.start())
                bt_pos = m.start()
                if bt_count % 2 == 1:
                    continue
                label_raw = m.group(1).strip()
                label_clean = label_raw.strip("`").strip()
                dest = m.group(2).strip().strip("<>")
                if label_clean.startswith(("http://", "https://")):
                    dest_no_frag = dest.split("#", 1)[0].rstrip("/")
                    if label_clean.rstrip("/") != dest_no_frag and label_clean.rstrip("/") != dest.rstrip("/"):
                        errors.append(
                            f"{p}:{lineno}: Link-text URL mismatch: label {label_clean!r} points to {dest!r}"
                        )
                if dest.rstrip("/") == "https://adk.dev":
                    lbl_norm = re.sub(r"\s+", " ", label_clean.strip("*_ ")).lower()
                    if lbl_norm not in ADK_ALLOWED_ROOT_LABELS:
                        errors.append(
                            f"{p}:{lineno}: Specific topic label {label_clean!r} links to root 'https://adk.dev/'; "
                            "use a verified deep link"
                        )
    return errors


def _check_adk_url_manifest(wdir: Path, tracked_paths: Sequence[Path]) -> list[str]:
    """ADK Gold Standard Check 9: Verify 100% `data/adk_docs_urls.json` coverage in docs and references."""
    manifest_path = wdir / "data" / "adk_docs_urls.json"
    if not manifest_path.is_file():
        return [f"{manifest_path}: Missing ADK documentation URL manifest"]
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{manifest_path}: Invalid JSON in URL manifest: {exc}"]

    urls = payload.get("urls") if isinstance(payload, dict) else None
    if not isinstance(urls, list) or not urls or not all(isinstance(u, str) for u in urls):
        return [f"{manifest_path}: Manifest must contain a non-empty 'urls' list of strings"]

    def _collect_urls(paths: Sequence[Path]) -> tuple[set[str], set[str]]:
        exact: set[str] = set()
        no_frag: set[str] = set()
        for p in paths:
            if not p.is_file():
                continue
            txt = p.read_text(encoding="utf-8")
            for raw_u in ADK_HTTP_URL_RE.findall(txt):
                cleaned = raw_u.rstrip(".,;:")
                exact.add(cleaned)
                exact.add(cleaned.rstrip("/"))
                base = cleaned.split("#", 1)[0]
                no_frag.add(base)
                no_frag.add(base.rstrip("/"))
        return exact, no_frag

    md_files = [p for p in tracked_paths if p.suffix == ".md" and not _is_excluded_workshop_path(p)]
    all_exact, all_no_frag = _collect_urls(md_files)
    ref_readme = wdir / "references" / "README.md"
    ref_exact, ref_no_frag = _collect_urls([ref_readme])

    def _is_covered(u: str, exact_set: set[str], no_frag_set: set[str]) -> bool:
        if "#" in u:
            return u in exact_set or u.rstrip("/") in exact_set
        return u in exact_set or u.rstrip("/") in exact_set or u in no_frag_set or u.rstrip("/") in no_frag_set

    errors: list[str] = []
    missing_ws = [u for u in urls if not _is_covered(u, all_exact, all_no_frag)]
    if missing_ws:
        errors.append(
            f"{manifest_path}: Missing {len(missing_ws)}/{len(urls)} manifest URL(s) in workshop .md files: "
            f"{missing_ws[:5]}"
        )
    missing_ref = [u for u in urls if not _is_covered(u, ref_exact, ref_no_frag)]
    if missing_ref:
        errors.append(
            f"{ref_readme}: Missing {len(missing_ref)}/{len(urls)} manifest URL(s) in references/README.md: "
            f"{missing_ref[:5]}"
        )
    return errors


_ADK_AGENT_LOADER_PROBE = r"""
import json
import sys
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.cli.utils.agent_loader import AgentLoader

cfg = json.loads(sys.stdin.read())
errors = []
profile = cfg["profile"]
wdir = cfg["wdir"]

if profile == "agentcli":
    ref_dir = cfg["reference_app_dir"]
    loader = NestedAgentLoader(ref_dir)
    listed = list(loader.list_agents())
    if not listed:
        errors.append(f"{ref_dir}: NestedAgentLoader discovered 0 agents in reference_app/")
    for agent_name in listed:
        try:
            loader.load_agent(agent_name)
        except Exception as exc:
            errors.append(f"{ref_dir}: NestedAgentLoader failed loading '{agent_name}': {exc}")
else:
    loader = NestedAgentLoader(wdir)
    listed = list(loader.list_agents())
    listed_norm = {a.replace("/", ".") for a in listed}
    forbidden = set(cfg["forbidden_prefixes"])
    for item in listed:
        head = item.replace("/", ".").split(".", 1)[0]
        if head in forbidden:
            errors.append(f"{wdir}: NestedAgentLoader leaked non-lesson directory '{item}'")
    for item in cfg["lessons"]:
        mod_name = item["mod"]
        lesson_name = item["lesson"]
        mod_dir = item["mod_dir"]
        dotted = f"{mod_name}.{lesson_name}"
        if dotted not in listed_norm:
            errors.append(f"{wdir}: NestedAgentLoader did not discover expected lesson '{dotted}'")
            continue
        try:
            loader.load_agent(dotted)
        except Exception as exc:
            errors.append(f"{wdir}: NestedAgentLoader failed loading '{dotted}': {exc}")
        try:
            flat_loader = AgentLoader(mod_dir)
            flat_loader.load_agent(lesson_name)
        except Exception as exc:
            errors.append(f"{mod_dir}: AgentLoader failed loading '{lesson_name}': {exc}")

print(json.dumps({"errors": errors}))
"""


def check_adk_agent_loader(
    wname: str,
    wdir: Path,
    lesson_dirs: Sequence[Path],
    *,
    python_bin: str | None = None,
) -> list[str]:
    """ADK Gold Standard Check 10: Verify ADK 2.15 `NestedAgentLoader` and `AgentLoader` discovery."""
    profile = ADK_WORKSHOP_PROFILES[wname]
    prof_kind: str = profile["profile"]  # type: ignore[assignment]
    py_exe = python_bin or run_workshop_scripts.resolve_workshop_python(wdir)
    forbidden_prefixes = sorted(
        (ADK_ALLOWED_TOP_LEVEL_DIRS - {"reference_app"})
        | {s.split("/", 1)[0] for s in ADK_LEGACY_STUB_DIRS.get(wname, ())}
    )
    payload = {
        "profile": prof_kind,
        "wdir": str(wdir),
        "reference_app_dir": str(wdir / "reference_app"),
        "forbidden_prefixes": forbidden_prefixes,
        "lessons": [
            {"mod": ldir.parent.name, "lesson": ldir.name, "mod_dir": str(ldir.parent)}
            for ldir in lesson_dirs
        ],
    }
    env = os.environ.copy()
    env["ADK_OFFLINE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MPLBACKEND"] = "Agg"
    try:
        res = subprocess.run(  # noqa: S603, RUF100
            [py_exe, "-c", _ADK_AGENT_LOADER_PROBE],
            input=json.dumps(payload),
            cwd=wdir,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return [f"{wdir}: ADK AgentLoader verification timed out after 120s"]

    if res.returncode != 0:
        detail = ((res.stderr or "") + "\n" + (res.stdout or "")).strip()[-600:]
        return [f"{wdir}: ADK AgentLoader probe failed (rc={res.returncode}): {detail}"]

    try:
        out_lines = [ln for ln in (res.stdout or "").splitlines() if ln.strip()]
        parsed = json.loads(out_lines[-1]) if out_lines else {}
        return [str(e) for e in parsed.get("errors", [])]
    except json.JSONDecodeError as exc:
        return [f"{wdir}: ADK AgentLoader probe returned invalid JSON: {exc}"]


def check_adk_moved_stubs(wname: str, wdir: Path) -> list[str]:
    """ADK Gold Standard Check 11: Verify legacy folders are clean moved-to `README.md` stubs."""
    errors: list[str] = []
    for rel_stub in ADK_LEGACY_STUB_DIRS.get(wname, ()):
        stub_dir = wdir / rel_stub
        if not stub_dir.is_dir():
            errors.append(f"{stub_dir}: Missing required moved-to stub directory '{rel_stub}'")
            continue
        rel_files = sorted(
            p.relative_to(stub_dir).as_posix()
            for p in stub_dir.rglob("*")
            if p.is_file() and not _is_excluded_workshop_path(p)
        )
        if rel_files != ["README.md"]:
            errors.append(
                f"{stub_dir}: Moved-to stub directory must contain only ['README.md'], found {rel_files}"
            )
            continue
        rm = stub_dir / "README.md"
        cleaned = _strip_code_and_escaped_dollars(rm.read_text(encoding="utf-8"))
        raw_targets = [m.group(1) for m in _SPARK_MD_LINK_TARGET_RE.finditer(cleaned)]
        raw_targets.extend(m.group(1) for m in _SPARK_HTML_HREF_RE.finditer(cleaned))
        has_valid_rel_link = False
        for raw in raw_targets:
            target = raw.strip().strip("<>")
            if not target or target.startswith(_NON_RELATIVE_LINK_PREFIXES):
                continue
            path_only = urllib.parse.unquote(target.split("#", 1)[0].split("?", 1)[0]).strip()
            if path_only and (stub_dir / path_only).resolve().exists():
                has_valid_rel_link = True
                break
        if not has_valid_rel_link:
            errors.append(
                f"{rm}: Moved-to stub README.md must contain >=1 relative Markdown link resolving on disk"
            )
    return errors


def _extract_bind_host_expr(
    expr: ast.AST | None,
    *,
    bindings: dict[str, ast.AST] | None = None,
    _seen: frozenset[str] = frozenset(),
) -> tuple[str | None, str]:
    """Resolve literal, variable, or env-fallback (`os.getenv` / `os.environ.get` / `or`) bind host strings."""
    if expr is None:
        return None, ""
    if isinstance(expr, ast.Name) and bindings and expr.id in bindings and expr.id not in _seen:
        return _extract_bind_host_expr(
            bindings[expr.id],
            bindings=bindings,
            _seen=_seen | {expr.id},
        )
    norm, disp = _extract_ast_str_prefix(expr, allow_join=True)
    if norm is not None and not disp.endswith("..."):
        return norm, disp
    if isinstance(expr, ast.BoolOp) and isinstance(expr.op, ast.Or) and expr.values:
        last_safe: tuple[str | None, str] = (None, "")
        for idx, operand in enumerate(expr.values):
            o_norm, o_disp = _extract_bind_host_expr(operand, bindings=bindings, _seen=_seen)
            if o_norm is None or o_disp.endswith("..."):
                continue
            if o_norm == "" and idx < len(expr.values) - 1:
                continue
            if o_norm not in ADK_SAFE_BIND_HOSTS:
                return o_norm, o_disp
            last_safe = (o_norm, o_disp)
        return last_safe
    if isinstance(expr, ast.Call):
        fn = expr.func
        if (
            isinstance(fn, ast.Attribute)
            and fn.attr in {"strip", "lstrip", "rstrip", "lower", "upper"}
            and not expr.args
            and not expr.keywords
        ):
            return _extract_bind_host_expr(fn.value, bindings=bindings, _seen=_seen)
        is_getenv = (
            (
                isinstance(fn, ast.Attribute)
                and fn.attr == "getenv"
                and isinstance(fn.value, ast.Name)
                and fn.value.id == "os"
            )
            or (isinstance(fn, ast.Name) and fn.id == "getenv")
            or (
                isinstance(fn, ast.Attribute)
                and fn.attr == "get"
                and (
                    (isinstance(fn.value, ast.Attribute) and fn.value.attr == "environ")
                    or (isinstance(fn.value, ast.Name) and fn.value.id == "environ")
                )
            )
        )
        if is_getenv:
            default_expr: ast.AST | None = None
            if len(expr.args) >= 2:
                default_expr = expr.args[1]
            else:
                for kw in expr.keywords:
                    if kw.arg == "default":
                        default_expr = kw.value
                        break
            if default_expr is not None:
                return _extract_bind_host_expr(default_expr, bindings=bindings, _seen=_seen)
    return None, ""


def _collect_calls_with_bindings(tree: ast.Module) -> list[tuple[ast.Call, dict[str, ast.AST]]]:
    """Collect `(call_node, visible_bindings)` pairs respecting module and function scopes."""
    module_bindings: dict[str, ast.AST] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            module_bindings[stmt.targets[0].id] = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            module_bindings[stmt.target.id] = stmt.value

    out: list[tuple[ast.Call, dict[str, ast.AST]]] = []

    def _collect_expr_calls(node: ast.AST, scope: dict[str, ast.AST]) -> None:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                out.append((sub, dict(scope)))

    def _walk_block(stmts: Sequence[ast.stmt], scope: dict[str, ast.AST]) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                fn_scope = dict(scope)
                for dec in stmt.decorator_list:
                    _collect_expr_calls(dec, scope)
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    pos_args = list(stmt.args.posonlyargs) + list(stmt.args.args)
                    n_no_default = len(pos_args) - len(stmt.args.defaults)
                    for idx, arg in enumerate(pos_args):
                        if idx >= n_no_default:
                            default_expr = stmt.args.defaults[idx - n_no_default]
                            _collect_expr_calls(default_expr, scope)
                            fn_scope[arg.arg] = default_expr
                        else:
                            fn_scope.pop(arg.arg, None)
                    for arg, kw_def in zip(stmt.args.kwonlyargs, stmt.args.kw_defaults, strict=False):
                        if kw_def is not None:
                            _collect_expr_calls(kw_def, scope)
                            fn_scope[arg.arg] = kw_def
                        else:
                            fn_scope.pop(arg.arg, None)
                _walk_block(stmt.body, fn_scope)
                continue
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                _collect_expr_calls(stmt.value, scope)
                scope[stmt.targets[0].id] = stmt.value
                continue
            if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
                _collect_expr_calls(stmt.value, scope)
                scope[stmt.target.id] = stmt.value
                continue
            for field, value in ast.iter_fields(stmt):
                if field in {"body", "orelse", "finalbody"} and isinstance(value, list):
                    _walk_block(value, scope)
                elif field == "handlers" and isinstance(value, list):
                    for handler in value:
                        if isinstance(handler, ast.ExceptHandler):
                            _walk_block(handler.body, scope)
                elif field == "cases" and isinstance(value, list):
                    for case in value:
                        body = getattr(case, "body", None)
                        if isinstance(body, list):
                            _walk_block(body, scope)
                elif isinstance(value, ast.AST):
                    _collect_expr_calls(value, scope)
                elif isinstance(value, list):
                    for item in value:
                        if isinstance(item, ast.AST):
                            _collect_expr_calls(item, scope)

    _walk_block(tree.body, dict(module_bindings))
    return out


def check_adk_web_app_safety(wname: str, wdir: Path) -> list[str]:
    """ADK Gold Standard Check 12: Enforce web app presence, test presence, zero native dialogs, and loopback host."""
    profile = ADK_WORKSHOP_PROFILES[wname]
    web_app_rel = profile["web_app_dir"]
    if not web_app_rel:
        return []
    errors: list[str] = []
    app_dir = wdir / str(web_app_rel)
    if not app_dir.is_dir():
        return [f"{app_dir}: Missing required web app directory '{web_app_rel}/'"]

    py_files = [p for p in sorted(app_dir.rglob("*.py")) if not _is_excluded_workshop_path(p)]
    if not py_files:
        errors.append(f"{app_dir}: Expected >=1 Python file inside '{web_app_rel}/'")

    web_test = wdir / str(profile["web_app_test"])
    if not web_test.is_file():
        errors.append(f"{web_test}: Missing required web app test file '{profile['web_app_test']}'")

    scan_exts = {".py", ".html", ".htm", ".js", ".mjs", ".ts", ".jsx", ".tsx", ".css"}
    for fpath in sorted(app_dir.rglob("*")):
        if not fpath.is_file() or fpath.suffix.lower() not in scan_exts or _is_excluded_workshop_path(fpath):
            continue
        try:
            text = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("//") or (fpath.suffix.lower() == ".py" and stripped.startswith("#")):
                continue
            m_dlg = ADK_NATIVE_DIALOG_RE.search(line)
            if m_dlg is None and fpath.suffix.lower() != ".py":
                m_dlg = ADK_WEB_SELF_DIALOG_RE.search(line)
            if m_dlg:
                errors.append(
                    f"{fpath}:{lineno}: Prohibited native browser dialog ({m_dlg.group(0)!r}); "
                    "use inline status banners or custom dialogs"
                )
        if fpath.suffix.lower() == ".py":
            try:
                tree = ast.parse(text, filename=str(fpath))
            except SyntaxError as exc:
                errors.append(f"{fpath}: SyntaxError: {exc}")
                continue
            for node, bindings in _collect_calls_with_bindings(tree):
                lineno = getattr(node, "lineno", 1)
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                if "host" in kw_map:
                    h_norm, h_disp = _extract_bind_host_expr(kw_map["host"], bindings=bindings)
                    if h_norm is not None and not h_disp.endswith("...") and h_norm not in ADK_SAFE_BIND_HOSTS:
                        errors.append(
                            f"{fpath}:{lineno}: Prohibited web server bind host={h_disp!r}; "
                            "bind '127.0.0.1' or 'localhost'"
                        )
                if (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "add_argument"
                    and "default" in kw_map
                ):
                    arg_strs = [_extract_ast_str_prefix(a)[0] for a in node.args]
                    if "--host" in arg_strs:
                        d_norm, d_disp = _extract_bind_host_expr(kw_map["default"], bindings=bindings)
                        if (
                            d_norm is not None
                            and not d_disp.endswith("...")
                            and d_norm not in ADK_SAFE_BIND_HOSTS
                        ):
                            errors.append(
                                f"{fpath}:{lineno}: Prohibited '--host' default={d_disp!r}; "
                                "default to '127.0.0.1'"
                            )
    return errors


def _json_contains_legacy_eval_keys(obj: object) -> list[str]:
    found: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and k in ADK_AGENTCLI_LEGACY_EVAL_KEYS:
                found.append(k)
            found.extend(_json_contains_legacy_eval_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_json_contains_legacy_eval_keys(item))
    elif isinstance(obj, str) and obj in ADK_AGENTCLI_LEGACY_EVAL_KEYS:
        found.append(obj)
    return sorted(set(found))


def check_agentcli_cli_and_eval_schema(
    wdir: Path,
    tracked_paths: Sequence[Path],
) -> list[str]:
    """ADK Gold Standard Check 13: Enforce verified `agents-cli` flags, SQL table names, and eval JSON schemas."""
    errors: list[str] = []
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        try:
            rel = p.relative_to(wdir).as_posix()
        except ValueError:
            rel = p.as_posix()
        if rel.startswith(("modules/", "tests/")) or "/tests/" in f"/{rel}":
            continue
        if p.suffix.lower() not in {".py", ".md", ".sh", ".yaml", ".yml", ".json", ".sql", ".txt"}:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for desc, pat in ADK_AGENTCLI_FORBIDDEN_PATTERNS:
                if pat.search(line):
                    errors.append(f"{p}:{lineno}: Prohibited agentcli pattern: {desc}")
            if p.suffix.lower() == ".sql" and ADK_AGENTCLI_BAD_SQL_RE.search(line):
                errors.append(
                    f"{p}:{lineno}: Fictional BigQuery table 'agent_runs' in SQL; use 'agent_events'"
                )

    eval_json_files: list[Path] = []
    search_roots = [
        wdir / "reference_app" / "tests" / "eval",
        wdir / "data",
        *(d for d in sorted(wdir.iterdir()) if d.is_dir() and d.name.startswith("m02_")),
    ]
    seen_eval: set[Path] = set()
    for root in search_roots:
        if not root.is_dir():
            continue
        for jp in sorted(root.rglob("*eval*.json")):
            if (
                jp.is_file()
                and jp.name not in {"offline_script.json", "adk_docs_urls.json"}
                and not _is_excluded_workshop_path(jp)
                and jp not in seen_eval
            ):
                seen_eval.add(jp)
                eval_json_files.append(jp)

    if not eval_json_files:
        errors.append(
            f"{wdir}: Expected >=1 eval dataset JSON (*eval*.json) under reference_app/tests/eval/, m02_*/, or data/"
        )
        return errors

    has_valid_eval_cases = False
    has_valid_metrics_to_run = False
    for jp in eval_json_files:
        try:
            data = json.loads(jp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{jp}: Invalid JSON in eval dataset: {exc}")
            continue
        if not isinstance(data, dict):
            errors.append(f"{jp}: Eval JSON top-level value must be a JSON object")
            continue
        bad_keys = _json_contains_legacy_eval_keys(data)
        if bad_keys:
            errors.append(f"{jp}: Prohibited legacy eval metric key(s): {bad_keys}")

        is_config_only = "config" in jp.name.lower()
        if "eval_cases" in data or not is_config_only:
            cases = data.get("eval_cases")
            if isinstance(cases, list) and len(cases) > 0 and all(isinstance(c, dict) for c in cases):
                has_valid_eval_cases = True
            else:
                errors.append(
                    f"{jp}: Eval dataset JSON must define a non-empty 'eval_cases' list of objects"
                )
        if "metrics_to_run" in data:
            metrics = data.get("metrics_to_run")
            if isinstance(metrics, list) and len(metrics) > 0 and all(isinstance(m, str) and m.strip() for m in metrics):
                has_valid_metrics_to_run = True
            else:
                errors.append(
                    f"{jp}: 'metrics_to_run' must be a non-empty list of metric name strings"
                )

    if not has_valid_eval_cases:
        errors.append(f"{wdir}: No valid 'eval_cases' dataset found across eval JSON files")
    if not has_valid_metrics_to_run:
        errors.append(f"{wdir}: No valid 'metrics_to_run' configuration found across eval JSON files")
    return errors


def check_adk_gold_standard(
    wname: str,
    wdir: Path,
    tracked_paths: Sequence[Path],
    *,
    run_agent_loader: bool = True,
) -> list[str]:
    """Run all 13 ADK gold-standard structural, hygiene, AST, snippet, loader, and web-safety checks."""
    if wname not in ADK_WORKSHOP_PROFILES:
        return [f"{wdir}: Unknown ADK workshop profile '{wname}'"]

    errors: list[str] = []
    lesson_dirs = _iter_adk_lesson_dirs(wdir)
    lesson_readmes = [ldir / "README.md" for ldir in lesson_dirs if (ldir / "README.md").is_file()]
    lesson_dir_set = {ldir.resolve() for ldir in lesson_dirs}

    # Check 1: Reference Hubs, slides, Instructor Guide, module READMEs
    errors.extend(_check_adk_hubs_and_structure(wname, wdir))
    # Check 2: Naming invariant (mNN_slug/lNN_M_slug valid Python identifiers)
    errors.extend(check_adk_folder_names(wname, wdir))
    # Check 3: Bundle completeness, agent.py simplicity budget, lesson README depth & sections
    errors.extend(check_adk_bundles_and_simplicity(wname, wdir, lesson_dirs))
    # Check 4: 100% Eri Santos Apache-2.0 headers + README License sections
    errors.extend(check_adk_license_headers(wdir, tracked_paths, lesson_dirs))

    # Check 5: Anti-fake & correctness AST lint on non-test .py files + lesson README Python blocks
    for p in tracked_paths:
        if p.suffix != ".py" or _is_excluded_workshop_path(p) or not p.is_file():
            continue
        try:
            rel_posix = p.relative_to(wdir).as_posix()
        except ValueError:
            rel_posix = p.as_posix()
        if rel_posix.startswith("tests/") or "/tests/" in f"/{rel_posix}":
            continue
        is_lesson = any(anc in lesson_dir_set for anc in p.resolve().parents)
        errors.extend(
            check_adk_python_ast(
                p.read_text(encoding="utf-8"),
                str(p),
                is_lesson_file=is_lesson,
            )
        )

    # Check 6: ADK-scoped raw citation markers [NNN] / [NNNN]
    for p in tracked_paths:
        if p.suffix == ".md" and not _is_excluded_workshop_path(p) and p.is_file():
            errors.extend(check_adk_citation_markers(p.read_text(encoding="utf-8"), str(p)))

    # Check 7: Lesson README snippet accuracy + Markdown link-text alignment
    errors.extend(_check_adk_snippets_and_links(wdir, tracked_paths, lesson_dirs))
    # Check 8: Generalized intuition-first math guard
    errors.extend(check_adk_math_intuition_guards(lesson_readmes))
    # Check 9: 100% data/adk_docs_urls.json manifest coverage
    errors.extend(_check_adk_url_manifest(wdir, tracked_paths))
    # Check 10: ADK 2.15 NestedAgentLoader & AgentLoader discovery
    if run_agent_loader:
        errors.extend(check_adk_agent_loader(wname, wdir, lesson_dirs))
    # Check 11: Legacy moved-to stub folders
    errors.extend(check_adk_moved_stubs(wname, wdir))
    # Check 12: Web app (studio/ and console/) safety scan
    errors.extend(check_adk_web_app_safety(wname, wdir))
    # Check 13: Agentcli CLI flags & eval dataset schema
    if wname == "google-adk-agentcli":
        errors.extend(check_agentcli_cli_and_eval_schema(wdir, tracked_paths))

    return errors


def _mask_project_id(proj: str) -> str:
    if len(proj) > 5:
        return f"{proj[:3]}***{proj[-2:]}"
    return "***"


def run_adk_live_smoke(
    wname: str,
    wdir: Path,
    *,
    timeout_sec: int = 600,
) -> tuple[bool, list[dict[str, object]]]:
    """Run serialized live-GCP smoke targets listed in `wdir/tests/live_smoke.txt`."""
    smoke_file = wdir / "tests" / "live_smoke.txt"
    if not smoke_file.is_file():
        print(f"  [FAIL] Missing live smoke manifest: {smoke_file}", file=sys.stderr)
        return False, []

    entries = [
        ln.strip()
        for ln in smoke_file.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    if not entries:
        print(f"  [FAIL] Live smoke manifest is empty: {smoke_file}", file=sys.stderr)
        return False, []

    include_spanner = os.environ.get("ADK_LIVE_INCLUDE_SPANNER", "").strip() == "1"
    resolved_scripts: list[Path] = []
    wdir_resolved = wdir.resolve()
    for entry in entries:
        if ADK_SPANNER_OPTIONAL_LESSON in entry and not include_spanner:
            print(
                f"  [FAIL] Optional Spanner lesson '{ADK_SPANNER_OPTIONAL_LESSON}' is excluded from "
                "live_smoke.txt by default (set ADK_LIVE_INCLUDE_SPANNER=1 to override)",
                file=sys.stderr,
            )
            return False, []
        rel_path = Path(entry)
        if rel_path.is_absolute():
            print(f"  [FAIL] Absolute path prohibited in live_smoke.txt: {entry!r}", file=sys.stderr)
            return False, []
        candidate = (wdir_resolved / rel_path).resolve()
        if wdir_resolved not in candidate.parents and candidate != wdir_resolved:
            print(f"  [FAIL] live_smoke.txt entry escapes workshop root: {entry!r}", file=sys.stderr)
            return False, []
        if candidate.is_dir():
            candidate = candidate / "demo.py"
        elif candidate.suffix != ".py":
            print(f"  [FAIL] live_smoke.txt entry must resolve to a directory or .py file: {entry!r}", file=sys.stderr)
            return False, []
        if not candidate.is_file():
            print(f"  [FAIL] live_smoke.txt target does not exist: {candidate}", file=sys.stderr)
            return False, []
        resolved_scripts.append(candidate)

    proj = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if proj.lower() in ADK_PLACEHOLDER_PROJECTS:
        print(
            "  [FAIL] GOOGLE_CLOUD_PROJECT must be set to a real GCP project ID for --live-gcp smoke tests",
            file=sys.stderr,
        )
        return False, []
    location = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1").strip() or "us-central1"
    masked_proj = _mask_project_id(proj)

    env = os.environ.copy()
    env.pop("ADK_OFFLINE", None)
    env["GOOGLE_CLOUD_PROJECT"] = proj
    env["GOOGLE_CLOUD_LOCATION"] = location
    env["GOOGLE_GENAI_USE_ENTERPRISE"] = "TRUE"
    env["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
    env["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] = "false"
    env["MPLBACKEND"] = "Agg"
    if not env.get("ADK_LAB_LEDGER_PATH", "").strip():
        env["ADK_LAB_LEDGER_PATH"] = str(wdir_resolved / ".adk_lab_state.json")

    py_bin = run_workshop_scripts.resolve_workshop_python(wdir)
    results: list[dict[str, object]] = []
    all_passed = True

    print(f"  [LIVE] Running {len(resolved_scripts)} serialized smoke target(s) for {wname} (project={masked_proj}, location={location})")
    for script_path in resolved_scripts:
        rel_script = script_path.relative_to(wdir_resolved).as_posix()
        cmd = [py_bin, "-W", "default::DeprecationWarning", str(script_path)]
        try:
            res = subprocess.run(  # noqa: S603, RUF100
                cmd,
                cwd=script_path.parent,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
            passed = res.returncode == 0
            combined = ((res.stderr or "") + "\n" + (res.stdout or "")).replace(proj, masked_proj)
            results.append(
                {
                    "script": rel_script,
                    "status": "PASS" if passed else "FAIL",
                    "returncode": res.returncode,
                    "output_tail": combined[-1200:] if not passed else "",
                }
            )
            if not passed:
                all_passed = False
                print(f"  [FAIL] Live smoke failed for {rel_script} (rc={res.returncode}):\n{combined[-1200:]}", file=sys.stderr)
        except subprocess.TimeoutExpired:
            all_passed = False
            results.append(
                {
                    "script": rel_script,
                    "status": "TIMEOUT",
                    "returncode": -1,
                    "output_tail": f"Timed out after {timeout_sec}s",
                }
            )
            print(f"  [FAIL] Live smoke timed out for {rel_script} after {timeout_sec}s", file=sys.stderr)

    return all_passed, results


def _strip_js_block_comments(text: str) -> str:
    """Replace `/* ... */` block comments with equivalent newlines so line numbers stay exact."""
    return _JS_BLOCK_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def check_bq_ai_lesson_ast(
    source: str,
    source_ref: str,
    *,
    lab_package: str = "bq_ai_lab",
) -> list[str]:
    """Anti-fake AST lint for cloud-native lesson scripts and notebook code cells."""
    errors: list[str] = []
    try:
        tree = ast.parse(source, filename=source_ref)
    except SyntaxError as exc:
        return [f"{source_ref}: SyntaxError: {exc}"]

    banned_import_prefixes = (
        BQ_AI_BANNED_IMPORT_PREFIXES
        if lab_package == "bq_ai_lab"
        else ("studio.preview_fixtures", "preview_fixtures", f"{lab_package}.fakes")
    )

    def _is_log_or_print_call(call: ast.Call) -> bool:
        if isinstance(call.func, ast.Name) and call.func.id == "print":
            return True
        if (
            isinstance(call.func, ast.Attribute)
            and call.func.attr in {"debug", "info", "warning", "warn", "error", "critical", "exception", "log"}
        ):
            if isinstance(call.func.value, ast.Name) and (
                "log" in call.func.value.id.lower() or call.func.value.id == "logging"
            ):
                return True
            if isinstance(call.func.value, ast.Attribute) and "log" in call.func.value.attr.lower():
                return True
        return False

    for node in ast.walk(tree):
        lineno = getattr(node, "lineno", 1)

        # (a) Forbidden imports (`studio.preview_fixtures`, `preview_fixtures`, `{lab_package}.fakes`)
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                if any(name == pref or name.startswith(f"{pref}.") for pref in banned_import_prefixes):
                    errors.append(
                        f"{source_ref}:{lineno}: Prohibited fake/preview import '{name}' in lesson code"
                    )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if any(mod == pref or mod.startswith(f"{pref}.") for pref in banned_import_prefixes):
                errors.append(
                    f"{source_ref}:{lineno}: Prohibited fake/preview import from '{mod}' in lesson code"
                )
            elif mod == "studio" and any(a.name == "preview_fixtures" for a in node.names):
                errors.append(
                    f"{source_ref}:{lineno}: Prohibited import 'from studio import preview_fixtures' in lesson code"
                )
            elif mod == lab_package and any(a.name == "fakes" for a in node.names):
                errors.append(
                    f"{source_ref}:{lineno}: Prohibited import 'from {lab_package} import fakes' in lesson code"
                )

        # (b) Fake/Mock/Stub/Simulated classes or helper functions
        if isinstance(node, ast.ClassDef) and node.name.startswith(BQ_AI_BANNED_CLASS_PREFIXES):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited fake/simulated class '{node.name}' in lesson code"
            )
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.lower().startswith(
            BQ_AI_BANNED_FUNC_PREFIXES
        ):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited fake/simulated helper function '{node.name}' in lesson code"
            )

        # (c) has_api_key = True
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Constant) and node.value.value is True:
                for tgt in node.targets:
                    if (isinstance(tgt, ast.Name) and tgt.id.lower() == "has_api_key") or (
                        isinstance(tgt, ast.Attribute) and tgt.attr.lower() == "has_api_key"
                    ):
                        errors.append(
                            f"{source_ref}:{lineno}: Prohibited anti-fake pattern 'has_api_key = True'"
                        )
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.value, ast.Constant)
            and node.value.value is True
        ):
            tgt = node.target
            if (isinstance(tgt, ast.Name) and tgt.id.lower() == "has_api_key") or (
                isinstance(tgt, ast.Attribute) and tgt.attr.lower() == "has_api_key"
            ):
                errors.append(
                    f"{source_ref}:{lineno}: Prohibited anti-fake pattern 'has_api_key = True'"
                )

        # (d) Simulated fallback messages or payloads inside except handlers
        if isinstance(node, ast.ExceptHandler):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and _is_log_or_print_call(sub):
                    chunks: list[str] = []
                    for arg in sub.args:
                        chunks.extend(_extract_literal_strings(arg))
                    for kw in sub.keywords:
                        chunks.extend(_extract_literal_strings(kw.value))
                    if "simulat" in " ".join(chunks).lower():
                        sub_line = getattr(sub, "lineno", lineno)
                        errors.append(
                            f"{source_ref}:{sub_line}: Prohibited simulated fallback inside except handler"
                        )
                elif (
                    isinstance(
                        sub,
                        (ast.Return, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Yield, ast.YieldFrom),
                    )
                    and sub.value is not None
                ):
                    chunks = _extract_fallback_strings(sub.value)
                    if "simulat" in " ".join(chunks).lower():
                        sub_line = getattr(sub, "lineno", lineno)
                        errors.append(
                            f"{source_ref}:{sub_line}: Prohibited simulated fallback inside except handler"
                        )

    return list(dict.fromkeys(errors))


def check_bq_ai_studio_safety(wdir: Path) -> list[str]:
    """Enforce BigQuery AI Showcase Studio presence, loopback bind, zero /healthz, zero native dialogs, and safe DOM."""
    errors: list[str] = []
    studio_dir = wdir / "studio"
    if not studio_dir.is_dir():
        return [f"{studio_dir}: Missing required BigQuery AI Showcase Studio directory 'studio/'"]
    if not (studio_dir / "app.py").is_file():
        errors.append(f"{studio_dir / 'app.py'}: Missing required Studio FastAPI entrypoint 'studio/app.py'")
    studio_test = wdir / "tests" / "test_studio_app.py"
    if not studio_test.is_file():
        errors.append(f"{studio_test}: Missing required Studio test suite 'tests/test_studio_app.py'")

    scan_exts = {".py", ".html", ".htm", ".js", ".mjs", ".ts", ".jsx", ".tsx", ".css"}
    frontend_exts = {".html", ".htm", ".js", ".mjs", ".ts", ".jsx", ".tsx"}
    found_loopback_bind = False

    for fpath in sorted(studio_dir.rglob("*")):
        if not fpath.is_file() or fpath.suffix.lower() not in scan_exts or _is_excluded_workshop_path(fpath):
            continue
        try:
            text = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        ext = fpath.suffix.lower()
        clean_text = text if ext == ".py" else _strip_js_block_comments(
            _SPARK_HTML_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
        )
        for lineno, line in enumerate(clean_text.splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("//") or (ext == ".py" and stripped.startswith("#")):
                continue
            m_dlg = ADK_NATIVE_DIALOG_RE.search(line)
            if m_dlg is None and ext != ".py":
                m_dlg = ADK_WEB_SELF_DIALOG_RE.search(line)
            if m_dlg:
                errors.append(
                    f"{fpath}:{lineno}: Prohibited native browser dialog ({m_dlg.group(0)!r}); "
                    "use inline status banners, toasts, or <dialog>"
                )
            if BQ_AI_STUDIO_HEALTHZ_RE.search(line) or CLOUD_RUN_HEALTHZ_GUARD_RE.search(line):
                errors.append(
                    f"{fpath}:{lineno}: Prohibited '/healthz' route in studio/; use '/api/health' and '/health'"
                )
            if ext in frontend_exts:
                m_dom = BQ_AI_UNSAFE_DOM_RE.search(line)
                if m_dom:
                    errors.append(
                        f"{fpath}:{lineno}: Prohibited unsafe DOM sink ({m_dom.group(0)!r}); "
                        "use textContent, createElement, and replaceChildren"
                    )

        if ext == ".py":
            try:
                tree = ast.parse(text, filename=str(fpath))
            except SyntaxError as exc:
                errors.append(f"{fpath}: SyntaxError: {exc}")
                continue
            for stmt in tree.body:
                tgt_name: str | None = None
                val_node: ast.AST | None = None
                if (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                ):
                    tgt_name = stmt.targets[0].id
                    val_node = stmt.value
                elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                    tgt_name = stmt.target.id
                    val_node = stmt.value
                if tgt_name in {"STUDIO_HOST", "HOST", "BIND_HOST"} and val_node is not None:
                    h_norm, h_disp = _extract_bind_host_expr(val_node)
                    if h_norm is not None and not h_disp.endswith("..."):
                        if h_norm in ADK_SAFE_BIND_HOSTS:
                            if fpath.name == "app.py":
                                found_loopback_bind = True
                        else:
                            errors.append(
                                f"{fpath}:{getattr(stmt, 'lineno', 1)}: Prohibited bind host {tgt_name}={h_disp!r}; "
                                "bind '127.0.0.1' or 'localhost'"
                            )

            for node, bindings in _collect_calls_with_bindings(tree):
                lineno = getattr(node, "lineno", 1)
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                if "host" in kw_map:
                    h_norm, h_disp = _extract_bind_host_expr(kw_map["host"], bindings=bindings)
                    if h_norm is not None and not h_disp.endswith("..."):
                        if h_norm in ADK_SAFE_BIND_HOSTS:
                            if fpath.name == "app.py":
                                found_loopback_bind = True
                        else:
                            errors.append(
                                f"{fpath}:{lineno}: Prohibited web server bind host={h_disp!r}; "
                                "bind '127.0.0.1' or 'localhost'"
                            )
                if (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "add_argument"
                    and "default" in kw_map
                ):
                    arg_strs = [_extract_ast_str_prefix(a)[0] for a in node.args]
                    if "--host" in arg_strs:
                        d_norm, d_disp = _extract_bind_host_expr(kw_map["default"], bindings=bindings)
                        if (
                            d_norm is not None
                            and not d_disp.endswith("...")
                            and d_norm not in ADK_SAFE_BIND_HOSTS
                        ):
                            errors.append(
                                f"{fpath}:{lineno}: Prohibited '--host' default={d_disp!r}; "
                                "default to '127.0.0.1'"
                            )

    if (studio_dir / "app.py").is_file() and not found_loopback_bind:
        errors.append(
            f"{studio_dir / 'app.py'}: Must bind explicitly to loopback ('127.0.0.1' or 'localhost')"
        )
    return list(dict.fromkeys(errors))


def check_bq_ai_workshop_structure(
    wdir: Path,
    tracked_paths: Sequence[Path],
) -> tuple[list[str], int, int]:
    """Gate 4 structural, hub, lesson, math-intuition, 381-URL, anti-fake AST, and Studio checks."""
    errors: list[str] = []

    # 1. Reference Hubs (34 hub files + INSTRUCTOR_GUIDE.md = 35)
    for hub, expected in BQ_AI_HUB_MINIMUMS:
        hub_dir = wdir / hub
        if not hub_dir.is_dir():
            errors.append(f"{hub_dir}: Missing Reference Hub directory '{hub}/'")
            continue
        if not (hub_dir / "README.md").is_file():
            errors.append(f"{hub_dir / 'README.md'}: Missing index README.md in '{hub}/'")
        non_readme = [p for p in hub_dir.glob("*.md") if p.name != "README.md"]
        if len(non_readme) < expected:
            errors.append(
                f"{hub_dir}: Expected >={expected} non-README Markdown files in '{hub}/', found {len(non_readme)}"
            )
    ref_readme = wdir / "references" / "README.md"
    if not ref_readme.is_file():
        errors.append(f"{ref_readme}: Missing master documentation index 'references/README.md'")
    if not (wdir / "INSTRUCTOR_GUIDE.md").is_file():
        errors.append(f"{wdir / 'INSTRUCTOR_GUIDE.md'}: Missing INSTRUCTOR_GUIDE.md in {wdir.name}")

    # 2. Lesson directories (>= 36), README depth (>= 150 lines), and `## 🧠 Intuition First`
    lesson_dirs = sorted(
        d
        for mod_d in sorted(wdir.iterdir(), key=lambda p: p.name)
        if mod_d.is_dir() and SPARK_LESSON_MOD_RE.match(mod_d.name)
        for d in sorted(mod_d.iterdir(), key=lambda p: p.name)
        if d.is_dir() and SPARK_LESSON_DIR_RE.match(d.name)
    )
    if len(lesson_dirs) < 36:
        errors.append(f"{wdir}: Expected >=36 lesson directories in {wdir.name}, found {len(lesson_dirs)}")

    lesson_readmes: list[Path] = []
    for ldir in lesson_dirs:
        rm = ldir / "README.md"
        if not rm.is_file():
            errors.append(f"{ldir.relative_to(wdir)}/README.md: Lesson README depth violation (missing)")
            continue
        lesson_readmes.append(rm)
        txt = rm.read_text(encoding="utf-8")
        line_cnt = len(txt.splitlines())
        if line_cnt < 150:
            errors.append(
                f"{rm.relative_to(wdir)}: Lesson README depth violation ({line_cnt} < 150 lines)"
            )
        headings = [h.strip() for h, _ in _extract_h2_sections(txt)]
        if not any("🧠 Intuition First" in h or h.lower() == "intuition first" for h in headings):
            errors.append(f"{rm.relative_to(wdir)}: Missing required '## 🧠 Intuition First' section")

    # 3. Math-intuition guard on lesson READMEs
    errors.extend(
        _check_lesson_readmes_math_intuition(
            lesson_readmes,
            guard_label="BigQuery AI math intuition guard violation",
        )
    )

    # 4. 100% Manifest URL coverage (`data/bq_ai_docs_urls.json`) in BOTH references/README.md and workshop .md files
    manifest_path = wdir / "data" / "bq_ai_docs_urls.json"
    manifest_url_count = 0
    if not manifest_path.is_file():
        errors.append(f"{manifest_path}: Missing BigQuery AI documentation manifest 'data/bq_ai_docs_urls.json'")
    else:
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{manifest_path}: Invalid JSON in documentation manifest: {exc}")
            payload = {}
        raw_urls = payload.get("urls") if isinstance(payload, dict) else None
        if not isinstance(raw_urls, list) or not raw_urls or not all(isinstance(u, str) for u in raw_urls):
            errors.append(f"{manifest_path}: Manifest must contain a non-empty 'urls' list of strings")
        else:
            expected_urls = [u.rstrip(".,;:").rstrip("/") for u in raw_urls]
            manifest_url_count = len(expected_urls)

            def _extract_bq_urls(paths: Sequence[Path]) -> set[str]:
                found: set[str] = set()
                for p in paths:
                    if not p.is_file():
                        continue
                    try:
                        txt = p.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        continue
                    for m_url in BQ_AI_URL_RE.findall(txt):
                        found.add(m_url.rstrip(".,;:").rstrip("/"))
                return found

            ref_resolved = ref_readme.resolve()
            md_files = [
                p
                for p in tracked_paths
                if p.suffix == ".md"
                and not _is_excluded_workshop_path(p)
                and p.resolve() != ref_resolved
            ]
            ws_urls = _extract_bq_urls(md_files)
            ref_urls = _extract_bq_urls([ref_readme])

            missing_ws = [u for u in expected_urls if u not in ws_urls]
            if missing_ws:
                errors.append(
                    f"{manifest_path}: Missing {len(missing_ws)}/{manifest_url_count} BigQuery docs URL(s) "
                    f"across non-references workshop .md files: {missing_ws[:5]}"
                )
            missing_ref = [u for u in expected_urls if u not in ref_urls]
            if missing_ref:
                errors.append(
                    f"{ref_readme}: Missing {len(missing_ref)}/{manifest_url_count} BigQuery docs URL(s) "
                    f"in references/README.md: {missing_ref[:5]}"
                )

    # 5. Anti-fake AST lint across lesson demo.py, exercise.py, solution.py, and demo.ipynb code cells
    lesson_dir_set = {d.resolve() for d in lesson_dirs}
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        if p.resolve().parent not in lesson_dir_set:
            continue
        if p.name in {"demo.py", "exercise.py", "solution.py"}:
            errors.extend(check_bq_ai_lesson_ast(p.read_text(encoding="utf-8"), str(p)))
        elif p.name == "demo.ipynb":
            try:
                nb_obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            for idx, cell in enumerate(nb_obj.get("cells", [])):
                if isinstance(cell, dict) and cell.get("cell_type") == "code":
                    raw_src_val = cell.get("source", [])
                    raw_src = "".join(raw_src_val) if isinstance(raw_src_val, list) else str(raw_src_val)
                    py_src = check_notebooks.strip_ipython_magics(raw_src)
                    if py_src and py_src.strip():
                        errors.extend(check_bq_ai_lesson_ast(py_src, f"{p}#cell-{idx}"))

    # 6. Studio safety check
    errors.extend(check_bq_ai_studio_safety(wdir))

    return errors, len(lesson_dirs), manifest_url_count


def check_lakehouse_workshop_structure(
    wdir: Path,
    tracked_paths: Sequence[Path],
) -> tuple[list[str], int, int]:
    """Gate 4 structural, hub, lesson, math-intuition, 91-URL, excluded-product, AST, and Studio checks."""
    errors: list[str] = []

    # 1. Reference Hubs (34 files + references/README.md + INSTRUCTOR_GUIDE.md)
    for hub, expected in LAKEHOUSE_HUB_MINIMUMS:
        hub_dir = wdir / hub
        if not hub_dir.is_dir():
            errors.append(f"{hub_dir}: Missing Reference Hub directory '{hub}/'")
            continue
        if not (hub_dir / "README.md").is_file():
            errors.append(f"{hub_dir / 'README.md'}: Missing index README.md in '{hub}/'")
        non_readme = [p for p in hub_dir.glob("*.md") if p.name != "README.md"]
        if len(non_readme) < expected:
            errors.append(
                f"{hub_dir}: Expected >={expected} non-README Markdown files in '{hub}/', found {len(non_readme)}"
            )
    ref_readme = wdir / "references" / "README.md"
    if not ref_readme.is_file():
        errors.append(f"{ref_readme}: Missing master documentation index 'references/README.md'")
    if not (wdir / "INSTRUCTOR_GUIDE.md").is_file():
        errors.append(f"{wdir / 'INSTRUCTOR_GUIDE.md'}: Missing INSTRUCTOR_GUIDE.md in {wdir.name}")

    # 2. Lesson directories (>= 40), README depth (>= 150 lines), and `## 🧠 Intuition First`
    lesson_dirs = sorted(
        d
        for mod_d in sorted(wdir.iterdir(), key=lambda p: p.name)
        if mod_d.is_dir() and SPARK_LESSON_MOD_RE.match(mod_d.name)
        for d in sorted(mod_d.iterdir(), key=lambda p: p.name)
        if d.is_dir() and SPARK_LESSON_DIR_RE.match(d.name)
    )
    if len(lesson_dirs) < 40:
        errors.append(f"{wdir}: Expected >=40 lesson directories in {wdir.name}, found {len(lesson_dirs)}")

    lesson_readmes: list[Path] = []
    for ldir in lesson_dirs:
        rm = ldir / "README.md"
        if not rm.is_file():
            errors.append(f"{ldir.relative_to(wdir)}/README.md: Lesson README depth violation (missing)")
            continue
        lesson_readmes.append(rm)
        txt = rm.read_text(encoding="utf-8")
        line_cnt = len(txt.splitlines())
        if line_cnt < 150:
            errors.append(
                f"{rm.relative_to(wdir)}: Lesson README depth violation ({line_cnt} < 150 lines)"
            )
        headings = [h.strip() for h, _ in _extract_h2_sections(txt)]
        if not any("🧠 Intuition First" in h or h.lower() == "intuition first" for h in headings):
            errors.append(f"{rm.relative_to(wdir)}: Missing required '## 🧠 Intuition First' section")

    # 3. Math-intuition guard on lesson READMEs
    errors.extend(
        _check_lesson_readmes_math_intuition(
            lesson_readmes,
            guard_label="Lakehouse math intuition guard violation",
        )
    )

    # 4. 100% Manifest URL coverage (`data/lakehouse_docs_urls.json`) in BOTH references/README.md and non-references .md
    manifest_path = wdir / "data" / "lakehouse_docs_urls.json"
    manifest_url_count = 0
    if not manifest_path.is_file():
        errors.append(f"{manifest_path}: Missing Lakehouse documentation manifest 'data/lakehouse_docs_urls.json'")
    else:
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{manifest_path}: Invalid JSON in documentation manifest: {exc}")
            payload = {}
        raw_urls = payload.get("urls") if isinstance(payload, dict) else None
        if not isinstance(raw_urls, list) or not raw_urls or not all(isinstance(u, str) for u in raw_urls):
            errors.append(f"{manifest_path}: Manifest must contain a non-empty 'urls' list of strings")
        else:
            expected_urls = [u.rstrip(".,;:").rstrip("/") for u in raw_urls]
            manifest_url_count = len(expected_urls)

            def _extract_lakehouse_urls(paths: Sequence[Path]) -> set[str]:
                found: set[str] = set()
                for p in paths:
                    if not p.is_file():
                        continue
                    try:
                        txt = p.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        continue
                    for m_url in LAKEHOUSE_URL_RE.findall(txt):
                        found.add(m_url.rstrip(".,;:").rstrip("/"))
                return found

            ref_resolved = ref_readme.resolve()
            md_files = [
                p
                for p in tracked_paths
                if p.suffix == ".md"
                and not _is_excluded_workshop_path(p)
                and p.resolve() != ref_resolved
            ]
            ws_urls = _extract_lakehouse_urls(md_files)
            ref_urls = _extract_lakehouse_urls([ref_readme])

            missing_ws = [u for u in expected_urls if u not in ws_urls]
            if missing_ws:
                errors.append(
                    f"{manifest_path}: Missing {len(missing_ws)}/{manifest_url_count} Lakehouse docs URL(s) "
                    f"across non-references workshop .md files: {missing_ws[:5]}"
                )
            missing_ref = [u for u in expected_urls if u not in ref_urls]
            if missing_ref:
                errors.append(
                    f"{ref_readme}: Missing {len(missing_ref)}/{manifest_url_count} Lakehouse docs URL(s) "
                    f"in references/README.md: {missing_ref[:5]}"
                )

    # 5. Excluded-product guard across tracked UTF-8 files
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(txt.splitlines(), 1):
            m_excl = LAKEHOUSE_EXCLUDED_PRODUCT_RE.search(line)
            if m_excl:
                errors.append(
                    f"{p}:{lineno}: Lakehouse excluded-product violation ({m_excl.group(0)!r})"
                )

    # 6. Anti-fake AST lint across lesson files + cloud-native Spark AST lint (zero local[*])
    lesson_dir_set = {d.resolve() for d in lesson_dirs}
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        rel_posix = p.as_posix()
        is_lesson_file = p.resolve().parent in lesson_dir_set
        if p.suffix == ".py":
            try:
                py_text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if is_lesson_file and p.name in {"demo.py", "exercise.py", "solution.py"}:
                errors.extend(check_bq_ai_lesson_ast(py_text, str(p), lab_package="lakehouse_lab"))
            if "/tests/" not in rel_posix:
                errors.extend(check_spark_cloud_native_ast(py_text, str(p)))
        elif p.suffix == ".ipynb":
            try:
                nb_obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            for idx, cell in enumerate(nb_obj.get("cells", [])):
                if isinstance(cell, dict) and cell.get("cell_type") == "code":
                    raw_src_val = cell.get("source", [])
                    raw_src = "".join(raw_src_val) if isinstance(raw_src_val, list) else str(raw_src_val)
                    py_src = check_notebooks.strip_ipython_magics(raw_src)
                    if py_src and py_src.strip():
                        cell_ref = f"{p}#cell-{idx}"
                        if is_lesson_file and p.name == "demo.ipynb":
                            errors.extend(check_bq_ai_lesson_ast(py_src, cell_ref, lab_package="lakehouse_lab"))
                        errors.extend(check_spark_cloud_native_ast(py_src, cell_ref))

    # 7. Studio safety check (reused verbatim from BigQuery AI Showcase Studio)
    errors.extend(check_bq_ai_studio_safety(wdir))

    return errors, len(lesson_dirs), manifest_url_count


def check_kc_ai_workshop_structure(
    wdir: Path,
    tracked_paths: Sequence[Path],
) -> tuple[list[str], int, int]:
    """Gate 4 checks for `knowledge-catalog-conversational-ai`: hubs, lessons, math, manifest, AST, Studio."""
    errors: list[str] = []

    if (wdir / "kc_ai_lab" / "offline.py").exists():
        errors.append(f"{wdir / 'kc_ai_lab' / 'offline.py'}: Prohibited fake helper offline.py")

    # 1. Reference Hubs (9 lectures, 10 ADRs, 7 cheatsheets, 3 slides + references/README.md + INSTRUCTOR_GUIDE.md)
    for hub, expected in KC_AI_HUB_MINIMUMS:
        hub_dir = wdir / hub
        if not hub_dir.is_dir():
            errors.append(f"{hub_dir}: Missing Reference Hub directory '{hub}/'")
            continue
        if not (hub_dir / "README.md").is_file():
            errors.append(f"{hub_dir / 'README.md'}: Missing index README.md in '{hub}/'")
        non_readme = [p for p in hub_dir.glob("*.md") if p.name != "README.md"]
        if len(non_readme) < expected:
            errors.append(
                f"{hub_dir}: Expected >={expected} non-README Markdown files in '{hub}/', found {len(non_readme)}"
            )
    ref_readme = wdir / "references" / "README.md"
    if not ref_readme.is_file():
        errors.append(f"{ref_readme}: Missing master documentation index 'references/README.md'")
    if not (wdir / "INSTRUCTOR_GUIDE.md").is_file():
        errors.append(f"{wdir / 'INSTRUCTOR_GUIDE.md'}: Missing INSTRUCTOR_GUIDE.md in {wdir.name}")

    # 2. Lesson directories (>= 34), README depth (>= 150 lines), `## 🧠 Intuition First`, >=1 KC doc link
    lesson_dirs = sorted(
        d
        for mod_d in sorted(wdir.iterdir(), key=lambda p: p.name)
        if mod_d.is_dir() and SPARK_LESSON_MOD_RE.match(mod_d.name)
        for d in sorted(mod_d.iterdir(), key=lambda p: p.name)
        if d.is_dir() and SPARK_LESSON_DIR_RE.match(d.name)
    )
    if len(lesson_dirs) < 34:
        errors.append(f"{wdir}: Expected >=34 lesson directories in {wdir.name}, found {len(lesson_dirs)}")

    lesson_readmes: list[Path] = []
    for ldir in lesson_dirs:
        rm = ldir / "README.md"
        if not rm.is_file():
            errors.append(f"{ldir.relative_to(wdir)}/README.md: Lesson README depth violation (missing)")
            continue
        lesson_readmes.append(rm)
        txt = rm.read_text(encoding="utf-8")
        line_cnt = len(txt.splitlines())
        if line_cnt < 150:
            errors.append(
                f"{rm.relative_to(wdir)}: Lesson README depth violation ({line_cnt} < 150 lines)"
            )
        headings = [h.strip() for h, _ in _extract_h2_sections(txt)]
        if not any("🧠 Intuition First" in h or h.lower() == "intuition first" for h in headings):
            errors.append(f"{rm.relative_to(wdir)}: Missing required '## 🧠 Intuition First' section")
        if KC_AI_URL_RE.search(txt) is None:
            errors.append(f"{rm.relative_to(wdir)}: Missing official Knowledge Catalog documentation link")

    # 3. Math-intuition guard on lesson READMEs
    errors.extend(
        _check_lesson_readmes_math_intuition(
            lesson_readmes,
            guard_label="Knowledge Catalog AI math intuition guard violation",
        )
    )

    # 4. 100% Manifest URL coverage (`data/kc_ai_docs_urls.json`) in references/README.md
    manifest_path = wdir / "data" / "kc_ai_docs_urls.json"
    manifest_url_count = 0
    if not manifest_path.is_file():
        errors.append(f"{manifest_path}: Missing tracked manifest 'data/kc_ai_docs_urls.json'")
    else:
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{manifest_path}: Invalid JSON in documentation manifest: {exc}")
            payload = {}
        raw_urls = payload.get("urls") if isinstance(payload, dict) else None
        if not isinstance(raw_urls, list) or not raw_urls or not all(isinstance(u, str) for u in raw_urls):
            errors.append(f"{manifest_path}: Manifest must contain a non-empty 'urls' list of strings")
        else:
            expected_urls = [u.rstrip(".,;:").rstrip("/") for u in raw_urls]
            manifest_url_count = len(expected_urls)
            ref_txt = ref_readme.read_text(encoding="utf-8") if ref_readme.is_file() else ""
            ref_urls = {u.rstrip(".,;:").rstrip("/") for u in KC_AI_URL_RE.findall(ref_txt)}
            missing_ref = [u for u in expected_urls if u not in ref_urls]
            if missing_ref:
                errors.append(
                    f"{ref_readme}: Missing {len(missing_ref)}/{manifest_url_count} Knowledge Catalog "
                    f"docs URL(s) in references/README.md: {missing_ref[:5]}"
                )

    # 5. Anti-fake AST lint across lesson scripts, notebooks, and adk_agents/
    lesson_dir_set = {d.resolve() for d in lesson_dirs}
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        is_lesson_file = p.resolve().parent in lesson_dir_set
        is_adk_agent_file = "adk_agents" in p.relative_to(wdir).parts
        if p.suffix == ".py" and (
            (is_lesson_file and p.name in {"demo.py", "exercise.py", "solution.py"})
            or is_adk_agent_file
        ):
            try:
                py_text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            errors.extend(check_bq_ai_lesson_ast(py_text, str(p), lab_package="kc_ai_lab"))
        elif p.suffix == ".ipynb" and is_lesson_file and p.name == "demo.ipynb":
            try:
                nb_obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            for idx, cell in enumerate(nb_obj.get("cells", [])):
                if isinstance(cell, dict) and cell.get("cell_type") == "code":
                    raw_src_val = cell.get("source", [])
                    raw_src = "".join(raw_src_val) if isinstance(raw_src_val, list) else str(raw_src_val)
                    py_src = check_notebooks.strip_ipython_magics(raw_src)
                    if py_src and py_src.strip():
                        errors.extend(
                            check_bq_ai_lesson_ast(py_src, f"{p}#cell-{idx}", lab_package="kc_ai_lab")
                        )

    # 6. Studio safety check (loopback bind, zero /healthz, zero unsafe DOM, zero native dialogs)
    errors.extend(check_bq_ai_studio_safety(wdir))

    return errors, len(lesson_dirs), manifest_url_count


def _scan_okf_shell_command_text(
    cmd_text: str,
    source_ref: str,
    lineno: int,
    *,
    context_label: str,
) -> list[str]:
    """Check a shell command line or `sh -c` payload for unpinned npx, curl|sh, or Node/kcmd binaries."""
    errors: list[str] = []
    if OKF_UNPINNED_NPX_RE.search(cmd_text):
        errors.append(
            f"{source_ref}:{lineno}: Prohibited unpinned 'npx' invocation in {context_label}"
        )
    if OKF_CURL_PIPE_SH_RE.search(cmd_text):
        errors.append(
            f"{source_ref}:{lineno}: Prohibited remote script piped directly into shell in {context_label}"
        )
    if OKF_SHELL_NODE_CLI_RE.search(cmd_text):
        errors.append(
            f"{source_ref}:{lineno}: Prohibited auto-executed Node/kcmd CLI command in {context_label}"
        )
    return errors


def _extract_hcl_variable_block(tf_text: str, var_name: str) -> str | None:
    """Return the brace-balanced body of `variable "<var_name>" { ... }`, or None if absent."""
    match = re.search(rf"""(?m)^\s*variable\s+["']{re.escape(var_name)}["']\s*\{{""", tf_text)
    if match is None:
        return None
    brace_start = match.end() - 1
    depth = 0
    in_str = False
    escaped = False
    for idx in range(brace_start, len(tf_text)):
        ch = tf_text[idx]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return tf_text[brace_start + 1 : idx]
    return None


def _check_okf_executable_cli_safety(
    raw_source: str,
    source_ref: str,
    *,
    is_shell: bool = False,
    py_source: str | None = None,
) -> list[str]:
    """Scan non-test executable code (`.py`, `.sh`, `.ipynb` code cells) for unpinned npx, curl|sh, or Node subprocesses."""
    errors: list[str] = []
    is_ipynb_cell = py_source is not None
    in_shell_cell_magic = False

    for lineno, line in enumerate(raw_source.splitlines(), 1):
        stripped = line.lstrip()
        if lineno == 1 and is_ipynb_cell and re.match(r"^%%(?:bash|sh|script\s+(?:bash|sh))\b", stripped):
            in_shell_cell_magic = True
            continue
        if stripped.startswith("#"):
            continue
        if is_shell or in_shell_cell_magic:
            errors.extend(
                _scan_okf_shell_command_text(
                    stripped,
                    source_ref,
                    lineno,
                    context_label="shell script" if is_shell else "notebook shell cell",
                )
            )
            continue
        if is_ipynb_cell and stripped.startswith("!"):
            shell_cmd = stripped.lstrip("!").lstrip()
            errors.extend(
                _scan_okf_shell_command_text(
                    shell_cmd,
                    source_ref,
                    lineno,
                    context_label="notebook '!' shell escape",
                )
            )
            continue
        if OKF_UNPINNED_NPX_RE.search(line):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited unpinned 'npx' invocation in executable code"
            )
        if OKF_CURL_PIPE_SH_RE.search(line):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited remote script piped directly into shell"
            )

    if is_shell or in_shell_cell_magic:
        return list(dict.fromkeys(errors))

    code_src = raw_source if py_source is None else py_source
    if not code_src.strip():
        return list(dict.fromkeys(errors))
    try:
        tree = ast.parse(code_src, filename=source_ref)
    except SyntaxError:
        return list(dict.fromkeys(errors))

    subproc_mods = {"subprocess"}
    os_mods = {"os"}
    subproc_direct: set[str] = set()
    os_direct: set[str] = set()
    subproc_fns = {"run", "Popen", "call", "check_call", "check_output"}
    os_fns = {"system", "popen"}
    async_fns = {"create_subprocess_exec", "create_subprocess_shell"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name
                if alias.name == "subprocess":
                    subproc_mods.add(bound)
                elif alias.name == "os":
                    os_mods.add(bound)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for alias in node.names:
                bound = alias.asname or alias.name
                if mod == "subprocess" and alias.name in subproc_fns:
                    subproc_direct.add(bound)
                elif mod == "os" and alias.name in os_fns:
                    os_direct.add(bound)
                elif mod == "asyncio" and alias.name in async_fns:
                    subproc_direct.add(bound)

    def _extract_cmd_info(expr: ast.AST | None) -> tuple[str | None, list[str]]:
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            raw_cmd = expr.value.strip()
            return raw_cmd, raw_cmd.split()
        if isinstance(expr, (ast.List, ast.Tuple)) and expr.elts:
            toks: list[str] = []
            for elt in expr.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    toks.append(elt.value.strip())
            return None, toks
        return None, []

    def _unwrap_env_index(toks: list[str], start: int = 0) -> int:
        idx = start
        while idx < len(toks):
            base = os.path.basename(toks[idx]).lower()
            if base == "env":
                idx += 1
                while idx < len(toks) and (
                    toks[idx].startswith("-") or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[idx])
                ):
                    idx += 1
                continue
            break
        return idx

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        is_exec_call = False
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            if (node.func.value.id in subproc_mods and node.func.attr in subproc_fns) or (
                node.func.value.id in os_mods and node.func.attr in os_fns
            ) or node.func.attr in async_fns:
                is_exec_call = True
        elif isinstance(node.func, ast.Name) and node.func.id in (subproc_direct | os_direct):
            is_exec_call = True
        if not is_exec_call:
            continue

        cmd_expr: ast.AST | None = node.args[0] if node.args else None
        if cmd_expr is None:
            for kw in node.keywords:
                if kw.arg == "args":
                    cmd_expr = kw.value
                    break
        raw_cmd_str, tokens = _extract_cmd_info(cmd_expr)
        lineno = getattr(node, "lineno", 1)
        if raw_cmd_str is not None:
            errors.extend(
                _scan_okf_shell_command_text(
                    raw_cmd_str,
                    source_ref,
                    lineno,
                    context_label="subprocess command string",
                )
            )
            continue
        if not tokens:
            continue

        head_idx = _unwrap_env_index(tokens, 0)
        head = os.path.basename(tokens[head_idx]).lower() if head_idx < len(tokens) else ""
        if head in OKF_NODE_CLI_BINS or any(
            os.path.basename(t).lower() in OKF_NODE_CLI_BINS
            for idx, t in enumerate(tokens)
            if idx == 0
            or tokens[idx - 1] in {"&&", "||", ";", "|"}
            or os.path.basename(tokens[idx - 1]).lower() == "env"
        ):
            errors.append(
                f"{source_ref}:{lineno}: Prohibited auto-executed Node/kcmd subprocess call ({tokens[head_idx if head_idx < len(tokens) else 0]!r})"
            )
        if head in OKF_SHELL_BINS:
            for idx in range(head_idx + 1, len(tokens) - 1):
                flag = tokens[idx]
                if flag == "-c" or (flag.startswith("-") and not flag.startswith("--") and "c" in flag[1:]):
                    errors.extend(
                        _scan_okf_shell_command_text(
                            tokens[idx + 1],
                            source_ref,
                            lineno,
                            context_label=f"'{head} {flag}' subprocess payload",
                        )
                    )
                    break

    return list(dict.fromkeys(errors))


def check_open_knowledge_format_workshop(
    wdir: Path,
    tracked_paths: Sequence[Path],
) -> tuple[list[str], int, int]:
    """Gate 4 checks for `open-knowledge-format`: server-free boundaries, hubs, lessons, manifests, AST, IaC, E2E digest."""
    errors: list[str] = []

    # 1. Workshop-local .gitignore must exist and cover local run artifacts
    local_gitignore = wdir / ".gitignore"
    if not local_gitignore.is_file():
        errors.append(f"{local_gitignore}: Missing workshop-local '.gitignore'")
    else:
        gi_text = local_gitignore.read_text(encoding="utf-8")
        for required_pattern in (".okf_lab_state.json", "receipts/", "*.receipt.json", "viz.html", ".staging/"):
            if required_pattern not in gi_text:
                errors.append(
                    f"{local_gitignore}: Missing required local-artifact ignore pattern {required_pattern!r}"
                )

    # 2. Server-free & zero-fake runtime package invariants
    for forbidden_rel in (
        Path("okf_lab") / "offline.py",
        Path("okf_lab") / "fakes.py",
        Path("mcp_server"),
        Path("studio"),
    ):
        forbidden_path = wdir / forbidden_rel
        if forbidden_path.exists():
            errors.append(f"{forbidden_path}: Prohibited server/fake artifact '{forbidden_rel.as_posix()}'")

    pyproject_path = wdir / "pyproject.toml"
    if not pyproject_path.is_file():
        errors.append(f"{pyproject_path}: Missing pyproject.toml in {wdir.name}")
    else:
        pyproj_txt = pyproject_path.read_text(encoding="utf-8")
        for banned_dep in ("fastapi", "uvicorn", "fastmcp"):
            if re.search(rf"""["']{banned_dep}\b""", pyproj_txt, re.IGNORECASE):
                errors.append(
                    f"{pyproject_path}: Prohibited local-server dependency {banned_dep!r} in server-free workshop"
                )

    # 3. Reference Hubs (7 lectures, 8 architectures, 6 cheatsheets, 3 slides + references/README.md + INSTRUCTOR_GUIDE.md)
    for hub, expected in OKF_HUB_MINIMUMS:
        hub_dir = wdir / hub
        if not hub_dir.is_dir():
            errors.append(f"{hub_dir}: Missing Reference Hub directory '{hub}/'")
            continue
        if not (hub_dir / "README.md").is_file():
            errors.append(f"{hub_dir / 'README.md'}: Missing index README.md in '{hub}/'")
        non_readme = [p for p in hub_dir.glob("*.md") if p.name != "README.md"]
        if len(non_readme) < expected:
            errors.append(
                f"{hub_dir}: Expected >={expected} non-README Markdown files in '{hub}/', found {len(non_readme)}"
            )
    ref_readme = wdir / "references" / "README.md"
    if not ref_readme.is_file():
        errors.append(f"{ref_readme}: Missing master documentation index 'references/README.md'")
    if not (wdir / "INSTRUCTOR_GUIDE.md").is_file():
        errors.append(f"{wdir / 'INSTRUCTOR_GUIDE.md'}: Missing INSTRUCTOR_GUIDE.md in {wdir.name}")

    # 4. Lesson directories (>= 28), README depth (>= 150 lines), `## 🧠 Intuition First`, >=1 official OKF/KC link
    lesson_dirs = sorted(
        d
        for mod_d in sorted(wdir.iterdir(), key=lambda p: p.name)
        if mod_d.is_dir() and SPARK_LESSON_MOD_RE.match(mod_d.name)
        for d in sorted(mod_d.iterdir(), key=lambda p: p.name)
        if d.is_dir() and SPARK_LESSON_DIR_RE.match(d.name)
    )
    if len(lesson_dirs) < 28:
        errors.append(f"{wdir}: Expected >=28 lesson directories in {wdir.name}, found {len(lesson_dirs)}")

    lesson_readmes: list[Path] = []
    for ldir in lesson_dirs:
        rm = ldir / "README.md"
        if not rm.is_file():
            errors.append(f"{ldir.relative_to(wdir)}/README.md: Lesson README depth violation (missing)")
            continue
        lesson_readmes.append(rm)
        txt = rm.read_text(encoding="utf-8")
        line_cnt = len(txt.splitlines())
        if line_cnt < 150:
            errors.append(
                f"{rm.relative_to(wdir)}: Lesson README depth violation ({line_cnt} < 150 lines)"
            )
        headings = [h.strip() for h, _ in _extract_h2_sections(txt)]
        if not any("🧠 Intuition First" in h or h.lower() == "intuition first" for h in headings):
            errors.append(f"{rm.relative_to(wdir)}: Missing required '## 🧠 Intuition First' section")
        if OKF_DOC_URL_RE.search(txt) is None and OKF_KC_DOC_URL_RE.search(txt) is None:
            errors.append(
                f"{rm.relative_to(wdir)}: Missing official OKF or Knowledge Catalog documentation link"
            )

    # 5. Math-intuition guard on lesson READMEs
    errors.extend(
        _check_lesson_readmes_math_intuition(
            lesson_readmes,
            guard_label="OKF math intuition guard violation",
        )
    )

    # 6. 100% Manifest URL coverage for BOTH data/okf_docs_urls.json (130) & data/kc_okf_docs_urls.json (77)
    ref_txt = ref_readme.read_text(encoding="utf-8") if ref_readme.is_file() else ""
    ref_okf_urls = {u.rstrip(".,;:").rstrip("/") for u in OKF_DOC_URL_RE.findall(ref_txt)}
    ref_kc_urls = {u.rstrip(".,;:").rstrip("/") for u in OKF_KC_DOC_URL_RE.findall(ref_txt)}
    manifest_url_count = 0

    for manifest_name, label, found_ref_urls in (
        ("okf_docs_urls.json", "OKF docs", ref_okf_urls),
        ("kc_okf_docs_urls.json", "Knowledge Catalog OKF docs", ref_kc_urls),
    ):
        manifest_path = wdir / "data" / manifest_name
        if not manifest_path.is_file():
            errors.append(f"{manifest_path}: Missing tracked manifest 'data/{manifest_name}'")
            continue
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{manifest_path}: Invalid JSON in documentation manifest: {exc}")
            continue
        raw_urls = payload.get("urls") if isinstance(payload, dict) else None
        if not isinstance(raw_urls, list) or not raw_urls or not all(isinstance(u, str) for u in raw_urls):
            errors.append(f"{manifest_path}: Manifest must contain a non-empty 'urls' list of strings")
            continue
        expected_urls = [u.rstrip(".,;:").rstrip("/") for u in raw_urls]
        manifest_url_count += len(expected_urls)
        missing_ref = [u for u in expected_urls if u not in found_ref_urls]
        if missing_ref:
            errors.append(
                f"{ref_readme}: Missing {len(missing_ref)}/{len(expected_urls)} {label} URL(s) "
                f"in references/README.md: {missing_ref[:5]}"
            )

    # 7. Anti-fake AST lint (lessons & adk_agents/) + scoped executable CLI safety (non-test .py/.sh/.ipynb)
    lesson_dir_set = {d.resolve() for d in lesson_dirs}
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        try:
            rel_parts = p.relative_to(wdir).parts
        except ValueError:
            rel_parts = p.parts
        if "tests" in rel_parts:
            continue

        is_lesson_file = p.resolve().parent in lesson_dir_set
        is_adk_agent_file = "adk_agents" in rel_parts
        if p.suffix == ".py":
            try:
                py_text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if (is_lesson_file and p.name in {"demo.py", "exercise.py", "solution.py"}) or is_adk_agent_file:
                errors.extend(check_bq_ai_lesson_ast(py_text, str(p), lab_package="okf_lab"))
            errors.extend(_check_okf_executable_cli_safety(py_text, str(p), is_shell=False))
        elif p.suffix == ".sh":
            try:
                sh_text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            errors.extend(_check_okf_executable_cli_safety(sh_text, str(p), is_shell=True))
        elif p.suffix == ".ipynb":
            try:
                nb_obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            for idx, cell in enumerate(nb_obj.get("cells", [])):
                if isinstance(cell, dict) and cell.get("cell_type") == "code":
                    raw_src_val = cell.get("source", [])
                    raw_src = "".join(raw_src_val) if isinstance(raw_src_val, list) else str(raw_src_val)
                    py_src = check_notebooks.strip_ipython_magics(raw_src)
                    cell_ref = f"{p}#cell-{idx}"
                    if is_lesson_file and p.name == "demo.ipynb" and py_src and py_src.strip():
                        errors.extend(check_bq_ai_lesson_ast(py_src, cell_ref, lab_package="okf_lab"))
                    errors.extend(
                        _check_okf_executable_cli_safety(
                            raw_src,
                            cell_ref,
                            is_shell=False,
                            py_source=py_src,
                        )
                    )

    # 8. Static Terraform invariants in infra/*.tf (dynamically assembled banned IAM tokens)
    infra_dir = wdir / "infra"
    tf_files = sorted(infra_dir.glob("*.tf")) if infra_dir.is_dir() else []
    if not tf_files:
        errors.append(f"{infra_dir}: Missing Terraform configuration files ('infra/*.tf')")
    else:
        combined_tf = "\n".join(p.read_text(encoding="utf-8") for p in tf_files)
        if "10.44.0.0/24" not in combined_tf:
            errors.append(
                f"{infra_dir}: Missing required disjoint subnet CIDR '10.44.0.0/24' in infra/*.tf"
            )
        variables_tf = infra_dir / "variables.tf"
        if not variables_tf.is_file():
            errors.append(f"{variables_tf}: Missing required Terraform variables file 'infra/variables.tf'")
        else:
            vars_tf_text = variables_tf.read_text(encoding="utf-8")
            for default_false_var in (
                "force_destroy_bucket",
                "enable_vpc_flow_logs",
                "enable_budget_alert",
            ):
                var_body = _extract_hcl_variable_block(vars_tf_text, default_false_var)
                if var_body is None:
                    errors.append(
                        f"{variables_tf}: Missing required variable block {default_false_var!r}"
                    )
                elif re.search(r"(?m)^\s*default\s*=\s*false\b", var_body) is None:
                    errors.append(
                        f"{variables_tf}: Variable {default_false_var!r} must explicitly set 'default = false'"
                    )
        banned_tf_tokens: tuple[str, ...] = (
            "google_service_account_key",
            "roles/" + "owner",
            "roles/" + "editor",
            "roles/compute." + "networkAdmin",
            "roles/dataplex." + "entryGroupOwner",
            "roles/dataplex." + "entryOwner",
            "all" + "Users",
            "all" + "AuthenticatedUsers",
        )
        for tf_path in tf_files:
            tf_text = tf_path.read_text(encoding="utf-8")
            for tok in banned_tf_tokens:
                if re.search(rf"(?<![A-Za-z0-9._/-]){re.escape(tok)}(?![A-Za-z0-9._/-])", tf_text):
                    errors.append(
                        f"{tf_path}: Prohibited Terraform resource or IAM binding ({tok!r})"
                    )

    # 9. Immutable E2E manifest digest verification (tests/e2e/MANIFEST.sha256 -> tests/e2e/test_okf_e2e.py)
    manifest_sha = wdir / "tests" / "e2e" / "MANIFEST.sha256"
    e2e_file = wdir / "tests" / "e2e" / "test_okf_e2e.py"
    if not manifest_sha.is_file():
        errors.append(f"{manifest_sha}: Missing immutable E2E digest manifest 'tests/e2e/MANIFEST.sha256'")
    elif not e2e_file.is_file():
        errors.append(f"{e2e_file}: Missing immutable E2E test file 'tests/e2e/test_okf_e2e.py'")
    else:
        manifest_lines = [
            ln.strip()
            for ln in manifest_sha.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")
        ]
        if not manifest_lines:
            errors.append(f"{manifest_sha}: Immutable E2E digest manifest is empty")
        else:
            verified_e2e_target = False
            e2e_resolved = e2e_file.resolve()
            for ln in manifest_lines:
                parts = ln.split(None, 1)
                if len(parts) != 2:
                    errors.append(f"{manifest_sha}: Malformed sha256sum line: {ln!r}")
                    continue
                expected_hex, rel_target_str = parts[0].lower(), parts[1].lstrip("*").strip()
                candidate = wdir.parent.parent / rel_target_str
                if not candidate.is_file():
                    candidate = wdir / rel_target_str
                if not candidate.is_file():
                    errors.append(f"{manifest_sha}: Digest target does not exist: {rel_target_str!r}")
                    continue
                actual_hex = hashlib.sha256(candidate.read_bytes()).hexdigest().lower()
                if actual_hex != expected_hex:
                    errors.append(
                        f"{manifest_sha}: SHA-256 mismatch for {rel_target_str!r} "
                        f"(expected {expected_hex[:12]}..., got {actual_hex[:12]}...)"
                    )
                if candidate.resolve() == e2e_resolved:
                    verified_e2e_target = True
            if not verified_e2e_target:
                errors.append(
                    f"{manifest_sha}: Manifest must cover 'tests/e2e/test_okf_e2e.py'"
                )

    return errors, len(lesson_dirs), manifest_url_count



def verify_single_workshop(
    workshop: str,
    skip_scripts: bool = False,
    strict_docs: bool = False,
    workers: int = 8,
    live_gcp: bool = False,
    force_adk_gold_standard: bool = False,
) -> bool:
    wname = workshop.removeprefix("workshops/").strip("/")
    wdir = REPO_ROOT / "workshops" / wname
    if not wdir.exists():
        print(f"[FAIL] Workshop directory does not exist: {wdir}", file=sys.stderr)
        return False

    print("=" * 88)
    print(f"VERIFYING WORKSHOP: {wname}")
    print("=" * 88)

    tracked = subprocess.check_output(  # noqa: S603, RUF100
        [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", f"workshops/{wname}"],
        cwd=REPO_ROOT,
        text=True,
    ).splitlines()
    tracked_paths = [
        REPO_ROOT / f
        for f in tracked
        if (REPO_ROOT / f).exists() and not _is_excluded_workshop_path(Path(f))
    ]

    is_adk_gold = is_adk_gold_standard(wname, force=force_adk_gold_standard)

    # 1. Retired model & static governance guards (Personal Copyright, Internal .goog, Project Hygiene, Prose URL Tally)
    strict_display_names = is_adk_gold or wname in {
        "bigquery-ai-ml-bigframes",
        "gcp-lakehouse-architecture",
        "knowledge-catalog-conversational-ai",
        "open-knowledge-format",
    }
    retired = check_retired_models.load_retired_models(include_display_names=strict_display_names)
    retired_hits = 0
    for p in tracked_paths:
        if check_retired_models.is_candidate_file(p):
            for lineno, model_id, line in check_retired_models.scan_file(
                p, retired, case_insensitive=strict_display_names
            ):
                print(f"  [FAIL] Retired model {model_id} in {p}:{lineno}: {line}", file=sys.stderr)
                retired_hits += 1
    if retired_hits:
        return False

    guard_targets = list(tracked_paths)
    workshops_index_md = REPO_ROOT / "workshops" / "README.md"
    if workshops_index_md.is_file():
        guard_targets.append(workshops_index_md)
    strict_runtime = (not wname.startswith("google-adk-")) or is_adk_gold
    guard_errors = check_workshop_static_guards(
        guard_targets,
        strict_runtime_hygiene=strict_runtime,
    )
    if guard_errors:
        for e in guard_errors[:20]:
            print(f"  [FAIL] {e}", file=sys.stderr)
        return False
    ignored_data_errors = check_workshop_ignored_data_fixtures(wdir, REPO_ROOT)
    if ignored_data_errors:
        for e in ignored_data_errors[:20]:
            print(f"  [FAIL] {e}", file=sys.stderr)
        return False
    print(
        f"[PASS] 1. Zero retired Gemini/embedding model IDs, Google LLC copyright headers, "
        f"internal .goog markers, prose URL tallies, credential leaks, or root-ignored data/ fixtures "
        f"across {len(tracked_paths)} tracked files."
    )

    # 2. Notebooks check (if any .ipynb files exist)
    nb_files = [p for p in tracked_paths if p.suffix == ".ipynb"]
    if nb_files:
        nb_errors: list[str] = []
        for nbp in nb_files:
            nb_errors.extend(
                check_notebooks.check_notebook_file(
                    nbp,
                    require_clean_outputs=True,
                    require_executed_outputs=(
                        live_gcp
                        and wname
                        in {
                            "apache-spark-ml",
                            "bigquery-ai-ml-bigframes",
                            "gcp-lakehouse-architecture",
                            "knowledge-catalog-conversational-ai",
                            "open-knowledge-format",
                        }
                    ),
                )
            )
        if nb_errors:
            for e in nb_errors[:20]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(f"[PASS] 2. Verified {len(nb_files)} Jupyter Notebooks (nbformat v4, AST syntax, hygiene).")
    else:
        print("[PASS] 2. No Jupyter Notebooks in this workshop.")

    # 3. SQL / GQL check (if any .sql files exist)
    sql_files = [p for p in tracked_paths if p.suffix == ".sql"]
    if sql_files:
        sql_stmts = 0
        sql_errors: list[str] = []
        for sp in sql_files:
            cnt, errs = bq_dry_run.validate_sql_file(sp)
            sql_stmts += cnt
            sql_errors.extend(errs)
        if sql_errors:
            for e in sql_errors[:20]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(f"[PASS] 3. Validated {sql_stmts} SQL/GQL statements across {len(sql_files)} SQL files.")
    else:
        print("[PASS] 3. No SQL/GQL files in this workshop.")

    # 4. Workshop-specific structural & manifest checks
    if wname == "bigquery-ai-ml-bigframes":
        bq_errors, bq_lesson_cnt, bq_url_cnt = check_bq_ai_workshop_structure(wdir, tracked_paths)
        if bq_errors:
            for e in bq_errors[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(
            f"[PASS] 4. Verified Reference Hubs (34 files + INSTRUCTOR_GUIDE.md), "
            f"{bq_lesson_cnt} deep lesson READMEs (>=150 lines + Intuition First), "
            f"BigQuery AI math intuition guard, 100% ({bq_url_cnt}/{bq_url_cnt}) official URL coverage "
            "(references/README.md + workshop .md), 0 anti-fake AST violations, and studio/ safety."
        )
    elif wname == "gcp-lakehouse-architecture":
        lh_errors, lh_lesson_cnt, lh_url_cnt = check_lakehouse_workshop_structure(wdir, tracked_paths)
        if lh_errors:
            for e in lh_errors[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(
            f"[PASS] 4. Verified Reference Hubs (34 files + references/README.md + INSTRUCTOR_GUIDE.md), "
            f"{lh_lesson_cnt} deep lesson READMEs (>=150 lines + Intuition First), "
            f"Lakehouse math intuition guard, 100% ({lh_url_cnt}/{lh_url_cnt}) official URL coverage "
            "(references/README.md + workshop .md), 0 excluded-product mentions, "
            "0 anti-fake / local[*] AST violations, and studio/ safety."
        )
    elif wname == "knowledge-catalog-conversational-ai":
        kc_errors, kc_lesson_cnt, kc_url_cnt = check_kc_ai_workshop_structure(wdir, tracked_paths)
        if kc_errors:
            for e in kc_errors[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(
            f"[PASS] 4. Verified Reference Hubs (9 lectures, 10 ADRs, 7 cheatsheets, 3 slides + "
            f"references/README.md + INSTRUCTOR_GUIDE.md), {kc_lesson_cnt} deep lesson READMEs "
            f"(>=150 lines + Intuition First), Knowledge Catalog AI math intuition guard, "
            f"100% ({kc_url_cnt}/{kc_url_cnt}) official URL coverage in references/README.md, "
            "0 anti-fake AST violations, and studio/ safety."
        )
    elif wname == "open-knowledge-format":
        okf_errors, okf_lesson_cnt, okf_url_cnt = check_open_knowledge_format_workshop(wdir, tracked_paths)
        if okf_errors:
            for e in okf_errors[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(
            f"[PASS] 4. Verified server-free boundaries, local .gitignore, Reference Hubs "
            f"(7 lectures, 8 ADRs, 6 cheatsheets, 3 slides + references/README.md + INSTRUCTOR_GUIDE.md), "
            f"{okf_lesson_cnt} deep lesson READMEs (>=150 lines + Intuition First), OKF math intuition guard, "
            f"100% ({okf_url_cnt}/{okf_url_cnt}) tracked manifest URL coverage in references/README.md, "
            "0 anti-fake AST or CLI-safety violations, Terraform invariants, and E2E MANIFEST.sha256."
        )
    elif wname == "bigquery-graph":
        g_manifest_name = "_".join(("graph", "notebook" + "lm", "urls.json"))
        g_manifest = json.loads((wdir / "data" / g_manifest_name).read_text(encoding="utf-8"))
        linked_urls = set()
        for p in tracked_paths:
            if p.name == "README.md":
                txt = p.read_text(encoding="utf-8")
                linked_urls.update(re.findall(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]#]+", txt))
        missing = [u for u in g_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} Graph URLs in {wname}", file=sys.stderr)
            return False
        print(f"[PASS] 4. Verified 100% ({len(g_manifest['urls'])}/{len(g_manifest['urls'])}) BigQuery Graph URL coverage.")
    elif wname == "agent-platform-mlops":
        for hub, expected in [("architectures", 6), ("cheatsheets", 5), ("lectures", 6), ("slides", 2)]:
            found = len(list((wdir / hub).glob("*.md")))
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        print("[PASS] 4. Verified all 19 Reference Hub files in agent-platform-mlops.")
    elif wname == "ai-native-harness-engineering":
        for hub, expected in [("architectures", 6), ("cheatsheets", 6), ("lectures", 6), ("slides", 2)]:
            found = len(list((wdir / hub).glob("*.md")))
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        print("[PASS] 4. Verified all 20 Reference Hub files in ai-native-harness-engineering.")
    elif wname == "model-armor":
        ma_manifest = json.loads((wdir / "data" / "model_armor_docs_urls.json").read_text(encoding="utf-8"))
        linked_urls = set()
        for p in tracked_paths:
            if p.name == "README.md":
                txt = p.read_text(encoding="utf-8")
                linked_urls.update(re.findall(r"https://docs\.cloud\.google\.com/model-armor/[^\s\)\]#]+", txt))
        missing = [u for u in ma_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} Model Armor URLs in {wname}: {missing[:5]}", file=sys.stderr)
            return False
        for hub, expected in [("architectures", 6), ("cheatsheets", 5), ("lectures", 6), ("slides", 3)]:
            found = len(list((wdir / hub).glob("*.md")))
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        print(
            f"[PASS] 4. Verified 100% ({len(ma_manifest['urls'])}/{len(ma_manifest['urls'])}) Model Armor URL coverage and all 20 Reference Hub files."
        )
    elif wname == "apache-spark-ml":
        for hub, expected in [("lectures", 7), ("architectures", 8), ("cheatsheets", 6), ("slides", 3)]:
            hub_dir = wdir / hub
            found = len([p for p in hub_dir.glob("*.md") if p.name != "README.md"]) if hub_dir.is_dir() else 0
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        if not (wdir / "INSTRUCTOR_GUIDE.md").is_file():
            print("  [FAIL] Missing INSTRUCTOR_GUIDE.md in apache-spark-ml", file=sys.stderr)
            return False

        lesson_dirs = sorted(
            d
            for mod_d in wdir.iterdir()
            if mod_d.is_dir() and SPARK_LESSON_MOD_RE.match(mod_d.name)
            for d in mod_d.iterdir()
            if d.is_dir() and SPARK_LESSON_DIR_RE.match(d.name)
        )
        if len(lesson_dirs) < 25:
            print(
                f"  [FAIL] Expected >=25 lesson directories in {wname}, found {len(lesson_dirs)}",
                file=sys.stderr,
            )
            return False
        short_readmes: list[str] = []
        for ldir in lesson_dirs:
            rm = ldir / "README.md"
            if not rm.is_file():
                short_readmes.append(f"{ldir.relative_to(wdir)}/README.md (missing)")
            else:
                line_cnt = len(rm.read_text(encoding="utf-8").splitlines())
                if line_cnt < 150:
                    short_readmes.append(f"{rm.relative_to(wdir)} ({line_cnt} < 150 lines)")
        if short_readmes:
            for item in short_readmes[:10]:
                print(f"  [FAIL] Lesson README depth violation: {item}", file=sys.stderr)
            return False

        math_guard_errors = check_spark_math_intuition_guards(lesson_dirs)
        if math_guard_errors:
            for e in math_guard_errors[:20]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False

        manifest_path = wdir / "data" / "spark_ml_docs_urls.json"
        if not manifest_path.is_file():
            manifest_path = REPO_ROOT / "docs" / "url-manifests" / "spark-ml-docs-urls.json"
        if not manifest_path.is_file():
            print(f"  [FAIL] Missing Spark ML URL manifest for {wname}", file=sys.stderr)
            return False
        spark_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        linked_urls = set()
        for p in tracked_paths:
            if p.suffix == ".md":
                txt = p.read_text(encoding="utf-8")
            elif p.suffix == ".ipynb":
                nb_obj = json.loads(p.read_text(encoding="utf-8"))
                txt = "\n".join(
                    "".join(c.get("source", [])) if isinstance(c.get("source"), list) else str(c.get("source", ""))
                    for c in nb_obj.get("cells", [])
                )
            else:
                continue
            for m_url in SPARK_URL_RE.findall(txt):
                linked_urls.add(m_url.rstrip(".,;:"))
        missing = [u for u in spark_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} Spark ML URLs in {wname}: {missing[:5]}", file=sys.stderr)
            return False

        ast_errors: list[str] = []
        for p in tracked_paths:
            rel_posix = p.as_posix()
            if p.suffix == ".py" and "/tests/" not in rel_posix:
                ast_errors.extend(check_spark_cloud_native_ast(p.read_text(encoding="utf-8"), str(p)))
            elif p.suffix == ".ipynb":
                nb_obj = json.loads(p.read_text(encoding="utf-8"))
                for idx, cell in enumerate(nb_obj.get("cells", [])):
                    if cell.get("cell_type") == "code":
                        raw_src_val = cell.get("source", [])
                        raw_src = "".join(raw_src_val) if isinstance(raw_src_val, list) else str(raw_src_val)
                        py_src = check_notebooks.strip_ipython_magics(raw_src)
                        if py_src and py_src.strip():
                            ast_errors.extend(check_spark_cloud_native_ast(py_src, f"{p}#cell-{idx}"))
        if ast_errors:
            for e in ast_errors[:20]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(
            f"[PASS] 4. Verified Reference Hubs, {len(lesson_dirs)} deep lesson READMEs (>=150 lines), "
            f"Spark ML math intuition guard (<={SPARK_LESSON_DISPLAY_MATH_BUDGET} display, "
            f"<={SPARK_LESSON_HEAVY_INLINE_BUDGET} heavy inline, learning/ links), "
            f"100% ({len(spark_manifest['urls'])}/{len(spark_manifest['urls'])}) Spark ML URLs, and 0 local[*] AST violations."
        )
    elif is_adk_gold:
        adk_errors = check_adk_gold_standard(wname, wdir, tracked_paths)
        if adk_errors:
            for e in adk_errors[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        adk_lessons = _iter_adk_lesson_dirs(wdir)
        print(
            f"[PASS] 4. Verified ADK gold-standard hubs, {len(adk_lessons)} lessons, "
            "naming, simplicity budget, Eri Santos headers, anti-fake AST, snippets, "
            "manifest coverage, AgentLoader, moved-to stubs, and web-app safety."
        )
    else:
        readme_count = sum(1 for p in tracked_paths if p.name == "README.md")
        print(f"[PASS] 4. Verified workshop structure ({readme_count} README.md files).")

    # 5. Strict Markdown & Link checks when --strict-docs is enabled
    if strict_docs:
        md_errors: list[str] = []
        link_errors: list[str] = []
        broken_map = check_links.load_broken_adk_urls()
        for p in tracked_paths:
            if p.suffix in {".md", ".ipynb"}:
                md_errors.extend(check_markdown.check_markdown_file(p))
                link_errors.extend(check_links.check_file(p, broken_map, online=False))
        if md_errors or link_errors:
            for e in (md_errors + link_errors)[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print("[PASS] 5. Strict Markdown & relative link verification passed (0 errors).")

    # 6. Execute workshop scripts
    if not skip_scripts:
        if wname in {
            "apache-spark-ml",
            "bigquery-ai-ml-bigframes",
            "gcp-lakehouse-architecture",
            "knowledge-catalog-conversational-ai",
        } and not live_gcp:
            items = run_workshop_scripts.discover_scripts(wdir)
            if not items:
                print(f"  [FAIL] Discovered 0 lesson scripts in {wname}", file=sys.stderr)
                return False
            for spath, _, _ in items:
                try:
                    src = spath.read_text(encoding="utf-8")
                    compile(src, str(spath), "exec")
                except SyntaxError as exc:
                    print(f"  [FAIL] SyntaxError in {spath}: {exc}", file=sys.stderr)
                    return False
            tests_dir = wdir / "tests"
            if tests_dir.is_dir() and any(tests_dir.rglob("test_*.py")):
                py_bin = run_workshop_scripts.resolve_workshop_python(wdir)
                test_env = os.environ.copy()
                test_env["PYTHONDONTWRITEBYTECODE"] = "1"
                try:
                    res = subprocess.run(  # noqa: S603, RUF100
                        [py_bin, "-m", "pytest", "-p", "no:cacheprovider", str(tests_dir), "-q"],
                        cwd=wdir,
                        env=test_env,
                        capture_output=True,
                        text=True,
                        timeout=180,
                        check=False,
                    )
                except subprocess.TimeoutExpired:
                    print(
                        f"  [FAIL] Offline pytest timed out after 180s in {tests_dir}",
                        file=sys.stderr,
                    )
                    return False
                if res.returncode != 0:
                    print(
                        f"  [FAIL] Offline pytest failed in {tests_dir}:\n{res.stdout}\n{res.stderr}",
                        file=sys.stderr,
                    )
                    return False
            print(
                f"[PASS] 6. Offline-verified {len(items)} cloud scripts (AST/bytecode) and offline pytest suite "
                "(pass --live-gcp for live GCP execution)."
            )
        elif wname == "open-knowledge-format" and not live_gcp:
            tests_dir = wdir / "tests"
            if not (tests_dir.is_dir() and any(tests_dir.rglob("test_*.py"))):
                print(f"  [FAIL] Missing offline pytest suite under {tests_dir}", file=sys.stderr)
                return False
            py_bin = run_workshop_scripts.resolve_workshop_python(wdir)
            test_env = os.environ.copy()
            test_env["PYTHONDONTWRITEBYTECODE"] = "1"
            try:
                res = subprocess.run(  # noqa: S603, RUF100
                    [py_bin, "-m", "pytest", "-p", "no:cacheprovider", str(tests_dir), "-q"],
                    cwd=wdir,
                    env=test_env,
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                print(f"  [FAIL] Offline pytest timed out after 180s in {tests_dir}", file=sys.stderr)
                return False
            if res.returncode != 0:
                print(
                    f"  [FAIL] Offline pytest failed in {tests_dir}:\n{res.stdout}\n{res.stderr}",
                    file=sys.stderr,
                )
                return False

            rep = run_workshop_scripts.run_workshop(
                "open-knowledge-format",
                workers=min(workers, 4),
                timeout_sec=180,
            )
            c = rep["counts"]
            if c["FAIL"] > 0 or c["TIMEOUT"] > 0:
                for r in rep["results"]:
                    if r["status"] in {"FAIL", "TIMEOUT"}:
                        print(f"  [FAIL] {r['script']}:\n{r['output_tail']}", file=sys.stderr)
                return False
            if c["EXERCISE_STUB"] != 28 or c["PASS"] < 57:
                print(
                    f"  [FAIL] Unexpected open-knowledge-format script counts: "
                    f"PASS={c['PASS']} (expected >=57), EXERCISE_STUB={c['EXERCISE_STUB']} (expected 28), "
                    f"FAIL={c['FAIL']}, TIMEOUT={c['TIMEOUT']}",
                    file=sys.stderr,
                )
                return False
            print(
                f"[PASS] 6. Offline pytest suite passed and executed {rep['total_scripts']} scripts "
                f"(PASS={c['PASS']}, EXERCISE_STUB={c['EXERCISE_STUB']}, FAIL=0, TIMEOUT=0)."
            )
        elif wname.startswith("google-adk-") and live_gcp:
            live_ok, live_results = run_adk_live_smoke(wname, wdir, timeout_sec=600)
            if not live_ok:
                return False
            print(
                f"[PASS] 6. Executed {len(live_results)} serialized live-GCP ADK smoke script(s) (FAIL=0)."
            )
        else:
            timeout_sec = (
                1200
                if wname == "apache-spark-ml"
                else (
                    600
                    if wname
                    in {
                        "bigquery-ai-ml-bigframes",
                        "gcp-lakehouse-architecture",
                        "knowledge-catalog-conversational-ai",
                        "open-knowledge-format",
                    }
                    else 180
                )
            )
            rep = run_workshop_scripts.run_workshop(wname, workers=workers, timeout_sec=timeout_sec)
            c = rep["counts"]
            if c["FAIL"] > 0 or c["TIMEOUT"] > 0:
                for r in rep["results"]:
                    if r["status"] in {"FAIL", "TIMEOUT"}:
                        print(f"  [FAIL] {r['script']}:\n{r['output_tail']}", file=sys.stderr)
                return False
            if wname.startswith("google-adk-"):
                use_gold_depr = is_adk_gold_standard(
                    "google-adk-intermediate",
                    force=(force_adk_gold_standard if wname == "google-adk-intermediate" else False),
                )
                if wname != "google-adk-intermediate":
                    allowlisted_depr: frozenset[str] = frozenset()
                elif use_gold_depr:
                    allowlisted_depr = GOLD_INTERMEDIATE_DEPR_PATHS
                else:
                    allowlisted_depr = LEGACY_INTERMEDIATE_DEPR_FOLDERS

                seen_allowlisted: set[str] = set()
                for r in rep["results"]:
                    script_p = Path(r["script"])
                    if wname == "google-adk-intermediate" and use_gold_depr:
                        try:
                            lesson_key = script_p.parent.relative_to(Path("workshops") / wname).as_posix()
                        except ValueError:
                            lesson_key = script_p.parent.as_posix()
                    else:
                        lesson_key = script_p.parent.name
                    wf_deprs = [
                        d
                        for d in r["deprecation_warnings"]
                        if any(
                            k in d
                            for k in ("SequentialAgent", "ParallelAgent", "LoopAgent", "VertexAiCodeExecutor")
                        )
                    ]
                    if wf_deprs:
                        if lesson_key not in allowlisted_depr:
                            print(
                                f"  [FAIL] Unexpected workflow/executor DeprecationWarning in {r['script']}: {wf_deprs}",
                                file=sys.stderr,
                            )
                            return False
                        seen_allowlisted.add(lesson_key)
                if wname == "google-adk-intermediate" and seen_allowlisted != allowlisted_depr:
                    missing_depr = allowlisted_depr - seen_allowlisted
                    print(
                        f"  [FAIL] Expected DeprecationWarning from allowlisted lessons {sorted(missing_depr)}",
                        file=sys.stderr,
                    )
                    return False
            print(
                f"[PASS] 6. Executed {rep['total_scripts']} scripts "
                f"(PASS={c['PASS']}, EXERCISE_STUB={c['EXERCISE_STUB']}, FAIL=0)."
            )

    return True


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify one or all workshops in gcp-ai-engineering.")
    parser.add_argument("workshop", nargs="?", default="all", help="Workshop directory name or 'all'")
    parser.add_argument("--all", dest="all_workshops", action="store_true", help="Verify all 14 workshops")
    parser.add_argument("--skip-scripts", action="store_true", help="Skip executing Python scripts")
    parser.add_argument("--strict-docs", action="store_true", help="Enforce strict Markdown and relative link checks")
    parser.add_argument("--live-gcp", action="store_true", help="Execute live GCP scripts for cloud-native workshops")
    parser.add_argument(
        "--force-adk-gold-standard",
        action="store_true",
        help="Force ADK gold-standard verification checks even when ADK_GOLD_STANDARD flag is False",
    )
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker count for script execution")
    args = parser.parse_args(argv)

    targets = WORKSHOP_NAMES if (args.all_workshops or args.workshop == "all") else [args.workshop]
    all_ok = True
    for w in targets:
        ok = verify_single_workshop(
            w,
            skip_scripts=args.skip_scripts,
            strict_docs=args.strict_docs,
            workers=args.workers,
            live_gcp=args.live_gcp,
            force_adk_gold_standard=args.force_adk_gold_standard,
        )
        if not ok:
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
