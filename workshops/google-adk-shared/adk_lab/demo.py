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
"""6-stage ADK lesson demo harness: preflight, build, run, inspect, break-it, cleanup."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import os
import sys
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import nullcontext
from pathlib import Path
from typing import Any

from adk_lab._offline_state import is_offline_mode, offline_mode_context
from adk_lab.config import AdkLabConfig, is_routed_vertex_model
from adk_lab.events import (
    collect_tool_calls,
    collect_tool_responses,
    collect_usage_tokens,
    extract_final_text,
    format_event_table,
)
from adk_lab.offline import (
    ScriptedLlm,
    patch_agent_models,
)
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.sanitizer import sanitize_dict, sanitize_text
from adk_lab.teardown import teardown_owner
from adk_lab.usage import estimate_usage_cost
from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.runners import InMemoryRunner
from google.genai import types

BuildFn = Callable[..., Any]
RunnerFn = Callable[[Any, list[str], RunConfig, AdkLabConfig, bool], Awaitable[dict[str, Any]]]
BreakItFn = Callable[..., Any]


def _set_model_attr(target: Any, model_obj: Any) -> bool:
    try:
        object.__setattr__(target, "model", model_obj)
        return True
    except (AttributeError, TypeError):
        try:
            target.model = model_obj
            return True
        except (AttributeError, TypeError):
            return False


def _has_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _http_options_has_base_url(http_options: Any) -> bool:
    if http_options is None:
        return False
    if isinstance(http_options, Mapping):
        return _has_non_empty_str(http_options.get("base_url"))
    return _has_non_empty_str(getattr(http_options, "base_url", None))


def _has_explicit_gemini_override(model_val: Any) -> bool:
    if model_val.client is not None or model_val.base_url is not None:
        return True
    kwargs = model_val.client_kwargs
    if not isinstance(kwargs, Mapping):
        return False
    if "location" in kwargs:
        return True
    if kwargs.get("vertexai") is False or kwargs.get("enterprise") is False:
        return True
    if _has_non_empty_str(kwargs.get("api_key")):
        return True
    return _http_options_has_base_url(kwargs.get("http_options"))


def _rebuild_gemini_with_client_kwargs(
    model_val: Any,
    merged_kwargs: dict[str, Any],
) -> Any:
    """Create a fresh Gemini instance with updated `client_kwargs` and zero stale caches."""
    model_cls = type(model_val)
    fields = getattr(model_cls, "model_fields", None)
    if isinstance(fields, Mapping):
        init_data: dict[str, Any] = {
            name: getattr(model_val, name)
            for name in fields
            if name != "client_kwargs"
        }
        extra = getattr(model_val, "model_extra", None)
        if isinstance(extra, Mapping):
            for key, val in extra.items():
                if key != "client_kwargs" and key not in init_data:
                    init_data[key] = val
        init_data["client_kwargs"] = merged_kwargs
        try:
            return model_cls(**init_data)
        except (TypeError, ValueError):
            pass

    copied = model_val.model_copy(update={"client_kwargs": merged_kwargs})
    copied_dict = getattr(copied, "__dict__", None)
    if isinstance(copied_dict, dict):
        for key in list(copied_dict):
            if key.startswith("_per_loop_") or key in {
                "_api_backend",
                "_live_api_version",
                "_base_url_and_api_version",
            }:
                copied_dict.pop(key, None)
    return copied


def bind_live_model_locations(
    target: Any,
    cfg: AdkLabConfig,
    *,
    env: Mapping[str, str] | None = None,
) -> list[tuple[str, str]]:
    """Bind per-agent Vertex AI endpoint locations without mutating `GOOGLE_CLOUD_LOCATION`.

    Global-endpoint Gemini models (e.g., `gemini-3.8-flash`) are bound to `global`
    via `Gemini(model=..., client_kwargs={"location": "global"})` when the active
    environment uses a regional or non-canonical `GOOGLE_CLOUD_LOCATION` (e.g.,
    `us-central1`, `GLOBAL`, `Global`, or whitespace-padded values). Regional-only
    models (`gemini-3.8-live`) are bound to `cfg.resource_region` when
    `GOOGLE_CLOUD_LOCATION` is `global`, unset, or non-canonical. Explicit `client`,
    `base_url`, `vertexai=False`, `enterprise=False`, `api_key`, `http_options`
    with `base_url`, and `client_kwargs["location"]` overrides on `Gemini`
    instances are preserved.
    """
    if target is None or not cfg.use_enterprise:
        return []

    active_env = os.environ if env is None else env
    env_loc = active_env.get("GOOGLE_CLOUD_LOCATION") or "global"
    visited: set[int] = set()
    visited_edges: set[int] = set()
    routed_seen: set[tuple[str, str]] = set()
    routed: list[tuple[str, str]] = []
    gemini_cls: Any = None

    def _get_gemini_cls() -> Any:
        nonlocal gemini_cls
        if gemini_cls is None:
            from google.adk.models import Gemini

            gemini_cls = Gemini
        return gemini_cls

    def _walk_edge_item(item: Any) -> None:
        if item is None or isinstance(item, (str, bytes, int, float, bool)):
            return
        item_id = id(item)
        if item_id in visited_edges:
            return
        visited_edges.add(item_id)
        if isinstance(item, (list, tuple, set)):
            for elem in item:
                _walk_edge_item(elem)
            return
        if isinstance(item, dict):
            for val in item.values():
                _walk_edge_item(val)
            return
        for edge_attr in (
            "from_node",
            "to_node",
            "route",
            "source",
            "target",
            "start",
            "end",
            "node",
            "router",
            "condition",
        ):
            sub = getattr(item, edge_attr, None)
            if sub is not None and not isinstance(sub, (str, bytes, int, float, bool)):
                _walk_edge_item(sub)
        _walk(item)

    def _walk(node: Any) -> None:
        if node is None or isinstance(node, (str, bytes, int, float, bool)):
            return
        obj_id = id(node)
        if obj_id in visited:
            return
        visited.add(obj_id)

        for attr_name in ("root_agent", "agent", "node", "_node", "_inner_node", "worker"):
            child = getattr(node, attr_name, None)
            if child is not None:
                _walk(child)

        if hasattr(node, "model"):
            model_val = getattr(node, "model", None)
            if isinstance(model_val, str) and is_routed_vertex_model(model_val):
                target_loc = cfg.model_location(model_val)
                if target_loc != env_loc:
                    g_cls = _get_gemini_cls()
                    if _set_model_attr(
                        node,
                        g_cls(model=model_val, client_kwargs={"location": target_loc}),
                    ):
                        pair = (model_val, target_loc)
                        if pair not in routed_seen:
                            routed_seen.add(pair)
                            routed.append(pair)
            elif model_val is not None and not isinstance(model_val, str):
                g_cls = _get_gemini_cls()
                if (
                    isinstance(model_val, g_cls)
                    and not _has_explicit_gemini_override(model_val)
                    and is_routed_vertex_model(model_val.model)
                ):
                    target_loc = cfg.model_location(model_val.model)
                    if target_loc != env_loc:
                        merged_kwargs = dict(model_val.client_kwargs or {})
                        merged_kwargs["location"] = target_loc
                        rebuilt = _rebuild_gemini_with_client_kwargs(model_val, merged_kwargs)
                        if _set_model_attr(node, rebuilt):
                            pair = (model_val.model, target_loc)
                            if pair not in routed_seen:
                                routed_seen.add(pair)
                                routed.append(pair)

        raw_tools = getattr(node, "tools", None)
        if isinstance(raw_tools, (list, tuple)):
            for tool in raw_tools:
                for tool_attr in ("agent", "node"):
                    inner = getattr(tool, tool_attr, None)
                    if inner is not None:
                        _walk(inner)

        subs = getattr(node, "sub_agents", None)
        if isinstance(subs, (list, tuple)):
            for sub in subs:
                _walk(sub)

        for collection_attr in ("sub_nodes", "nodes", "_nodes"):
            items = getattr(node, collection_attr, None)
            if isinstance(items, (list, tuple, set)):
                for sub_node in items:
                    _walk(sub_node)

        iter_static = getattr(node, "_iter_static_children", None)
        if callable(iter_static):
            try:
                static_children = list(iter_static())
            except (AttributeError, TypeError, ValueError):
                static_children = []
            for static_child in static_children:
                _walk(static_child)

        fn_self = getattr(getattr(node, "_func", None), "__self__", None)
        if fn_self is not None:
            _walk(fn_self)

        graph = getattr(node, "graph", None)
        if graph is not None:
            for gnode in getattr(graph, "nodes", None) or []:
                _walk(gnode)
            for gedge in getattr(graph, "edges", None) or []:
                _walk_edge_item(gedge)

        for edge in getattr(node, "edges", None) or []:
            _walk_edge_item(edge)

    _walk(target)
    return routed


def _invoke_stage_fn(
    fn: Callable[..., Any],
    cfg: AdkLabConfig,
    offline: bool,
) -> Any:
    """Invoke a stage callback (`build_fn` / `break_it_fn`) across supported signatures.

    Supports:
      - `fn(cfg, offline: bool = False)` (positional-or-keyword)
      - `fn(cfg, *, offline: bool = False)` (keyword-only `offline`)
      - `fn(offline: bool = False)` / `fn(*, offline: bool = False)` (no `cfg`)
      - `fn(_cfg, _offline)` / `lambda cfg, off: ...` (positional 2-arg)
    """
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return fn(cfg, offline=offline)

    params = list(sig.parameters.values())
    pos_params = [
        p
        for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    kw_only_names = {p.name for p in params if p.kind is inspect.Parameter.KEYWORD_ONLY}
    has_var_kw = any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params)
    has_var_pos = any(p.kind is inspect.Parameter.VAR_POSITIONAL for p in params)
    has_offline_kw = (
        "offline" in kw_only_names
        or any(
            p.name == "offline" and p.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
            for p in params
        )
        or has_var_kw
    )

    if "cfg" in kw_only_names and has_offline_kw and not pos_params:
        return fn(cfg=cfg, offline=offline)
    if (
        has_offline_kw
        and not has_var_pos
        and (
            len(pos_params) == 0
            or (len(pos_params) == 1 and pos_params[0].name == "offline")
        )
    ):
        return fn(offline=offline)
    if has_offline_kw:
        return fn(cfg, offline=offline)
    if len(pos_params) == 1 and not has_var_pos and pos_params[0].name in {"offline", "_offline"}:
        return fn(offline)
    return fn(cfg, offline)


def build_arg_parser(description: str) -> argparse.ArgumentParser:
    """Create the standardized CLI parser shared by all ADK lesson `demo.py` runners."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Run deterministically using ScriptedLlm and adk_lab.fakes (zero cloud calls).",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="Keep live cloud resources recorded in `.adk_lab_state.json` after Stage 6.",
    )
    parser.add_argument(
        "--max-llm-calls",
        type=int,
        default=12,
        help="Maximum LLM calls allowed via RunConfig(max_llm_calls=...) guardrail (default: 12).",
    )
    parser.add_argument(
        "--prompt",
        default="",
        help="Optional override prompt for Stage 3 execution.",
    )
    return parser


def evaluate_expectations(
    expect: Mapping[str, Any],
    *,
    events: Sequence[Any],
    final_text: str,
    state: Mapping[str, Any],
    extra: Mapping[str, Any] | None = None,
) -> list[str]:
    """Evaluate an `offline_script.json` `expect` contract and return failure messages."""
    failures: list[str] = []
    meta = dict(extra or {})
    tool_calls = collect_tool_calls(events)
    tool_responses = collect_tool_responses(events)
    called_names = {c["name"] for c in tool_calls}

    for needle in expect.get("final_contains", []):
        if str(needle).lower() not in final_text.lower():
            failures.append(f"Expected final_text to contain {needle!r}, got {final_text!r}")

    for needle in expect.get("final_not_contains", []):
        if str(needle).lower() in final_text.lower():
            failures.append(f"Expected final_text NOT to contain {needle!r}")

    for tool_name in expect.get("tools_called", []):
        if tool_name not in called_names:
            failures.append(f"Expected tool {tool_name!r} to be called; called={sorted(called_names)}")

    for tool_name in expect.get("tools_not_called", []):
        if tool_name in called_names:
            failures.append(f"Expected tool {tool_name!r} NOT to be called")

    blocked_tools = set(meta.get("tools_blocked", []))
    for resp in tool_responses:
        payload = resp.get("response")
        if isinstance(payload, Mapping) and ("error" in payload or payload.get("blocked")):
            blocked_tools.add(str(resp.get("name", "")))
    for tool_name in expect.get("tools_blocked", []):
        if tool_name not in blocked_tools:
            failures.append(f"Expected tool {tool_name!r} to be blocked; blocked={sorted(blocked_tools)}")

    if "transferred_to" in expect:
        want_target = str(expect["transferred_to"])
        transfer_targets = {
            str(c.get("args", {}).get("agent_name", ""))
            for c in tool_calls
            if c.get("name") == "transfer_to_agent"
        }
        authors = {str(getattr(e, "author", "")) for e in events}
        if want_target not in transfer_targets and want_target not in authors:
            failures.append(
                f"Expected transfer to {want_target!r}; transfers={sorted(transfer_targets)}, authors={sorted(authors)}"
            )

    if "route_taken" in expect:
        want_route = str(expect["route_taken"])
        observed_routes = {str(getattr(e, "route", "")) for e in events if getattr(e, "route", None)}
        if "route_taken" in meta:
            observed_routes.add(str(meta["route_taken"]))
        if want_route not in observed_routes:
            failures.append(f"Expected route {want_route!r}; observed={sorted(observed_routes)}")

    if "confirmation_requested" in expect:
        want_req = bool(expect["confirmation_requested"])
        saw_req = bool(meta.get("confirmation_requested")) or any(
            c.get("name") == "adk_request_confirmation" for c in tool_calls
        ) or any(
            bool(getattr(getattr(e, "actions", None), "requested_tool_confirmations", None))
            for e in events
        )
        if saw_req != want_req:
            failures.append(f"Expected confirmation_requested={want_req}, observed={saw_req}")

    if "confirmation_resumed" in expect:
        want_resumed = bool(expect["confirmation_resumed"])
        saw_resumed = bool(meta.get("confirmation_resumed")) or any(
            r.get("name") == "adk_request_confirmation" for r in tool_responses
        )
        if saw_resumed != want_resumed:
            failures.append(f"Expected confirmation_resumed={want_resumed}, observed={saw_resumed}")

    if "long_running_resumed" in expect:
        want_lro = bool(expect["long_running_resumed"])
        if "long_running_resumed" in meta:
            saw_lro = bool(meta["long_running_resumed"])
        else:
            lro_pause_idx: dict[str, int] = {}
            lro_pause_author: dict[str, str] = {}
            for idx, ev in enumerate(events):
                ev_author = str(getattr(ev, "author", "") or "").strip()
                for tid in getattr(ev, "long_running_tool_ids", None) or ():
                    tid_s = str(tid)
                    if tid_s not in lro_pause_idx:
                        lro_pause_idx[tid_s] = idx
                        if ev_author:
                            lro_pause_author[tid_s] = ev_author

            saw_lro = False
            if lro_pause_idx:
                for idx, ev in enumerate(events):
                    ev_author = str(getattr(ev, "author", "") or "").strip()
                    content = getattr(ev, "content", None)
                    for part in getattr(content, "parts", None) or ():
                        fr = getattr(part, "function_response", None)
                        if fr is None:
                            continue
                        fr_id = str(getattr(fr, "id", "") or "")
                        if fr_id not in lro_pause_idx or idx <= lro_pause_idx[fr_id]:
                            continue
                        pause_author = lro_pause_author.get(fr_id, "")
                        if pause_author and ev_author and ev_author == pause_author:
                            continue
                        payload = getattr(fr, "response", None)
                        status_val = (
                            str(payload.get("status", "")).strip().lower()
                            if isinstance(payload, Mapping)
                            else ""
                        )
                        if status_val in {"pending", "in_progress", "running"}:
                            continue
                        saw_lro = True
                        break
                    if saw_lro:
                        break
        if saw_lro != want_lro:
            failures.append(f"Expected long_running_resumed={want_lro}, observed={saw_lro}")

    for key in expect.get("state_keys", []):
        if key not in state:
            failures.append(f"Expected state key {key!r} to exist; keys={sorted(state.keys())}")

    for key, expected_val in dict(expect.get("state_equals", {})).items():
        if state.get(key) != expected_val:
            failures.append(f"Expected state[{key!r}] == {expected_val!r}, got {state.get(key)!r}")

    if "min_events" in expect:
        min_ev = int(expect["min_events"])
        if len(events) < min_ev:
            failures.append(f"Expected at least {min_ev} event(s), got {len(events)}")

    if "max_parallel_workers" in expect:
        cap = int(expect["max_parallel_workers"])
        observed_max = int(meta.get("max_parallel_workers", 0))
        if observed_max > cap:
            failures.append(f"Observed parallel workers {observed_max} exceeded cap {cap}")

    for bool_flag in ("dlp_masked", "catalog_blocked", "pubsub_acked", "eventarc_published"):
        if bool_flag in expect:
            want_val = bool(expect[bool_flag])
            got_val = bool(meta.get(bool_flag, False))
            if got_val != want_val:
                failures.append(f"Expected {bool_flag}={want_val}, got {got_val}")

    return failures


async def _default_run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    *,
    app_name: str,
    user_id: str = "learner_01",
    session_id: str = "session_01",
) -> dict[str, Any]:
    if isinstance(target, App):
        runner = InMemoryRunner(app=target)
        resolved_app_name = target.name
    else:
        runner = InMemoryRunner(agent=target, app_name=app_name)
        resolved_app_name = app_name

    await runner.session_service.create_session(
        app_name=resolved_app_name,
        user_id=user_id,
        session_id=session_id,
    )

    all_events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=msg,
            run_config=run_config,
        ):
            all_events.append(event)

    session = await runner.session_service.get_session(
        app_name=resolved_app_name,
        user_id=user_id,
        session_id=session_id,
    )
    state = dict(getattr(session, "state", None) or {})
    return {"events": all_events, "state": state, "extra": {}}


async def run_lesson_demo_async(
    *,
    lesson_name: str,
    lesson_dir: Path | str,
    build_fn: BuildFn,
    prompts: Sequence[str],
    owner_tag: str | None = None,
    runner_fn: RunnerFn | None = None,
    break_it_fn: BreakItFn | None = None,
    required_apis: Sequence[str] = (),
    argv: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Execute the standardized 6-stage ADK lesson demo lifecycle."""
    parser = build_arg_parser(f"Run ADK lesson demo: {lesson_name}")
    cli_argv = list(sys.argv[1:]) if argv is None else list(argv)
    args = parser.parse_args(cli_argv)
    ldir = Path(lesson_dir).resolve()
    tag = owner_tag or f"lesson:{lesson_name}"

    offline = bool(args.offline or is_offline_mode())
    active_prompts = [args.prompt] if args.prompt.strip() else list(prompts)

    offline_ctx = offline_mode_context(True) if offline else nullcontext()
    with offline_ctx:
        # ------------------------------------------------------------------
        # Stage 1 — Preflight
        # ------------------------------------------------------------------
        print(f"\n=== Stage 1 — Preflight ({lesson_name}) ===")
        if offline:
            cfg = AdkLabConfig.from_env()
            print(f"[offline] Running `{lesson_name}` in deterministic offline mode (zero GCP calls).")
        else:
            try:
                cfg = verify_gcp_preflight(
                    required_apis=required_apis if required_apis else (),
                    check_live_apis=bool(required_apis),
                )
            except AdkPreflightError as exc:
                print(f"[ERROR] {exc}", file=sys.stderr)
                if exc.hint:
                    print(exc.hint, file=sys.stderr)
                raise SystemExit(exc.exit_code) from exc
            print(
                f"[live] Preflight OK | project={cfg.masked_project_id} "
                f"| location={cfg.location} | model={cfg.gemini_model}"
            )

        script_data: dict[str, Any] = {}
        script_path = ldir / "offline_script.json"
        if offline and script_path.is_file():
            script_data = json.loads(script_path.read_text(encoding="utf-8"))

        run_config = RunConfig(max_llm_calls=max(1, int(args.max_llm_calls)))
        result_summary: dict[str, Any] = {}

        try:
            # --------------------------------------------------------------
            # Stage 2 — Build
            # --------------------------------------------------------------
            print(f"\n=== Stage 2 — Build ({lesson_name}) ===")
            target = _invoke_stage_fn(build_fn, cfg, offline)
            if offline:
                llm = ScriptedLlm(script_data=script_data)
                patch_agent_models(target, llm)
                print(f"[offline] Attached ScriptedLlm ({script_path.name if script_path.is_file() else 'default'}).")
            else:
                routed_models = bind_live_model_locations(target, cfg)
                print(f"[live] Built `{type(target).__name__}` with model `{cfg.gemini_model}`.")
                if routed_models:
                    summary = ", ".join(f"{model} -> {loc}" for model, loc in routed_models)
                    print(
                        f"[live] Routed Vertex AI model endpoint(s): {summary} "
                        f"(regional GCP resources remain in `{cfg.resource_region}`)."
                    )

            # --------------------------------------------------------------
            # Stage 3 — Run
            # --------------------------------------------------------------
            print(f"\n=== Stage 3 — Run ({lesson_name}) ===")
            if runner_fn is not None:
                run_out = await runner_fn(target, active_prompts, run_config, cfg, offline)
            else:
                run_out = await _default_run_turns(
                    target,
                    active_prompts,
                    run_config,
                    app_name=lesson_name,
                )

            events = list(run_out.get("events", []))
            state = dict(run_out.get("state", {}))
            extra = dict(run_out.get("extra", {}))
            final_text = extract_final_text(events)

            # --------------------------------------------------------------
            # Stage 4 — Inspect
            # --------------------------------------------------------------
            print(f"\n=== Stage 4 — Inspect ({lesson_name}) ===")
            print(format_event_table(events, sanitize_project_id=cfg.project_id))
            safe_final = sanitize_text(final_text, project_id=cfg.project_id, mode="mask")
            print(f"\nFinal Response:\n{safe_final}")
            if state:
                safe_state = sanitize_dict(state, project_id=cfg.project_id, mode="mask")
                print(f"Final State: {json.dumps(safe_state, default=str, sort_keys=True)}")

            usage_totals = collect_usage_tokens(events)
            model_label = "scripted-offline-llm" if offline else cfg.gemini_model
            usage_report = estimate_usage_cost(
                model_label,
                prompt_tokens=usage_totals["prompt_token_count"],
                candidate_tokens=usage_totals["candidates_token_count"],
                cached_tokens=usage_totals["cached_content_token_count"],
            )
            print(f"Usage: {usage_report.format_summary()}")

            expect_block = script_data.get("expect")
            if offline and isinstance(expect_block, Mapping) and expect_block:
                failures = evaluate_expectations(
                    expect_block,
                    events=events,
                    final_text=final_text,
                    state=state,
                    extra=extra,
                )
                if failures:
                    print("[FAIL] Offline expectation checks failed:", file=sys.stderr)
                    for failure in failures:
                        print(f"  - {failure}", file=sys.stderr)
                    raise SystemExit(1)
                print("[offline] All offline_script.json expectations passed.")

            # --------------------------------------------------------------
            # Stage 5 — Break-It
            # --------------------------------------------------------------
            print(f"\n=== Stage 5 — Break-It ({lesson_name}) ===")
            break_it_result: Any = None
            if break_it_fn is not None:
                maybe_coro = _invoke_stage_fn(break_it_fn, cfg, offline)
                break_it_result = await maybe_coro if asyncio.iscoroutine(maybe_coro) else maybe_coro
                if break_it_result is not None:
                    print(sanitize_text(str(break_it_result), project_id=cfg.project_id, mode="mask"))
            else:
                prefix = "[offline] " if offline else ""
                print(f"{prefix}No custom break-it hook configured for this lesson.")

            result_summary = {
                "lesson": lesson_name,
                "offline": offline,
                "events": events,
                "final_text": safe_final,
                "state": state,
                "usage": usage_report,
                "break_it": break_it_result,
            }
            return result_summary
        finally:
            # --------------------------------------------------------------
            # Stage 6 — Cleanup
            # --------------------------------------------------------------
            print(f"\n=== Stage 6 — Cleanup ({lesson_name}) ===")
            if offline:
                print("[offline] No live cloud resources created; ledger cleanup skipped.")
            elif args.keep:
                print(f"[live] --keep set; leaving resources under `{tag}` in `.adk_lab_state.json`.")
            else:
                cleanup = teardown_owner(tag, config=cfg, dry_run=False)
                print(
                    f"[live] Teardown complete for `{tag}` | "
                    f"deleted={len(cleanup['deleted'])} | errors={len(cleanup['errors'])} | "
                    f"remaining_active={cleanup['remaining_active']}"
                )


def run_lesson_demo(
    *,
    lesson_name: str,
    lesson_dir: Path | str,
    build_fn: BuildFn,
    prompts: Sequence[str],
    owner_tag: str | None = None,
    runner_fn: RunnerFn | None = None,
    break_it_fn: BreakItFn | None = None,
    required_apis: Sequence[str] = (),
    argv: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Synchronous entry point wrapping `run_lesson_demo_async`."""
    return asyncio.run(
        run_lesson_demo_async(
            lesson_name=lesson_name,
            lesson_dir=lesson_dir,
            build_fn=build_fn,
            prompts=prompts,
            owner_tag=owner_tag,
            runner_fn=runner_fn,
            break_it_fn=break_it_fn,
            required_apis=required_apis,
            argv=argv,
        )
    )
