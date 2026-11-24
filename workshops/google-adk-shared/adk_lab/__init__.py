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
"""`adk_lab` — Shared runtime, offline harness, fakes, pricing, ledger, and teardown package."""

from __future__ import annotations

import importlib
from typing import Any

# Lazy PEP 562 exports keep `python -m adk_lab.preflight` and `python -m adk_lab.teardown`
# free of runpy RuntimeWarnings while preserving `from adk_lab import <symbol>`.
_EXPORT_MAP: dict[str, tuple[str, str]] = {
    # config
    "DEFAULT_EMBEDDING_MODEL": ("adk_lab.config", "DEFAULT_EMBEDDING_MODEL"),
    "DEFAULT_GEMINI_LITE_MODEL": ("adk_lab.config", "DEFAULT_GEMINI_LITE_MODEL"),
    "DEFAULT_GEMINI_LIVE_MODEL": ("adk_lab.config", "DEFAULT_GEMINI_LIVE_MODEL"),
    "DEFAULT_GEMINI_MODEL": ("adk_lab.config", "DEFAULT_GEMINI_MODEL"),
    "DEFAULT_GEMINI_PRO_MODEL": ("adk_lab.config", "DEFAULT_GEMINI_PRO_MODEL"),
    "DEFAULT_LOCATION": ("adk_lab.config", "DEFAULT_LOCATION"),
    "DEFAULT_THELOOK_DATASET": ("adk_lab.config", "DEFAULT_THELOOK_DATASET"),
    "PROJECT_ID_RE": ("adk_lab.config", "PROJECT_ID_RE"),
    "AdkLabConfig": ("adk_lab.config", "AdkLabConfig"),
    "is_placeholder_project": ("adk_lab.config", "is_placeholder_project"),
    "load_dotenv_file": ("adk_lab.config", "load_dotenv_file"),
    "mask_identifier": ("adk_lab.config", "mask_identifier"),
    # demo
    "build_arg_parser": ("adk_lab.demo", "build_arg_parser"),
    "evaluate_expectations": ("adk_lab.demo", "evaluate_expectations"),
    "run_lesson_demo": ("adk_lab.demo", "run_lesson_demo"),
    "run_lesson_demo_async": ("adk_lab.demo", "run_lesson_demo_async"),
    # events
    "collect_tool_calls": ("adk_lab.events", "collect_tool_calls"),
    "collect_tool_responses": ("adk_lab.events", "collect_tool_responses"),
    "collect_usage_tokens": ("adk_lab.events", "collect_usage_tokens"),
    "extract_final_text": ("adk_lab.events", "extract_final_text"),
    "format_event_table": ("adk_lab.events", "format_event_table"),
    "is_final_event": ("adk_lab.events", "is_final_event"),
    "print_event_table": ("adk_lab.events", "print_event_table"),
    # fakes
    "ALL_FAKE_CLASSES": ("adk_lab.fakes", "ALL_FAKE_CLASSES"),
    "FakeBigQueryClient": ("adk_lab.fakes", "FakeBigQueryClient"),
    "FakeDlpClient": ("adk_lab.fakes", "FakeDlpClient"),
    "FakeEventarcClient": ("adk_lab.fakes", "FakeEventarcClient"),
    "FakeFirestoreClient": ("adk_lab.fakes", "FakeFirestoreClient"),
    "FakeGcsClient": ("adk_lab.fakes", "FakeGcsClient"),
    "FakeKnowledgeCatalogClient": ("adk_lab.fakes", "FakeKnowledgeCatalogClient"),
    "FakeModelArmorClient": ("adk_lab.fakes", "FakeModelArmorClient"),
    "FakePubSubClient": ("adk_lab.fakes", "FakePubSubClient"),
    "FakeSpannerClient": ("adk_lab.fakes", "FakeSpannerClient"),
    "format_offline_lines": ("adk_lab.fakes", "format_offline_lines"),
    "require_offline_mode": ("adk_lab.fakes", "require_offline_mode"),
    # ledger
    "DEFAULT_LEDGER_NAME": ("adk_lab.ledger", "DEFAULT_LEDGER_NAME"),
    "clear_ledger": ("adk_lab.ledger", "clear_ledger"),
    "list_resources": ("adk_lab.ledger", "list_resources"),
    "mark_resource_status": ("adk_lab.ledger", "mark_resource_status"),
    "record_resource": ("adk_lab.ledger", "record_resource"),
    "remove_resource": ("adk_lab.ledger", "remove_resource"),
    "resolve_ledger_path": ("adk_lab.ledger", "resolve_ledger_path"),
    # offline
    "OfflineModeRequiredError": ("adk_lab._offline_state", "OfflineModeRequiredError"),
    "ScriptedLlm": ("adk_lab.offline", "ScriptedLlm"),
    "activate_offline_mode": ("adk_lab._offline_state", "activate_offline_mode"),
    "is_offline_mode": ("adk_lab._offline_state", "is_offline_mode"),
    "offline_mode_context": ("adk_lab._offline_state", "offline_mode_context"),
    "patch_agent_models": ("adk_lab.offline", "patch_agent_models"),
    # preflight
    "DEFAULT_REQUIRED_APIS": ("adk_lab.preflight", "DEFAULT_REQUIRED_APIS"),
    "AdkPreflightError": ("adk_lab.preflight", "AdkPreflightError"),
    "verify_gcp_preflight": ("adk_lab.preflight", "verify_gcp_preflight"),
    # sanitizer
    "sanitize_dict": ("adk_lab.sanitizer", "sanitize_dict"),
    "sanitize_text": ("adk_lab.sanitizer", "sanitize_text"),
    # teardown
    "RESOURCE_CATEGORIES": ("adk_lab.teardown", "RESOURCE_CATEGORIES"),
    "SUPPORTED_RESOURCE_KINDS": ("adk_lab.teardown", "SUPPORTED_RESOURCE_KINDS"),
    "describe_teardown_action": ("adk_lab.teardown", "describe_teardown_action"),
    "teardown_all": ("adk_lab.teardown", "teardown_all"),
    "teardown_owner": ("adk_lab.teardown", "teardown_owner"),
    "teardown_workshop": ("adk_lab.teardown", "teardown_workshop"),
    # usage
    "DEFAULT_MAX_AGE_DAYS": ("adk_lab.usage", "DEFAULT_MAX_AGE_DAYS"),
    "UsageReport": ("adk_lab.usage", "UsageReport"),
    "check_pricing_staleness": ("adk_lab.usage", "check_pricing_staleness"),
    "compute_pt_burndown_tokens": ("adk_lab.usage", "compute_pt_burndown_tokens"),
    "estimate_agent_platform_cost": ("adk_lab.usage", "estimate_agent_platform_cost"),
    "estimate_usage_cost": ("adk_lab.usage", "estimate_usage_cost"),
    "load_pricing": ("adk_lab.usage", "load_pricing"),
}

__all__ = [
    "ALL_FAKE_CLASSES",
    "AdkLabConfig",
    "AdkPreflightError",
    "DEFAULT_EMBEDDING_MODEL",
    "DEFAULT_GEMINI_LITE_MODEL",
    "DEFAULT_GEMINI_LIVE_MODEL",
    "DEFAULT_GEMINI_MODEL",
    "DEFAULT_GEMINI_PRO_MODEL",
    "DEFAULT_LEDGER_NAME",
    "DEFAULT_LOCATION",
    "DEFAULT_MAX_AGE_DAYS",
    "DEFAULT_REQUIRED_APIS",
    "DEFAULT_THELOOK_DATASET",
    "FakeBigQueryClient",
    "FakeDlpClient",
    "FakeEventarcClient",
    "FakeFirestoreClient",
    "FakeGcsClient",
    "FakeKnowledgeCatalogClient",
    "FakeModelArmorClient",
    "FakePubSubClient",
    "FakeSpannerClient",
    "OfflineModeRequiredError",
    "PROJECT_ID_RE",
    "RESOURCE_CATEGORIES",
    "SUPPORTED_RESOURCE_KINDS",
    "ScriptedLlm",
    "UsageReport",
    "activate_offline_mode",
    "build_arg_parser",
    "check_pricing_staleness",
    "clear_ledger",
    "collect_tool_calls",
    "collect_tool_responses",
    "collect_usage_tokens",
    "compute_pt_burndown_tokens",
    "describe_teardown_action",
    "estimate_agent_platform_cost",
    "estimate_usage_cost",
    "evaluate_expectations",
    "extract_final_text",
    "format_event_table",
    "format_offline_lines",
    "is_final_event",
    "is_offline_mode",
    "is_placeholder_project",
    "list_resources",
    "load_dotenv_file",
    "load_pricing",
    "mark_resource_status",
    "mask_identifier",
    "offline_mode_context",
    "patch_agent_models",
    "print_event_table",
    "record_resource",
    "remove_resource",
    "require_offline_mode",
    "resolve_ledger_path",
    "run_lesson_demo",
    "run_lesson_demo_async",
    "sanitize_dict",
    "sanitize_text",
    "teardown_all",
    "teardown_owner",
    "teardown_workshop",
    "verify_gcp_preflight",
]


def __getattr__(name: str) -> Any:
    if name in _EXPORT_MAP:
        mod_name, attr_name = _EXPORT_MAP[name]
        module = importlib.import_module(mod_name)
        value = getattr(module, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
