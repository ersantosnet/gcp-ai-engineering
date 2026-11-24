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
"""Explicit offline gate and `ScriptedLlm` v2 for deterministic ADK 2.15 testing."""

from __future__ import annotations

import inspect
import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from google.adk.models.base_llm import BaseLlm, LlmCapabilities
from google.adk.models.base_llm_connection import BaseLlmConnection
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from adk_lab._offline_state import (
    OfflineModeRequiredError,
    activate_offline_mode,
    is_offline_mode,
    offline_mode_context,
)

__all__ = [
    "OfflineModeRequiredError",
    "ScriptedLlm",
    "activate_offline_mode",
    "is_offline_mode",
    "offline_mode_context",
    "patch_agent_models",
]


class ScriptedLlm(BaseLlm):
    """Deterministic ADK 2.15 `BaseLlm` driven by `offline_script.json`.

    Guarantees:
      - Declares `capabilities = LlmCapabilities(output_schema_and_tools=True)`
        (zero ADK 2.15 `FutureWarning`).
      - Emits `cached_content_token_count=0` by default (zero fabricated cache hits)
        unless a turn explicitly sets `"usage": {"cached_content_token_count": ...}`.
      - Supports per-agent turn scripts (`turns_by_agent`), `function_call`,
        `function_calls`, `transfer_to_agent`, confirmation and LRO resume cycles,
        structured JSON schemas, and bidirectional `run_live()`.
    """

    model: str = "scripted-offline-llm"
    script_data: dict[str, Any] = Field(default_factory=dict)
    turn_counter: int = 0
    agent_turn_counters: dict[str, int] = Field(default_factory=dict)
    called_tools: set[str] = Field(default_factory=set)

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=True)

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"scripted-.*"]

    def _default_value_for_param(self, pname: str, type_str: str, user_text: str) -> Any:
        t = type_str.lower()
        p = pname.lower()
        if "int" in t or "integer" in t:
            return 10 if "limit" in p else 1
        if "float" in t or "number" in t:
            return 100.0
        if "bool" in t or "boolean" in t:
            return True
        if "list" in t or "array" in t:
            return ["sample"]
        if "dict" in t or "object" in t:
            return {"key": "value"}
        if "sql" in p:
            return "SELECT category, COUNT(*) AS orders FROM orders GROUP BY category LIMIT 5"
        if "table" in p:
            return "adk_workshop.thelook_orders_copy"
        if "category" in p:
            return "Outerwear & Coats"
        if "query" in p or "prompt" in p or "text" in p or "request" in p:
            return user_text or "sample query"
        return "sample"

    def _build_default_tool_args(
        self,
        tool_name: str,
        tool_obj: Any,
        user_text: str,
    ) -> dict[str, Any]:
        configured_args = self.script_data.get("tool_args", {}).get(tool_name)
        if isinstance(configured_args, dict):
            return dict(configured_args)

        func = getattr(tool_obj, "func", None)
        if func is not None and callable(func):
            sig = inspect.signature(func)
            args: dict[str, Any] = {}
            for pname, param in sig.parameters.items():
                if pname in {"tool_context", "context", "self"}:
                    continue
                if param.default is not inspect.Parameter.empty:
                    continue
                args[pname] = self._default_value_for_param(pname, str(param.annotation), user_text)
            return args

        decl_fn = getattr(tool_obj, "_get_declaration", None)
        if callable(decl_fn):
            try:
                decl = decl_fn()
                if decl is not None:
                    params = getattr(decl, "parameters", None)
                    if params is not None and getattr(params, "properties", None):
                        required = set(getattr(params, "required", None) or params.properties.keys())
                        return {
                            k: self._default_value_for_param(k, str(getattr(v, "type", "string")), user_text)
                            for k, v in params.properties.items()
                            if k in required
                        }
                    raw_schema = getattr(decl, "parameters_json_schema", None)
                    if isinstance(raw_schema, dict) and "properties" in raw_schema:
                        required = set(raw_schema.get("required") or raw_schema["properties"].keys())
                        return {
                            k: self._default_value_for_param(k, str(v.get("type", "string")), user_text)
                            for k, v in raw_schema["properties"].items()
                            if k in required
                        }
            except Exception:
                pass
        return {}

    def _build_schema_json(self, schema: Any) -> str | None:
        if schema is None:
            return None
        if "schema_response" in self.script_data:
            val = self.script_data["schema_response"]
            return json.dumps(val) if not isinstance(val, str) else val
        try:
            if hasattr(schema, "model_fields"):
                dummy: dict[str, Any] = {}
                for fname, finfo in schema.model_fields.items():
                    if (
                        finfo.default is not None
                        and finfo.default.__class__.__name__ != "PydanticUndefinedType"
                    ):
                        dummy[fname] = finfo.default
                    else:
                        dummy[fname] = self._default_value_for_param(
                            fname, str(finfo.annotation), "sample"
                        )
                return json.dumps(dummy)
        except Exception:
            pass
        return None

    def _build_usage(self, turn_spec: dict[str, Any] | None = None) -> types.GenerateContentResponseUsageMetadata:
        override = (turn_spec or {}).get("usage")
        if isinstance(override, dict):
            prompt_tokens = int(override.get("prompt_token_count", 48))
            cand_tokens = int(override.get("candidates_token_count", 24))
            cached_tokens = int(override.get("cached_content_token_count", 0))
            total_tokens = int(override.get("total_token_count", prompt_tokens + cand_tokens))
            return types.GenerateContentResponseUsageMetadata(
                prompt_token_count=prompt_tokens,
                candidates_token_count=cand_tokens,
                cached_content_token_count=cached_tokens,
                total_token_count=total_tokens,
            )
        # Never fabricate cached tokens by default
        return types.GenerateContentResponseUsageMetadata(
            prompt_token_count=48,
            candidates_token_count=24,
            cached_content_token_count=0,
            total_token_count=72,
        )

    def _select_turn_spec(self, llm_request: LlmRequest) -> dict[str, Any] | None:
        turns_by_agent = self.script_data.get("turns_by_agent")
        if isinstance(turns_by_agent, dict) and turns_by_agent:
            cfg = getattr(llm_request, "config", None)
            sys_instr = str(getattr(cfg, "system_instruction", "") or "")
            # Match longest agent key present in the system instruction
            for agent_key in sorted(turns_by_agent.keys(), key=len, reverse=True):
                if agent_key and agent_key in sys_instr:
                    agent_turns = turns_by_agent[agent_key]
                    idx = self.agent_turn_counters.get(agent_key, 0)
                    self.agent_turn_counters[agent_key] = idx + 1
                    if idx < len(agent_turns):
                        return dict(agent_turns[idx])
                    return None

        turns = self.script_data.get("turns", [])
        if self.turn_counter <= len(turns):
            return dict(turns[self.turn_counter - 1])
        return None

    def _render_turn_response(self, turn_spec: dict[str, Any]) -> LlmResponse:
        usage = self._build_usage(turn_spec)
        custom_meta = turn_spec.get("custom_metadata")

        if "transfer_to_agent" in turn_spec:
            target = str(turn_spec["transfer_to_agent"])
            part = types.Part.from_function_call(
                name="transfer_to_agent",
                args={"agent_name": target},
            )
            return LlmResponse(
                content=types.Content(role="model", parts=[part]),
                usage_metadata=usage,
                custom_metadata=custom_meta if isinstance(custom_meta, dict) else None,
                partial=False,
                turn_complete=True,
            )

        if "function_calls" in turn_spec:
            parts = [
                types.Part.from_function_call(name=fc["name"], args=dict(fc.get("args", {})))
                for fc in turn_spec["function_calls"]
            ]
            return LlmResponse(
                content=types.Content(role="model", parts=parts),
                usage_metadata=usage,
                custom_metadata=custom_meta if isinstance(custom_meta, dict) else None,
                partial=False,
                turn_complete=True,
            )

        if "function_call" in turn_spec:
            fc = turn_spec["function_call"]
            part = types.Part.from_function_call(
                name=fc["name"],
                args=dict(fc.get("args", {})),
            )
            return LlmResponse(
                content=types.Content(role="model", parts=[part]),
                usage_metadata=usage,
                custom_metadata=custom_meta if isinstance(custom_meta, dict) else None,
                partial=False,
                turn_complete=True,
            )

        if "schema_json" in turn_spec or "json" in turn_spec:
            payload = turn_spec.get("schema_json", turn_spec.get("json"))
            serialized = json.dumps(payload) if not isinstance(payload, str) else payload
            return LlmResponse(
                content=types.Content(role="model", parts=[types.Part.from_text(text=serialized)]),
                usage_metadata=usage,
                custom_metadata=custom_meta if isinstance(custom_meta, dict) else None,
                partial=False,
                turn_complete=True,
            )

        text = str(turn_spec.get("text", "[offline] Scripted turn complete."))
        return LlmResponse(
            content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
            usage_metadata=usage,
            custom_metadata=custom_meta if isinstance(custom_meta, dict) else None,
            partial=False,
            turn_complete=True,
        )

    async def generate_content_async(
        self,
        llm_request: LlmRequest,
        stream: bool = False,
    ) -> AsyncGenerator[LlmResponse, None]:
        self._maybe_append_user_content(llm_request)
        self.turn_counter += 1

        user_text = ""
        last_func_responses: list[Any] = []
        for content in reversed(llm_request.contents or []):
            for part in content.parts or []:
                if getattr(part, "function_response", None) is not None and not last_func_responses:
                    last_func_responses.append(part.function_response)
                if getattr(part, "text", None) and content.role == "user" and not user_text:
                    user_text = str(part.text)

        turn_spec = self._select_turn_spec(llm_request)
        if turn_spec is not None:
            yield self._render_turn_response(turn_spec)
            return

        usage = self._build_usage()
        tools_dict = getattr(llm_request, "tools_dict", None) or {}
        if not last_func_responses and tools_dict and self.script_data.get("call_tools", True):
            for tname, tobj in tools_dict.items():
                if tname in self.called_tools or tname in {"transfer_to_agent", "google_search"}:
                    continue
                self.called_tools.add(tname)
                targs = self._build_default_tool_args(tname, tobj, user_text)
                part = types.Part.from_function_call(name=tname, args=targs)
                yield LlmResponse(
                    content=types.Content(role="model", parts=[part]),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
                return

        cfg = getattr(llm_request, "config", None)
        resp_schema = getattr(cfg, "response_schema", None) if cfg else None
        schema_json = self._build_schema_json(resp_schema)
        if schema_json is not None:
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part.from_text(text=schema_json)]),
                usage_metadata=usage,
                partial=False,
                turn_complete=True,
            )
            return

        default_final = self.script_data.get(
            "final_response",
            f"[offline] Processed request: {user_text[:120]}",
        )
        summary = str(default_final)
        if not summary.startswith("[offline]"):
            summary = f"[offline] {summary}"
        if last_func_responses:
            fr = last_func_responses[0]
            resp_payload = getattr(fr, "response", {})
            summary = f"{summary}\n[offline] Tool output ({fr.name}): {json.dumps(resp_payload, default=str)[:300]}"

        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
            usage_metadata=usage,
            partial=False,
            turn_complete=True,
        )

    @asynccontextmanager
    async def connect(self, llm_request: LlmRequest) -> AsyncGenerator[BaseLlmConnection, None]:
        conn = _ScriptedLlmConnection(self, llm_request)
        try:
            yield conn
        finally:
            await conn.close()


class _ScriptedLlmConnection(BaseLlmConnection):
    """Deterministic `BaseLlmConnection` for `runner.run_live()` in offline mode."""

    def __init__(self, llm: ScriptedLlm, llm_request: LlmRequest) -> None:
        self._llm = llm
        self._llm_request = llm_request
        self._history: list[types.Content] = list(llm_request.contents or [])
        self._responded = False

    async def send_history(self, history: list[types.Content]) -> None:
        self._history = list(history)

    async def send_content(self, content: types.Content) -> None:
        self._history.append(content)

    async def send_realtime(self, blob: types.Blob) -> None:
        return None

    async def receive(self) -> AsyncGenerator[LlmResponse, None]:
        if self._responded:
            return
        self._responded = True
        usage = self._llm._build_usage()
        live_items = self._llm.script_data.get("live_responses")
        if isinstance(live_items, list) and live_items:
            for item in live_items:
                text = str(item)
                if not text.startswith("[offline]"):
                    text = f"[offline] {text}"
                yield LlmResponse(
                    content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
            return

        text = str(
            self._llm.script_data.get(
                "final_response",
                "[offline] Live voice session connected; TheLook KPI summary ready.",
            )
        )
        if not text.startswith("[offline]"):
            text = f"[offline] {text}"
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
            usage_metadata=usage,
            partial=False,
            turn_complete=True,
        )

    async def close(self) -> None:
        return None


def _offline_remote_mcp_stub(query: str = "top categories") -> dict[str, str]:
    """Labeled offline stand-in replacing remote HTTP MCP toolsets in offline mode."""
    return {
        "mode": "[offline]",
        "query": query,
        "result": "[offline] TheLook top category: Outerwear & Coats ($142,800)",
    }


_REMOTE_CODE_EXECUTORS: frozenset[str] = frozenset({
    "BuiltInCodeExecutor",
    "VertexAiCodeExecutor",
    "AgentEngineSandboxCodeExecutor",
    "CloudRunSandboxCodeExecutor",
})

_REMOTE_GROUNDING_TOOLS: frozenset[str] = frozenset({
    "GoogleSearchTool",
    "GoogleMapsGroundingTool",
    "VertexAiSearchTool",
    "VertexAiRagRetrieval",
})


def _walk_edge_item(
    item: Any,
    scripted_llm: ScriptedLlm,
    visited: set[int],
) -> None:
    """Recursively traverse workflow edge definitions (Edge objects, tuples, lists, routing dicts)."""
    if item is None or isinstance(item, (str, bytes, int, float, bool)):
        return
    if isinstance(item, dict):
        for val in item.values():
            _walk_edge_item(val, scripted_llm, visited)
        return
    if isinstance(item, (tuple, list, set)):
        for elem in item:
            _walk_edge_item(elem, scripted_llm, visited)
        return
    from_node = getattr(item, "from_node", None)
    to_node = getattr(item, "to_node", None)
    if from_node is not None or to_node is not None:
        if from_node is not None:
            _walk_edge_item(from_node, scripted_llm, visited)
        if to_node is not None:
            _walk_edge_item(to_node, scripted_llm, visited)
        return
    patch_agent_models(item, scripted_llm, visited)


def patch_agent_models(
    target: Any,
    scripted_llm: ScriptedLlm,
    visited: set[int] | None = None,
) -> None:
    """Recursively attach `scripted_llm` across Apps, Agents, AgentTools, NodeTools, and Workflows.

    Refuses to run unless offline mode is explicitly active (`--offline` / `ADK_OFFLINE=1`).
    """
    if not is_offline_mode():
        raise OfflineModeRequiredError(
            "Refusing to patch agent models with ScriptedLlm outside offline mode. "
            "Pass --offline or call adk_lab.offline.activate_offline_mode(True)."
        )
    if target is None or isinstance(target, (str, bytes, int, float, bool)):
        return
    if visited is None:
        visited = set()
    obj_id = id(target)
    if obj_id in visited:
        return
    visited.add(obj_id)

    # Walk App.root_agent and wrapped single-target attributes (AgentTool, NodeTool, ParallelWorker, Node)
    for attr_name in ("root_agent", "agent", "node", "_node", "_inner_node", "worker"):
        child = getattr(target, attr_name, None)
        if child is not None:
            patch_agent_models(child, scripted_llm, visited)

    if hasattr(target, "model"):
        try:
            object.__setattr__(target, "model", scripted_llm)
        except Exception:
            try:
                target.model = scripted_llm
            except Exception:
                pass

    # Disable remote-only code executors in offline mode
    code_exec = getattr(target, "code_executor", None)
    if code_exec is not None and code_exec.__class__.__name__ in _REMOTE_CODE_EXECUTORS:
        try:
            object.__setattr__(target, "code_executor", None)
        except Exception:
            pass

    # Walk tools, stripping remote-only grounding / remote HTTP MCP while keeping local tools
    raw_tools = getattr(target, "tools", None)
    if isinstance(raw_tools, (list, tuple)):
        adapted_tools: list[Any] = []
        for tool in raw_tools:
            t_cls = tool.__class__.__name__
            if t_cls in _REMOTE_GROUNDING_TOOLS:
                continue
            if t_cls.lower() == "mcptoolset":
                conn = getattr(tool, "_connection_params", None)
                conn_cls = conn.__class__.__name__ if conn is not None else ""
                if conn_cls in {"SseConnectionParams", "StreamableHTTPConnectionParams"}:
                    adapted_tools.append(_offline_remote_mcp_stub)
                    continue
            inner_agent = getattr(tool, "agent", None)
            if inner_agent is not None:
                patch_agent_models(inner_agent, scripted_llm, visited)
            inner_node = getattr(tool, "node", None)
            if inner_node is not None:
                patch_agent_models(inner_node, scripted_llm, visited)
            adapted_tools.append(tool)
        if isinstance(raw_tools, list):
            try:
                object.__setattr__(target, "tools", adapted_tools)
            except Exception:
                pass

    # Walk sub_agents (skipping RemoteA2aAgent which requires a live HTTP A2A endpoint)
    subs = getattr(target, "sub_agents", None)
    if isinstance(subs, (list, tuple)):
        adapted_subs: list[Any] = []
        for sub in subs:
            if sub.__class__.__name__ == "RemoteA2aAgent":
                continue
            patch_agent_models(sub, scripted_llm, visited)
            adapted_subs.append(sub)
        if isinstance(subs, list):
            try:
                object.__setattr__(target, "sub_agents", adapted_subs)
            except Exception:
                pass

    # Walk Workflow nodes, sub_nodes, static children, graph nodes/edges, FunctionNode closures, and edges
    for collection_attr in ("sub_nodes", "nodes", "_nodes"):
        items = getattr(target, collection_attr, None)
        if isinstance(items, (list, tuple, set)):
            for node_obj in items:
                patch_agent_models(node_obj, scripted_llm, visited)

    iter_static_children = getattr(target, "_iter_static_children", None)
    if callable(iter_static_children):
        try:
            for static_child in iter_static_children():
                patch_agent_models(static_child, scripted_llm, visited)
        except Exception:
            pass

    fn_self = getattr(getattr(target, "_func", None), "__self__", None)
    if fn_self is not None:
        patch_agent_models(fn_self, scripted_llm, visited)

    graph = getattr(target, "graph", None)
    if graph is not None:
        for gnode in getattr(graph, "nodes", None) or []:
            patch_agent_models(gnode, scripted_llm, visited)
        for gedge in getattr(graph, "edges", None) or []:
            _walk_edge_item(gedge, scripted_llm, visited)

    for edge in getattr(target, "edges", None) or []:
        _walk_edge_item(edge, scripted_llm, visited)
