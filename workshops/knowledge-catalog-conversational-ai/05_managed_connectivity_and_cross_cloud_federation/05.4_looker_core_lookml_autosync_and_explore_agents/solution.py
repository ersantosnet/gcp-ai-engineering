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
"""Lesson 05.4 Reference Solution: LookML AI curation parser & Explore Data Agent validation."""

from __future__ import annotations

import argparse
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

from kc_ai_lab.ca_client import validate_chat_datasources, validate_query_data_engine  # noqa: E402
from kc_ai_lab.catalog_ops import validate_regional_alignment  # noqa: E402

LOOKML_DIR: Path = WORKSHOP_ROOT / "data" / "lookml_sample"
DEFAULT_LOOKER_URI: str = "https://example-looker-instance.cloud.looker.com"
MAX_RECOMMENDED_EXPLORES: int = 5
_HEADER_RE = re.compile(r"\b(view|explore|dimension|measure)\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*\{")
_ENUM_RE = re.compile(
    r'allowed_value\s*:\s*\{\s*label\s*:\s*"([^"]*)"\s+value\s*:\s*"([^"]*)"\s*\}'
)


def _strip_comments(text: str) -> str:
    out: list[str] = []
    for line in text.splitlines():
        in_q = False
        esc = False
        cut = len(line)
        for idx, ch in enumerate(line):
            if esc:
                esc = False
            elif ch == "\\" and in_q:
                esc = True
            elif ch == '"':
                in_q = not in_q
            elif ch == "#" and not in_q:
                cut = idx
                break
        out.append(line[:cut])
    return "\n".join(out)


def _blocks(text: str, kinds: frozenset[str]) -> list[tuple[str, str, str]]:
    src = _strip_comments(text)
    found: list[tuple[str, str, str]] = []
    pos = 0
    while pos < len(src):
        m = _HEADER_RE.search(src, pos)
        if not m:
            break
        kind, name = m.group(1), m.group(2)
        start = m.end() - 1
        depth, in_q, esc, i = 0, False, False, start
        while i < len(src):
            ch = src[i]
            if esc:
                esc = False
            elif ch == "\\" and in_q:
                esc = True
            elif ch == '"':
                in_q = not in_q
            elif not in_q:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
            i += 1
        if depth != 0:
            raise ValueError(f"Unbalanced braces in {kind} {name}.")
        if kind in kinds:
            found.append((kind, name, src[start + 1 : i]))
            pos = i + 1
        else:
            pos = start + 1
    return found


def _scalar(body: str, key: str) -> str | None:
    qm = re.search(rf'\b{re.escape(key)}\s*:\s*"([^"]*)"', body)
    if qm:
        return qm.group(1)
    bm = re.search(rf"\b{re.escape(key)}\s*:\s*([A-Za-z0-9_.-]+)", body)
    return bm.group(1) if bm else None


def parse_lookml_view(text: str) -> dict[str, Any]:
    """Parse a LookML view file preserving nested `allowed_value` blocks and curation tags."""
    views = _blocks(text, frozenset({"view"}))
    if not views:
        raise ValueError("Missing view block.")
    _, vname, vbody = views[0]
    first = re.search(r"\b(?:dimension|measure)\s*:", vbody)
    header = vbody[: first.start()] if first else vbody
    tbl_m = re.search(r"\bsql_table_name\s*:\s*(.*?)\s*;;", header, flags=re.DOTALL)
    fields: list[dict[str, Any]] = []
    for kind, fname, fbody in _blocks(vbody, frozenset({"dimension", "measure"})):
        enums = [{"label": lbl, "value": val} for lbl, val in _ENUM_RE.findall(fbody)]
        body_clean = _ENUM_RE.sub("", fbody)
        syn_m = re.search(r"\bsynonyms\s*:\s*\[([^\]]*)\]", body_clean)
        synonyms = re.findall(r'"([^"]*)"', syn_m.group(1)) if syn_m else []
        flt_m = re.search(r"\bfilters\s*:\s*\[([^\]]*)\]", body_clean)
        filters = [flt_m.group(1).strip()] if flt_m and flt_m.group(1).strip() else []
        fields.append(
            {
                "kind": kind,
                "name": fname,
                "primary_key": (_scalar(body_clean, "primary_key") or "no").lower() == "yes",
                "hidden": (_scalar(body_clean, "hidden") or "no").lower() == "yes",
                "label": _scalar(body_clean, "label"),
                "description": _scalar(body_clean, "description"),
                "synonyms": synonyms,
                "allowed_values": enums,
                "filters": filters,
            }
        )
    return {
        "view": vname,
        "sql_table_name": tbl_m.group(1).strip().strip("`") if tbl_m else "",
        "label": _scalar(header, "label"),
        "description": _scalar(header, "description"),
        "fields": fields,
    }


def parse_lookml_model(text: str, *, model_name: str = "retail_analytics") -> dict[str, Any]:
    """Parse connection, includes, and explores from a `.model.lkml` file."""
    clean = _strip_comments(text)
    return {
        "model": model_name,
        "connection": _scalar(clean, "connection") or "",
        "includes": re.findall(r'\binclude\s*:\s*"([^"]+)"', clean),
        "explores": [
            {
                "name": ename,
                "label": _scalar(ebody, "label"),
                "description": _scalar(ebody, "description"),
            }
            for _, ename, ebody in _blocks(clean, frozenset({"explore"}))
        ],
    }


def parse_lookml_dashboard(text: str) -> dict[str, Any]:
    """Parse YAML `.dashboard.lkml` extracting `agent:` and elements."""
    data = yaml.safe_load(text)
    if not isinstance(data, list) or not data:
        raise ValueError("Dashboard YAML must be a non-empty list.")
    d = data[0]
    return {
        "dashboard": str(d["dashboard"]),
        "title": str(d.get("title", "")),
        "agent": str(d.get("agent", "")).strip() or None,
        "elements": list(d.get("elements", [])),
    }


def score_lookml_ai_curation(view: Mapping[str, Any]) -> dict[str, Any]:
    """Score curation signals across visible fields only (`hidden: yes` excluded)."""
    fields = list(view.get("fields", []))
    hidden = [f["name"] for f in fields if f.get("hidden")]
    visible = [f for f in fields if not f.get("hidden")]
    annotated = sum(
        1
        for f in visible
        if any(f.get(k) for k in ("label", "description", "synonyms", "allowed_values", "filters"))
    )
    return {
        "hidden_fields": hidden,
        "visible_field_count": len(visible),
        "annotated_visible_count": annotated,
        "curation_coverage": round(annotated / max(1, len(visible)), 4),
    }


def build_looker_explore_agent_spec(
    *,
    looker_instance_uri: str,
    model_name: str,
    explores: Sequence[Mapping[str, Any]],
    dashboard_agent: str,
) -> dict[str, Any]:
    """Enforce `<= 5` Explores, validate `Chat` v1 routing, and build `geminidataanalytics` protos."""
    from google.cloud import geminidataanalytics as gda

    if not explores or len(explores) > MAX_RECOMMENDED_EXPLORES:
        raise ValueError(
            f"Explore count ({len(explores)}) must be within 1..{MAX_RECOMMENDED_EXPLORES}."
        )
    if not dashboard_agent.strip():
        raise ValueError("dashboard_agent must be non-empty.")
    validate_chat_datasources(["looker"])
    refs = [
        gda.LookerExploreReference(
            looker_instance_uri=looker_instance_uri,
            lookml_model=model_name,
            explore=str(e["name"]),
        )
        for e in explores
    ]
    gq = gda.LookerGoldenQuery(
        natural_language_questions=["What is net realized margin by region?"],
        looker_query=gda.LookerQuery(
            model=model_name,
            explore=str(explores[0]["name"]),
            fields=[f"{explores[0]['name']}.region", f"{explores[0]['name']}.net_realized_margin"],
        ),
    )
    ctx = gda.Context(
        system_instruction="Use governed LookML measures and exclude hidden fields.",
        datasource_references=gda.DatasourceReferences(
            looker=gda.LookerExploreReferences(explore_references=refs)
        ),
        looker_golden_queries=[gq],
    )
    return {
        "agent": dashboard_agent,
        "explore_count": len(refs),
        "golden_query_count": len(ctx.looker_golden_queries),
    }


def verify_solution_invariants() -> dict[str, Any]:
    """Run positive and negative checks on LookML parsing, curation, and agent routing."""
    view = parse_lookml_view((LOOKML_DIR / "retail_orders.view.lkml").read_text(encoding="utf-8"))
    model = parse_lookml_model((LOOKML_DIR / "retail_analytics.model.lkml").read_text(encoding="utf-8"))
    dash = parse_lookml_dashboard(
        (LOOKML_DIR / "executive_margin.dashboard.lkml").read_text(encoding="utf-8")
    )
    assert view["sql_table_name"] == "kc_ai_workshop.retail_fct_orders_certified"
    status_field = next(f for f in view["fields"] if f["name"] == "status")
    assert len(status_field["allowed_values"]) == 4

    sc = score_lookml_ai_curation(view)
    assert sc["hidden_fields"] == ["internal_user_surrogate"]
    assert sc["visible_field_count"] == 6
    assert sc["curation_coverage"] == 1.0
    assert dash["agent"] == "retail_margin_data_agent"

    spec = build_looker_explore_agent_spec(
        looker_instance_uri=DEFAULT_LOOKER_URI,
        model_name=model["model"],
        explores=model["explores"],
        dashboard_agent=dash["agent"],
    )

    # Negative check 1: > 5 Explores rejected.
    try:
        build_looker_explore_agent_spec(
            looker_instance_uri=DEFAULT_LOOKER_URI,
            model_name=model["model"],
            explores=[{"name": f"exp_{i}"} for i in range(6)],
            dashboard_agent=dash["agent"],
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for > 5 Explores.")

    # Negative check 2: QueryData must reject Looker.
    try:
        validate_query_data_engine("looker")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError when routing Looker to QueryData.")

    validate_regional_alignment("global", "us-central1")
    return {"scorecard": sc, "agent_spec": spec}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.4 Reference Solution runner.")
    parser.add_argument("--print-plan", action="store_true", help="Print steps and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline LookML checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[05.4][solution][plan] Parse LookML samples, score AI curation, and verify Looker Explore Data Agent protos.")
        return 0

    summary = verify_solution_invariants()
    print(f"[05.4][solution] All invariants passed: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
