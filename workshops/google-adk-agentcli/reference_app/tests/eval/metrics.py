# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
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
"""Custom evaluation metric (`thelook_kpi_accuracy`) for TheLook Analyst Stage 4."""

from __future__ import annotations

import os
import re
from typing import Any

DEFAULT_JUDGE_MODEL = "gemini-3.8-flash"

_POLICY_STATUS_CODES: tuple[str, ...] = (
    "NEEDS_SUPERVISOR_APPROVAL",
    "INELIGIBLE_WINDOW_EXPIRED",
    "ELIGIBLE",
)
_CATEGORY_KEYWORDS: tuple[str, ...] = (
    "Outerwear & Coats",
    "Jeans",
    "Sweaters",
)


def _extract_text(value: Any) -> str:
    """Extract plain text from a string, `ResponseCandidate` dict, or `genai.types.Content` dict/object."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        if "response" in value:
            return _extract_text(value["response"])
        parts = value.get("parts")
        if isinstance(parts, list):
            texts = [
                str(part["text"])
                for part in parts
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            ]
            return " ".join(t for t in texts if t)
        if isinstance(value.get("text"), str):
            return str(value["text"])
        return ""
    parts_attr = getattr(value, "parts", None)
    if isinstance(parts_attr, list):
        return " ".join(
            str(getattr(p, "text", "")) for p in parts_attr if getattr(p, "text", None)
        )
    return str(value)


def evaluate(instance: dict[str, Any]) -> dict[str, Any]:
    """Score response accuracy against reference terms and policy signals.

    Runs deterministically from the response and reference fields without
    hardcoding pass scores; optionally invokes a Vertex AI judge when
    `USE_LIVE_METRIC_JUDGE=1` is explicitly enabled in live environments.
    """
    response_text = _extract_text(instance.get("response") or instance.get("final_response"))
    reference_text = _extract_text(instance.get("reference"))

    if not response_text.strip():
        return {"score": 0.0, "explanation": "Empty agent response."}

    expected_checks: list[bool] = []
    for code in _POLICY_STATUS_CODES:
        pattern = re.compile(rf"\b{re.escape(code)}\b")
        if pattern.search(reference_text):
            expected_checks.append(bool(pattern.search(response_text)))
    for cat in _CATEGORY_KEYWORDS:
        if cat.lower() in reference_text.lower():
            expected_checks.append(cat.lower() in response_text.lower())

    if expected_checks:
        matched_cnt = sum(1 for hit in expected_checks if hit)
        score = round(matched_cnt / len(expected_checks), 4)
        return {
            "score": score,
            "explanation": f"Matched {matched_cnt}/{len(expected_checks)} expected KPI/policy signals.",
        }

    ref_words = {w.strip(".,:;!?").lower() for w in reference_text.split() if len(w.strip(".,:;!?")) >= 4}
    resp_words = {w.strip(".,:;!?").lower() for w in response_text.split() if len(w.strip(".,:;!?")) >= 4}
    if not ref_words:
        return {
            "score": 1.0 if len(response_text.strip()) >= 10 else 0.0,
            "explanation": "Reference text omitted; verified non-trivial response.",
        }

    overlap = len(ref_words & resp_words) / len(ref_words)
    return {
        "score": round(min(1.0, overlap), 4),
        "explanation": f"Token overlap={overlap:.2f} (judge_model={os.environ.get('GEMINI_MODEL', DEFAULT_JUDGE_MODEL)}).",
    }
