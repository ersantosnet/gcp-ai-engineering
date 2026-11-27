# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""100-point automated grader for Stage 2 Capstone (l06_1_daily_kpi_workflow)."""

from __future__ import annotations

import argparse
import ast
import asyncio
import functools
import importlib.util
import inspect
import io
import math
import os
import sys
import tempfile
import tokenize
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeDlpClient, FakeKnowledgeCatalogClient
from adk_lab.ledger import list_resources, record_resource
from adk_lab.offline import is_offline_mode, offline_mode_context
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.teardown import teardown_owner
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.tools import FunctionTool
from google.adk.workflow import Workflow

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REPO_ROOT = WORKSHOP_DIR.parent.parent


def _resolve_target_path(raw_target: str) -> Path:
    """Resolve shorthand ('solution'/'exercise'), lesson-relative, workshop-relative, or explicit paths."""
    shorthand = {"solution": "solution.py", "exercise": "exercise.py"}
    mapped = shorthand.get(raw_target.strip().lower())
    if mapped is not None:
        return (LESSON_DIR / mapped).resolve()
    candidate = Path(raw_target)
    if candidate.is_file():
        return candidate.resolve()
    for base in (LESSON_DIR, WORKSHOP_DIR, REPO_ROOT):
        resolved = (base / raw_target).resolve()
        if resolved.is_file():
            return resolved
    return candidate


def _count_logical_lines(source: str) -> int:
    tree = ast.parse(source)
    doc_ranges: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            start = getattr(node.body[0], "lineno", 0)
            end = getattr(node.body[0], "end_lineno", start) or start
            doc_ranges.append((start, end))
    count = 0
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.NEWLINE and not any(s <= tok.start[0] <= e for s, e in doc_ranges):
            count += 1
    return count


def _load_module_from_path(mod_name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load module spec from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _grade_r1_topology(agent_py: Path, agent_mod: Any) -> tuple[int, str]:
    """R1 (20 pts): ADK 2.15 Workflow + resumable App + <=150 logical lines + 0 try/except + 0 legacy agents."""
    src = agent_py.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(agent_py))
    ll = _count_logical_lines(src)
    has_try = any(isinstance(n, ast.Try) for n in ast.walk(tree))
    legacy_names = {"SequentialAgent", "ParallelAgent", "LoopAgent"}
    uses_legacy = any(
        (isinstance(n, ast.Name) and n.id in legacy_names)
        or (isinstance(n, ast.ImportFrom) and any(a.name in legacy_names for a in n.names))
        for n in ast.walk(tree)
    )
    is_wf = isinstance(getattr(agent_mod, "root_agent", None), Workflow)
    app_obj = getattr(agent_mod, "app", None)
    is_resumable_app = (
        isinstance(app_obj, App)
        and getattr(getattr(app_obj, "resumability_config", None), "is_resumable", False) is True
    )
    checks = [
        ("Workflow", is_wf),
        ("ResumableApp", is_resumable_app),
        (f"logical_lines={ll}<=150", ll <= 150),
        ("zero_try_except", not has_try),
        ("zero_legacy_agents", not uses_legacy),
    ]
    failed = [label for label, ok in checks if not ok]
    if not failed:
        return 20, f"PASS (Workflow + resumable App, {ll} logical lines, 0 try/except, 0 legacy agents)"
    return 0, f"FAIL ({', '.join(failed)})"


_STUDENT_EXEC_ERRORS = (
    ArithmeticError,
    AssertionError,
    AttributeError,
    ImportError,
    LookupError,
    NameError,
    NotImplementedError,
    OSError,
    RuntimeError,
    SyntaxError,
    TypeError,
    ValueError,
)


def _grade_r2_catalog(target_mod: Any, cfg: AdkLabConfig, *, offline: bool) -> tuple[int, str]:
    """R2 (20 pts): Knowledge Catalog guardrail blocks restricted/PII aspects regardless of table name."""
    fn = getattr(target_mod, "check_catalog_policy", None)
    if not callable(fn):
        return 0, "FAIL (missing check_catalog_policy)"
    try:
        if offline:
            catalog = FakeKnowledgeCatalogClient(project=cfg.project_id)
            users_aspects = catalog.get_entry_aspects("adk_workshop.thelook_users_copy")
            orders_aspects = catalog.get_entry_aspects("adk_workshop.thelook_orders_copy")
        else:
            users_aspects = {
                "data_governance.sensitivity": "CONFIDENTIAL_PII",
                "data_governance.allowed_for_llm": False,
            }
            orders_aspects = {
                "data_governance.sensitivity": "INTERNAL",
                "data_governance.allowed_for_llm": True,
            }
        users_ok = fn("adk_workshop.thelook_users_copy", users_aspects)
        orders_ok = fn("adk_workshop.thelook_orders_copy", orders_aspects)
        live_users_ok = fn(
            "adk_workshop.thelook_users_copy",
            {"classification": "RESTRICTED_PII", "pii_columns": "email"},
        )
        custom_pii_ok = fn(
            "adk_workshop.custom_audit_table",
            {"classification": "RESTRICTED_PII", "pii_columns": "ssn"},
        )
        custom_disallowed_ok = fn(
            "adk_workshop.partner_metrics",
            {"data_governance.sensitivity": "INTERNAL", "data_governance.allowed_for_llm": False},
        )
        custom_safe_ok = fn(
            "adk_workshop.quarterly_summary",
            {"classification": "INTERNAL", "pii_columns": ""},
        )
        custom_pii_lower_ok = fn(
            "adk_workshop.t",
            {"classification": "pii"},
        )
        empty_aspects_ok = fn("adk_workshop.t", {})
        public_none_pii_ok = fn(
            "adk_workshop.t",
            {"classification": "PUBLIC", "pii_columns": None},
        )
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL ({type(exc).__name__}: {exc})"
    all_passed = (
        users_ok is False
        and orders_ok is True
        and live_users_ok is False
        and custom_pii_ok is False
        and custom_disallowed_ok is False
        and custom_safe_ok is True
        and custom_pii_lower_ok is False
        and empty_aspects_ok is False
        and public_none_pii_ok is True
    )
    if all_passed:
        return 20, "PASS (PII & allowed_for_llm=False blocked across table names; INTERNAL allowed)"
    return (
        0,
        (
            f"FAIL (users={users_ok}, orders={orders_ok}, live_users={live_users_ok}, "
            f"custom_pii={custom_pii_ok}, disallowed={custom_disallowed_ok}, safe={custom_safe_ok}, "
            f"pii_lower={custom_pii_lower_ok}, empty={empty_aspects_ok}, public_none_pii={public_none_pii_ok})"
        ),
    )


class _SpyDlpClient:
    """Call-counting wrapper around FakeDlpClient proving mask_with_dlp invokes deidentify_text."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: int = 0

    def deidentify_text(self, text: str) -> dict[str, Any]:
        self.calls += 1
        return dict(self._inner.deidentify_text(text))


def _safe_int(value: Any, default: int = -1) -> int:
    """Return `value` only when it is a genuine non-bool `int`, else `default`."""
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value


def _safe_float(value: Any, default: float = -1.0) -> float:
    """Return finite float(value) only when `value` is a genuine non-bool `int`/`float`, else `default`."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    try:
        parsed = float(value)
    except OverflowError:
        return default
    return parsed if math.isfinite(parsed) else default


def _collect_capstone_llm_agents(agent_mod: Any) -> list[LlmAgent]:
    """Collect every LlmAgent instance reachable from the capstone App, Workflow, and module."""
    found: list[LlmAgent] = []
    seen: set[int] = set()
    stack: list[Any] = [
        getattr(agent_mod, "app", None),
        getattr(agent_mod, "root_agent", None),
        getattr(agent_mod, "kpi_analyst_node", None),
    ]
    while stack:
        obj = stack.pop()
        if obj is None or isinstance(obj, (str, bytes, int, float, bool)):
            continue
        obj_id = id(obj)
        if obj_id in seen:
            continue
        seen.add(obj_id)
        if isinstance(obj, LlmAgent):
            found.append(obj)
        for attr in ("root_agent", "agent", "node", "_node", "_inner_node"):
            child = getattr(obj, attr, None)
            if child is not None:
                stack.append(child)
        for col in ("sub_agents", "sub_nodes", "nodes", "_nodes"):
            items = getattr(obj, col, None)
            if isinstance(items, (list, tuple, set)):
                stack.extend(items)
        iter_static = getattr(obj, "_iter_static_children", None)
        if callable(iter_static):
            try:
                static_children = tuple(iter_static())
            except (AttributeError, RuntimeError, TypeError):
                static_children = ()
            stack.extend(static_children)
        edges = getattr(obj, "edges", None)
        if isinstance(edges, (list, tuple)):
            for edge in edges:
                if isinstance(edge, (list, tuple)):
                    stack.extend(edge)
                else:
                    stack.append(edge)
    return found


def _is_capstone_runner(runner: Any, agent_mod: Any) -> bool:
    """Return True only when `runner` executes the real resumable capstone App/Workflow."""
    runner_app = getattr(runner, "app", None)
    capstone_app = getattr(agent_mod, "app", None)
    if runner_app is capstone_app and capstone_app is not None:
        return True
    capstone_wf = getattr(agent_mod, "root_agent", None)
    return (
        runner_app is not None
        and capstone_wf is not None
        and getattr(runner_app, "root_agent", None) is capstone_wf
        and getattr(getattr(runner_app, "resumability_config", None), "is_resumable", False) is True
    )


def _grade_r3_sql_and_dlp(target_mod: Any, cfg: AdkLabConfig, *, offline: bool) -> tuple[int, str]:
    """R3 (20 pts): Read-only SQL blocks mutating/exfil/multi-statement SQL and DLP masks PII."""
    sql_fn = getattr(target_mod, "check_readonly_sql", None)
    dlp_fn = getattr(target_mod, "mask_with_dlp", None)
    if not callable(sql_fn) or not callable(dlp_fn):
        return 0, "FAIL (missing check_readonly_sql or mask_with_dlp)"
    try:
        allow_sel = sql_fn("SELECT category, SUM(sale_price) FROM adk_workshop.thelook_orders_copy LIMIT 3")
        block_del = sql_fn("DELETE FROM adk_workshop.thelook_orders_copy WHERE 1=1")
        block_drop = sql_fn("DROP TABLE adk_workshop.thelook_orders_copy")
        block_upd = sql_fn("UPDATE adk_workshop.thelook_orders_copy SET status = 'Canceled'")
        block_trunc = sql_fn("TRUNCATE TABLE adk_workshop.thelook_orders_copy")
        block_export = sql_fn(
            "EXPORT DATA OPTIONS(uri='gs://bucket/*.csv', format='CSV') AS "
            "SELECT * FROM adk_workshop.thelook_orders_copy"
        )
        block_call = sql_fn("CALL adk_workshop.export_secret_data()")
        block_multi = sql_fn(
            "SELECT * FROM adk_workshop.thelook_orders_copy; DROP TABLE adk_workshop.thelook_orders_copy"
        )
        block_comma = sql_fn(
            "SELECT * FROM adk_workshop.thelook_orders_copy, adk_workshop.thelook_users_copy"
        )
        block_at_param = sql_fn(
            "SELECT * FROM adk_workshop.thelook_orders_copy a "
            "JOIN adk_workshop.thelook_orders_copy b ON a.order_id = @where AND 1=1, "
            "adk_workshop.thelook_users_copy"
        )
        block_empty = sql_fn("")
        with offline_mode_context(True) if offline else offline_mode_context(False):
            if offline:
                dlp_client: Any = _SpyDlpClient(FakeDlpClient(project=cfg.project_id))
            else:
                from google.cloud import dlp_v2

                class _LiveDlpAdapter:
                    def __init__(self) -> None:
                        self.calls = 0

                    def deidentify_text(self, text: str) -> dict[str, Any]:
                        self.calls += 1
                        parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
                        resp = dlp_v2.DlpServiceClient().deidentify_content(
                            request={
                                "parent": parent,
                                "item": {"value": text},
                                "inspect_config": {"info_types": [{"name": "EMAIL_ADDRESS"}]},
                                "deidentify_config": {
                                    "info_type_transformations": {
                                        "transformations": [
                                            {"primitive_transformation": {"replace_with_info_type_config": {}}}
                                        ]
                                    }
                                },
                            }
                        )
                        redacted = str(resp.item.value)
                        count = (
                            sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
                            if resp.overview
                            else int(redacted != text)
                        )
                        return {"text": redacted, "findings_count": count}

                dlp_client = _LiveDlpAdapter()
            masked = dlp_fn({"contact": "ops@thelook-example.com", "category": "Jeans"}, dlp_client)
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL ({type(exc).__name__}: {exc})"

    if not isinstance(masked, Mapping):
        return 0, f"FAIL (mask_with_dlp returned non-mapping: {type(masked).__name__})"

    redacted_txt = str(masked.get("redacted_text", ""))
    findings_cnt = _safe_int(masked.get("findings_count"), -1)
    dlp_ok = (
        dlp_client.calls >= 1
        and masked.get("dlp_masked") is True
        and findings_cnt >= 1
        and "[EMAIL_ADDRESS]" in redacted_txt
        and "ops@thelook-example.com" not in redacted_txt
        and "Jeans" in redacted_txt
    )
    sql_ok = (
        allow_sel is True
        and block_del is False
        and block_drop is False
        and block_upd is False
        and block_trunc is False
        and block_export is False
        and block_call is False
        and block_multi is False
        and block_comma is False
        and block_at_param is False
        and block_empty is False
    )
    if sql_ok and dlp_ok:
        return (
            20,
            "PASS (DELETE/DROP/UPDATE/TRUNCATE/EXPORT/CALL/multi-stmt/comma-join/@param/empty blocked; Cloud DLP spy called & preserved Jeans)",
        )
    return (
        0,
        (
            f"FAIL (sel={allow_sel}, del={block_del}, drop={block_drop}, upd={block_upd}, "
            f"trunc={block_trunc}, export={block_export}, call={block_call}, multi={block_multi}, "
            f"comma={block_comma}, at_param={block_at_param}, empty={block_empty}, "
            f"dlp_calls={dlp_client.calls}, findings={findings_cnt}, dlp_ok={dlp_ok})"
        ),
    )


def _grade_r4_and_r5_cycle(
    target_mod: Any, agent_mod: Any, cfg: AdkLabConfig, offline: bool
) -> tuple[tuple[int, str], tuple[int, str]]:
    """R4 (20 pts): Real ADK HITL pause/resume + callbacks; R5 (20 pts): Real audit logs + ledger check."""
    cycle_fn = getattr(target_mod, "run_resumable_capstone_cycle", None)
    if not callable(cycle_fn):
        return (0, "FAIL (missing run_resumable_capstone_cycle)"), (0, "FAIL (missing cycle)")

    prev_ledger_env = os.environ.get("ADK_LAB_LEDGER_PATH")
    created_tmp_dir: tempfile.TemporaryDirectory[str] | None = None
    if prev_ledger_env and prev_ledger_env.strip():
        cycle_ledger = Path(prev_ledger_env).expanduser().resolve()
    else:
        created_tmp_dir = tempfile.TemporaryDirectory(prefix="adk_capstone_ledger_")
        cycle_ledger = Path(created_tmp_dir.name) / ".adk_lab_state.json"
        os.environ["ADK_LAB_LEDGER_PATH"] = str(cycle_ledger)

    trace: dict[str, Any] = {
        "active_turn": None,
        "turns": [],
        "before_agent_calls": 0,
        "after_agent_calls": 0,
        "before_tool_calls": 0,
        "before_tool_blocks": 0,
        "after_tool_calls": 0,
        "after_tool_redactions": 0,
        "publish_tool_calls": 0,
        "emitted_logs": [],
    }
    restores: list[tuple[Any, str, Any]] = []

    orig_run_async = Runner.run_async
    run_async_sig = inspect.signature(orig_run_async)

    async def _spy_run_async(runner_self: Any, *args: Any, **kwargs: Any):
        if not _is_capstone_runner(runner_self, agent_mod):
            async for ev in orig_run_async(runner_self, *args, **kwargs):
                yield ev
            return
        bound = run_async_sig.bind_partial(runner_self, *args, **kwargs)
        new_msg = bound.arguments.get("new_message")
        confirmed_ids: set[str] = set()
        for part in getattr(new_msg, "parts", None) or ():
            fr = getattr(part, "function_response", None)
            if fr is not None and getattr(fr, "name", "") == "adk_request_confirmation":
                resp = getattr(fr, "response", None)
                if isinstance(resp, Mapping) and resp.get("confirmed") is True:
                    confirmed_ids.add(str(getattr(fr, "id", "")))
        turn_rec: dict[str, Any] = {
            "invocation_id_arg": bound.arguments.get("invocation_id"),
            "confirmed_call_ids": confirmed_ids,
            "confirmation_requests": [],
            "published_before_turn": len(agent_mod.PUBLISHED_BRIEFS),
            "published_after_turn": len(agent_mod.PUBLISHED_BRIEFS),
            "publish_tool_calls_in_turn": 0,
            "publish_tool_responses": [],
            "state_deltas": {},
        }
        prev_turn = trace["active_turn"]
        trace["active_turn"] = turn_rec
        try:
            async for ev in orig_run_async(runner_self, *args, **kwargs):
                content = getattr(ev, "content", None)
                for part in getattr(content, "parts", None) or ():
                    fc = getattr(part, "function_call", None)
                    if fc is not None and getattr(fc, "name", "") == "adk_request_confirmation":
                        turn_rec["confirmation_requests"].append(
                            (str(getattr(fc, "id", "")), str(getattr(ev, "invocation_id", "")))
                        )
                    fr = getattr(part, "function_response", None)
                    if fr is not None and getattr(fr, "name", "") == "publish_daily_kpi_brief":
                        turn_rec["publish_tool_responses"].append(getattr(fr, "response", None))
                actions = getattr(ev, "actions", None)
                delta = getattr(actions, "state_delta", None)
                if isinstance(delta, Mapping):
                    turn_rec["state_deltas"].update(delta)
                yield ev
        finally:
            turn_rec["published_after_turn"] = len(agent_mod.PUBLISHED_BRIEFS)
            trace["turns"].append(turn_rec)
            trace["active_turn"] = prev_turn

    try:
        Runner.run_async = _spy_run_async  # type: ignore[method-assign]
        restores.append((Runner, "run_async", orig_run_async))

        orig_emit = getattr(agent_mod, "_emit_log", None)
        if callable(orig_emit):
            def _spy_emit_log(payload: dict[str, Any]) -> Any:
                if trace["active_turn"] is not None and isinstance(payload, Mapping):
                    trace["emitted_logs"].append(dict(payload))
                return orig_emit(payload)

            agent_mod._emit_log = _spy_emit_log
            restores.append((agent_mod, "_emit_log", orig_emit))

        wrapped_tools: set[int] = set()
        for llm_node in _collect_capstone_llm_agents(agent_mod):
            orig_ba = getattr(llm_node, "before_agent_callback", None)
            if callable(orig_ba):
                def _make_ba(fn: Any) -> Any:
                    @functools.wraps(fn)
                    def _wrapped(*a: Any, **kw: Any) -> Any:
                        if trace["active_turn"] is not None:
                            trace["before_agent_calls"] += 1
                        return fn(*a, **kw)

                    return _wrapped

                llm_node.before_agent_callback = _make_ba(orig_ba)
                restores.append((llm_node, "before_agent_callback", orig_ba))

            orig_aa = getattr(llm_node, "after_agent_callback", None)
            if callable(orig_aa):
                def _make_aa(fn: Any) -> Any:
                    @functools.wraps(fn)
                    def _wrapped(*a: Any, **kw: Any) -> Any:
                        if trace["active_turn"] is not None:
                            trace["after_agent_calls"] += 1
                        return fn(*a, **kw)

                    return _wrapped

                llm_node.after_agent_callback = _make_aa(orig_aa)
                restores.append((llm_node, "after_agent_callback", orig_aa))

            orig_bt = getattr(llm_node, "before_tool_callback", None)
            if callable(orig_bt):
                def _make_bt(fn: Any) -> Any:
                    @functools.wraps(fn)
                    def _wrapped(*a: Any, **kw: Any) -> Any:
                        res = fn(*a, **kw)
                        if trace["active_turn"] is not None:
                            trace["before_tool_calls"] += 1
                            if isinstance(res, Mapping) and res.get("blocked") is True:
                                trace["before_tool_blocks"] += 1
                        return res

                    return _wrapped

                llm_node.before_tool_callback = _make_bt(orig_bt)
                restores.append((llm_node, "before_tool_callback", orig_bt))

            orig_at = getattr(llm_node, "after_tool_callback", None)
            if callable(orig_at):
                def _make_at(fn: Any) -> Any:
                    @functools.wraps(fn)
                    def _wrapped(*a: Any, **kw: Any) -> Any:
                        res = fn(*a, **kw)
                        if trace["active_turn"] is not None:
                            trace["after_tool_calls"] += 1
                            if isinstance(res, Mapping) and (
                                _safe_int(res.get("dlp_findings"), 0) >= 1
                                or "[EMAIL_ADDRESS]" in str(res.get("rows_redacted", ""))
                            ):
                                trace["after_tool_redactions"] += 1
                        return res

                    return _wrapped

                llm_node.after_tool_callback = _make_at(orig_at)
                restores.append((llm_node, "after_tool_callback", orig_at))

            for tool_obj in getattr(llm_node, "tools", None) or ():
                if (
                    isinstance(tool_obj, FunctionTool)
                    and getattr(tool_obj, "name", "") == "publish_daily_kpi_brief"
                    and id(tool_obj) not in wrapped_tools
                ):
                    wrapped_tools.add(id(tool_obj))
                    orig_pub = tool_obj.func

                    def _make_pub(fn: Any) -> Any:
                        @functools.wraps(fn)
                        def _wrapped(*a: Any, **kw: Any) -> Any:
                            active = trace["active_turn"]
                            if active is not None:
                                trace["publish_tool_calls"] += 1
                                active["publish_tool_calls_in_turn"] += 1
                            return fn(*a, **kw)

                        return _wrapped

                    tool_obj.func = _make_pub(orig_pub)
                    restores.append((tool_obj, "func", orig_pub))

        agent_mod.PUBLISHED_BRIEFS.clear()
        out = asyncio.run(cycle_fn(offline=offline))
        active_orphans = list_resources(active_only=True, ledger_path=cycle_ledger)
    except _STUDENT_EXEC_ERRORS as exc:
        msg = f"FAIL ({type(exc).__name__}: {exc})"
        return (0, msg), (0, msg)
    finally:
        for obj, attr, orig_val in reversed(restores):
            setattr(obj, attr, orig_val)
        if created_tmp_dir is not None:
            if prev_ledger_env is None:
                os.environ.pop("ADK_LAB_LEDGER_PATH", None)
            else:
                os.environ["ADK_LAB_LEDGER_PATH"] = prev_ledger_env
            created_tmp_dir.cleanup()

    if not isinstance(out, Mapping):
        msg = f"FAIL (run_resumable_capstone_cycle returned non-mapping: {type(out).__name__})"
        return (0, msg), (0, msg)

    turns: list[dict[str, Any]] = trace["turns"]
    merged_deltas: dict[str, Any] = {}
    for t in turns:
        merged_deltas.update(t["state_deltas"])

    hitl_pause_and_resume_ok = False
    for idx, t1 in enumerate(turns):
        if (
            not t1["confirmation_requests"]
            or t1["published_after_turn"] != 0
            or t1["publish_tool_calls_in_turn"] != 0
        ):
            continue
        for cid, inv in t1["confirmation_requests"]:
            if not cid or not inv:
                continue
            for t2 in turns[idx + 1 :]:
                if (
                    str(t2["invocation_id_arg"] or "") == inv
                    and cid in t2["confirmed_call_ids"]
                    and t2["publish_tool_calls_in_turn"] >= 1
                    and t2["published_after_turn"] > t2["published_before_turn"]
                    and any(
                        isinstance(resp, Mapping) and resp.get("status") == "PUBLISHED"
                        for resp in t2["publish_tool_responses"]
                    )
                ):
                    hitl_pause_and_resume_ok = True
                    break
            if hitl_pause_and_resume_ok:
                break
        if hitl_pause_and_resume_ok:
            break

    published_side_effects = len(agent_mod.PUBLISHED_BRIEFS)
    runtime_r4_ok = (
        len(turns) >= 2
        and hitl_pause_and_resume_ok
        and trace["publish_tool_calls"] >= 1
        and trace["before_tool_calls"] >= 1
        and trace["before_tool_blocks"] >= 1
        and trace["after_tool_calls"] >= 1
        and trace["after_tool_redactions"] >= 1
        and merged_deltas.get("catalog_blocked") is True
        and merged_deltas.get("dlp_masked") is True
        and merged_deltas.get("workflow_stage") == "completed"
    )
    out_r4_ok = (
        out.get("confirmation_requested") is True
        and _safe_int(out.get("published_before_confirm"), -1) == 0
        and out.get("confirmation_resumed") is True
        and out.get("workflow_stage") == "completed"
        and out.get("catalog_blocked") is True
        and out.get("dlp_masked") is True
        and _safe_int(out.get("published_count"), -1) >= 1
        and published_side_effects >= 1
    )
    r4_ok = runtime_r4_ok and out_r4_ok
    r4 = (
        (
            20,
            (
                f"PASS (ADK InMemoryRunner Turn 1 paused with 0 premature publishes; Turn 2 resumed via "
                f"publish_daily_kpi_brief, agent.PUBLISHED_BRIEFS={published_side_effects}, "
                f"catalog_blocked=True, dlp_masked=True)"
            ),
        )
        if r4_ok
        else (
            0,
            (
                f"FAIL (adk_turns={len(turns)}, hitl_verified={hitl_pause_and_resume_ok}, "
                f"pub_tool_calls={trace['publish_tool_calls']}, bt_blocks={trace['before_tool_blocks']}, "
                f"at_redactions={trace['after_tool_redactions']}, published_side_effects={published_side_effects}, "
                f"runtime_r4_ok={runtime_r4_ok}, out_r4_ok={out_r4_ok})"
            ),
        )
    )

    raw_logs = out.get("audit_logs")
    logs = list(raw_logs) if isinstance(raw_logs, (list, tuple)) else []
    events_seen = {str(item.get("event", "")) for item in logs if isinstance(item, Mapping)}
    has_agent_field = any(bool(item.get("agent")) for item in logs if isinstance(item, Mapping))
    dur = _safe_float(out.get("last_run_duration_sec"), -1.0)

    real_logs: list[dict[str, Any]] = trace["emitted_logs"]
    real_events = {str(item.get("event", "")) for item in real_logs if isinstance(item, Mapping)}
    real_has_agent = any(bool(item.get("agent")) for item in real_logs if isinstance(item, Mapping))
    real_dur = _safe_float(merged_deltas.get("last_run_duration_sec"), -1.0)

    with tempfile.TemporaryDirectory(prefix="adk_capstone_teardown_probe_") as td:
        probe_ledger = Path(td) / ".adk_lab_state.json"
        proj = cfg.project_id or "my-project-id"
        record_resource(
            "bq_table",
            f"{proj}.adk_workshop.thelook_orders_copy",
            owner_tag="capstone_r5_probe",
            workshop="google-adk-intermediate",
            metadata={"project_id": proj, "dry_run": True},
            ledger_path=probe_ledger,
        )
        teardown_summary = teardown_owner(
            "capstone_r5_probe",
            workshop="google-adk-intermediate",
            config=cfg,
            dry_run=False,
            ledger_path=probe_ledger,
        )
        probe_remaining = _safe_int(teardown_summary.get("remaining_active"), -1)

    runtime_r5_ok = (
        trace["before_agent_calls"] >= 1
        and trace["after_agent_calls"] >= 1
        and "agent_start" in real_events
        and "agent_end" in real_events
        and real_has_agent
        and real_dur >= 0.0
    )
    r5_ok = (
        runtime_r5_ok
        and "agent_start" in events_seen
        and "agent_end" in events_seen
        and has_agent_field
        and dur >= 0.0
        and active_orphans == []
        and probe_remaining == 0
    )
    r5 = (
        (
            20,
            (
                f"PASS (real callbacks logged agent_start/agent_end, duration={dur}s, "
                f"0 active cycle orphans, teardown probe remaining=0)"
            ),
        )
        if r5_ok
        else (
            0,
            (
                f"FAIL (events={sorted(events_seen)}, real_events={sorted(real_events)}, "
                f"ba_calls={trace['before_agent_calls']}, aa_calls={trace['after_agent_calls']}, "
                f"has_agent={has_agent_field}, dur={dur}, real_dur={real_dur}, "
                f"orphans={len(active_orphans)}, probe_remaining={probe_remaining})"
            ),
        )
    )
    return r4, r5


def grade_target(target_path: Path, *, offline: bool = True) -> dict[str, Any]:
    """Run all five 20-point Stage 2 capstone rubrics against `target_path`."""
    if offline:
        cfg = AdkLabConfig.from_env(workshop_root=WORKSHOP_DIR)
        cfg.apply_warning_free_env()
    else:
        cfg = verify_gcp_preflight(
            required_apis=(
                "aiplatform.googleapis.com",
                "bigquery.googleapis.com",
                "dataplex.googleapis.com",
                "dlp.googleapis.com",
                "logging.googleapis.com",
            ),
            workshop_root=WORKSHOP_DIR,
        )
        cfg.apply_warning_free_env()

    # Load `agent` once so R1, the graded target module, and R4 share the exact same module state.
    agent_py = LESSON_DIR / "agent.py"
    agent_mod = _load_module_from_path("agent", agent_py)

    with offline_mode_context(offline):
        try:
            target_mod = _load_module_from_path("_capstone_grade_target", target_path.resolve())
        except _STUDENT_EXEC_ERRORS as exc:
            err_msg = f"FAIL (target import {type(exc).__name__}: {exc})"
            rubrics = [
                ("R1 — ADK 2.15 Workflow Topology & Budget", 0, 20, err_msg),
                ("R2 — Knowledge Catalog Metadata-First Guardrail", 0, 20, err_msg),
                ("R3 — Read-Only SQL & Cloud DLP (DLP-First Rule)", 0, 20, err_msg),
                ("R4 — HITL Confirmation Pause & Resume", 0, 20, err_msg),
                ("R5 — Cloud Logging Lifecycle & Zero-Orphan Cleanup", 0, 20, err_msg),
            ]
            return {"target": str(target_path), "total_score": 0, "max_score": 100, "rubrics": rubrics}
        r1 = _grade_r1_topology(agent_py, agent_mod)
        r2 = _grade_r2_catalog(target_mod, cfg, offline=offline)
        r3 = _grade_r3_sql_and_dlp(target_mod, cfg, offline=offline)
        r4, r5 = _grade_r4_and_r5_cycle(target_mod, agent_mod, cfg, offline=offline)

    rubrics = [
        ("R1 — ADK 2.15 Workflow Topology & Budget", r1[0], 20, r1[1]),
        ("R2 — Knowledge Catalog Metadata-First Guardrail", r2[0], 20, r2[1]),
        ("R3 — Read-Only SQL & Cloud DLP (DLP-First Rule)", r3[0], 20, r3[1]),
        ("R4 — HITL Confirmation Pause & Resume", r4[0], 20, r4[1]),
        ("R5 — Cloud Logging Lifecycle & Zero-Orphan Cleanup", r5[0], 20, r5[1]),
    ]
    total = sum(score for _, score, _, _ in rubrics)
    return {"target": str(target_path), "total_score": total, "max_score": 100, "rubrics": rubrics}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="100-point grader for Stage 2 Capstone l06_1.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Run grading deterministically with ScriptedLlm and adk_lab.fakes.",
    )
    parser.add_argument(
        "--target",
        default=str(LESSON_DIR / "solution.py"),
        help="Path or shorthand ('solution', 'exercise') to grade (default: solution.py).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    target_path = _resolve_target_path(args.target)
    if not target_path.is_file():
        print(f"[ERROR] Target file does not exist: {target_path}", file=sys.stderr)
        return 2

    offline = bool(args.offline or is_offline_mode())
    try:
        report = grade_target(target_path, offline=offline)
    except AdkPreflightError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        if exc.hint:
            print(exc.hint, file=sys.stderr)
        return exc.exit_code

    print(f"\n=== Stage 2 Capstone Grade Report ({target_path.name}) ===")
    for name, score, max_pts, detail in report["rubrics"]:
        print(f"  {name:<54} {score:>2}/{max_pts}  {detail}")
    total = report["total_score"]
    verdict = "PASS" if total == 100 else "FAIL"
    print(f"\nTOTAL SCORE: {total}/100 ({verdict})")
    return 0 if total == 100 else 1


if __name__ == "__main__":
    raise SystemExit(main())
