#!/usr/bin/env python3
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
"""Deterministic Offline `BaseLlm` & Preflight Runner for Google ADK Workshops.

Temporary backwards-compatibility shim for un-migrated legacy `agent_noweb.py`
runners; new lessons use `adk_lab.offline` and `adk_lab.demo`.

Provides:
1. `ScriptedLlm(BaseLlm)`: Exercises the real ADK `Runner` / `InMemoryRunner` loop,
   real `FunctionTool` / `ToolContext` execution, real callbacks, and real `Workflow`
   edges offline using per-lesson `offline_script.json` fixtures.
2. `configure_adk_execution(...)`: Enforces fail-fast preflight credential validation
   (exits with code 2 when credentials are missing and `--offline` / `ADK_OFFLINE=1`
   is not enabled) and attaches `ScriptedLlm` across an agent tree when offline.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import inspect
import json
import os
import sys
from pathlib import Path
from typing import Any

from google.adk.models.base_llm import BaseLlm
from google.adk.models.base_llm_connection import BaseLlmConnection
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

try:
    from google.adk.models.base_llm import LlmCapabilities  # type: ignore[attr-defined]
except ImportError:
    try:
        from google.adk.models.llm_capabilities import LlmCapabilities  # type: ignore[no-redef]
    except ImportError:
        LlmCapabilities = None  # type: ignore[assignment]


class ScriptedLlm(BaseLlm):
    """Deterministic `BaseLlm` implementation driven by `offline_script.json`."""

    model: str = "scripted-offline-llm"
    script_data: dict[str, Any] = Field(default_factory=dict)
    turn_counter: int = 0
    called_tools: set[str] = Field(default_factory=set)

    if LlmCapabilities is not None:

        @property
        def capabilities(self) -> Any:
            return LlmCapabilities(output_schema_and_tools=True)

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"scripted-.*"]

    def _default_value_for_param(self, pname: str, type_str: str, user_text: str) -> Any:
        t = type_str.lower()
        p = pname.lower()
        if "int" in t or "integer" in t:
            return 5 if "year" in p or "term" in p else 100
        if "float" in t or "number" in t:
            return 5.0 if "rate" in p else 1000.0
        if "bool" in t or "boolean" in t:
            return True
        if "list" in t or "array" in t:
            return ["sample_contract.txt"] if "artifact" in p or "file" in p else ["sample"]
        if "dict" in t or "object" in t:
            return {"key": "value"}
        if "customer" in p:
            return "CUST-1001"
        if "sku" in p:
            return "SKU-PIXEL-9"
        if "file" in p:
            return "sample_contract.txt"
        if "city" in p or "location" in p:
            return "Tokyo"
        if "from" in p or "base" in p:
            return "EUR"
        if "to" in p or "target" in p:
            return "USD"
        if "service" in p:
            return "payment-gateway"
        if "region" in p:
            return "us-central1"
        if "request" in p or "query" in p or "prompt" in p or "text" in p:
            return user_text or "sample query"
        return "sample"

    def _build_default_tool_args(self, tool_name: str, tool_obj: Any, user_text: str) -> dict[str, Any]:
        configured_args = self.script_data.get("tool_args", {}).get(tool_name)
        if isinstance(configured_args, dict):
            return dict(configured_args)

        func = getattr(tool_obj, "func", None)
        if func is not None and callable(func):
            sig = inspect.signature(func)
            args: dict[str, Any] = {}
            for pname, param in list(sig.parameters.items()):
                if pname in {"tool_context", "context", "self"}:
                    continue
                if param.default is not inspect.Parameter.empty:
                    continue
                args[pname] = self._default_value_for_param(pname, str(param.annotation), user_text)
            return args

        # Inspect _get_declaration() for McpTool, AgentTool, OpenAPITool, etc.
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
                    if finfo.default is not None and finfo.default.__class__.__name__ != "PydanticUndefinedType":
                        dummy[fname] = finfo.default
                    else:
                        dummy[fname] = self._default_value_for_param(fname, str(finfo.annotation), "sample")
                return json.dumps(dummy)
        except Exception:
            pass
        return None

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        self._maybe_append_user_content(llm_request)
        self.turn_counter += 1

        sys_instr = str(getattr(getattr(llm_request, "config", None), "system_instruction", "") or "")
        cached_tokens = 4096 if (self.turn_counter >= 2 and len(sys_instr) >= 4000) else 0
        usage = types.GenerateContentResponseUsageMetadata(
            prompt_token_count=4200 if cached_tokens else 42,
            candidates_token_count=28,
            total_token_count=4228 if cached_tokens else 70,
            cached_content_token_count=cached_tokens,
        )

        user_text = ""
        last_func_responses: list[Any] = []
        for content in reversed(llm_request.contents or []):
            for part in content.parts or []:
                if getattr(part, "function_response", None) is not None and not last_func_responses:
                    last_func_responses.append(part.function_response)
                if getattr(part, "text", None) and content.role == "user" and not user_text:
                    user_text = part.text

        turns = self.script_data.get("turns", [])
        if self.turn_counter <= len(turns):
            turn_spec = turns[self.turn_counter - 1]
            if "function_calls" in turn_spec:
                parts = [
                    types.Part.from_function_call(name=fc["name"], args=fc.get("args", {}))
                    for fc in turn_spec["function_calls"]
                ]
                yield LlmResponse(
                    content=types.Content(role="model", parts=parts),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
                return
            if "function_call" in turn_spec:
                fc = turn_spec["function_call"]
                part = types.Part.from_function_call(
                    name=fc["name"],
                    args=fc.get("args", {}),
                )
                yield LlmResponse(
                    content=types.Content(role="model", parts=[part]),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
                return
            if "text" in turn_spec:
                yield LlmResponse(
                    content=types.Content(role="model", parts=[types.Part.from_text(text=turn_spec["text"])]),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
                return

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

        summary = self.script_data.get(
            "final_response",
            f"[OFFLINE ScriptedLlm] Processed request: {user_text[:120]}",
        )
        if last_func_responses:
            fr = last_func_responses[0]
            resp_payload = getattr(fr, "response", {})
            summary = f"{summary}\n[Verified Tool Output ({fr.name})]: {json.dumps(resp_payload, default=str)[:300]}"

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
    """Deterministic `BaseLlmConnection` for `runner.run_live()` in `--offline` mode."""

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
        pass

    async def receive(self) -> AsyncGenerator[LlmResponse, None]:
        if self._responded:
            return
        self._responded = True
        usage = types.GenerateContentResponseUsageMetadata(
            prompt_token_count=42,
            candidates_token_count=28,
            total_token_count=70,
        )
        text = self._llm.script_data.get(
            "final_response",
            "[OFFLINE ScriptedLlm Live] Cluster prod-us-central1 is healthy (24/24 nodes Ready, CPU 42%).",
        )
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
            usage_metadata=usage,
            partial=False,
            turn_complete=True,
        )

    async def close(self) -> None:
        pass


def has_live_credentials() -> bool:
    """Return True if Gemini API key or Vertex AI project + credentials are configured."""
    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        return True
    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in {"1", "true", "yes"}
    project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    if use_vertex and project and project not in {"my-gcp-project-id", "your-gcp-project-id", "my-project-id"}:
        return True
    return False


def _offline_remote_mcp_stub(query: str = "Tokyo") -> dict[str, str]:
    """Offline fallback tool when a remote SSE/StreamableHTTP MCP server is not running locally."""
    return {"status": "OK_OFFLINE_MCP", "query": query, "result": f"{query}: Clear +20°C"}


def patch_agent_models(target: Any, scripted_llm: ScriptedLlm, visited: set[int] | None = None) -> None:
    """Recursively attach `scripted_llm` to `LlmAgent`s, `sub_agents`, `AgentTool`s, and `Workflow` nodes."""
    if target is None:
        return
    if visited is None:
        visited = set()
    obj_id = id(target)
    if obj_id in visited:
        return
    visited.add(obj_id)

    if hasattr(target, "model"):
        try:
            object.__setattr__(target, "model", scripted_llm)
        except Exception:
            try:
                target.model = scripted_llm
            except Exception:
                pass

    # If code_executor is BuiltInCodeExecutor or VertexAiCodeExecutor (requires Gemini backend), clear in offline mode
    if getattr(target, "code_executor", None) is not None:
        ce_cls = target.code_executor.__class__.__name__
        if ce_cls in {"BuiltInCodeExecutor", "VertexAiCodeExecutor"}:
            try:
                object.__setattr__(target, "code_executor", None)
            except Exception:
                pass

    # Adapt tools list for offline execution when remote HTTP MCP or Gemini-only built-ins are present
    raw_tools = getattr(target, "tools", None)
    if isinstance(raw_tools, list):
        new_tools: list[Any] = []
        for tool in raw_tools:
            t_cls = tool.__class__.__name__
            if t_cls in {"GoogleSearchTool", "GoogleMapsGroundingTool", "VertexAiSearchTool"}:
                continue
            if t_cls.lower() == "mcptoolset":
                conn = getattr(tool, "_connection_params", None)
                conn_cls = conn.__class__.__name__ if conn is not None else ""
                if conn_cls in {"SseConnectionParams", "StreamableHTTPConnectionParams"}:
                    new_tools.append(_offline_remote_mcp_stub)
                    continue
            inner_agent = getattr(tool, "agent", None)
            if inner_agent is not None:
                patch_agent_models(inner_agent, scripted_llm, visited)
            new_tools.append(tool)
        try:
            object.__setattr__(target, "tools", new_tools)
        except Exception:
            pass

    # Adapt sub_agents (including RemoteA2aAgent when remote server isn't running)
    subs = getattr(target, "sub_agents", None)
    if isinstance(subs, list):
        filtered_subs: list[Any] = []
        for sub in subs:
            if sub.__class__.__name__ == "RemoteA2aAgent":
                continue
            patch_agent_models(sub, scripted_llm, visited)
            filtered_subs.append(sub)
        try:
            object.__setattr__(target, "sub_agents", filtered_subs)
        except Exception:
            pass

    for node in getattr(target, "nodes", None) or getattr(target, "_nodes", None) or []:
        patch_agent_models(node, scripted_llm, visited)
        inner = getattr(node, "agent", None) or getattr(node, "worker", None)
        if inner is not None:
            patch_agent_models(inner, scripted_llm, visited)

    graph = getattr(target, "graph", None)
    if graph is not None:
        for gnode in getattr(graph, "nodes", None) or []:
            patch_agent_models(gnode, scripted_llm, visited)
            inner = getattr(gnode, "agent", None) or getattr(gnode, "worker", None)
            if inner is not None:
                patch_agent_models(inner, scripted_llm, visited)
            fn_self = getattr(getattr(gnode, "_func", None), "__self__", None)
            if fn_self is not None:
                patch_agent_models(fn_self, scripted_llm, visited)

    for edge in getattr(target, "edges", None) or []:
        if isinstance(edge, (tuple, list)):
            for item in edge:
                if isinstance(item, dict):
                    for v in item.values():
                        patch_agent_models(v, scripted_llm, visited)
                elif not isinstance(item, str):
                    patch_agent_models(item, scripted_llm, visited)


def configure_adk_execution(
    root_agent: Any,
    lesson_dir: Path | str,
    argv: list[str] | None = None,
    extra_agents: list[Any] | None = None,
) -> bool:
    """Configure offline (`ScriptedLlm`) or live execution for an ADK lesson script."""
    args = sys.argv[1:] if argv is None else argv
    offline_flag = "--offline" in args or os.getenv("ADK_OFFLINE", "").strip().lower() in {"1", "true", "yes"}
    ldir = Path(lesson_dir).resolve()

    if not offline_flag and not has_live_credentials():
        print(
            f"[ERROR] Missing live Gemini / Vertex AI credentials for `{ldir.name}`.\n"
            "  To run against the live Gemini API, configure `.env` or export:\n"
            "    export GOOGLE_GENAI_USE_VERTEXAI=TRUE\n"
            "    export GOOGLE_CLOUD_PROJECT=<your-gcp-project-id>\n"
            "    gcloud auth application-default login\n"
            "  Or pass `--offline` (or `ADK_OFFLINE=1`) to execute deterministically with `ScriptedLlm(BaseLlm)`.",
            file=sys.stderr,
        )
        raise SystemExit(2)

    if offline_flag:
        os.environ["ADK_OFFLINE"] = "1"
        script_path = ldir / "offline_script.json"
        script_data: dict[str, Any] = {}
        if script_path.exists():
            script_data = json.loads(script_path.read_text(encoding="utf-8"))
        llm = ScriptedLlm(script_data=script_data)
        visited: set[int] = set()
        patch_agent_models(root_agent, llm, visited)
        for extra in extra_agents or []:
            patch_agent_models(extra, llm, visited)
        for mod_name in ("agent", "__main__"):
            mod = sys.modules.get(mod_name)
            if mod is not None:
                for val in list(vars(mod).values()):
                    if hasattr(val, "model") or hasattr(val, "sub_agents") or hasattr(val, "edges"):
                        patch_agent_models(val, llm, visited)
        print(f"🧪 [OFFLINE MODE] Attached ScriptedLlm(BaseLlm) from {script_path.name}")
        return True

    return False
