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
"""Backend data provider powering Studio LIVE GCP and OFFLINE PREVIEW modes."""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import unquote

import yaml
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS, get_catalog_client
from kc_ai_lab.config import WORKSHOP_ROOT, KcAiConfig, load_config
from kc_ai_lab.datasets import CERTIFIED_TABLES, RESTRICTED_TABLES, STALE_DQ_TABLES, TRAP_TABLES
from kc_ai_lab.eval_metrics import load_eval_golden, paired_bootstrap_ci
from kc_ai_lab.okf import load_okf_bundle
from kc_ai_lab.pricing import (
    check_pricing_staleness,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    load_pricing,
)
from kc_ai_lab.safety import check_metadata_gate, screen_text_dlp_then_model_armor
from kc_ai_lab.sanitizer import sanitize_text
from kc_ai_lab.sql_guard import validate_sql_guardrails
from studio.preview_fixtures import (
    PREVIEW_ABLATION_VECTORS,
    PREVIEW_CATALOG_ENTRIES,
    PREVIEW_CHANGE_REQUESTS,
    PREVIEW_DQ_SCORECARDS,
    PREVIEW_LINEAGE_EDGES,
)

ALLOWLISTED_GCS_BUCKETS: frozenset[str] = frozenset({"kc-ai-workshop-signals"})
_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_INJECTION_HINT_RE = re.compile(
    r"(?i)(?:ignore\s+previous\s+instructions|system\s+prompt|jailbreak|drop\s+table)"
)
_EMAIL_MASK_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")


def validate_allowlisted_gcs_uri(uri: str, cfg: KcAiConfig) -> str:
    """Validate a `gs://` URI strictly against allowlisted buckets with zero path traversal."""
    raw = (uri or "").strip()
    decoded = unquote(raw)
    if not raw.startswith("gs://") or not decoded.startswith("gs://"):
        raise ValueError("URI must use the `gs://` scheme.")
    if "\\" in decoded or "\x00" in decoded or ".." in decoded.split("/"):
        raise ValueError("URI contains prohibited path traversal or control characters.")
    if ".." in decoded:
        raise ValueError("URI must not contain `..` segments.")
    remainder = decoded.removeprefix("gs://")
    bucket, sep, obj_path = remainder.partition("/")
    allowed = set(ALLOWLISTED_GCS_BUCKETS)
    if cfg.effective_bucket:
        allowed.add(cfg.effective_bucket)
    if not bucket or bucket not in allowed:
        raise ValueError(f"Bucket {bucket!r} is not in the workshop allowlist.")
    if not sep or not obj_path or obj_path.startswith("/"):
        raise ValueError("URI must include a non-empty relative object path.")
    for seg in obj_path.split("/"):
        if not seg or seg in {".", ".."} or not _SAFE_SEGMENT_RE.match(seg):
            raise ValueError(f"Invalid URI path segment: {seg!r}.")
    return raw


class StudioDataProvider:
    """Serves live GCP responses when configured or explicitly badged OFFLINE PREVIEW payloads."""

    def __init__(self, *, force_offline: bool = False) -> None:
        self.cfg: KcAiConfig = load_config()
        env_offline = os.environ.get("KC_AI_STUDIO_OFFLINE", "").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        self.offline: bool = force_offline or env_offline or not self.cfg.is_valid_project

    @property
    def badge(self) -> str:
        """Return explicit UI badge label: `OFFLINE PREVIEW` or `LIVE GCP`."""
        return "OFFLINE PREVIEW" if self.offline else "LIVE GCP"

    def search_and_context(
        self,
        *,
        query: str,
        output_format: str = "yaml",
        context_budget: int = 2400,
    ) -> dict[str, Any]:
        """Tab 1: Filtered `search_entries` and compressed `lookup_context` preview."""
        if not self.offline:
            try:
                from google.cloud import dataplex_v1

                client = get_catalog_client(self.cfg)
                req = dataplex_v1.SearchEntriesRequest(
                    name=f"projects/{self.cfg.project_id}/locations/global",
                    query=query,
                    page_size=8,
                    semantic_search=True,
                )
                live_hits = [
                    {
                        "fqn": sanitize_text(
                            h.dataplex_entry.fully_qualified_name, project_id=self.cfg.project_id
                        ),
                        "entry_type": h.dataplex_entry.entry_type,
                    }
                    for h in client.search_entries(request=req)
                ]
                rendered = (
                    yaml.safe_dump({"entries": live_hits}, sort_keys=False)
                    if output_format == "yaml"
                    else str(live_hits)
                )[:context_budget]
                return {
                    "badge": self.badge,
                    "query": query,
                    "output_format": output_format,
                    "context_budget": context_budget,
                    "results": live_hits,
                    "rendered_context": rendered,
                }
            except Exception as exc:
                safe_msg = sanitize_text(str(exc), project_id=self.cfg.project_id)
                return {
                    "badge": self.badge,
                    "query": query,
                    "output_format": output_format,
                    "context_budget": context_budget,
                    "results": [],
                    "error": safe_msg,
                    "rendered_context": "",
                }

        tokens = [t.lower() for t in re.split(r"\W+", query) if t]
        matches = [
            entry
            for entry in PREVIEW_CATALOG_ENTRIES
            if not tokens
            or any(
                tok in entry["table"].lower()
                or tok in entry["vertical"].lower()
                or tok in entry["summary"].lower()
                for tok in tokens
            )
        ] or list(PREVIEW_CATALOG_ENTRIES[:3])
        compact = [
            {
                "table": m["table"],
                "tier": m["tier"],
                "is_certified": m["is_certified"],
                "sensitivity": m["sensitivity"],
                "glossary_terms": m["glossary_terms"],
            }
            for m in matches[:10]
        ]
        if output_format == "yaml":
            rendered = yaml.safe_dump({"context": compact}, sort_keys=False)
        elif output_format == "xml":
            rows = "".join(
                f"<entry table='{c['table']}' tier='{c['tier']}' certified='{c['is_certified']}'/>"
                for c in compact
            )
            rendered = f"<knowledgeContext>{rows}</knowledgeContext>"
        else:
            import json

            rendered = json.dumps({"context": compact}, indent=2)
        raw_total = sum(m["raw_tokens"] for m in matches)
        ctx_total = sum(m["context_tokens"] for m in matches)
        return {
            "badge": self.badge,
            "query": query,
            "output_format": output_format,
            "context_budget": context_budget,
            "results": matches,
            "raw_tokens": raw_total,
            "context_tokens": ctx_total,
            "compression_ratio": round(1.0 - (ctx_total / max(1, raw_total)), 3),
            "rendered_context": rendered[:context_budget],
        }

    def inspect_okf(self, *, context_budget: int = 2400, source_uri: str) -> dict[str, Any]:
        """Tab 2: OKF v0.2 Context Set progressive-disclosure hops & changeRequest preview."""
        bundle = load_okf_bundle(
            WORKSHOP_ROOT / "data" / "okf_context_set", context_budget=context_budget
        )
        return {
            "badge": self.badge,
            "source_uri": source_uri,
            "okf_version": bundle["okf_version"],
            "catalog_tool_managed": bundle["catalog_manifest"]["tool_managed"],
            "total_chars": bundle["total_chars"],
            "context_budget": context_budget,
            "documents": [
                {
                    "relative_path": d["relative_path"],
                    "kind": d["frontmatter"].get("kind", "doc"),
                    "provenance": d["frontmatter"].get("provenance"),
                    "stale_after": str(d["frontmatter"].get("stale_after")),
                    "verified": d["frontmatter"].get("verified", False),
                    "char_count": d["char_count"],
                }
                for d in bundle["documents"]
            ],
            "skipped_by_budget": bundle["skipped_by_budget"],
            "change_requests": list(PREVIEW_CHANGE_REQUESTS),
        }

    def health_and_lineage(self) -> dict[str, Any]:
        """Tab 3: 7-dimension Auto DQ scorecards, profiling modes, and PII blast radius."""
        return {
            "badge": self.badge,
            "scorecards": PREVIEW_DQ_SCORECARDS,
            "profiling_modes": [
                {"mode": "STANDARD", "status": "GA", "target": "Structured BigQuery tables"},
                {"mode": "LIGHTWEIGHT", "status": "Preview", "target": "Fast low-cost column stats"},
                {
                    "mode": "UNSTRUCTURED",
                    "status": "Preview (REST v1)",
                    "target": "BigLake ObjectTable obj_governance_sops -> graph-profile",
                },
            ],
            "lineage_edges": list(PREVIEW_LINEAGE_EDGES),
            "retention_days": 30,
            "max_streaming_hops": 100,
        }

    def ablation_and_finops(self) -> dict[str, Any]:
        """Tab 4: 4-tier NL2SQL ablation with real paired bootstrap CIs & FinOps telemetry."""
        golden = load_eval_golden()
        base = PREVIEW_ABLATION_VECTORS["T0_raw_schema"]
        tiers_summary: list[dict[str, Any]] = []
        for name, vec in PREVIEW_ABLATION_VECTORS.items():
            stats = paired_bootstrap_ci(base, vec, n_resamples=500, seed=42)
            tiers_summary.append(
                {
                    "tier": name,
                    "accuracy": round(stats["treatment_mean"], 3),
                    "lift_vs_t0": round(stats["mean_diff"], 3),
                    "ci_low": round(stats["ci_low"], 3),
                    "ci_high": round(stats["ci_high"], 3),
                }
            )
        pricing = load_pricing()
        doc_usage = compute_billable_token_usage(
            {"promptTokenCount": 42_000, "candidatesTokenCount": 8_500, "thoughtsTokenCount": 14_200},
            model=self.cfg.gemini_model,
            pricing=pricing,
        )
        return {
            "badge": self.badge,
            "golden_prompt_count": len(golden),
            "tiers": tiers_summary,
            "pricing_retrieved_date": pricing["retrieved_date"],
            "pricing_staleness_warning": check_pricing_staleness(pricing),
            "data_documentation_usage": doc_usage,
            "sample_bq_scan_usd_100mib": estimate_bq_scan_cost_usd(104_857_600, pricing=pricing),
            "mcp_endpoint_count": len(HOSTED_MCP_ENDPOINTS),
        }

    def run_guarded_chat(
        self,
        *,
        prompt: str,
        target_table: str,
        sql_candidate: str = "",
    ) -> dict[str, Any]:
        """Tab 5: Run Layer 1 Metadata Gate -> Layer 2 DLP v2 -> Layer 3 Regional Model Armor."""
        tbl_short = target_table.strip().strip("`").split(".")[-1].lower()
        gate = check_metadata_gate(
            table=target_table,
            sensitivity="RESTRICTED_PII" if tbl_short in RESTRICTED_TABLES else "INTERNAL",
            tier="BRONZE_ADHOC" if tbl_short in TRAP_TABLES else "GOLD",
            is_certified=tbl_short in CERTIFIED_TABLES,
            dq_passed=tbl_short not in STALE_DQ_TABLES,
        )
        if not gate.allowed:
            return {
                "badge": self.badge,
                "allowed": False,
                "stage": gate.stage,
                "bytes_billed": 0,
                "reason": gate.reason,
                "trace": gate.audit_trace,
            }

        if sql_candidate.strip():
            sql_res = validate_sql_guardrails(sql_candidate, readonly_only=True)
            if not sql_res.ok:
                return {
                    "badge": self.badge,
                    "allowed": False,
                    "stage": "sql_guard_block",
                    "bytes_billed": 0,
                    "reason": "; ".join(sql_res.errors),
                    "trace": gate.audit_trace,
                }

        if not self.offline:
            verdict = screen_text_dlp_then_model_armor(prompt, self.cfg, direction="prompt")
            return {
                "badge": self.badge,
                "allowed": verdict.allowed,
                "stage": verdict.stage,
                "dlp_findings_count": verdict.dlp_findings_count,
                "model_armor_verdict": verdict.model_armor_verdict,
                "redacted_prompt": verdict.redacted_text,
                "reason": verdict.reason,
                "trace": [*gate.audit_trace, *verdict.audit_trace],
            }

        # Explicit OFFLINE PREVIEW deterministic pipeline preview (never used by lesson code).
        emails_found = _EMAIL_MASK_RE.findall(prompt)
        masked_prompt = _EMAIL_MASK_RE.sub("[EMAIL_ADDRESS]", prompt)
        ma_hit = bool(_INJECTION_HINT_RE.search(masked_prompt))
        trace = [
            *gate.audit_trace,
            {"layer": "dlp_v2_preview", "findings_count": len(emails_found)},
            {
                "layer": "model_armor_rep_preview",
                "verdict": "MATCH_FOUND" if ma_hit else "NO_MATCH_FOUND",
            },
        ]
        return {
            "badge": self.badge,
            "allowed": not ma_hit,
            "stage": "model_armor_block" if ma_hit else ("dlp_deidentify" if emails_found else "allow"),
            "dlp_findings_count": len(emails_found),
            "model_armor_verdict": "MATCH_FOUND" if ma_hit else "NO_MATCH_FOUND",
            "redacted_prompt": masked_prompt,
            "bytes_billed": 0,
            "reason": (
                "Prompt injection pattern blocked in OFFLINE PREVIEW."
                if ma_hit
                else "Passed 3-layer gate in OFFLINE PREVIEW (enable live GCP ADC to query BigQuery)."
            ),
            "trace": trace,
        }
