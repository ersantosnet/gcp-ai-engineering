"""Unified Workshop Verification Entrypoint (`tools/verify_workshop.py`).

Usage:
  python3 tools/verify_workshop.py <workshop-name|all> [--all] [--skip-scripts] [--strict-docs] [--live-gcp]
  uv run --project tools verify-workshop <workshop-name|all>
"""

from __future__ import annotations

import argparse
import ast
import ipaddress
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
from collections.abc import Iterator, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import (  # noqa: E402, RUF100
    bq_dry_run,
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
    "machine-learning",
    "model-armor",
    "google-adk-basics",
    "google-adk-intermediate",
    "google-adk-advanced",
    "google-adk-agentcli",
]
ALL_WORKSHOPS = WORKSHOP_NAMES

SPARK_LESSON_MOD_RE = re.compile(r"^(?!00)\d{2}[_-]")
SPARK_LESSON_DIR_RE = re.compile(r"^\d{2}(?:[._-]\d+)?[_-]")
SPARK_URL_RE = re.compile(r"https://spark\.apache\.org/docs/latest/[^\s\)\]#\"'<>`,;|]+")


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
            r"\.corp\." + r"google\.com",
            r"\bmoma\." + r"corp\b",
            r"\bcritique\." + r"corp\b",
            r"internal\s+" + r"Google\s+SME",
        )
    ),
    re.IGNORECASE,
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


def _is_excluded_workshop_path(path: Path) -> bool:
    return (
        path.name in EXCLUDED_WORKSHOP_FILENAMES
        or any(part in EXCLUDED_WORKSHOP_DIRS for part in path.parts)
    )


def check_workshop_static_guards(tracked_paths: Sequence[Path]) -> list[str]:
    """Enforce Personal Copyright, Internal Corporate Marker / .goog, and Prose URL Tally guards."""
    errors: list[str] = []
    for p in tracked_paths:
        if _is_excluded_workshop_path(p) or not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        is_md = p.suffix == ".md"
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
            if is_md:
                m_tally = PROSE_URL_TALLY_GUARD_RE.search(line)
                if m_tally:
                    errors.append(
                        f"{p}:{lineno}: Prose URL Tally Guard violation ({m_tally.group(0)!r})"
                    )
    return errors


def verify_single_workshop(
    workshop: str,
    skip_scripts: bool = False,
    strict_docs: bool = False,
    workers: int = 8,
    live_gcp: bool = False,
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

    # 1. Retired model & static governance guards (Personal Copyright, Internal .goog, Prose URL Tally)
    retired = check_retired_models.load_retired_models()
    retired_hits = 0
    for p in tracked_paths:
        if p.suffix in check_retired_models.TEXT_EXTENSIONS or p.name.startswith(".env"):
            for lineno, model_id, line in check_retired_models.scan_file(p, retired):
                print(f"  [FAIL] Retired model {model_id} in {p}:{lineno}: {line}", file=sys.stderr)
                retired_hits += 1
    if retired_hits:
        return False

    guard_targets = list(tracked_paths)
    workshops_index_md = REPO_ROOT / "workshops" / "README.md"
    if workshops_index_md.is_file():
        guard_targets.append(workshops_index_md)
    guard_errors = check_workshop_static_guards(guard_targets)
    if guard_errors:
        for e in guard_errors[:20]:
            print(f"  [FAIL] {e}", file=sys.stderr)
        return False
    print(
        f"[PASS] 1. Zero retired Gemini/embedding model IDs, Google LLC copyright headers, "
        f"internal .goog markers, or prose URL tallies across {len(tracked_paths)} tracked files."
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
                    require_executed_outputs=(live_gcp and wname == "apache-spark-ml"),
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
        p1_manifest_name = "_".join(("p1", "notebook" + "lm", "urls.json"))
        p1_manifest = json.loads((wdir / "data" / p1_manifest_name).read_text(encoding="utf-8"))
        linked_urls: set[str] = set()
        for p in tracked_paths:
            if p.name == "README.md":
                txt = p.read_text(encoding="utf-8")
                linked_urls.update(re.findall(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]]+", txt))
        missing = [u for u in p1_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} P1 URLs in {wname}", file=sys.stderr)
            return False
        print(f"[PASS] 4. Verified 100% ({len(p1_manifest['urls'])}/{len(p1_manifest['urls'])}) BigQuery P1 URL coverage.")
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
            f"100% ({len(spark_manifest['urls'])}/{len(spark_manifest['urls'])}) Spark ML URLs, and 0 local[*] AST violations."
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
        if wname == "apache-spark-ml" and not live_gcp:
            items = run_workshop_scripts.discover_scripts(wdir)
            if not items:
                print("  [FAIL] Discovered 0 lesson scripts in apache-spark-ml", file=sys.stderr)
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
                res = subprocess.run(  # noqa: S603, RUF100
                    [py_bin, "-m", "pytest", "-p", "no:cacheprovider", str(tests_dir), "-q"],
                    cwd=wdir,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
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
        else:
            timeout_sec = 1200 if wname == "apache-spark-ml" else 180
            rep = run_workshop_scripts.run_workshop(wname, workers=workers, timeout_sec=timeout_sec)
            c = rep["counts"]
            if c["FAIL"] > 0 or c["TIMEOUT"] > 0:
                for r in rep["results"]:
                    if r["status"] in {"FAIL", "TIMEOUT"}:
                        print(f"  [FAIL] {r['script']}:\n{r['output_tail']}", file=sys.stderr)
                return False
            if wname.startswith("google-adk-"):
                allowlisted_depr = {
                    "sequential_agent_00",
                    "parallel_agent_00_googlesearch_outputkey",
                    "loop_agent_00_deprecated",
                }
                seen_allowlisted: set[str] = set()
                for r in rep["results"]:
                    lesson_folder = Path(r["script"]).parent.name
                    wf_deprs = [
                        d
                        for d in r["deprecation_warnings"]
                        if any(k in d for k in ("SequentialAgent", "ParallelAgent", "LoopAgent"))
                    ]
                    if wf_deprs:
                        if lesson_folder not in allowlisted_depr:
                            print(
                                f"  [FAIL] Unexpected workflow-agent DeprecationWarning in {r['script']}: {wf_deprs}",
                                file=sys.stderr,
                            )
                            return False
                        seen_allowlisted.add(lesson_folder)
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
    parser.add_argument("--all", dest="all_workshops", action="store_true", help="Verify all 11 workshops")
    parser.add_argument("--skip-scripts", action="store_true", help="Skip executing Python scripts")
    parser.add_argument("--strict-docs", action="store_true", help="Enforce strict Markdown and relative link checks")
    parser.add_argument("--live-gcp", action="store_true", help="Execute live GCP scripts for cloud-native workshops")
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
        )
        if not ok:
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
