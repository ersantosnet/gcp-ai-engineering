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
"""Google Cloud Knowledge Catalog (Dataplex Universal Catalog) bridge, sync, bulk import guards, and MCP metadata."""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from okf_lab.config import OkfConfig
from okf_lab.parser import OkfDocument, OkfParseError, dump_okf_document, parse_okf_file
from okf_lab.paths import PathSecurityError, ensure_within_bundle, is_hidden_path
from okf_lab.trust import derive_trust_tier, effective_status

# 3 Hosted Remote MCP endpoints / 15 unique official tools
HOSTED_MCP_ENDPOINTS: dict[str, tuple[str, ...]] = {
    "https://dataplex.googleapis.com/mcp": (
        "search_entries",
        "lookup_context",
        "lookup_entry",
    ),
    "https://dataplex.googleapis.com/mcp/data-products": (
        "create_data_product",
        "get_data_product",
        "list_data_products",
        "update_data_product",
        "delete_data_product",
        "create_data_asset",
        "get_data_asset",
        "list_data_assets",
        "update_data_asset",
        "delete_data_asset",
        "get_operation",
    ),
    "https://datalineage.googleapis.com/mcp": ("search_lineage",),
}

MCP_PROTOCOL_VERSION: str = "2026-07-28"

ANALYST_READONLY_MCP_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "https://dataplex.googleapis.com/mcp": (
        "search_entries",
        "lookup_context",
        "lookup_entry",
    ),
    "https://dataplex.googleapis.com/mcp/data-products": (
        "get_data_product",
        "list_data_products",
        "get_data_asset",
        "list_data_assets",
        "get_operation",
    ),
    "https://datalineage.googleapis.com/mcp": ("search_lineage",),
}

MCP_TOOLBOX_PREBUILT_TOOL: str = "search_aspect_types"
KCMD_MCP_TOOLS: tuple[str, ...] = ("pull", "push", "list-entries", "lookup-entry", "modify-entry")

ASPECT_DATA_MAX_BYTES: int = 120_000  # 120 KB UTF-8 JSON cap (exempting schema & data-profile)
DATA_PROFILE_MAX_BYTES: int = 1_000_000  # 1 MB cap for data-profile aspect
OVERVIEW_MAX_BYTES: int = 102_400  # 100 KiB cap for dataplex-types.global.overview content
MAX_LABEL_LEN: int = 128
MAX_LOOKUP_CONTEXT_RESOURCES: int = 10
MAX_BATCH_CHANGE_OPS: int = 250
DATAPLEX_WRITE_QUOTA_RPM: int = 1_500
DATAPLEX_READ_QUOTA_RPM: int = 6_000
MAX_IMPORT_FILE_BYTES: int = 1_073_741_824  # Strictly < 1 GiB per file
MAX_IMPORT_JOB_BYTES: int = 3_000_000_000  # <= 3 GB per metadata import job

SCHEMA_JOIN_PRECEDENCE: tuple[str, ...] = ("USER", "TABLE_CONSTRAINTS", "QUERY_HISTORY", "AGENT")

PREVIEW_EXCLUDED_CONTROLS: frozenset[str] = frozenset(
    {"vpc_sc", "cmek", "drz", "access_transparency", "assured_workloads"}
)

ALLOWED_LOOKUP_CONTEXT_FORMATS: frozenset[str] = frozenset({"yaml", "xml", "json"})
OVERVIEW_ASPECT_KEY: str = "dataplex-types.global.overview"

_LABEL_KEY_RE: re.Pattern[str] = re.compile(r"[^a-z0-9_-]+")
_ENTRY_ID_RE: re.Pattern[str] = re.compile(r"[^a-zA-Z0-9._-]+")
_STANDARD_MAPPED_KEYS: frozenset[str] = frozenset(
    {
        "type",
        "title",
        "description",
        "tags",
        "resource",
        "generated",
        "sources",
        "verified",
        "status",
        "stale_after",
        "superseded_by",
        "runtime",
        "parameters",
        "computation",
        "executor",
        "attester",
    }
)


def check_preview_compliance_gate(
    *,
    requires_vpc_sc: bool = False,
    requires_cmek: bool = False,
    requires_drz: bool = False,
    requires_access_transparency: bool = False,
    requires_assured_workloads: bool = False,
) -> tuple[bool, list[str]]:
    """Block Preview Path B / Knowledge Studio when any Preview-excluded compliance control is required."""
    requested = {
        "vpc_sc": bool(requires_vpc_sc),
        "cmek": bool(requires_cmek),
        "drz": bool(requires_drz),
        "access_transparency": bool(requires_access_transparency),
        "assured_workloads": bool(requires_assured_workloads),
    }
    blockers = sorted(
        ctrl for ctrl, needed in requested.items() if needed and ctrl in PREVIEW_EXCLUDED_CONTROLS
    )
    return (len(blockers) == 0), blockers


def _sanitize_label_key(tag: str) -> str:
    cleaned = _LABEL_KEY_RE.sub("-", tag.strip().lower()).strip("-")
    if not cleaned:
        cleaned = "tag"
    if not cleaned[0].isalpha():
        cleaned = f"t-{cleaned}"
    if len(cleaned) > MAX_LABEL_LEN:
        raise ValueError(
            f"Tag label {tag!r} exceeds MAX_LABEL_LEN ({MAX_LABEL_LEN} characters)."
        )
    return cleaned


def _concept_id_to_entry_id(concept_id: str) -> str:
    return _ENTRY_ID_RE.sub("-", concept_id.replace("/", "--")).strip("-") or "concept"


def _custom_aspect_key(cfg: OkfConfig) -> str:
    return f"{cfg.project_id}.{cfg.resource_region}.{cfg.aspect_type_id}"


def _entry_to_dict(entry: Any) -> dict[str, Any]:
    if isinstance(entry, Mapping):
        return dict(entry)
    to_dict_fn = getattr(entry, "to_dict", None)
    if callable(to_dict_fn):
        converted = to_dict_fn()
        if isinstance(converted, Mapping):
            return dict(converted)
    return {
        "name": getattr(entry, "name", ""),
        "entry_type": getattr(entry, "entry_type", ""),
        "fully_qualified_name": getattr(entry, "fully_qualified_name", ""),
        "entry_source": getattr(entry, "entry_source", {}),
        "aspects": getattr(entry, "aspects", {}),
    }


def _decode_json_field(raw_val: Any) -> Any:
    if isinstance(raw_val, str) and raw_val.strip():
        return json.loads(raw_val)
    return raw_val


def map_okf_doc_to_catalog_entry(doc: OkfDocument, cfg: OkfConfig) -> dict[str, Any]:
    """Map an OKF v0.3 concept document to a Knowledge Catalog Path A Entry + flat `okf-concept-v03` Aspect."""
    fm = doc.frontmatter
    entry_id = _concept_id_to_entry_id(doc.concept_id)
    entry_name = f"{cfg.entry_group_name}/entries/{entry_id}"

    raw_tags = fm.get("tags") or []
    labels: dict[str, str] = {}
    for tag in raw_tags:
        tag_str = str(tag).strip()
        if not tag_str:
            continue
        if len(tag_str) > MAX_LABEL_LEN:
            raise ValueError(
                f"Tag {tag_str!r} on {doc.concept_id!r} exceeds MAX_LABEL_LEN ({MAX_LABEL_LEN})."
            )
        labels[_sanitize_label_key(tag_str)] = "true"

    extensions = {k: v for k, v in fm.items() if k not in _STANDARD_MAPPED_KEYS}
    aspect_data: dict[str, str] = {
        "concept_id": str(doc.concept_id),
        "rel_path": str(doc.rel_path),
        "type": str(fm.get("type", "Concept")),
        "status": effective_status(fm),
        "trust_tier": derive_trust_tier(fm),
    }

    generated = fm.get("generated")
    if isinstance(generated, Mapping):
        if generated.get("by") is not None:
            aspect_data["generated_by"] = str(generated["by"])
        if generated.get("at") is not None:
            aspect_data["generated_at"] = str(generated["at"])

    if fm.get("stale_after") is not None:
        aspect_data["stale_after"] = str(fm["stale_after"])
    if fm.get("superseded_by") is not None:
        aspect_data["superseded_by"] = str(fm["superseded_by"])

    if fm.get("sources"):
        aspect_data["sources_json"] = json.dumps(fm["sources"], ensure_ascii=False, sort_keys=True)
    if fm.get("verified"):
        aspect_data["verified_json"] = json.dumps(fm["verified"], ensure_ascii=False, sort_keys=True)

    computation_meta = {
        k: fm[k]
        for k in ("runtime", "parameters", "computation", "executor", "attester")
        if k in fm and fm[k] is not None
    }
    if computation_meta:
        aspect_data["computation_json"] = json.dumps(
            computation_meta, ensure_ascii=False, sort_keys=True
        )
    if raw_tags:
        aspect_data["tags_json"] = json.dumps([str(t) for t in raw_tags], ensure_ascii=False)
    if extensions:
        aspect_data["extensions_json"] = json.dumps(extensions, ensure_ascii=False, sort_keys=True)

    aspect_bytes = len(json.dumps(aspect_data, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    if aspect_bytes > ASPECT_DATA_MAX_BYTES:
        raise ValueError(
            f"Aspect.data for {doc.concept_id!r} ({aspect_bytes} bytes) exceeds "
            f"ASPECT_DATA_MAX_BYTES ({ASPECT_DATA_MAX_BYTES})."
        )

    overview_bytes = len(doc.body.encode("utf-8"))
    if overview_bytes > OVERVIEW_MAX_BYTES:
        raise ValueError(
            f"Overview content for {doc.concept_id!r} ({overview_bytes} bytes) exceeds "
            f"OVERVIEW_MAX_BYTES ({OVERVIEW_MAX_BYTES})."
        )

    entry_source: dict[str, Any] = {
        "display_name": str(fm.get("title") or doc.concept_id),
        "description": str(fm.get("description") or ""),
        "system": "okf-v0.3",
        "labels": labels,
    }
    if fm.get("resource"):
        entry_source["resource"] = str(fm["resource"])

    aspect_key = _custom_aspect_key(cfg)
    return {
        "name": entry_name,
        "entry_type": f"projects/{cfg.project_id}/locations/{cfg.resource_region}/entryTypes/okf-concept",
        "fully_qualified_name": f"okf:{cfg.project_id}.{cfg.entry_group_id}.{entry_id}",
        "entry_source": entry_source,
        "aspects": {
            aspect_key: {
                "aspect_type": cfg.aspect_type_name,
                "data": aspect_data,
            },
            OVERVIEW_ASPECT_KEY: {
                "aspect_type": "projects/dataplex-types/locations/global/aspectTypes/overview",
                "data": {"content": doc.body},
            },
        },
    }


def map_catalog_entry_to_okf_doc(
    entry: Mapping[str, Any],
    *,
    bundle_root: Path,
) -> OkfDocument:
    """Losslessly reconstruct an `OkfDocument` from a Path A Knowledge Catalog Entry mapping."""
    entry_dict = _entry_to_dict(entry)
    root = Path(bundle_root).resolve()

    entry_source = entry_dict.get("entry_source") or {}
    if not isinstance(entry_source, Mapping):
        entry_source = {
            "display_name": getattr(entry_source, "display_name", ""),
            "description": getattr(entry_source, "description", ""),
            "resource": getattr(entry_source, "resource", ""),
            "labels": dict(getattr(entry_source, "labels", {}) or {}),
        }

    aspects = entry_dict.get("aspects") or {}
    custom_data: dict[str, Any] = {}
    body = ""
    if isinstance(aspects, Mapping):
        for key, aspect_val in aspects.items():
            a_data = (
                aspect_val.get("data", {})
                if isinstance(aspect_val, Mapping)
                else getattr(aspect_val, "data", {})
            )
            if not isinstance(a_data, Mapping):
                a_data = dict(a_data) if a_data else {}
            if key == OVERVIEW_ASPECT_KEY or str(key).endswith(".overview"):
                body = str(a_data.get("content", ""))
            elif "type" in a_data or "concept_id" in a_data:
                custom_data = dict(a_data)

    raw_name = str(entry_dict.get("name", ""))
    fallback_id = raw_name.rsplit("/entries/", 1)[-1].replace("--", "/") if raw_name else "concept"
    concept_id = str(custom_data.get("concept_id") or fallback_id).strip()
    rel_path = str(custom_data.get("rel_path") or f"{concept_id}.md").strip()
    if not rel_path.lower().endswith(".md"):
        raise PathSecurityError(
            f"Catalog entry `rel_path` must target a Markdown (.md) file, got {rel_path!r}."
        )
    safe_path = ensure_within_bundle(root, root / rel_path)
    if safe_path.suffix.lower() != ".md":
        raise PathSecurityError(
            f"Resolved catalog entry path must end with `.md`, got {safe_path.name!r}."
        )

    fm: dict[str, Any] = {"type": str(custom_data.get("type") or "Concept")}
    display_name = str(entry_source.get("display_name") or "").strip()
    if display_name:
        fm["title"] = display_name
    desc = str(entry_source.get("description") or "").strip()
    if desc:
        fm["description"] = desc
    resource = str(entry_source.get("resource") or "").strip()
    if resource:
        fm["resource"] = resource

    # Decode flat string/`*_json` fields (aligned with infra/main.tf) AND nested dict fallbacks.
    if custom_data.get("tags_json"):
        decoded_tags = _decode_json_field(custom_data["tags_json"])
        if isinstance(decoded_tags, list):
            fm["tags"] = [str(t) for t in decoded_tags]
    elif custom_data.get("tags"):
        fm["tags"] = list(custom_data["tags"])
    elif isinstance(entry_source.get("labels"), Mapping) and entry_source["labels"]:
        fm["tags"] = sorted(str(k) for k in entry_source["labels"])

    if custom_data.get("status"):
        fm["status"] = str(custom_data["status"])

    if isinstance(custom_data.get("generated"), Mapping):
        fm["generated"] = dict(custom_data["generated"])
    else:
        gen_block: dict[str, str] = {}
        if custom_data.get("generated_by"):
            gen_block["by"] = str(custom_data["generated_by"])
        if custom_data.get("generated_at"):
            gen_block["at"] = str(custom_data["generated_at"])
        if gen_block:
            fm["generated"] = gen_block

    if custom_data.get("sources_json"):
        fm["sources"] = _decode_json_field(custom_data["sources_json"])
    elif custom_data.get("sources") is not None:
        fm["sources"] = custom_data["sources"]

    if custom_data.get("verified_json"):
        fm["verified"] = _decode_json_field(custom_data["verified_json"])
    elif custom_data.get("verified") is not None:
        fm["verified"] = custom_data["verified"]

    for scalar_key in ("stale_after", "superseded_by"):
        if custom_data.get(scalar_key):
            fm[scalar_key] = str(custom_data[scalar_key])

    if custom_data.get("computation_json"):
        decoded_comp = _decode_json_field(custom_data["computation_json"])
        if isinstance(decoded_comp, Mapping):
            for ck, cv in decoded_comp.items():
                fm[str(ck)] = cv
    else:
        for opt_key in ("runtime", "parameters", "computation", "executor", "attester"):
            if opt_key in custom_data and custom_data[opt_key] is not None:
                fm[opt_key] = custom_data[opt_key]

    extensions = (
        _decode_json_field(custom_data["extensions_json"])
        if custom_data.get("extensions_json")
        else custom_data.get("extensions")
    )
    if isinstance(extensions, Mapping):
        for ext_k, ext_v in extensions.items():
            fm[str(ext_k)] = ext_v

    return OkfDocument(
        concept_id=concept_id,
        path=safe_path,
        rel_path=rel_path,
        frontmatter=fm,
        body=body,
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )


def _load_bundle_concepts(bundle_root: Path) -> list[OkfDocument]:
    root = Path(bundle_root).resolve()
    docs: list[OkfDocument] = []
    for walk_root, dirs, filenames in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        walk_path = Path(walk_root)
        for fname in sorted(filenames):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            full = walk_path / fname
            if is_hidden_path(full.relative_to(root)):
                continue
            try:
                doc = parse_okf_file(root, full)
            except (OkfParseError, PathSecurityError):
                continue
            if doc.kind == "concept":
                docs.append(doc)
    return docs


def _canonical_entry_fingerprint(entry: Mapping[str, Any]) -> str:
    payload = {
        "name": entry.get("name"),
        "entry_source": entry.get("entry_source"),
        "aspects": entry.get("aspects"),
    }
    return json.dumps(payload, sort_keys=True, default=str)


def diff_bundle_vs_catalog(
    bundle_root: Path,
    remote_entries: Mapping[str, Mapping[str, Any]],
    cfg: OkfConfig,
) -> dict[str, list[str]]:
    """Compute idempotent create/update/unchanged/orphaned_remote sets between bundle and Catalog."""
    local_docs = _load_bundle_concepts(bundle_root)
    local_mapped = {
        mapped["name"]: mapped
        for mapped in (map_okf_doc_to_catalog_entry(doc, cfg) for doc in local_docs)
    }

    to_create: list[str] = []
    to_update: list[str] = []
    unchanged: list[str] = []

    for name in sorted(local_mapped.keys()):
        if name not in remote_entries:
            to_create.append(name)
        elif _canonical_entry_fingerprint(local_mapped[name]) != _canonical_entry_fingerprint(
            _entry_to_dict(remote_entries[name])
        ):
            to_update.append(name)
        else:
            unchanged.append(name)

    orphaned_remote = sorted(name for name in remote_entries if name not in local_mapped)
    return {
        "to_create": to_create,
        "to_update": to_update,
        "unchanged": unchanged,
        "orphaned_remote": orphaned_remote,
    }


def _get_live_catalog_client(cfg: OkfConfig) -> Any:
    from google.api_core.client_options import ClientOptions
    from google.cloud import dataplex_v1

    opts = ClientOptions(quota_project_id=cfg.project_id) if cfg.is_valid_project else None
    return dataplex_v1.CatalogServiceClient(client_options=opts)


def push_bundle_to_catalog(
    bundle_root: Path,
    cfg: OkfConfig,
    *,
    catalog_client: Any | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Idempotently push an OKF v0.3 bundle to Path A EntryGroup (`cfg.entry_group_name`)."""
    local_docs = _load_bundle_concepts(bundle_root)
    local_mapped = {
        mapped["name"]: mapped
        for mapped in (map_okf_doc_to_catalog_entry(doc, cfg) for doc in local_docs)
    }

    remote_entries: dict[str, dict[str, Any]] = {}
    client = catalog_client
    if client is None and not dry_run:
        client = _get_live_catalog_client(cfg)

    if client is not None:
        listed = client.list_entries(request={"parent": cfg.entry_group_name})
        for item in listed:
            entry_dict = _entry_to_dict(item)
            if entry_dict.get("name"):
                remote_entries[str(entry_dict["name"])] = entry_dict

    diff = diff_bundle_vs_catalog(bundle_root, remote_entries, cfg)
    created: list[str] = []
    updated: list[str] = []

    if not dry_run and client is not None:
        for name in diff["to_create"]:
            mapped = local_mapped[name]
            entry_id = name.rsplit("/entries/", 1)[-1]
            client.create_entry(
                request={
                    "parent": cfg.entry_group_name,
                    "entry_id": entry_id,
                    "entry": mapped,
                }
            )
            created.append(name)
        for name in diff["to_update"]:
            mapped = local_mapped[name]
            client.update_entry(request={"entry": mapped})
            updated.append(name)

    return {
        "entry_group": cfg.entry_group_name,
        "dry_run": bool(dry_run),
        "diff": diff,
        "created": created,
        "updated": updated,
        "total_local_concepts": len(local_mapped),
    }


def pull_bundle_from_catalog(
    cfg: OkfConfig,
    *,
    catalog_client: Any | None = None,
    target_dir: Path | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Pull OKF v0.3 entries from `cfg.entry_group_name` and optionally write Markdown files."""
    client = catalog_client if catalog_client is not None else (
        None if dry_run else _get_live_catalog_client(cfg)
    )
    out_root = Path(target_dir).resolve() if target_dir is not None else Path.cwd().resolve()

    docs: list[OkfDocument] = []
    written: list[str] = []
    if client is not None:
        listed = client.list_entries(request={"parent": cfg.entry_group_name})
        for item in listed:
            entry_dict = _entry_to_dict(item)
            doc = map_catalog_entry_to_okf_doc(entry_dict, bundle_root=out_root)
            docs.append(doc)
            if not dry_run and target_dir is not None:
                dest = ensure_within_bundle(out_root, out_root / doc.rel_path)
                if dest.suffix.lower() != ".md":
                    raise PathSecurityError(
                        f"Refusing to write non-Markdown file during catalog pull: {doc.rel_path!r}"
                    )
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(dump_okf_document(doc.frontmatter, doc.body), encoding="utf-8")
                written.append(doc.rel_path)

    return {
        "entry_group": cfg.entry_group_name,
        "dry_run": bool(dry_run),
        "concepts": [d.concept_id for d in docs],
        "written_files": written,
    }


def build_metadata_import_job_spec(
    gcs_jsonl_uris: Sequence[str],
    *,
    sync_mode: Literal["INCREMENTAL", "FULL", "NONE"] = "INCREMENTAL",
    entry_group_id: str,
    allowed_entry_groups: Collection[str],
    confirm_full_wipe: bool = False,
    file_sizes_bytes: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Build a guarded `metadataJobs` JSONL IMPORT spec blocking empty-file FULL wipes and oversize imports."""
    if isinstance(gcs_jsonl_uris, (str, bytes)) or not gcs_jsonl_uris:
        raise ValueError("`gcs_jsonl_uris` must be a non-empty sequence of `gs://` URIs.")
    uris = [str(u).strip() for u in gcs_jsonl_uris]
    for uri in uris:
        if not uri.startswith("gs://") or len(uri) <= 5:
            raise ValueError(f"Metadata import URI must start with `gs://`: {uri!r}")

    mode = str(sync_mode).strip().upper()
    if mode not in {"INCREMENTAL", "FULL", "NONE"}:
        raise ValueError(f"Unsupported metadata import `sync_mode`: {sync_mode!r}")

    allowed_set = {str(g).strip() for g in allowed_entry_groups if str(g).strip()}
    clean_group = str(entry_group_id).strip()
    if not clean_group:
        raise ValueError("`entry_group_id` must be non-empty.")

    if mode == "FULL":
        if not confirm_full_wipe:
            raise ValueError(
                "FULL metadata import can wipe existing EntryGroup entries; "
                "pass `confirm_full_wipe=True` explicitly."
            )
        if clean_group not in allowed_set:
            raise ValueError(
                f"EntryGroup {clean_group!r} is not in `allowed_entry_groups` {sorted(allowed_set)} "
                "for FULL sync."
            )
        if not file_sizes_bytes:
            raise ValueError(
                "FULL metadata import requires verified non-zero `file_sizes_bytes` for every URI."
            )

    total_bytes = 0
    if file_sizes_bytes is not None:
        for uri in uris:
            if uri not in file_sizes_bytes:
                raise ValueError(f"Missing byte size verification for import URI {uri!r}.")
            size = int(file_sizes_bytes[uri])
            if size <= 0:
                raise ValueError(
                    f"Zero-byte or negative import file blocked ({uri!r}: {size} bytes) "
                    "to prevent accidental metadata wipe."
                )
            if size >= MAX_IMPORT_FILE_BYTES:
                raise ValueError(
                    f"Import file {uri!r} ({size} bytes) must be strictly < 1 GiB "
                    f"({MAX_IMPORT_FILE_BYTES} bytes)."
                )
            total_bytes += size
        if total_bytes > MAX_IMPORT_JOB_BYTES:
            raise ValueError(
                f"Total metadata import job size ({total_bytes} bytes) exceeds 3 GB cap "
                f"({MAX_IMPORT_JOB_BYTES} bytes)."
            )

    return {
        "type": "IMPORT",
        "import_spec": {
            "source_storage_uri": uris[0] if len(uris) == 1 else uris,
            "source_storage_uris": uris,
            "entry_sync_mode": mode,
            "aspect_sync_mode": mode,
            "scope": {
                "entry_groups": [clean_group],
            },
        },
        "verified_total_bytes": total_bytes,
    }


def build_batch_change_request(operations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Build a bounded `requestBatchMetadataChange` payload (`1..250` ops, non-transactional)."""
    if isinstance(operations, (str, bytes)) or not isinstance(operations, Sequence):
        raise ValueError("`operations` must be a non-empty sequence of operation mappings.")
    count = len(operations)
    if count < 1 or count > MAX_BATCH_CHANGE_OPS:
        raise ValueError(
            f"`requestBatchMetadataChange` accepts 1..{MAX_BATCH_CHANGE_OPS} operations; got {count}."
        )
    return {
        "operation_count": count,
        "transactional_rollback": False,
        "execution_order": (
            "delete_links",
            "delete_entries",
            "upsert_entries",
            "upsert_links",
        ),
        "operations": [dict(op) for op in operations],
    }


def lookup_entry_context(
    client: Any,
    project_id: str,
    location: str,
    resources: Sequence[str],
    *,
    output_format: str = "yaml",
    context_budget: int | None = None,
) -> Any:
    """Invoke `CatalogServiceClient.lookup_context` enforcing 1..10 resources and valid output format."""
    if isinstance(resources, (str, bytes)) or not isinstance(resources, Sequence):
        raise ValueError("`resources` must be a sequence of Dataplex entry resource names.")
    cleaned = [str(r).strip() for r in resources if str(r).strip()]
    if not cleaned or len(cleaned) != len(resources):
        raise ValueError("`resources` must be non-empty and contain no blank entries.")
    if len(cleaned) > MAX_LOOKUP_CONTEXT_RESOURCES:
        raise ValueError(
            f"`lookup_context` accepts at most {MAX_LOOKUP_CONTEXT_RESOURCES} resources; "
            f"received {len(cleaned)}."
        )
    fmt = output_format.strip().lower()
    if fmt not in ALLOWED_LOOKUP_CONTEXT_FORMATS:
        raise ValueError(
            f"Unsupported `lookup_context` format {output_format!r}; "
            f"expected one of {sorted(ALLOWED_LOOKUP_CONTEXT_FORMATS)}."
        )

    options: dict[str, str] = {"format": fmt}
    if context_budget is not None:
        if context_budget <= 0:
            raise ValueError("`context_budget` must be positive.")
        options["context_budget"] = str(int(context_budget))

    request = {
        "name": f"projects/{project_id}/locations/{location.lower()}",
        "resources": cleaned,
        "options": options,
    }
    return client.lookup_context(request=request)


def wait_for_bigquery_entry(
    client: Any,
    entry_name: str,
    *,
    max_attempts: int = 6,
    base_delay_s: float = 0.5,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Any:
    """Poll `lookup_entry` with exponential backoff to handle async `@bigquery` ingestion lag."""
    from google.api_core.exceptions import NotFound

    parts = entry_name.split("/")
    parent = "/".join(parts[:4]) if len(parts) >= 4 else ""
    last_exc: Exception | None = None

    for attempt in range(max(1, max_attempts)):
        try:
            return client.lookup_entry(request={"name": parent, "entry": entry_name})
        except NotFound as exc:
            last_exc = exc
            if attempt + 1 < max_attempts:
                sleep_fn(base_delay_s * (2**attempt))

    raise TimeoutError(
        f"Timed out waiting for async `@bigquery` entry ingestion after {max_attempts} attempt(s): {entry_name}"
    ) from last_exc


def command_builder(
    action: Literal["init", "pull", "status", "push", "mcp"],
    *,
    bundle_path: str = ".",
    dry_run: bool = True,
) -> dict[str, Any]:
    """Docs-only preview builder for `@google-cloud/kcmd` Context Set commands (never executes subprocesses)."""
    allowed_actions = ("init", "pull", "status", "push", "mcp")
    if action not in allowed_actions:
        raise ValueError(f"Unsupported kcmd action {action!r}; expected one of {allowed_actions}.")

    argv: list[str] = ["kcmd", action]
    if action != "mcp":
        argv.extend(["--bundle", str(bundle_path)])
    if dry_run and action in {"push", "pull"}:
        argv.append("--dry-run")

    return {
        "argv": argv,
        "package": "@google-cloud/kcmd",
        "warning": (
            "Docs-only preview (`executed=False`). Install strictly the scoped `@google-cloud/kcmd` "
            "package — never install unscoped `kcmd` (collides with unrelated `cengler/kcmd` Apache "
            "Kafka CLI). Tool-managed `catalog.yaml` is read-only."
        ),
        "executed": False,
    }
