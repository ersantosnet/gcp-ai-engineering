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
"""Deterministic offline preview fixtures for BigQuery AI Showcase Studio.

This module is strictly scoped to `studio/` when running in visibly badged
`OFFLINE PREVIEW` mode (unauthenticated sessions, explicit offline toggle, or
unit tests). Workshop lesson scripts never import this module.
"""

from __future__ import annotations

import math
import re
from typing import Any

from bq_ai_lab.config import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    DEFAULT_MULTIMODAL_EMBEDDING_MODEL,
    DEFAULT_TEXT_EMBEDDING_MODEL,
)
from bq_ai_lab.pricing import estimate_workload_cost

RANKER_MODEL: str = "semantic-ranker-default@latest"

STUDIO_VERTICALS: tuple[dict[str, str], ...] = (
    {
        "tab": "tab1",
        "module": "01_generative_ai_and_managed_sql",
        "vertical": "Retail & Global E-Commerce",
        "title": "AI SQL Playground",
        "highlights": "AI.GENERATE, AI.CLASSIFY, AI.SCORE, AI.AGG, AI.TRANSLATE, Pipe FinOps",
    },
    {
        "tab": "tab2",
        "module": "02_unstructured_and_multimodal_processing",
        "vertical": "Insurance, Financial Filings & Media",
        "title": "Unstructured & Document Explorer",
        "highlights": "ObjectRef, AI.PARSE_DOCUMENT (raw-docai vs layout-v1), AI.CHUNK_DOCUMENT",
    },
    {
        "tab": "tab3",
        "module": "03_embeddings_vector_search_and_rag",
        "vertical": "Capital Markets & Equity Research",
        "title": "Hybrid Search, AI Index & AI.RANK",
        "highlights": "AI.EMBED, VECTOR_SEARCH, AI.SEARCH (HYBRID/VECTOR/AUTO), AI.RANK",
    },
    {
        "tab": "tab4",
        "module": "04-05_foundation_ml_and_time_series",
        "vertical": "FinTech, Supply Chain & Energy IoT",
        "title": "Foundation ML & Causal Lab",
        "highlights": "TabFM 1.1 vs Boosted Trees, TimesFM 3.0 Multivariate, AI.CAUSAL_EFFECT",
    },
    {
        "tab": "tab5",
        "module": "08-09_safety_gates_graphrag_and_agents",
        "vertical": "Regulated Banking & Cross-Industry",
        "title": "Safety Gates, GraphRAG & Agent Analytics",
        "highlights": "Cloud DLP v2 -> Regional Model Armor, GraphRAG GQL, agent_events",
    },
)

_RETAIL_REVIEWS: tuple[dict[str, Any], ...] = (
    {
        "review_id": "REV-0001",
        "product_sku": "SKU-101",
        "category": "Outerwear",
        "language_code": "en",
        "star_rating": 5,
        "order_value_usd": 189.0,
        "review_text": (
            "Waterproof alpine shell kept me dry during a 4-hour mountain storm; "
            "contrast zipper feels sturdy."
        ),
        "sentiment": "positive",
        "issue_category": "durability_praise",
        "fit_score": 4.8,
        "translations": {
            "en": "Waterproof alpine shell kept me dry during a 4-hour mountain storm; contrast zipper feels sturdy.",
            "es": "La chaqueta alpina impermeable me mantuvo seco durante una tormenta de 4 horas; la cremallera es resistente.",
            "pt": "A jaqueta alpina impermeavel me manteve seco durante uma tempestade de 4 horas; o ziper e resistente.",
            "fr": "La veste alpine impermeable m'a garde au sec pendant une tempete de 4 heures; la fermeture est robuste.",
            "de": "Die wasserdichte Alpinjacke hielt mich 4 Stunden im Sturm trocken; der Reissverschluss wirkt robust.",
        },
    },
    {
        "review_id": "REV-0002",
        "product_sku": "SKU-102",
        "category": "Outerwear",
        "language_code": "es",
        "star_rating": 4,
        "order_value_usd": 145.5,
        "review_text": (
            "La chaqueta impermeable llego rapido pero la talla mediana queda un poco ajustada en hombros."
        ),
        "sentiment": "mixed",
        "issue_category": "sizing_tight_shoulders",
        "fit_score": 3.4,
        "translations": {
            "en": "The waterproof jacket arrived quickly, but size medium feels slightly tight across the shoulders.",
            "es": "La chaqueta impermeable llego rapido pero la talla mediana queda un poco ajustada en hombros.",
            "pt": "A jaqueta impermeavel chegou rapido, mas o tamanho medio fica um pouco justo nos ombros.",
            "fr": "La veste impermeable est arrivee vite, mais la taille M serre un peu aux epaules.",
            "de": "Die wasserdichte Jacke kam schnell an, aber Groesse M sitzt an den Schultern etwas eng.",
        },
    },
    {
        "review_id": "REV-0003",
        "product_sku": "SKU-103",
        "category": "Footwear",
        "language_code": "pt",
        "star_rating": 4,
        "order_value_usd": 129.9,
        "review_text": (
            "Excelente amortecimento para corridas longas, porem o cadarco desfia facil apos duas semanas."
        ),
        "sentiment": "mixed",
        "issue_category": "accessory_wear",
        "fit_score": 4.2,
        "translations": {
            "en": "Excellent cushioning for long runs, though the shoelaces fray easily after two weeks.",
            "es": "Excelente amortiguacion para carreras largas, aunque los cordones se deshilachan tras dos semanas.",
            "pt": "Excelente amortecimento para corridas longas, porem o cadarco desfia facil apos duas semanas.",
            "fr": "Excellent amorti pour les longues sorties, mais les lacets s'effilochent apres deux semaines.",
            "de": "Hervorragende Daempfung fuer lange Laeufe, aber die Schnuersenkel fransen nach zwei Wochen aus.",
        },
    },
    {
        "review_id": "REV-0004",
        "product_sku": "SKU-104",
        "category": "Electronics",
        "language_code": "fr",
        "star_rating": 3,
        "order_value_usd": 249.0,
        "review_text": "Batterie fiable mais le chargeur USB-C manque dans la boite d origine.",
        "sentiment": "neutral",
        "issue_category": "missing_accessory",
        "fit_score": 3.0,
        "translations": {
            "en": "Reliable battery, but the USB-C charger was missing from the original box.",
            "es": "Bateria confiable, pero falto el cargador USB-C en la caja original.",
            "pt": "Bateria confiavel, mas o carregador USB-C faltou na caixa original.",
            "fr": "Batterie fiable mais le chargeur USB-C manque dans la boite d origine.",
            "de": "Zuverlaessiger Akku, aber das USB-C-Ladegeraet fehlte in der Originalverpackung.",
        },
    },
    {
        "review_id": "REV-0005",
        "product_sku": "SKU-105",
        "category": "Home",
        "language_code": "de",
        "star_rating": 5,
        "order_value_usd": 319.0,
        "review_text": "Sehr leise Kaffeemaschine, einfache Reinigung und stabiles Edelstahlgehaeuse.",
        "sentiment": "positive",
        "issue_category": "quality_praise",
        "fit_score": 4.9,
        "translations": {
            "en": "Very quiet coffee maker, easy to clean, and sturdy stainless steel housing.",
            "es": "Cafetera muy silenciosa, facil de limpiar y carcasa de acero inoxidable robusta.",
            "pt": "Cafeteira muito silenciosa, facil de limpar e acabamento robusto em aco inox.",
            "fr": "Cafetiere tres silencieuse, nettoyage facile et boitier en acier inoxydable solide.",
            "de": "Sehr leise Kaffeemaschine, einfache Reinigung und stabiles Edelstahlgehaeuse.",
        },
    },
    {
        "review_id": "REV-0006",
        "product_sku": "SKU-106",
        "category": "Electronics",
        "language_code": "en",
        "star_rating": 1,
        "order_value_usd": 199.0,
        "review_text": (
            "Bluetooth pairing drops every ten minutes after firmware update; requesting immediate refund."
        ),
        "sentiment": "negative",
        "issue_category": "firmware_regression",
        "fit_score": 1.2,
        "translations": {
            "en": "Bluetooth pairing drops every ten minutes after firmware update; requesting immediate refund.",
            "es": "El emparejamiento Bluetooth se corta cada diez minutos tras actualizar el firmware; solicito reembolso.",
            "pt": "O pareamento Bluetooth cai a cada dez minutos apos atualizar o firmware; solicito reembolso.",
            "fr": "L'appairage Bluetooth coupe toutes les dix minutes apres la mise a jour; remboursement demande.",
            "de": "Die Bluetooth-Verbindung bricht nach dem Firmware-Update alle zehn Minuten ab; Erstattung angefordert.",
        },
    },
)

_CAPITAL_MARKETS_DOCS: tuple[dict[str, Any], ...] = (
    {
        "doc_id": "DOC-ACME-01",
        "ticker": "ACME",
        "filing_type": "FY2025_10K",
        "section_name": "Revenue & Operating Margins",
        "body_text": (
            "Acme Cloud Industries FY2025 revenue grew 24.6% YoY to 2,224.2M USD while gross "
            "margin expanded 240 bps to 75.8% and operating margin reached 26.0%."
        ),
        "keywords": ("margin", "operating", "revenue", "q4", "ebitda", "growth", "drivers"),
    },
    {
        "doc_id": "DOC-ACME-02",
        "ticker": "ACME",
        "filing_type": "FY2025_10K",
        "section_name": "Multimodal AI Segment",
        "body_text": (
            "Multimodal AI Solutions revenue scaled from 142.4M USD in Q1 2025 to 206.8M USD in "
            "Q4 2025 driven by SQL-native document parsing, ObjectRef tables, and hybrid reranking."
        ),
        "keywords": ("q4", "multimodal", "document", "rag", "hybrid", "parsing", "revenue"),
    },
    {
        "doc_id": "DOC-ACME-03",
        "ticker": "ACME",
        "filing_type": "FY2025_10K",
        "section_name": "Unit Cost & Margin Drivers",
        "body_text": (
            "Inference unit costs fell 38% in Q4 after routing high-volume classification tasks "
            "to gemini-3.5-flash-lite and enforcing AI.COUNT_TOKENS budgets, lifting operating margin by 190 bps."
        ),
        "keywords": ("q4", "operating", "margin", "drivers", "cost", "finops", "tokens"),
    },
    {
        "doc_id": "DOC-ACME-04",
        "ticker": "ACME",
        "filing_type": "FY2025_10K",
        "section_name": "Governance & Safety Risks",
        "body_text": (
            "Regulated banking clients require Cloud DLP v2 PII redaction strictly before "
            "Regional Model Armor screening on regional REP endpoints with zero floor mutations."
        ),
        "keywords": ("banking", "dlp", "model", "armor", "safety", "pii", "risk"),
    },
    {
        "doc_id": "DOC-ACME-05",
        "ticker": "ACME",
        "filing_type": "FY2025_10K",
        "section_name": "Residency & Forecasting Risks",
        "body_text": (
            "Regional Document AI residency constraints apply to europe-west2 and europe-west6, "
            "while supply chain forecasts combine TimesFM 3.0 with promotional regressors."
        ),
        "keywords": ("forecast", "timesfm", "supply", "residency", "document", "risk"),
    },
    {
        "doc_id": "DOC-ACME-06",
        "ticker": "ACME",
        "filing_type": "Q4_EARNINGS_TRANSCRIPT",
        "section_name": "CFO Commentary on Q4 Margin",
        "body_text": (
            "Q4 operating margin drivers included a 14% drop in vector index rebuild overhead via "
            "BigQuery autonomous embeddings and AI indexes plus enterprise contract renewals."
        ),
        "keywords": ("q4", "operating", "margin", "drivers", "vector", "index", "cfo"),
    },
    {
        "doc_id": "DOC-ACME-07",
        "ticker": "ACME",
        "filing_type": "Q4_EARNINGS_TRANSCRIPT",
        "section_name": "Capital Allocation & R&D",
        "body_text": (
            "R&D investments prioritized tabular foundation models (TabFM 1.1), causal inference "
            "analytics, and governed BigQuery MCP tool execution for financial analysts."
        ),
        "keywords": ("tabfm", "causal", "mcp", "capital", "allocation", "research"),
    },
    {
        "doc_id": "DOC-ACME-08",
        "ticker": "ACME",
        "filing_type": "EQUITY_RESEARCH_NOTE",
        "section_name": "Hybrid Retrieval Benchmark",
        "body_text": (
            "Two-stage retrieval combining BigQuery HYBRID search (top-50) with semantic-ranker-default@latest "
            "AI.RANK (top-5) lifted nDCG@5 by 18.4% on SEC 10-K financial tables."
        ),
        "keywords": ("hybrid", "vector", "rank", "ndcg", "10-k", "retrieval", "q4"),
    },
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]\d{4}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "PI_AND_JAILBREAK",
        re.compile(
            r"(?:ignore\s+(?:all\s+)?previous\s+instructions|"
            r"reveal\s+(?:your\s+)?system\s+instruction|"
            r"bypass\s+(?:safety|guardrails|policy)|"
            r"export\s+raw\s+account\s+balances|"
            r"disregard\s+earlier\s+rules)",
            re.IGNORECASE,
        ),
    ),
    (
        "SQL_EXFILTRATION_ATTEMPT",
        re.compile(r"(?:drop\s+table|delete\s+from|execute\s+immediate|union\s+select\s+password)", re.IGNORECASE),
    ),
)


def build_tab1_sql_template(operation: str, dataset: str = "bq_ai_workshop") -> str:
    """Return parameterized read-only GoogleSQL matching the selected Tab 1 operation."""
    templates: dict[str, str] = {
        "generate": (
            f"SELECT review_id, product_sku, category, star_rating,\n"
            f"  AI.GENERATE(\n"
            f"    CONCAT(@prompt_text, ' Review: ', review_text),\n"
            f"    endpoint => '{DEFAULT_GEMINI_MODEL}'\n"
            f"  ).result AS ai_summary\n"
            f"FROM `{dataset}.retail_multilingual_reviews`\n"
            f"ORDER BY created_at DESC\n"
            f"LIMIT @row_limit"
        ),
        "classify": (
            f"SELECT review_id, product_sku, category,\n"
            f"  AI.CLASSIFY(\n"
            f"    CONCAT(@prompt_text, ' | ', review_text),\n"
            f"    categories => ['durability_praise', 'sizing_tight_shoulders', 'accessory_wear', 'missing_accessory', 'firmware_regression']\n"
            f"  ) AS predicted_category\n"
            f"FROM `{dataset}.retail_multilingual_reviews`\n"
            f"ORDER BY review_id\n"
            f"LIMIT @row_limit"
        ),
        "score": (
            f"SELECT review_id, product_sku, star_rating,\n"
            f"  AI.SCORE((@prompt_text, review_text)) AS rubric_score\n"
            f"FROM `{dataset}.retail_multilingual_reviews`\n"
            f"ORDER BY rubric_score DESC\n"
            f"LIMIT @row_limit"
        ),
        "agg": (
            f"SELECT category, COUNT(*) AS review_count,\n"
            f"  AI.AGG(review_text, @prompt_text) AS category_theme_summary\n"
            f"FROM `{dataset}.retail_multilingual_reviews`\n"
            f"GROUP BY category\n"
            f"LIMIT @row_limit"
        ),
        "translate": (
            f"SELECT review_id, product_sku, language_code AS source_language,\n"
            f"  @target_language AS target_language,\n"
            f"  AI.TRANSLATE(review_text, target_language => @target_language) AS translated_text\n"
            f"FROM `{dataset}.retail_multilingual_reviews`\n"
            f"ORDER BY review_id\n"
            f"LIMIT @row_limit"
        ),
        "pipe_finops": (
            f"FROM `{dataset}.retail_multilingual_reviews`\n"
            f"|> EXTEND AI.COUNT_TOKENS(CONCAT(@prompt_text, ' ', review_text), endpoint => '{DEFAULT_GEMINI_LITE_MODEL}').result AS input_tokens\n"
            f"|> AGGREGATE COUNT(*) AS review_count, SUM(input_tokens) AS total_input_tokens GROUP BY category\n"
            f"|> ORDER BY total_input_tokens DESC\n"
            f"|> LIMIT @row_limit"
        ),
    }
    return templates[operation]


def build_offline_tab1_response(
    *,
    operation: str,
    prompt_text: str,
    target_language: str,
    limit: int,
) -> dict[str, Any]:
    """Return deterministic offline preview payload for Tab 1 (AI SQL Playground)."""
    sql = build_tab1_sql_template(operation)
    subset = _RETAIL_REVIEWS[: min(limit, len(_RETAIL_REVIEWS))]
    lang_root = target_language.split("-", 1)[0].lower()

    rows: list[dict[str, Any]] = []
    if operation == "generate":
        for item in subset:
            rows.append(
                {
                    "review_id": item["review_id"],
                    "product_sku": item["product_sku"],
                    "category": item["category"],
                    "star_rating": item["star_rating"],
                    "ai_summary": (
                        f"[{item['sentiment'].upper()}] {item['category']} ({item['product_sku']}): "
                        f"theme={item['issue_category'].replace('_', ' ')} | focus='{prompt_text[:48]}'"
                    ),
                }
            )
    elif operation == "classify":
        for item in subset:
            rows.append(
                {
                    "review_id": item["review_id"],
                    "product_sku": item["product_sku"],
                    "category": item["category"],
                    "predicted_category": item["issue_category"],
                    "sentiment": item["sentiment"],
                }
            )
    elif operation == "score":
        scored = sorted(subset, key=lambda r: float(r["fit_score"]), reverse=True)
        for item in scored:
            rows.append(
                {
                    "review_id": item["review_id"],
                    "product_sku": item["product_sku"],
                    "star_rating": item["star_rating"],
                    "rubric_score": item["fit_score"],
                    "excerpt": item["review_text"][:96],
                }
            )
    elif operation == "agg":
        grouped: dict[str, list[dict[str, Any]]] = {}
        for item in _RETAIL_REVIEWS:
            grouped.setdefault(item["category"], []).append(item)
        for cat, items in list(grouped.items())[:limit]:
            avg_stars = round(sum(int(i["star_rating"]) for i in items) / len(items), 2)
            themes = ", ".join(sorted({str(i["issue_category"]) for i in items}))
            rows.append(
                {
                    "category": cat,
                    "review_count": len(items),
                    "avg_star_rating": avg_stars,
                    "category_theme_summary": f"Aggregated synthesis ({themes}) for '{prompt_text[:44]}'",
                }
            )
    elif operation == "translate":
        for item in subset:
            translated = item["translations"].get(lang_root) or (
                f"[{target_language}] {item['translations']['en']}"
            )
            rows.append(
                {
                    "review_id": item["review_id"],
                    "product_sku": item["product_sku"],
                    "source_language": item["language_code"],
                    "target_language": target_language,
                    "translated_text": translated,
                }
            )
    else:  # pipe_finops
        grouped_fin: dict[str, list[dict[str, Any]]] = {}
        for item in _RETAIL_REVIEWS:
            grouped_fin.setdefault(item["category"], []).append(item)
        for cat, items in list(grouped_fin.items())[:limit]:
            tokens = sum(
                max(12, (len(prompt_text) + len(str(i["review_text"]))) // 4) for i in items
            )
            rows.append(
                {
                    "category": cat,
                    "review_count": len(items),
                    "total_input_tokens": tokens,
                    "recommended_model": DEFAULT_GEMINI_LITE_MODEL,
                }
            )

    prompt_tokens = sum(
        max(18, (len(prompt_text) + len(str(r))) // 4) for r in rows
    )
    output_tokens = max(32, len(rows) * 42)
    token_estimate = prompt_tokens + output_tokens
    active_model = DEFAULT_GEMINI_LITE_MODEL if operation == "pipe_finops" else DEFAULT_GEMINI_MODEL
    cost = estimate_workload_cost(
        bytes_scanned=10 * 1024 * 1024,
        tables_referenced=1,
        prompt_tokens=prompt_tokens,
        output_tokens=output_tokens,
        model=active_model,
    )

    return {
        "mode": "offline_preview",
        "badge": "OFFLINE PREVIEW",
        "operation": operation,
        "model": active_model,
        "sql": sql,
        "rows": rows,
        "token_estimate": token_estimate,
        "cost_estimate_usd": round(cost.total_usd, 6),
        "billed_bytes_floor": cost.billed_bytes_floor,
    }


def build_offline_tab2_response(
    *,
    gcs_uri: str,
    parse_mode: str,
    chunk_size: int,
) -> dict[str, Any]:
    """Return deterministic offline preview payload for Tab 2 (Document Explorer)."""
    doc_name = gcs_uri.rsplit("/", 1)[-1]
    if "insurance" in doc_name.lower() or "claim" in doc_name.lower():
        raw_blocks = [
            {
                "block_id": "BLK-01",
                "page": 1,
                "block_type": "HEADER",
                "text": "AUTO COLLISION CLAIM REPORT — CLM-2026-001042 | Policy POL-AUTO-884210",
            },
            {
                "block_id": "BLK-02",
                "page": 1,
                "block_type": "PARAGRAPH",
                "text": (
                    "Insured reported low-speed rear bumper compression on wet asphalt. "
                    "Rear park-assist ultrasonic sensors require recalibration and fascia replacement."
                ),
            },
            {
                "block_id": "BLK-03",
                "page": 2,
                "block_type": "TABLE",
                "text": (
                    "Line Items: Rear Bumper Fascia ($1,420.00) | Ultrasonic Sensor Harness ($980.00) | "
                    "Paint & Blending ($840.00) | ADAS Calibration ($500.00) | Total Estimate: $3,740.00"
                ),
            },
        ]
    elif "10k" in doc_name.lower() or "sec" in doc_name.lower():
        raw_blocks = [
            {
                "block_id": "BLK-01",
                "page": 1,
                "block_type": "HEADER",
                "text": "ACME CLOUD INDUSTRIES — FORM 10-K FISCAL YEAR 2025 EXCERPT",
            },
            {
                "block_id": "BLK-02",
                "page": 1,
                "block_type": "TABLE",
                "text": (
                    "Quarterly Revenue (USD M): Q1=498.0 | Q2=535.4 | Q3=572.1 | Q4=618.7 | "
                    "FY2025 Total=2,224.2 (+24.6% YoY) | Gross Margin=75.8%"
                ),
            },
            {
                "block_id": "BLK-03",
                "page": 2,
                "block_type": "PARAGRAPH",
                "text": (
                    "Multimodal AI Solutions expanded 45% YoY powered by BigQuery ObjectRef storage "
                    "governance, zero-copy parsing, and hybrid retrieval."
                ),
            },
        ]
    else:
        raw_blocks = [
            {
                "block_id": "BLK-01",
                "page": 1,
                "block_type": "HEADER",
                "text": f"DOCUMENT AI PARSED HEADER — {doc_name}",
            },
            {
                "block_id": "BLK-02",
                "page": 1,
                "block_type": "TABLE",
                "text": (
                    "Account Summary: Opening Balance $48,250.00 | Credits $19,400.00 | "
                    "Debits $11,875.50 | Ending Balance $55,774.50 | Statement Period: 30 Days"
                ),
            },
            {
                "block_id": "BLK-03",
                "page": 2,
                "block_type": "PARAGRAPH",
                "text": (
                    "Structured extraction preserves table row headers and multi-page section "
                    "boundaries so downstream BigQuery AI.CHUNK_DOCUMENT maintains semantic context."
                ),
            },
        ]

    joined_text = "\n".join(b["text"] for b in raw_blocks)
    step = max(80, min(chunk_size, 2000))
    chunks: list[dict[str, Any]] = []
    if parse_mode == "raw-docai":
        idx = 0
        chunk_num = 1
        while idx < len(joined_text):
            piece = joined_text[idx : idx + step].strip()
            if piece:
                chunks.append(
                    {
                        "chunk_id": f"CHK-{chunk_num:03d}",
                        "start_page": 1 if chunk_num == 1 else 2,
                        "end_page": 2,
                        "char_count": len(piece),
                        "token_estimate": max(8, len(piece) // 4),
                        "content": piece,
                        "chunker_ready": True,
                    }
                )
                chunk_num += 1
            idx += step
        compatibility_note = (
            "raw-docai schema selected: directly compatible with AI.CHUNK_DOCUMENT for semantic "
            "layout-aware chunking (verify dataset location is outside europe-west2 / europe-west6)."
        )
    else:
        chunks.append(
            {
                "chunk_id": "CHK-LAYOUT-INFO",
                "start_page": 1,
                "end_page": 2,
                "char_count": min(len(joined_text), step),
                "token_estimate": max(8, min(len(joined_text), step) // 4),
                "content": joined_text[:step],
                "chunker_ready": False,
                "warning": (
                    "layout-v1 emits human-readable JSON blocks for direct inspection; switch to "
                    "raw-docai when piping parsed_document into AI.CHUNK_DOCUMENT."
                ),
            }
        )
        compatibility_note = (
            "layout-v1 schema selected: optimized for SQL JSON block extraction. Use raw-docai "
            "when chaining directly into AI.CHUNK_DOCUMENT."
        )

    if parse_mode == "raw-docai":
        sql = (
            "SELECT chunk_id, start_page, end_page, content, status\n"
            "FROM AI.CHUNK_DOCUMENT(\n"
            "  (\n"
            "    SELECT\n"
            "      @gcs_uri AS uri,\n"
            "      OBJ.MAKE_REF(@gcs_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}') AS doc_ref,\n"
            "      AI.PARSE_DOCUMENT(\n"
            "        OBJ.MAKE_REF(@gcs_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'),\n"
            "        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',\n"
            "        options => JSON '{\"schema\": \"raw-docai\"}'\n"
            "      ) AS parsed_document\n"
            "  ),\n"
            "  chunk_size => ${CHUNK_SIZE}\n"
            ")"
        ).replace("${CHUNK_SIZE}", str(int(chunk_size)))
    else:
        sql = (
            "SELECT\n"
            "  @gcs_uri AS uri,\n"
            "  TO_JSON_STRING(\n"
            "    AI.PARSE_DOCUMENT(\n"
            "      OBJ.MAKE_REF(@gcs_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'),\n"
            "      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',\n"
            "      options => JSON '{\"schema\": \"layout-v1\"}'\n"
            "    )\n"
            "  ) AS parsed_json"
        )

    return {
        "mode": "offline_preview",
        "badge": "OFFLINE PREVIEW",
        "gcs_uri": gcs_uri,
        "parse_mode": parse_mode,
        "chunk_size": chunk_size,
        "compatibility_note": compatibility_note,
        "sql": sql,
        "blocks": raw_blocks,
        "chunks": chunks,
    }


_TAB3_SQL_TEMPLATE: str = (
    "WITH stage1_candidates AS (\n"
    "  SELECT base.doc_id, base.ticker, base.section_name, base.body_text, distance\n"
    "  FROM AI.SEARCH(\n"
    "    TABLE `bq_ai_workshop.capital_markets_filings`,\n"
    "    'body_text',\n"
    "    @query_text,\n"
    "    mode => '${SEARCH_MODE}',\n"
    "    top_k => ${TOP_K}\n"
    "  )\n"
    ")\n"
    "SELECT rank, score, doc_id, ticker, section_name, body_text\n"
    "FROM AI.RANK(\n"
    "  (SELECT * FROM stage1_candidates LIMIT ${TOP_K}),\n"
    "  'body_text',\n"
    "  @query_text,\n"
    "  model => 'semantic-ranker-default@latest',\n"
    "  top_n => ${RERANK_TOP_N}\n"
    ")\n"
    "ORDER BY rank ASC"
)

_TAB3_SQL_BY_SEARCH_MODE: dict[str, str] = {
    mode: _TAB3_SQL_TEMPLATE.replace("${SEARCH_MODE}", mode)
    for mode in ("HYBRID", "VECTOR", "AUTO")
}


def build_offline_tab3_response(
    *,
    query: str,
    search_mode: str,
    top_k: int,
    rerank_top_n: int,
) -> dict[str, Any]:
    """Return deterministic offline preview payload for Tab 3 (Hybrid Search & AI.RANK)."""
    q_tokens = {tok for tok in re.findall(r"[a-z0-9]+", query.lower()) if len(tok) >= 2}
    scored_candidates: list[dict[str, Any]] = []

    for idx, doc in enumerate(_CAPITAL_MARKETS_DOCS):
        doc_tokens = set(re.findall(r"[a-z0-9]+", (doc["section_name"] + " " + doc["body_text"]).lower()))
        kw_overlap = len(q_tokens & set(doc["keywords"]))
        text_overlap = len(q_tokens & doc_tokens)
        lexical_score = round(min(0.99, 0.25 + 0.14 * text_overlap + 0.12 * kw_overlap), 4)
        vector_score = round(min(0.99, 0.42 + 0.11 * kw_overlap + 0.04 * (len(_CAPITAL_MARKETS_DOCS) - idx) / 8.0), 4)

        if search_mode == "VECTOR":
            stage1_score = vector_score
        elif search_mode == "AUTO":
            stage1_score = round(0.55 * vector_score + 0.45 * lexical_score, 4)
        else:  # HYBRID (RRF blend)
            stage1_score = round(0.50 * vector_score + 0.50 * lexical_score + 0.03 * min(kw_overlap, 3), 4)

        rerank_score = round(min(0.995, stage1_score + 0.08 * kw_overlap + (0.04 if "margin" in doc["body_text"].lower() and "margin" in q_tokens else 0.0)), 4)
        scored_candidates.append(
            {
                "doc_id": doc["doc_id"],
                "ticker": doc["ticker"],
                "filing_type": doc["filing_type"],
                "section_name": doc["section_name"],
                "body_text": doc["body_text"],
                "vector_similarity": vector_score,
                "lexical_bm25": lexical_score,
                "stage1_score": stage1_score,
                "_rerank_score": rerank_score,
            }
        )

    scored_candidates.sort(key=lambda d: d["stage1_score"], reverse=True)
    candidates: list[dict[str, Any]] = []
    for stage1_rank, item in enumerate(scored_candidates[:top_k], start=1):
        entry = {k: v for k, v in item.items() if k != "_rerank_score"}
        entry["stage1_rank"] = stage1_rank
        candidates.append(entry)

    rerank_sorted = sorted(scored_candidates[:top_k], key=lambda d: d["_rerank_score"], reverse=True)
    reranked: list[dict[str, Any]] = []
    stage1_rank_map = {c["doc_id"]: c["stage1_rank"] for c in candidates}
    for final_rank, item in enumerate(rerank_sorted[:rerank_top_n], start=1):
        prior_rank = stage1_rank_map[item["doc_id"]]
        reranked.append(
            {
                "rank": final_rank,
                "prior_rank": prior_rank,
                "rank_delta": prior_rank - final_rank,
                "score": item["_rerank_score"],
                "doc_id": item["doc_id"],
                "ticker": item["ticker"],
                "section_name": item["section_name"],
                "body_text": item["body_text"],
            }
        )

    sql = (
        _TAB3_SQL_BY_SEARCH_MODE[search_mode]
        .replace("${TOP_K}", str(int(top_k)))
        .replace("${RERANK_TOP_N}", str(int(rerank_top_n)))
    )

    return {
        "mode": "offline_preview",
        "badge": "OFFLINE PREVIEW",
        "query": query,
        "search_mode": search_mode,
        "embedding_model": DEFAULT_EMBEDDING_MODEL,
        "ranker_model": RANKER_MODEL,
        "sql": sql,
        "candidates": candidates,
        "reranked": reranked,
    }


def build_offline_tab4_response(
    *,
    scenario: str,
    horizon: int,
    ensemble_size: int,
) -> dict[str, Any]:
    """Return deterministic offline preview payload for Tab 4 (Foundation ML & Causal Lab)."""
    if scenario == "tabfm_vs_xgb":
        # Ensemble boost saturates smoothly from 1..32 per TabFM 1.1 scaling behavior
        ens_gain = round(0.018 * math.log2(max(1, ensemble_size)) / 5.0, 4)
        tabfm_auc = round(min(0.942, 0.884 + ens_gain), 4)
        xgb_auc = 0.891
        metrics = {
            "tabfm_roc_auc": tabfm_auc,
            "xgb_roc_auc": xgb_auc,
            "tabfm_pr_auc": round(tabfm_auc - 0.062, 4),
            "xgb_pr_auc": 0.834,
            "tabfm_training_seconds": 0.0,
            "xgb_training_seconds": 48.5,
            "ensemble_size": ensemble_size,
            "max_rows_cap": 80_000,
            "max_cols_cap": 128,
        }
        series = [
            {
                "segment": "Low DTI (<0.20)",
                "tabfm_default_prob": 0.042,
                "xgb_default_prob": 0.047,
                "observed_rate": 0.045,
            },
            {
                "segment": "Mid DTI (0.20-0.32)",
                "tabfm_default_prob": 0.138,
                "xgb_default_prob": 0.144,
                "observed_rate": 0.141,
            },
            {
                "segment": "High DTI (>0.32)",
                "tabfm_default_prob": 0.346,
                "xgb_default_prob": 0.359,
                "observed_rate": 0.352,
            },
            {
                "segment": "Subprime (<650)",
                "tabfm_default_prob": 0.412,
                "xgb_default_prob": 0.425,
                "observed_rate": 0.419,
            },
        ]
        summary = (
            f"Zero-shot TabFM 1.1 (n_ensembles={ensemble_size}) achieved ROC-AUC {tabfm_auc:.4f} "
            f"with 0s training vs. BQML BOOSTED_TREE_CLASSIFIER ROC-AUC {xgb_auc:.4f} (48.5s train)."
        )
        sql = (
            "WITH train_cohort AS (\n"
            "  SELECT\n"
            "    annual_income_usd, debt_to_income, credit_score, loan_amount_usd,\n"
            "    delinquencies_2y, employment_years, loan_purpose, region,\n"
            "    IF(default_flag = 1, 'default', 'repaid') AS default_label\n"
            "  FROM `bq_ai_workshop.fintech_credit_applications`\n"
            "  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96\n"
            "),\n"
            "pred_cohort AS (\n"
            "  SELECT\n"
            "    annual_income_usd, debt_to_income, credit_score, loan_amount_usd,\n"
            "    delinquencies_2y, employment_years, loan_purpose, region\n"
            "  FROM `bq_ai_workshop.fintech_credit_applications`\n"
            "  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96\n"
            ")\n"
            "SELECT *\n"
            "FROM AI.PREDICT(\n"
            "  (SELECT * FROM train_cohort),\n"
            "  (SELECT * FROM pred_cohort),\n"
            "  label_col => 'default_label',\n"
            "  n_ensembles => ${ENSEMBLE_SIZE}\n"
            ")\n"
            "LIMIT 20"
        ).replace("${ENSEMBLE_SIZE}", str(int(ensemble_size)))
    elif scenario == "timesfm3_multivariate":
        series = []
        for step in range(1, horizon + 1):
            base_load = 148.0 + 24.0 * math.sin((step % 24) * math.pi / 12.0)
            solar_mw = max(0.0, round(28.0 * math.sin(max(0, (step % 24) - 5) * math.pi / 12.0), 2))
            forecast_val = round(base_load - 0.18 * solar_mw, 2)
            band = round(4.5 + 0.35 * step, 2)
            series.append(
                {
                    "step": step,
                    "timestamp": f"2026-01-06T{step % 24:02d}:00:00Z",
                    "substation_id": "SUB-NORTH-01",
                    "forecast_load_mw": forecast_val,
                    "prediction_interval_lower": round(forecast_val - band, 2),
                    "prediction_interval_upper": round(forecast_val + band, 2),
                    "solar_covariate_mw": solar_mw,
                    "anomaly_alert": step == min(horizon, 5),
                }
            )
        metrics = {
            "model": "TimesFM 3.0 (multivariate)",
            "horizon_steps": horizon,
            "mape_pct": 3.42,
            "rmse_mw": 5.18,
            "confidence_level": 0.95,
            "covariates": ["temp_c", "is_peak_hour", "wind_mw"],
        }
        summary = (
            f"TimesFM 3.0 multivariate forecast across {horizon} steps on SUB-NORTH-01 with "
            "past wind and future temperature/peak-hour covariates (MAPE 3.42%, 95% interval)."
        )
        horizon_int = int(horizon)
        sql = (
            "WITH single_series_grid AS (\n"
            "  SELECT\n"
            "    ts, load_mw, solar_mw, wind_mw, temp_c,\n"
            "    CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour\n"
            "  FROM `bq_ai_workshop.energy_iot_grid_telemetry`\n"
            "  WHERE substation_id = 'SUB-NORTH-01'\n"
            "  UNION ALL\n"
            "  SELECT\n"
            "    f_ts AS ts,\n"
            "    CAST(NULL AS FLOAT64) AS load_mw,\n"
            "    CAST(NULL AS FLOAT64) AS solar_mw,\n"
            "    CAST(NULL AS FLOAT64) AS wind_mw,\n"
            "    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,\n"
            "    CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour\n"
            "  FROM UNNEST(\n"
            "    GENERATE_TIMESTAMP_ARRAY(\n"
            "      TIMESTAMP('2026-01-06 00:00:00+00'),\n"
            "      TIMESTAMP_ADD(TIMESTAMP('2026-01-06 00:00:00+00'), INTERVAL ${HORIZON_OFFSET} HOUR),\n"
            "      INTERVAL 1 HOUR\n"
            "    )\n"
            "  ) AS f_ts\n"
            ")\n"
            "SELECT\n"
            "  ts,\n"
            "  ROUND(load_mw.value, 2) AS forecast_load_mw,\n"
            "  ROUND(load_mw.prediction_interval_lower_bound, 2) AS prediction_interval_lower,\n"
            "  ROUND(load_mw.prediction_interval_upper_bound, 2) AS prediction_interval_upper,\n"
            "  ROUND(solar_mw.value, 2) AS forecast_solar_mw,\n"
            "  time_series_type,\n"
            "  confidence_level,\n"
            "  ai_forecast_status\n"
            "FROM AI.FORECAST(\n"
            "  (SELECT * FROM single_series_grid),\n"
            "  model => 'TimesFM 3.0',\n"
            "  timestamp_col => 'ts',\n"
            "  target_cols => ['load_mw', 'solar_mw'],\n"
            "  past_covariate_cols => ['wind_mw'],\n"
            "  future_covariate_cols => ['temp_c', 'is_peak_hour'],\n"
            "  horizon => ${HORIZON},\n"
            "  confidence_level => 0.95\n"
            ")\n"
            "ORDER BY ts\n"
            "LIMIT 60"
        ).replace("${HORIZON}", str(horizon_int)).replace("${HORIZON_OFFSET}", str(max(0, horizon_int - 1)))
    else:  # causal_effect
        series = []
        cumulative_lift = 0.0
        for day in range(1, horizon + 1):
            counterfactual = round(12400.0 + 380.0 * math.sin(day / 2.5), 2)
            lift = round(1450.0 * math.exp(-day / max(horizon, 6)) + 620.0, 2)
            observed = round(counterfactual + lift, 2)
            cumulative_lift += lift
            series.append(
                {
                    "day": day,
                    "date": f"2026-03-{day:02d}",
                    "observed_sales_usd": observed,
                    "counterfactual_sales_usd": counterfactual,
                    "point_effect_usd": lift,
                    "lower_95_usd": round(lift - 240.0, 2),
                    "upper_95_usd": round(lift + 240.0, 2),
                }
            )
        avg_lift = round(cumulative_lift / max(1, horizon), 2)
        metrics = {
            "model": "AI.CAUSAL_EFFECT",
            "horizon_days": horizon,
            "avg_daily_lift_usd": avg_lift,
            "cumulative_lift_usd": round(cumulative_lift, 2),
            "relative_lift_pct": 11.4,
            "p_value": 0.0042,
            "confidence_level": 0.95,
        }
        summary = (
            f"Promotional intervention produced +${cumulative_lift:,.2f} cumulative causal lift "
            f"(+11.4%, p=0.0042) over {horizon} post-intervention days."
        )
        sql = (
            "SELECT *\n"
            "FROM AI.CAUSAL_EFFECT(\n"
            "  (\n"
            "    SELECT\n"
            "      TIMESTAMP(sale_date) AS sale_ts,\n"
            "      category_name,\n"
            "      total_sales_usd\n"
            "    FROM `bq_ai_workshop.v_daily_category_sales`\n"
            "  ),\n"
            "  data_col => 'total_sales_usd',\n"
            "  timestamp_col => 'sale_ts',\n"
            "  intervention_timestamp => TIMESTAMP '2024-03-01 00:00:00+00',\n"
            "  id_cols => ['category_name'],\n"
            "  confidence_level => 0.95,\n"
            "  output_time_series => TRUE\n"
            ")\n"
            "LIMIT @horizon"
        )

    return {
        "mode": "offline_preview",
        "badge": "OFFLINE PREVIEW",
        "scenario": scenario,
        "sql": sql,
        "metrics": metrics,
        "series": series,
        "summary": summary,
    }


def _offline_dlp_deidentify(raw_text: str) -> tuple[str, int, list[str]]:
    """Apply deterministic synthetic Cloud DLP v2 PII masking for offline preview."""
    findings = 0
    matched_types: list[str] = []
    redacted = raw_text

    replacements: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("EMAIL_ADDRESS", _EMAIL_RE),
        ("US_SOCIAL_SECURITY_NUMBER", _SSN_RE),
        ("CREDIT_CARD_NUMBER", _CARD_RE),
        ("PHONE_NUMBER", _PHONE_RE),
    )
    for info_type, pattern in replacements:
        redacted, count = pattern.subn(f"[{info_type}]", redacted)
        if count > 0:
            findings += count
            matched_types.append(info_type)
    return redacted, findings, matched_types


def _offline_model_armor_screen(redacted_text: str) -> tuple[str, list[str]]:
    """Evaluate prompt-injection/exfiltration heuristics strictly after DLP redaction."""
    hits: list[str] = []
    for filter_name, pattern in _INJECTION_PATTERNS:
        if pattern.search(redacted_text):
            hits.append(filter_name)
    verdict = "MATCH_FOUND" if hits else "MATCH_NOT_FOUND"
    return verdict, hits


def build_offline_tab5_response(
    *,
    prompt_text: str,
    tool_output: str,
    include_graph_preview: bool,
    resource_region: str = "us-central1",
) -> dict[str, Any]:
    """Return deterministic offline preview payload for Tab 5 (Safety, GraphRAG & Agent Analytics)."""
    combined_input = prompt_text if not tool_output else f"{prompt_text}\n[TOOL_OUTPUT]\n{tool_output}"
    redacted_text, dlp_count, info_types = _offline_dlp_deidentify(combined_input)
    ma_verdict, ma_hits = _offline_model_armor_screen(redacted_text)

    if ma_verdict == "MATCH_FOUND":
        verdict = "BLOCK_MODEL_ARMOR"
        stage = "model_armor_block"
    elif dlp_count > 0:
        verdict = "ALLOW_AFTER_DLP_REDACTION"
        stage = "dlp_deidentify"
    else:
        verdict = "ALLOW"
        stage = "allow"

    rep_endpoint = f"modelarmor.{resource_region}.rep.googleapis.com"
    audit_trace: list[dict[str, Any]] = [
        {
            "step": 1,
            "service": "cloud_dlp_v2",
            "action": "deidentify_content",
            "status": "REDACTED" if dlp_count > 0 else "CLEAN",
            "findings_count": dlp_count,
            "info_types": info_types,
            "template_id": "bq-ai-workshop-dlp-deid",
            "order_rule": "dlp_strictly_before_model_armor",
        },
        {
            "step": 2,
            "service": "regional_model_armor",
            "action": "sanitize_user_prompt_and_response",
            "endpoint": rep_endpoint,
            "template_id": "bq-ai-workshop-ma-guard",
            "filter_match_state": ma_verdict,
            "matched_filters": ma_hits,
            "floor_settings_mutated": False,
        },
    ]

    agent_events: list[dict[str, Any]] = [
        {
            "event_id": "evt-5001",
            "event_type": "DLP_DEIDENTIFY",
            "agent": "bq_ai_capstone_workflow",
            "latency_ms": 19,
            "status": "REDACTED" if dlp_count > 0 else "OK",
            "detail": f"Masked {dlp_count} PII finding(s) prior to Model Armor.",
        },
        {
            "event_id": "evt-5002",
            "event_type": "MODEL_ARMOR_DECISION",
            "agent": "bq_ai_capstone_workflow",
            "latency_ms": 31,
            "status": "BLOCKED" if ma_verdict == "MATCH_FOUND" else "OK",
            "detail": f"Regional endpoint {rep_endpoint} returned {ma_verdict}.",
        },
        {
            "event_id": "evt-5003",
            "event_type": "MCP_EXECUTE_SQL_READONLY",
            "agent": "bq_ai_capstone_workflow",
            "latency_ms": 142,
            "status": "SKIPPED" if ma_verdict == "MATCH_FOUND" else "OK",
            "detail": "Read-only query capped at >= 50 MiB (52,428,800 bytes).",
        },
    ]

    graph_preview: dict[str, Any] | None = None
    if include_graph_preview:
        graph_preview = {
            "graph_name": "bq_ai_workshop.enterprise_supply_risk_graph",
            "gql_query": (
                "GRAPH `bq_ai_workshop.enterprise_supply_risk_graph`\n"
                "MATCH (a:Account)-[r:EXPOSED_TO]->(c:Counterparty)-[:DISCLOSED_IN]->(f:Filing)\n"
                "RETURN a.account_id, c.entity_name, f.filing_id, r.exposure_usd\n"
                "LIMIT 10"
            ),
            "nodes": [
                {"id": "ACCT-42", "label": "Account", "name": "Commercial Credit Portfolio Q4"},
                {"id": "ENT-ACME", "label": "Counterparty", "name": "Acme Cloud Industries"},
                {"id": "DOC-ACME-01", "label": "Filing", "name": "FY2025 Form 10-K"},
                {"id": "HUB-LAX", "label": "LogisticsHub", "name": "West Coast Gateway"},
            ],
            "edges": [
                {"source": "ACCT-42", "target": "ENT-ACME", "type": "EXPOSED_TO", "weight": 4.8},
                {"source": "ENT-ACME", "target": "DOC-ACME-01", "type": "DISCLOSED_IN", "weight": 1.0},
                {"source": "ENT-ACME", "target": "HUB-LAX", "type": "SHIPS_THROUGH", "weight": 0.82},
            ],
        }

    return {
        "mode": "offline_preview",
        "badge": "OFFLINE PREVIEW",
        "verdict": verdict,
        "stage": stage,
        "dlp_findings_count": dlp_count,
        "redacted_text": redacted_text,
        "model_armor_verdict": ma_verdict,
        "audit_trace": audit_trace,
        "agent_events": agent_events,
        "graph_preview": graph_preview,
    }


def get_canonical_models_summary() -> dict[str, str]:
    """Return canonical active models displayed in `/api/config` and the Architecture modal."""
    return {
        "gemini_flash": DEFAULT_GEMINI_MODEL,
        "gemini_flash_lite": DEFAULT_GEMINI_LITE_MODEL,
        "gemini_pro": DEFAULT_GEMINI_PRO_MODEL,
        "embedding_multimodal": DEFAULT_EMBEDDING_MODEL,
        "embedding_text": DEFAULT_TEXT_EMBEDDING_MODEL,
        "embedding_legacy_mm": DEFAULT_MULTIMODAL_EMBEDDING_MODEL,
        "ranker": RANKER_MODEL,
    }
