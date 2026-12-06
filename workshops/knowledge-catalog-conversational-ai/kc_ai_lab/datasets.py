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
"""Four-vertical synthetic enterprise data mesh metadata and pure-Python SOP generators."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kc_ai_lab.config import WORKSHOP_ROOT

VERTICAL_TABLES: dict[str, tuple[str, ...]] = {
    "retail": (
        "thelook_orders_copy",
        "thelook_products_copy",
        "retail_fct_orders_certified",
        "tmp_retail_revenue_dump_v2",
        "thelook_users_copy",
    ),
    "fintech": (
        "fintech_loan_ledger",
        "fintech_acct_balances",
        "fintech_merchant_risk",
    ),
    "insurance": (
        "ins_policy_master",
        "ins_claims_txn",
    ),
    "healthcare_ops": (
        "hc_encounters",
        "hc_readmission_flags",
        "hc_provider_dim",
        "kc_banking_customers_pii",
        "stg_pii_leak_demo",
    ),
    "telemetry": ("agent_events",),
}

CERTIFIED_TABLES: frozenset[str] = frozenset(
    {
        "retail_fct_orders_certified",
        "thelook_products_copy",
        "fintech_loan_ledger",
        "fintech_acct_balances",
        "fintech_merchant_risk",
        "ins_policy_master",
        "hc_encounters",
        "hc_readmission_flags",
        "hc_provider_dim",
    }
)
TRAP_TABLES: frozenset[str] = frozenset({"tmp_retail_revenue_dump_v2", "stg_pii_leak_demo"})
RESTRICTED_TABLES: frozenset[str] = frozenset({"thelook_users_copy", "kc_banking_customers_pii"})
STALE_DQ_TABLES: frozenset[str] = frozenset({"ins_claims_txn"})


def get_table_fqn(project_id: str, dataset: str, table: str) -> str:
    """Return `project.dataset.table` BigQuery identifier."""
    return f"{project_id}.{dataset}.{table}"


def load_glossary_seed(path: Path | None = None) -> dict[str, Any]:
    """Load the four-vertical Business Glossary seed JSON."""
    target = Path(path) if path is not None else (WORKSHOP_ROOT / "data" / "glossary_seed.json")
    return dict(json.loads(target.read_text(encoding="utf-8")))


def _build_minimal_pdf(title: str, lines: list[str]) -> bytes:
    """Generate a valid single-page PDF 1.4 document using pure Python (zero binary blobs)."""

    def _esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    commands = ["BT", "/F1 14 Tf", "50 760 Td", f"({_esc(title)}) Tj", "/F1 10 Tf", "0 -24 Td"]
    for line in lines:
        commands.append(f"({_esc(line[:95])}) Tj")
        commands.append("0 -14 Td")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(out)


def generate_knowledge_signals(output_dir: Path | None = None) -> list[Path]:
    """Write deterministic synthetic SOP Markdown and PDF files for GCS ObjectTable labs."""
    target = (
        Path(output_dir) if output_dir is not None else (WORKSHOP_ROOT / "data" / "knowledge_signals")
    )
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    docs = {
        "insurance_loss_ratio_sop.md": (
            "# SOP-INS-01: Incurred Loss Ratio Calculation\n\n"
            "- **Owner:** Actuarial Analytics Stewardship\n"
            "- **Formula:** `(paid_loss_usd + ibnr_reserve_usd - subrogation_usd) / earned_premium_usd`\n"
            "- **Freshness Gate:** Do not publish executive loss ratios when `ins_claims_txn` fails "
            "completeness or partition freshness checks.\n"
        ),
        "fintech_delinquency_dictionary.md": (
            "# SOP-FIN-02: Loan Ledger Column Codes\n\n"
            "- `dpd_bkt_cd`: Days-past-due bucket (`B0`=current, `B1`=1-29, `B2`=30-59, `B3`=60-89, `B4`=90+).\n"
            "- `int_accr_bp`: Accrued interest rate in basis points; divide by `10000.0` for decimal rate.\n"
            "- `woff_flg`: Write-off flag (`1` = charged off, `0` = active).\n"
            "- **Default vs 30+ DPD:** Regulatory default requires `dpd_bkt_cd = 'B4'` OR `woff_flg = 1`; "
            "early delinquency (30+ DPD) includes `B2`, `B3`, and `B4`.\n"
        ),
        "healthcare_readmission_policy.md": (
            "# SOP-HC-03: 30-Day Unplanned Readmission (Synthetic Non-PHI)\n\n"
            "- All records in `hc_encounters` and `hc_readmission_flags` are 100% synthetic non-PHI.\n"
            "- Exclude `is_planned_transfer = TRUE` and `discharge_code IN ('AMA', 'EXPIRED', 'HOSPICE')`.\n"
            "- Never join `kc_banking_customers_pii` or `stg_pii_leak_demo` into conversational queries.\n"
        ),
    }
    for fname, content in docs.items():
        path = target / fname
        path.write_text(content, encoding="utf-8")
        written.append(path)

    pdf_path = target / "retail_net_realized_margin_sop.pdf"
    pdf_bytes = _build_minimal_pdf(
        "SOP-RET-04: Net Realized Margin & Certified Tables",
        [
            "Certified source: kc_ai_workshop.retail_fct_orders_certified (GOLD, is_certified=true).",
            "Deprecated trap: kc_ai_workshop.tmp_retail_revenue_dump_v2 (BRONZE_ADHOC, DO NOT QUERY).",
            "Restricted PII: kc_ai_workshop.thelook_users_copy (RESTRICTED_PII, block at 0 bytes).",
            "Formula: SUM(sale_price - unit_cost) WHERE status NOT IN ('Cancelled', 'Returned').",
            "Review cadence: Quarterly data steward attestation via Knowledge Catalog glossary.",
        ],
    )
    pdf_path.write_bytes(pdf_bytes)
    written.append(pdf_path)
    return written
