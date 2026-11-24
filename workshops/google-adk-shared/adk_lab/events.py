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
"""ADK 2.15 event-stream inspection helpers and sanitized ASCII table formatting."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from adk_lab.sanitizer import sanitize_text


def is_final_event(event: Any) -> bool:
    """Safely invoke `event.is_final_response()` as a method (never as a truthy attribute)."""
    fn = getattr(event, "is_final_response", None)
    if callable(fn):
        return bool(fn())
    return False


def _extract_non_thought_texts(event: Any) -> list[str]:
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    texts: list[str] = []
    for part in parts:
        if getattr(part, "thought", False):
            continue
        text = getattr(part, "text", None)
        if text:
            texts.append(str(text))
    return texts


def extract_final_text(events: Sequence[Any]) -> str:
    """Return non-thought text joined across all final-response events."""
    chunks: list[str] = []
    for event in events:
        if not is_final_event(event):
            continue
        chunks.extend(_extract_non_thought_texts(event))
    return "\n".join(c for c in chunks if c).strip()


def collect_tool_calls(events: Sequence[Any]) -> list[dict[str, Any]]:
    """Extract all function/tool calls emitted across an ADK event stream."""
    calls: list[dict[str, Any]] = []
    for event in events:
        content = getattr(event, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            fc = getattr(part, "function_call", None)
            if fc is None:
                continue
            calls.append(
                {
                    "name": getattr(fc, "name", ""),
                    "id": getattr(fc, "id", None),
                    "args": dict(getattr(fc, "args", None) or {}),
                    "author": getattr(event, "author", ""),
                }
            )
    return calls


def collect_tool_responses(events: Sequence[Any]) -> list[dict[str, Any]]:
    """Extract all function/tool responses recorded across an ADK event stream."""
    responses: list[dict[str, Any]] = []
    for event in events:
        content = getattr(event, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            fr = getattr(part, "function_response", None)
            if fr is None:
                continue
            responses.append(
                {
                    "name": getattr(fr, "name", ""),
                    "id": getattr(fr, "id", None),
                    "response": getattr(fr, "response", None),
                    "author": getattr(event, "author", ""),
                }
            )
    return responses


def collect_usage_tokens(events: Sequence[Any]) -> dict[str, int]:
    """Sum prompt, candidate, cached, and total token counts across events."""
    prompt_total = 0
    candidate_total = 0
    cached_total = 0
    total_tokens = 0
    for event in events:
        um = getattr(event, "usage_metadata", None)
        if um is None:
            continue
        p = int(getattr(um, "prompt_token_count", 0) or 0)
        c = int(getattr(um, "candidates_token_count", 0) or 0)
        cached = int(getattr(um, "cached_content_token_count", 0) or 0)
        tot = int(getattr(um, "total_token_count", 0) or (p + c))
        prompt_total += p
        candidate_total += c
        cached_total += cached
        total_tokens += tot
    return {
        "prompt_token_count": prompt_total,
        "candidates_token_count": candidate_total,
        "cached_content_token_count": cached_total,
        "total_token_count": total_tokens,
    }


def format_event_table(
    events: Sequence[Any],
    *,
    sanitize_project_id: str | None = None,
    max_preview_chars: int = 72,
) -> str:
    """Format an ADK event stream as a sanitized Markdown table."""
    lines = [
        "| # | Author | Final | Tool Calls | Text Preview |",
        "| :-: | :--- | :-: | :--- | :--- |",
    ]
    for idx, event in enumerate(events, 1):
        author = str(getattr(event, "author", "unknown"))
        final_flag = "yes" if is_final_event(event) else "no"
        content = getattr(event, "content", None)
        parts = getattr(content, "parts", None) or []
        tool_names: list[str] = []
        for part in parts:
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", None):
                tool_names.append(str(fc.name))
            fr = getattr(part, "function_response", None)
            if fr is not None and getattr(fr, "name", None):
                tool_names.append(f"resp:{fr.name}")
        tools_cell = ", ".join(tool_names) if tool_names else "-"

        raw_text = " ".join(_extract_non_thought_texts(event)).replace("\n", " ").strip()
        if raw_text:
            sanitized_full = sanitize_text(raw_text, project_id=sanitize_project_id, mode="mask")
            if len(sanitized_full) > max_preview_chars:
                cutoff = max(1, max_preview_chars - 3)
                sanitized_full = sanitized_full[:cutoff] + "..."
            safe_preview = sanitized_full.replace("|", "\\|")
        else:
            safe_preview = "-"
        safe_author = sanitize_text(author, project_id=sanitize_project_id, mode="mask")
        safe_tools = sanitize_text(tools_cell, project_id=sanitize_project_id, mode="mask")
        lines.append(f"| {idx} | {safe_author} | {final_flag} | {safe_tools} | {safe_preview} |")
    return "\n".join(lines)


def print_event_table(
    events: Sequence[Any],
    *,
    sanitize_project_id: str | None = None,
    max_preview_chars: int = 72,
) -> str:
    """Print and return the sanitized Markdown event table."""
    table = format_event_table(
        events,
        sanitize_project_id=sanitize_project_id,
        max_preview_chars=max_preview_chars,
    )
    print(table)
    return table
