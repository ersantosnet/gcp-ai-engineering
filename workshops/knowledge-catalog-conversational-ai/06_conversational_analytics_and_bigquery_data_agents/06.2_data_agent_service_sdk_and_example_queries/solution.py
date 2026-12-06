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
"""Lesson 06.2 reference solution: Context-as-code `DataAgent` (`v1`) builders and serializer."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

import proto  # noqa: E402
from google.cloud import geminidataanalytics  # noqa: E402
from google.protobuf import wrappers_pb2  # noqa: E402
from kc_ai_lab.ca_client import (  # noqa: E402
    build_bigquery_data_agent,
    build_example_query,
    build_schema_relationship,
)
from kc_ai_lab.config import AIP122_ID_RE, MIN_BYTES_BILLED, load_config  # noqa: E402
from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES, load_glossary_seed  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def glossary_seed_to_terms(
    glossary_seed: Mapping[str, Any],
    *,
    category_id: str | None = None,
) -> list[dict[str, Any]]:
    """Convert `data/glossary_seed.json` entries into `GlossaryTerm` (`v1`) keyword dicts."""
    out: list[dict[str, Any]] = []
    for raw in glossary_seed.get("terms", ()):
        if category_id is not None and raw.get("category_id") != category_id:
            continue
        labels = [str(s).strip() for s in raw.get("synonyms", ()) if str(s).strip()]
        out.append(
            {
                "display_name": str(raw["display_name"]),
                "description": str(raw["description"]),
                "labels": labels,
            }
        )
    return out


def build_domain_create_request(
    project_id: str,
    location: str,
    data_agent_id: str,
    *,
    dataset: str,
    table_ids: Sequence[str],
    example_queries: Sequence[Any],
    glossary_terms: Sequence[Mapping[str, Any]],
    relationships: Sequence[tuple[str, str, str, str]],
    max_bytes_billed: int = MIN_BYTES_BILLED,
) -> geminidataanalytics.CreateDataAgentRequest:
    """Assemble a validated `geminidataanalytics.CreateDataAgentRequest` (`v1`)."""
    if not AIP122_ID_RE.match(data_agent_id):
        raise ValueError(f"`data_agent_id` ({data_agent_id!r}) must satisfy AIP-122 lowercase syntax.")
    if isinstance(max_bytes_billed, bool) or max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(f"`max_bytes_billed` must be >= {MIN_BYTES_BILLED} (50 MiB).")
    blocked = sorted(set(table_ids) & (TRAP_TABLES | RESTRICTED_TABLES))
    if blocked:
        raise ValueError(f"Disallowed trap/restricted tables in DataAgent spec: {blocked}.")

    agent = build_bigquery_data_agent(
        display_name=f"Domain Agent ({data_agent_id})",
        description=f"Governed BigQuery Data Agent for {dataset}.",
        system_instruction="Prefer ExampleQuery SQL templates and respect GlossaryTerm definitions.",
        table_refs=[(project_id, dataset, tbl) for tbl in table_ids],
        example_queries=example_queries,
        glossary_terms=glossary_terms,
        data_agent_id=data_agent_id,
    )
    ctx = agent.data_analytics_agent.published_context
    for left_tbl, left_col, right_tbl, right_col in relationships:
        ctx.schema_relationships.append(
            build_schema_relationship(
                f"{project_id}.{dataset}.{left_tbl}",
                left_col,
                f"{project_id}.{dataset}.{right_tbl}",
                right_col,
            )
        )
    ctx.options = geminidataanalytics.ConversationOptions(
        datasource=geminidataanalytics.DatasourceOptions(
            big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=max_bytes_billed)
        )
    )
    return geminidataanalytics.CreateDataAgentRequest(
        parent=f"projects/{project_id}/locations/{location}",
        data_agent_id=data_agent_id,
        data_agent=agent,
    )


def export_agent_context_as_code(
    request: geminidataanalytics.CreateDataAgentRequest,
) -> dict[str, Any]:
    """Serialize `CreateDataAgentRequest` to a deterministic JSON-compatible dict for Git diffs."""
    raw = proto.Message.to_dict(request, preserving_proto_field_name=True)
    return dict(json.loads(json.dumps(raw, sort_keys=True)))


def _verify_solution(project_id: str, location: str, dataset: str, max_bytes_billed: int) -> dict[str, Any]:
    terms = glossary_seed_to_terms(load_glossary_seed(), category_id="fintech-credit")
    assert len(terms) == 3 and all("synonyms" not in t for t in terms)
    eq = build_example_query(
        "Show regulatory default count by loan segment.",
        (
            "SELECT prod_seg_cd, COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1) AS defaults "
            "FROM `kc_ai_workshop.fintech_loan_ledger` WHERE prod_seg_cd = @seg GROUP BY prod_seg_cd"
        ),
        parameters=[{"name": "seg", "description": "Product segment code", "data_type": "STRING"}],
    )
    req = build_domain_create_request(
        project_id,
        location,
        "kc-ai-fintech-agent",
        dataset=dataset,
        table_ids=("fintech_loan_ledger", "fintech_acct_balances"),
        example_queries=(eq,),
        glossary_terms=terms,
        relationships=(("fintech_loan_ledger", "acct_id", "fintech_acct_balances", "acct_id"),),
        max_bytes_billed=max_bytes_billed,
    )
    exported = export_agent_context_as_code(req)
    return {
        "data_agent_id": exported["data_agent_id"],
        "glossary_terms": len(terms),
        "schema_relationships": len(
            exported["data_agent"]["data_analytics_agent"]["published_context"]["schema_relationships"]
        ),
        "labels": exported["data_agent"]["labels"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print plan summary and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else "example-project"
        result = _verify_solution(proj, cfg.location, cfg.bq_dataset, cfg.max_bytes_billed)
        print(json.dumps({"lesson": "06.2_solution", "mode": "dry-run", **result}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    result = _verify_solution(cfg.project_id, cfg.location, cfg.bq_dataset, cfg.max_bytes_billed)
    print(json.dumps({"lesson": "06.2_solution", "project": cfg.masked_project_id, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
