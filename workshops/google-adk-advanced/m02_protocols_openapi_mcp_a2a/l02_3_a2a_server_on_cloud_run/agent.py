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
"""Lesson l02_3: TheLook Regional FX & Margin Conversion specialist exposed over A2A."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"

FX_RATES_FROM_USD: dict[str, float] = {
    "USD": 1.00,
    "EUR": 0.92,
    "GBP": 0.79,
    "BRL": 5.05,
    "JPY": 154.00,
}


def convert_thelook_revenue(amount_usd: float, target_currency: str) -> dict[str, Any]:
    """Convert TheLook USD revenue into EUR, GBP, BRL, or JPY using deterministic treasury rates."""
    code = target_currency.strip().upper()
    rate = FX_RATES_FROM_USD.get(code)
    if rate is None:
        return {
            "status": "UNSUPPORTED_CURRENCY",
            "target_currency": code,
            "supported": sorted(FX_RATES_FROM_USD.keys()),
        }
    converted = round(float(amount_usd) * rate, 2)
    return {
        "status": "OK",
        "amount_usd": round(float(amount_usd), 2),
        "target_currency": code,
        "fx_rate": rate,
        "converted_amount": converted,
    }


root_agent = LlmAgent(
    name="thelook_fx_a2a_server",
    model=MODEL_ID,
    description="Converts TheLook regional revenue metrics across USD, EUR, GBP, BRL, and JPY over A2A.",
    instruction=(
        "Use `convert_thelook_revenue` to convert USD figures into the requested target currency "
        "and report both the USD input and formatted converted revenue concisely."
    ),
    tools=[convert_thelook_revenue],
)
