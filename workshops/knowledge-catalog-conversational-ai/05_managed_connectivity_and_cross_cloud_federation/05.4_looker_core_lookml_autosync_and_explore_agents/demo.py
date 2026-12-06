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
"""Lesson 05.4: Looker Core (~4h auto-sync), LookML AI curation parser & Explore Data Agents."""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.ca_client import (  # noqa: E402
    build_ca_job_labels,
    validate_chat_datasources,
    validate_query_data_engine,
)
from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    validate_regional_alignment,
)
from kc_ai_lab.config import load_config, mask_identifier  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

LOOKML_SAMPLE_DIR: Path = WORKSHOP_ROOT / "data" / "lookml_sample"
DEFAULT_DRY_RUN_PROJECT: str = "example-kc-project"
DEFAULT_DRY_RUN_LOOKER_URI: str = "https://example-looker-instance.cloud.looker.com"
LOOKER_AUTOSYNC_CADENCE_HOURS: float = 4.0
RECOMMENDED_MAX_LOOKER_EXPLORES: int = 5

_BLOCK_HEADER_RE = re.compile(r"\b(view|explore|dimension|measure)\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*\{")
_ALLOWED_VALUE_RE = re.compile(
    r'allowed_value\s*:\s*\{\s*label\s*:\s*"([^"]*)"\s+value\s*:\s*"([^"]*)"\s*\}'
)
_QUOTED_STR_RE = re.compile(r'"([^"]*)"')


def _strip_lookml_comments(text: str) -> str:
    """Remove `#` line comments outside double-quoted strings."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        in_quote = False
        escaped = False
        cut = len(line)
        for idx, ch in enumerate(line):
            if escaped:
                escaped = False
                continue
            if ch == "\\" and in_quote:
                escaped = True
                continue
            if ch == '"':
                in_quote = not in_quote
                continue
            if ch == "#" and not in_quote:
                cut = idx
                break
        cleaned_lines.append(line[:cut])
    return "\n".join(cleaned_lines)


def _extract_named_blocks(text: str, target_kinds: frozenset[str]) -> list[tuple[str, str, str]]:
    """Extract brace-balanced `kind: name { ... }` LookML blocks safely (supports nested braces)."""
    src = _strip_lookml_comments(text)
    blocks: list[tuple[str, str, str]] = []
    pos = 0
    n = len(src)

    while pos < n:
        match = _BLOCK_HEADER_RE.search(src, pos)
        if not match:
            break
        kind, name = match.group(1), match.group(2)
        brace_start = match.end() - 1
        depth = 0
        in_quote = False
        escaped = False
        i = brace_start
        while i < n:
            ch = src[i]
            if escaped:
                escaped = False
            elif ch == "\\" and in_quote:
                escaped = True
            elif ch == '"':
                in_quote = not in_quote
            elif not in_quote:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
            i += 1
        if depth != 0:
            raise ValueError(f"Unbalanced braces in LookML {kind} '{name}'.")
        body = src[brace_start + 1 : i]
        if kind in target_kinds:
            blocks.append((kind, name, body))
            pos = i + 1
        else:
            pos = brace_start + 1
    return blocks


def _extract_scalar(body: str, key: str) -> str | None:
    quoted = re.search(rf'\b{re.escape(key)}\s*:\s*"([^"]*)"', body)
    if quoted:
        return quoted.group(1)
    bare = re.search(rf"\b{re.escape(key)}\s*:\s*([A-Za-z0-9_.-]+)", body)
    return bare.group(1) if bare else None


def _extract_bracket_list(body: str, key: str) -> list[str]:
    match = re.search(rf"\b{re.escape(key)}\s*:\s*\[([^\]]*)\]", body, flags=re.DOTALL)
    if not match:
        return []
    inner = match.group(1).strip()
    if not inner:
        return []
    quoted = _QUOTED_STR_RE.findall(inner)
    if quoted and key == "synonyms":
        return quoted
    return [part.strip() for part in inner.split(",") if part.strip()]


def parse_lookml_view(text: str) -> dict[str, Any]:
    """Parse a `.view.lkml` file including nested `allowed_value`, `synonyms`, `hidden`, `filters`."""
    views = _extract_named_blocks(text, frozenset({"view"}))
    if not views:
        raise ValueError("No `view:` block found in LookML view file.")
    _, view_name, view_body = views[0]

    # Separate view-level header lines (before the first dimension/measure block).
    first_field = re.search(r"\b(?:dimension|measure)\s*:", view_body)
    header = view_body[: first_field.start()] if first_field else view_body
    sql_tbl_match = re.search(r"\bsql_table_name\s*:\s*(.*?)\s*;;", header, flags=re.DOTALL)
    sql_table_name = sql_tbl_match.group(1).strip().strip("`") if sql_tbl_match else ""

    fields: list[dict[str, Any]] = []
    for kind, fname, fbody in _extract_named_blocks(view_body, frozenset({"dimension", "measure"})):
        sql_match = re.search(r"\bsql\s*:\s*(.*?)\s*;;", fbody, flags=re.DOTALL)
        allowed_values = [
            {"label": lbl, "value": val} for lbl, val in _ALLOWED_VALUE_RE.findall(fbody)
        ]
        # Strip allowed_value blocks before reading field-level `label:` to avoid grabbing enum labels.
        fbody_no_enums = _ALLOWED_VALUE_RE.sub("", fbody)
        raw_filters = re.search(r"\bfilters\s*:\s*\[([^\]]*)\]", fbody_no_enums)
        filters = [raw_filters.group(1).strip()] if raw_filters and raw_filters.group(1).strip() else []

        fields.append(
            {
                "kind": kind,
                "name": fname,
                "type": _extract_scalar(fbody_no_enums, "type") or "string",
                "primary_key": (_extract_scalar(fbody_no_enums, "primary_key") or "no").lower() == "yes",
                "hidden": (_extract_scalar(fbody_no_enums, "hidden") or "no").lower() == "yes",
                "label": _extract_scalar(fbody_no_enums, "label"),
                "description": _extract_scalar(fbody_no_enums, "description"),
                "synonyms": _extract_bracket_list(fbody_no_enums, "synonyms"),
                "allowed_values": allowed_values,
                "filters": filters,
                "value_format_name": _extract_scalar(fbody_no_enums, "value_format_name"),
                "sql": sql_match.group(1).strip() if sql_match else "",
            }
        )

    return {
        "view": view_name,
        "sql_table_name": sql_table_name,
        "label": _extract_scalar(header, "label"),
        "description": _extract_scalar(header, "description"),
        "fields": fields,
    }


def parse_lookml_model(text: str, *, model_name: str = "retail_analytics") -> dict[str, Any]:
    """Parse a `.model.lkml` file for `connection`, `include`, and `explore` declarations."""
    clean = _strip_lookml_comments(text)
    connection = _extract_scalar(clean, "connection") or ""
    includes = re.findall(r'\binclude\s*:\s*"([^"]+)"', clean)
    explores = [
        {
            "name": ename,
            "label": _extract_scalar(ebody, "label"),
            "description": _extract_scalar(ebody, "description"),
        }
        for _, ename, ebody in _extract_named_blocks(clean, frozenset({"explore"}))
    ]
    return {
        "model": model_name,
        "connection": connection,
        "includes": includes,
        "explores": explores,
    }


def parse_lookml_dashboard(text: str) -> dict[str, Any]:
    """Parse a `.dashboard.lkml` YAML definition including the Conversational Analytics `agent:` key."""
    parsed = yaml.safe_load(text)
    if not isinstance(parsed, list) or not parsed or not isinstance(parsed[0], Mapping):
        raise ValueError("LookML dashboard must deserialize to a non-empty YAML list of objects.")
    dash = parsed[0]
    elements = [
        {
            "title": str(el.get("title", "")),
            "model": str(el.get("model", "")),
            "explore": str(el.get("explore", "")),
            "type": str(el.get("type", "")),
            "fields": [str(f) for f in el.get("fields", [])],
        }
        for el in dash.get("elements", [])
        if isinstance(el, Mapping)
    ]
    return {
        "dashboard": str(dash["dashboard"]),
        "title": str(dash.get("title", "")),
        "layout": str(dash.get("layout", "")),
        "agent": str(dash.get("agent", "")).strip() or None,
        "elements": elements,
    }


def score_lookml_ai_curation(view: Mapping[str, Any]) -> dict[str, Any]:
    """Compute AI-readiness curation scorecard over visible LookML fields (excluding `hidden: yes`)."""
    all_fields = list(view.get("fields", []))
    hidden_fields = [f["name"] for f in all_fields if f.get("hidden")]
    visible_fields = [f for f in all_fields if not f.get("hidden")]

    signal_counts: dict[str, int] = {
        "label": 0,
        "description": 0,
        "synonyms": 0,
        "allowed_value": 0,
        "filters": 0,
    }
    per_field: list[dict[str, Any]] = []
    recommendations: list[str] = []

    for fld in visible_fields:
        signals: list[str] = []
        if fld.get("label"):
            signals.append("label")
            signal_counts["label"] += 1
        if fld.get("description"):
            signals.append("description")
            signal_counts["description"] += 1
        if fld.get("synonyms"):
            signals.append("synonyms")
            signal_counts["synonyms"] += 1
        if fld.get("allowed_values"):
            signals.append("allowed_value")
            signal_counts["allowed_value"] += 1
        if fld.get("filters"):
            signals.append("filters")
            signal_counts["filters"] += 1
        if not fld.get("description"):
            recommendations.append(f"Add `description` to visible {fld['kind']} `{fld['name']}`.")
        per_field.append(
            {
                "name": fld["name"],
                "kind": fld["kind"],
                "signal_count": len(signals),
                "signals": signals,
            }
        )

    annotated = sum(1 for item in per_field if item["signal_count"] > 0)
    coverage = annotated / max(1, len(visible_fields))
    return {
        "view": str(view["view"]),
        "total_fields": len(all_fields),
        "hidden_fields": hidden_fields,
        "visible_field_count": len(visible_fields),
        "annotated_visible_count": annotated,
        "curation_coverage": round(coverage, 4),
        "signal_counts": signal_counts,
        "per_field": per_field,
        "recommendations": recommendations,
    }


def validate_explore_agent_budget(explores: Sequence[Mapping[str, Any]]) -> list[str]:
    """Enforce `1 <= len(explores) <= 5` recommended Looker Explore Data Agent scope."""
    count = len(explores)
    if count <= 0:
        raise ValueError("A Looker Explore Data Agent must bind at least 1 curated Explore.")
    if count > RECOMMENDED_MAX_LOOKER_EXPLORES:
        raise ValueError(
            f"Looker Explore count ({count}) exceeds recommended <= {RECOMMENDED_MAX_LOOKER_EXPLORES} "
            "Explores per agent; split by business domain to preserve SQL precision."
        )
    return [str(e["name"]) for e in explores]


def build_looker_explore_agent_context(
    *,
    looker_instance_uri: str,
    model_name: str,
    explores: Sequence[Mapping[str, Any]],
    agent_id: str = "retail-margin-data-agent",
) -> dict[str, Any]:
    """Build real `geminidataanalytics` v1 Looker Explore references & verified golden queries."""
    from google.cloud import geminidataanalytics as gda

    validate_chat_datasources(["looker"])
    explore_names = validate_explore_agent_budget(explores)

    # Confirm QueryData strictly rejects Looker (must route through DataChatService.Chat v1).
    query_data_rejected = False
    try:
        validate_query_data_engine("looker")
    except ValueError:
        query_data_rejected = True

    refs = [
        gda.LookerExploreReference(
            looker_instance_uri=looker_instance_uri,
            lookml_model=model_name,
            explore=ename,
        )
        for ename in explore_names
    ]
    golden_queries = [
        gda.LookerGoldenQuery(
            natural_language_questions=[
                "What is Net Realized Margin by sales region?",
                "Show net profit dollars grouped by geo territory.",
            ],
            looker_query=gda.LookerQuery(
                model=model_name,
                explore=explore_names[0],
                fields=[
                    f"{explore_names[0]}.region",
                    f"{explore_names[0]}.net_realized_margin",
                ],
                sorts=[f"{explore_names[0]}.net_realized_margin desc"],
                limit="10",
            ),
        ),
        gda.LookerGoldenQuery(
            natural_language_questions=[
                "Compare active order revenue across product categories for Complete orders."
            ],
            looker_query=gda.LookerQuery(
                model=model_name,
                explore=explore_names[0],
                fields=[
                    f"{explore_names[0]}.category",
                    f"{explore_names[0]}.active_order_revenue",
                ],
                filters=[
                    gda.LookerQuery.Filter(field=f"{explore_names[0]}.status", value="Complete")
                ],
                limit="10",
            ),
        ),
    ]
    context = gda.Context(
        system_instruction=(
            "Answer retail margin questions strictly from the governed Looker Explore. "
            "Never expose hidden surrogate keys or mix Cancelled/Returned orders into realized margin."
        ),
        datasource_references=gda.DatasourceReferences(
            looker=gda.LookerExploreReferences(explore_references=refs)
        ),
        looker_golden_queries=golden_queries,
    )
    labels = build_ca_job_labels(data_agent_id=agent_id)
    return {
        "sdk_context_class": type(context).__name__,
        "api_method": "DataChatService.Chat (v1)",
        "query_data_explicitly_rejected": query_data_rejected,
        "explore_count": len(refs),
        "explores": explore_names,
        "golden_query_count": len(context.looker_golden_queries),
        "labels": labels,
        "advanced_analytics_note": (
            "Optional ephemeral Python sandbox operates post-query on governed Looker result sets; "
            "requires explicit admin enablement and never bypasses Looker access_filter rules."
        ),
    }


def build_looker_lineage_and_publishing_plan(
    *,
    project_id: str,
    bq_location: str,
    view: Mapping[str, Any],
    model: Mapping[str, Any],
    dashboard: Mapping[str, Any],
    app_location: str = "global",
    gateway_region: str = "us-central1",
) -> dict[str, Any]:
    """Build bidirectional BigQuery <-> Looker Core lineage & Gemini Enterprise publishing plan."""
    validate_regional_alignment(app_location, gateway_region)
    raw_table = str(view.get("sql_table_name", ""))
    parts = [p for p in raw_table.split(".") if p]
    if len(parts) == 2:
        dataset, table = parts
    elif len(parts) == 3:
        _, dataset, table = parts
    else:
        raise ValueError(f"Expected dataset.table in sql_table_name, got {raw_table!r}.")

    bq_entry = build_bigquery_entry_name(project_id, bq_location, dataset, table)
    explore_name = model["explores"][0]["name"]
    return {
        "autosync_cadence_hours": LOOKER_AUTOSYNC_CADENCE_HOURS,
        "bidirectional_lineage": [
            {
                "from": f"bigquery:{project_id}.{dataset}.{table}",
                "to": f"looker:{model['model']}.view.{view['view']}",
                "direction": "upstream_to_lookml",
            },
            {
                "from": f"looker:{model['model']}.view.{view['view']}",
                "to": f"looker:{model['model']}.explore.{explore_name}",
                "direction": "view_to_explore",
            },
            {
                "from": f"looker:{model['model']}.explore.{explore_name}",
                "to": f"looker:dashboard.{dashboard['dashboard']}",
                "direction": "explore_to_dashboard",
            },
        ],
        "bigquery_entry_name": bq_entry,
        "dashboard_agent_binding": dashboard.get("agent"),
        "gemini_enterprise_publishing": {
            "app_location": app_location,
            "gateway_region": gateway_region,
            "identity_mode": "per_user_oauth_passthrough",
            "regional_alignment_valid": True,
        },
    }


def check_looker_tenant_gate(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Deterministically gate live Looker Core API calls on `LOOKER_INSTANCE_URI`."""
    env = os.environ if environ is None else environ
    uri = env.get("LOOKER_INSTANCE_URI", "").strip()
    configured = uri.startswith("https://") and len(uri) > len("https://")
    return {
        "env_var": "LOOKER_INSTANCE_URI",
        "configured": configured,
        "mode": "live_looker_configured" if configured else "unconfigured_deterministic_validation",
        "masked_uri": mask_identifier(uri.removeprefix("https://")) if configured else "",
    }


def run_looker_bridge_validation(
    *,
    project_id: str,
    bq_location: str = "US",
    gateway_region: str = "us-central1",
    lookml_dir: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Parse all LookML sample files, score curation, build SDK protos & validate publishing."""
    base = Path(lookml_dir) if lookml_dir is not None else LOOKML_SAMPLE_DIR
    env = os.environ if environ is None else environ

    view = parse_lookml_view((base / "retail_orders.view.lkml").read_text(encoding="utf-8"))
    model = parse_lookml_model(
        (base / "retail_analytics.model.lkml").read_text(encoding="utf-8"),
        model_name="retail_analytics",
    )
    dashboard = parse_lookml_dashboard(
        (base / "executive_margin.dashboard.lkml").read_text(encoding="utf-8")
    )
    scorecard = score_lookml_ai_curation(view)

    # Confirm dashboard elements reference a declared model and explore.
    declared_explores = {e["name"] for e in model["explores"]}
    for elem in dashboard["elements"]:
        if elem["model"] != model["model"] or elem["explore"] not in declared_explores:
            raise ValueError(
                f"Dashboard element {elem['title']!r} references unknown "
                f"{elem['model']}.{elem['explore']}."
            )
    if not dashboard.get("agent"):
        raise ValueError("Dashboard is missing the Conversational Analytics `agent:` binding.")

    gate = check_looker_tenant_gate(env)
    uri = env.get("LOOKER_INSTANCE_URI", "").strip() or DEFAULT_DRY_RUN_LOOKER_URI
    agent_label_id = str(dashboard["agent"]).replace("_", "-")
    agent_ctx = build_looker_explore_agent_context(
        looker_instance_uri=uri,
        model_name=model["model"],
        explores=model["explores"],
        agent_id=agent_label_id,
    )
    app_loc = env.get("GEMINI_ENTERPRISE_LOCATION", "global").strip() or "global"
    lineage_plan = build_looker_lineage_and_publishing_plan(
        project_id=project_id,
        bq_location=bq_location,
        view=view,
        model=model,
        dashboard=dashboard,
        app_location=app_loc,
        gateway_region=gateway_region,
    )
    return {
        "view": view,
        "model": model,
        "dashboard": dashboard,
        "scorecard": scorecard,
        "agent_context": agent_ctx,
        "lineage_and_publishing": lineage_plan,
        "tenant_gate": gate,
    }


def build_plan(project_label: str) -> list[str]:
    """Return ordered execution plan for Lesson 05.4."""
    return [
        "1. Parse data/lookml_sample/{retail_analytics.model,retail_orders.view,executive_margin.dashboard}.lkml.",
        "2. Compute AI-curation scorecard over visible fields (excluding hidden: yes surrogate keys).",
        "3. Enforce <= 5 Explores budget and verify DataChatService.Chat (v1) vs QueryData rejection.",
        "4. Build real geminidataanalytics v1 LookerExploreReference, LookerGoldenQuery & Context protos.",
        f"5. Verify LookML dashboard `agent:` binding, ~4h auto-sync bidirectional BigQuery lineage ({project_label}), Advanced Analytics sandbox note & Gemini Enterprise regional alignment.",
        "6. Gate live Looker Core calls strictly on LOOKER_INSTANCE_URI (exit 0 cleanly when unset).",
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.4: Looker Core auto-sync, LookML AI curation & Explore Data Agents."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print planned steps and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse LookML samples and validate geminidataanalytics v1 protos offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    if args.print_plan:
        label = cfg.masked_project_id if cfg.is_valid_project else "<your-project-id>"
        print(f"[05.4][plan] project={label}")
        for step in build_plan(label):
            print(f"  {step}")
        return 0

    if not args.dry_run:
        try:
            cfg = verify_gcp_preflight(check_live_apis=False)
        except KcAiPreflightError as exc:
            print(f"[05.4][notice] GCP project unset ({exc}); running deterministic LookML checks.")

    proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
    res = run_looker_bridge_validation(
        project_id=proj,
        bq_location=cfg.bq_location,
        gateway_region=cfg.resource_region,
    )
    mode = "dry-run" if args.dry_run else "validated"
    sc = res["scorecard"]
    ac = res["agent_context"]
    print(
        f"[05.4][{mode}] LookML view={sc['view']} | visible={sc['visible_field_count']}/{sc['total_fields']} "
        f"| hidden={sc['hidden_fields']} | curation={sc['curation_coverage']:.0%}"
    )
    print(
        f"[05.4][{mode}] Dashboard agent: {res['dashboard']['agent']} "
        f"| explores={ac['explore_count']}/{RECOMMENDED_MAX_LOOKER_EXPLORES} "
        f"| golden_queries={ac['golden_query_count']} "
        f"| query_data_rejected={ac['query_data_explicitly_rejected']}"
    )
    print(
        f"[05.4][{mode}] Auto-sync cadence: ~{res['lineage_and_publishing']['autosync_cadence_hours']:.0f}h "
        f"| lineage_edges={len(res['lineage_and_publishing']['bidirectional_lineage'])} "
        f"| GE_region_ok={res['lineage_and_publishing']['gemini_enterprise_publishing']['regional_alignment_valid']}"
    )
    print(f"[05.4][gate] {res['tenant_gate']['env_var']}: {res['tenant_gate']['mode']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
