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
"""Lesson 02.2 demo: Bulk glossary `metadataJobs` (FULL/INCREMENTAL) & GitOps diffs."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import build_bigquery_entry_name, get_catalog_client  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    RESTRICTED_TABLES,
    TRAP_TABLES,
    load_glossary_seed,
)
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

LINK_TYPE_PREFIX = "projects/dataplex-types/locations/global/entryLinkTypes"


def serialize_glossary_to_ndjson(
    seed: Mapping[str, Any],
    project_id: str,
    bq_location: str,
) -> tuple[list[str], list[str]]:
    """Return deterministic `(term_ndjson_lines, link_ndjson_lines)` for GCS staging."""
    glossary_id = str(seed["glossary_id"])
    base_entry = (
        f"projects/{project_id}/locations/global/entryGroups/@dataplex/entries/"
        f"projects/{project_id}/locations/global/glossaries/{glossary_id}"
    )

    term_lines: list[str] = []
    link_lines: list[str] = []
    for term in sorted(seed.get("terms", []), key=lambda t: str(t["term_id"])):
        tid = str(term["term_id"])
        cat_id = str(term["category_id"])
        term_entry_name = f"{base_entry}/terms/{tid}"
        term_record = {
            "entry": {
                "name": term_entry_name,
                "entryType": "projects/dataplex-types/locations/global/entryTypes/glossary-term",
                "parentEntry": f"{base_entry}/categories/{cat_id}",
                "entrySource": {
                    "displayName": str(term["display_name"]),
                    "description": str(term["description"]),
                },
                "aspects": {
                    "dataplex-types.global.overview": {
                        "data": {
                            "content": (
                                f"{term['description']} "
                                f"Synonyms: {', '.join(sorted(term.get('synonyms', [])))}."
                            )
                        }
                    }
                },
            }
        }
        term_lines.append(json.dumps(term_record, sort_keys=True))

        link_kind = str(term.get("entry_link_type", "definition"))
        for col in sorted(term.get("linked_columns", [])):
            dataset, table, column = str(col).split(".")
            bq_entry = build_bigquery_entry_name(project_id, bq_location, dataset, table)
            digest = hashlib.sha256(f"{tid}:{col}".encode()).hexdigest()[:10]
            link_record = {
                "entryLink": {
                    "name": (
                        f"projects/{project_id}/locations/global/entryGroups/@dataplex"
                        f"/entryLinks/lk-{tid[:24]}-{digest}"
                    ),
                    "entryLinkType": f"{LINK_TYPE_PREFIX}/{link_kind}",
                    "entryReferences": [
                        {"name": bq_entry, "path": f"Schema.{column}", "type": "SOURCE"},
                        {"name": term_entry_name, "type": "TARGET"},
                    ],
                }
            }
            link_lines.append(json.dumps(link_record, sort_keys=True))

    return term_lines, link_lines


def diff_glossary_seeds(
    before: Mapping[str, Any],
    after: Mapping[str, Any],
) -> dict[str, Any]:
    """Compute a deterministic GitOps diff between two `glossary_seed.json` snapshots."""
    b_cats = {str(c["category_id"]): c for c in before.get("categories", [])}
    a_cats = {str(c["category_id"]): c for c in after.get("categories", [])}
    b_terms = {str(t["term_id"]): t for t in before.get("terms", [])}
    a_terms = {str(t["term_id"]): t for t in after.get("terms", [])}

    added_terms = sorted(set(a_terms) - set(b_terms))
    removed_terms = sorted(set(b_terms) - set(a_terms))
    modified_terms: dict[str, list[str]] = {}
    for tid in sorted(set(a_terms) & set(b_terms)):
        changed_fields: list[str] = []
        for field in ("category_id", "display_name", "description", "entry_link_type"):
            if b_terms[tid].get(field) != a_terms[tid].get(field):
                changed_fields.append(field)
        for list_field in ("synonyms", "linked_columns"):
            b_set = sorted(str(x) for x in b_terms[tid].get(list_field, []))
            a_set = sorted(str(x) for x in a_terms[tid].get(list_field, []))
            if b_set != a_set:
                changed_fields.append(list_field)
        if changed_fields:
            modified_terms[tid] = changed_fields

    policy_violations: list[str] = []
    seen_syns: dict[str, str] = {}
    for tid, term in sorted(a_terms.items()):
        for col in term.get("linked_columns", []):
            table = str(col).split(".")[1] if str(col).count(".") == 2 else ""
            if table in TRAP_TABLES or table in RESTRICTED_TABLES:
                policy_violations.append(f"term {tid!r} links disallowed table {table!r}")
        for syn in term.get("synonyms", []):
            norm = str(syn).strip().lower()
            if norm in seen_syns and seen_syns[norm] != tid:
                policy_violations.append(f"duplicate synonym {syn!r} ({seen_syns[norm]} vs {tid})")
            seen_syns[norm] = tid

    has_deletions = bool(removed_terms or (set(b_cats) - set(a_cats)))
    return {
        "added_categories": sorted(set(a_cats) - set(b_cats)),
        "removed_categories": sorted(set(b_cats) - set(a_cats)),
        "added_terms": added_terms,
        "removed_terms": removed_terms,
        "modified_terms": modified_terms,
        "recommended_sync_mode": "FULL_WITH_REVIEW" if has_deletions else "INCREMENTAL",
        "policy_violations": policy_violations,
    }


def build_import_metadata_job(
    project_id: str,
    bucket_name: str,
    object_path: str,
    glossary_id: str,
    *,
    sync_mode: str = "INCREMENTAL",
    validate_only: bool = True,
) -> Any:
    """Build a validated `dataplex_v1.CreateMetadataJobRequest` for bulk glossary import."""
    from google.cloud import dataplex_v1

    spec_cls = dataplex_v1.MetadataJob.ImportJobSpec
    mode_upper = sync_mode.strip().upper()
    if mode_upper not in {"FULL", "INCREMENTAL"}:
        raise ValueError(f"`sync_mode` must be FULL or INCREMENTAL, got {sync_mode!r}.")
    mode_enum = getattr(spec_cls.SyncMode, mode_upper)

    uri = f"gs://{bucket_name}/{object_path.lstrip('/')}"
    digest = hashlib.sha256(f"{uri}:{mode_upper}".encode()).hexdigest()[:8]
    job = dataplex_v1.MetadataJob(
        type_=dataplex_v1.MetadataJob.Type.IMPORT,
        import_spec=spec_cls(
            source_storage_uri=uri,
            entry_sync_mode=mode_enum,
            aspect_sync_mode=mode_enum,
            log_level=spec_cls.LogLevel.INFO,
            scope=spec_cls.ImportJobScope(
                glossaries=[
                    f"projects/{project_id}/locations/global/glossaries/{glossary_id}"
                ],
                entry_link_types=[
                    f"{LINK_TYPE_PREFIX}/definition",
                    f"{LINK_TYPE_PREFIX}/synonym",
                    f"{LINK_TYPE_PREFIX}/related",
                ],
                referenced_entry_scopes=[f"projects/{project_id}"],
            ),
        ),
    )
    return dataplex_v1.CreateMetadataJobRequest(
        parent=f"projects/{project_id}/locations/global",
        metadata_job_id=f"kc-ai-gloss-{mode_upper.lower()[:4]}-{digest}",
        metadata_job=job,
        validate_only=validate_only,
    )


def build_export_metadata_job(project_id: str, bucket_name: str, prefix: str = "exports/glossary") -> Any:
    """Build a validated `dataplex_v1.MetadataJob` (`EXPORT`) targeting GCS."""
    from google.cloud import dataplex_v1

    exp_cls = dataplex_v1.MetadataJob.ExportJobSpec
    return dataplex_v1.MetadataJob(
        type_=dataplex_v1.MetadataJob.Type.EXPORT,
        export_spec=exp_cls(
            output_path=f"gs://{bucket_name}/{prefix.strip('/')}/",
            scope=exp_cls.ExportJobScope(
                projects=[f"projects/{project_id}"],
                entry_groups=[f"projects/{project_id}/locations/global/entryGroups/@dataplex"],
            ),
        ),
    )


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return execution steps without invoking cloud APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        "1. Serialize `data/glossary_seed.json` into deterministic term & entry-link NDJSON payloads.",
        "2. Compile `MetadataJob` (`IMPORT` in both `INCREMENTAL` and `FULL` modes, plus `EXPORT`) protos.",
        "3. Run a deterministic GitOps diff contrasting baseline vs proposed synonym & column additions (and verify policy-violation detection).",
        f"4. [Live only] List existing `metadataJobs` in `{proj}` (`locations/global`) read-only without mutating live glossaries.",
    ]


def run_live(cfg: KcAiConfig) -> None:
    """Inspect existing Dataplex `metadataJobs` read-only in `locations/global`."""
    from google.api_core.exceptions import GoogleAPICallError

    client = get_catalog_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/global"
    try:
        jobs = list(client.list_metadata_jobs(parent=parent))
        print(f"[02.2][live] Found {len(jobs)} metadataJobs in {cfg.masked_project_id}/global")
        for job in jobs[:5]:
            print(f"  - {job.name.rsplit('/', 1)[-1]} | type={job.type_.name} | state={job.status.state.name}")
    except GoogleAPICallError as exc:
        print(f"[02.2][live] API warning ({type(exc).__name__}): {exc}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.2: Bulk glossary import/export & GitOps stewardship."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Serialize NDJSON & run GitOps diff offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[02.2] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        bucket = cfg.effective_bucket or f"{proj}-kc-ai-workshop"
        seed = load_glossary_seed()
        term_lines, link_lines = serialize_glossary_to_ndjson(seed, proj, cfg.bq_location)
        print(
            f"  OK NDJSON generated: terms={len(term_lines)} lines, entry_links={len(link_lines)} lines"
        )

        req_inc = build_import_metadata_job(
            proj, bucket, "metadata_jobs/glossary_terms.jsonl", seed["glossary_id"], sync_mode="INCREMENTAL"
        )
        req_full = build_import_metadata_job(
            proj, bucket, "metadata_jobs/glossary_terms.jsonl", seed["glossary_id"], sync_mode="FULL"
        )
        exp_job = build_export_metadata_job(proj, bucket)
        print(
            f"  OK MetadataJob protos: {req_inc.metadata_job_id} ({req_inc.metadata_job.import_spec.entry_sync_mode.name}), "
            f"{req_full.metadata_job_id} ({req_full.metadata_job.import_spec.entry_sync_mode.name}), "
            f"export={exp_job.type_.name}"
        )

        proposed = copy.deepcopy(seed)
        proposed["terms"][0]["synonyms"].append("realized contribution margin")
        diff = diff_glossary_seeds(seed, proposed)
        print(f"  OK GitOps stewardship diff: {diff}")
        return 0 if not diff["policy_violations"] else 1

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
