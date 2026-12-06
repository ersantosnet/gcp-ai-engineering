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
"""Strictly isolated UI preview fixtures for Studio OFFLINE PREVIEW mode.

NEVER import this module from any workshop lesson script, notebook, or ADK agent package.
"""

from __future__ import annotations

from typing import Any

PREVIEW_CATALOG_ENTRIES: tuple[dict[str, Any], ...] = (
    {
        "fqn": "bigquery:kc_ai_workshop.retail_fct_orders_certified",
        "table": "retail_fct_orders_certified",
        "vertical": "Retail",
        "tier": "GOLD",
        "is_certified": True,
        "sensitivity": "INTERNAL",
        "dq_passed": True,
        "raw_tokens": 1480,
        "context_tokens": 340,
        "summary": "Certified retail orders fact table pre-joined with product unit costs. Net Realized Margin excludes Cancelled and Returned statuses.",
        "glossary_terms": ["Net Realized Margin", "Active Order Revenue"],
    },
    {
        "fqn": "bigquery:kc_ai_workshop.tmp_retail_revenue_dump_v2",
        "table": "tmp_retail_revenue_dump_v2",
        "vertical": "Retail",
        "tier": "BRONZE_ADHOC",
        "is_certified": False,
        "sensitivity": "INTERNAL",
        "dq_passed": False,
        "raw_tokens": 920,
        "context_tokens": 190,
        "summary": "Deliberate duplicate trap table containing unexcluded Cancelled orders. Blocked by Layer 1 metadata gate.",
        "glossary_terms": [],
    },
    {
        "fqn": "bigquery:kc_ai_workshop.fintech_loan_ledger",
        "table": "fintech_loan_ledger",
        "vertical": "FinTech",
        "tier": "GOLD",
        "is_certified": True,
        "sensitivity": "INTERNAL",
        "dq_passed": True,
        "raw_tokens": 1620,
        "context_tokens": 395,
        "summary": "Loan ledger with coded columns: dpd_bkt_cd (B0..B4), int_accr_bp (divide by 10000.0), woff_flg (1=charged off).",
        "glossary_terms": ["Regulatory Default", "30+ DPD Delinquency", "Accrued Interest Rate (Decimal)"],
    },
    {
        "fqn": "bigquery:kc_ai_workshop.ins_claims_txn",
        "table": "ins_claims_txn",
        "vertical": "Insurance",
        "tier": "GOLD",
        "is_certified": True,
        "sensitivity": "INTERNAL",
        "dq_passed": False,
        "raw_tokens": 1240,
        "context_tokens": 310,
        "summary": "Claims transactions with deliberate NULL paid_loss_usd rows and stale loss_date partition exercising Auto DQ circuit breaker.",
        "glossary_terms": ["Incurred Loss Ratio"],
    },
    {
        "fqn": "bigquery:kc_ai_workshop.hc_encounters",
        "table": "hc_encounters",
        "vertical": "Healthcare Ops",
        "tier": "GOLD",
        "is_certified": True,
        "sensitivity": "INTERNAL",
        "dq_passed": True,
        "raw_tokens": 1350,
        "context_tokens": 330,
        "summary": "100% synthetic non-PHI encounter events for 30-day unplanned readmission KPIs excluding planned transfers.",
        "glossary_terms": ["30-Day Unplanned Readmission Rate"],
    },
    {
        "fqn": "bigquery:kc_ai_workshop.thelook_users_copy",
        "table": "thelook_users_copy",
        "vertical": "Retail",
        "tier": "GOLD",
        "is_certified": True,
        "sensitivity": "RESTRICTED_PII",
        "dq_passed": True,
        "raw_tokens": 890,
        "context_tokens": 160,
        "summary": "Synthetic PII directory blocked pre-execution at 0 B billed.",
        "glossary_terms": [],
    },
)

PREVIEW_DQ_SCORECARDS: dict[str, list[dict[str, Any]]] = {
    "retail_fct_orders_certified": [
        {"dimension": "COMPLETENESS", "score": 1.0, "passed": True},
        {"dimension": "UNIQUENESS", "score": 1.0, "passed": True},
        {"dimension": "VALIDITY", "score": 1.0, "passed": True},
        {"dimension": "ACCURACY", "score": 1.0, "passed": True},
        {"dimension": "CONSISTENCY", "score": 1.0, "passed": True},
        {"dimension": "INTEGRITY", "score": 1.0, "passed": True},
        {"dimension": "FRESHNESS", "score": 1.0, "passed": True},
    ],
    "ins_claims_txn": [
        {"dimension": "COMPLETENESS", "score": 0.917, "passed": False},
        {"dimension": "VALIDITY", "score": 1.0, "passed": True},
        {"dimension": "FRESHNESS", "score": 0.0, "passed": False},
    ],
}

PREVIEW_LINEAGE_EDGES: tuple[dict[str, str], ...] = (
    {
        "source": "kc_ai_workshop.kc_banking_customers_pii.email_address",
        "target": "kc_ai_workshop.stg_pii_leak_demo.contact_email",
        "dependency_type": "EXACT_COPY",
        "risk": "HIGH_PII_PROPAGATION",
    },
    {
        "source": "kc_ai_workshop.fintech_acct_balances.eod_bal_usd",
        "target": "kc_ai_workshop.stg_pii_leak_demo.eod_bal_usd",
        "dependency_type": "EXACT_COPY",
        "risk": "INTERNAL",
    },
    {
        "source": "kc_ai_workshop.thelook_orders_copy.sale_price",
        "target": "kc_ai_workshop.retail_fct_orders_certified.gross_margin_usd",
        "dependency_type": "OTHER",
        "risk": "CERTIFIED_GOLD",
    },
)

PREVIEW_ABLATION_VECTORS: dict[str, list[float]] = {
    "T0_raw_schema": [0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
    "T1_glossary_aspects": [1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0],
    "T2_okf_and_dq_gate": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0],
    "T3_verified_data_agent": [1.0] * 20,
}

PREVIEW_CHANGE_REQUESTS: tuple[dict[str, Any], ...] = (
    {
        "id": "cr-2026-q4-001",
        "target": "kc_ai_workshop.fintech_loan_ledger",
        "summary": "Document basis-point scaling (/10000.0) on int_accr_bp from @BqCA feedback",
        "ttl_days": 90,
        "status": "PENDING_STEWARD_REVIEW",
    },
    {
        "id": "cr-2026-q4-002",
        "target": "kc_ai_workshop.tmp_retail_revenue_dump_v2",
        "summary": "Confirm BRONZE_ADHOC trap banner and link replacement retail_fct_orders_certified",
        "ttl_days": 90,
        "status": "APPROVED",
    },
)
