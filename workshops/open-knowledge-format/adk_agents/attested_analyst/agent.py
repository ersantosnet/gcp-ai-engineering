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
"""Attested BigQuery Analyst ADK 2.15 agent (`WriteMode.BLOCKED`, Layer 1 Gate -> DLP v2 -> Model Armor REP)."""

from __future__ import annotations

import functools
import json
import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from okf_lab.attestation import SqlGuardError, attest_sql_equality, validate_bq_identifier
from okf_lab.config import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_MAX_BYTES_BILLED,
    MIN_BYTES_BILLED,
    WORKSHOP_ROOT,
    OkfConfig,
    load_config,
)
from okf_lab.parser import OkfParseError, parse_okf_file
from okf_lab.paths import PathSecurityError, concept_id_to_path, is_hidden_path
from okf_lab.safety import check_trust_gate, screen_text_dlp_then_model_armor
from okf_lab.sanitizer import sanitize_text
from okf_lab.trust import STATUS_RANK, TRUST_RANK, derive_trust_tier, effective_status

_DEFAULT_BUNDLE_SUBPATH: tuple[str, ...] = ("data", "bundles", "acme_retail_v03")
DEFAULT_ALLOWED_BUNDLE_ROOTS: tuple[Path, ...] = (
    WORKSHOP_ROOT / "data" / "bundles",
    WORKSHOP_ROOT / "data" / "ossie_model_sample",
)


def _attested_tool[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """Preserve wrapped function signature and ADK FunctionTool schema metadata."""

    @functools.wraps(fn)
    def _wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        return fn(*args, **kwargs)

    return _wrapped


def _effective_allowed_roots(allowed_roots: Sequence[Path] | None = None) -> tuple[Path, ...]:
    """Return host-configured allowed bundle base directories (never controllable by LLM args)."""
    if allowed_roots is not None:
        return tuple(Path(r).expanduser().resolve() for r in allowed_roots)
    roots: list[Path] = list(DEFAULT_ALLOWED_BUNDLE_ROOTS)
    env_extra = os.environ.get("OKF_ALLOWED_BUNDLE_ROOTS", "").strip()
    if env_extra:
        for raw in env_extra.split(os.pathsep):
            entry = raw.strip()
            if not entry or "\x00" in entry:
                continue
            cand = Path(entry).expanduser()
            if cand.is_absolute():
                resolved = cand.resolve()
                if resolved != Path(resolved.anchor):
                    roots.append(resolved)
    return tuple(roots)


def _resolve_bundle_root(
    bundle_path: str = "",
    *,
    allowed_roots: Sequence[Path] | None = None,
) -> Path:
    """Resolve and strictly confine the OKF bundle directory within host-configured base roots."""
    bases = _effective_allowed_roots(allowed_roots)
    if not bases:
        raise PathSecurityError("No allowed OKF bundle base roots are configured.")

    cleaned = str(bundle_path or "").strip()
    if "\x00" in cleaned:
        raise PathSecurityError("NUL byte is forbidden in `bundle_path`.")

    candidate = (
        Path(cleaned).expanduser()
        if cleaned
        else WORKSHOP_ROOT.joinpath(*_DEFAULT_BUNDLE_SUBPATH)
    )
    cand_real = os.path.realpath(candidate)

    for base in bases:
        base_real = os.path.realpath(base)
        try:
            common = os.path.commonpath([base_real, cand_real])
        except ValueError:
            continue
        if common == base_real:
            rel_path = Path(os.path.relpath(cand_real, base_real))
            if is_hidden_path(rel_path):
                raise PathSecurityError(
                    f"Hidden dot-prefixed segments are forbidden in bundle path: {bundle_path!r}"
                )
            return Path(cand_real)

    raise PathSecurityError(
        f"Bundle path {bundle_path!r} is outside host-configured allowed OKF bundle roots."
    )


def build_bigquery_toolset(
    *,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> BigQueryToolset:
    """Build a strictly read-only `BigQueryToolset` (`WriteMode.BLOCKED`, >= 50 MiB floor)."""
    if isinstance(max_bytes_billed, bool) or not isinstance(max_bytes_billed, int):
        raise ValueError("`max_bytes_billed` must be an integer byte count.")
    if max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(
            f"`max_bytes_billed` ({max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB floor)."
        )
    return BigQueryToolset(
        bigquery_tool_config=BigQueryToolConfig(
            write_mode=WriteMode.BLOCKED,
            maximum_bytes_billed=max_bytes_billed,
        )
    )


def verify_sql_attestation_receipt(
    concept_id: str,
    receipt: Mapping[str, Any],
    *,
    bundle_root: Path | None = None,
    bq_client: Any | None = None,
    expected_project: str | None = None,
    cfg: OkfConfig | None = None,
    allowed_roots: Sequence[Path] | None = None,
) -> dict[str, Any]:
    """Deterministically verify an `Attested Computation` job receipt against BigQuery."""
    active_cfg = cfg if cfg is not None else load_config()
    try:
        root = _resolve_bundle_root(
            str(bundle_root) if bundle_root is not None else "",
            allowed_roots=allowed_roots,
        )
    except PathSecurityError as exc:
        return {
            "ok": False,
            "concept_id": concept_id,
            "job_id": str(receipt.get("job_id", "")),
            "reason": str(exc),
        }

    if not root.is_dir():
        return {
            "ok": False,
            "concept_id": concept_id,
            "job_id": str(receipt.get("job_id", "")),
            "reason": f"OKF bundle directory does not exist: {root.name}",
        }

    try:
        doc_path = concept_id_to_path(root, concept_id)
        if not doc_path.is_file():
            return {
                "ok": False,
                "concept_id": concept_id,
                "job_id": str(receipt.get("job_id", "")),
                "reason": f"Concept file not found for {concept_id!r}.",
            }
        doc = parse_okf_file(root, doc_path)
    except (PathSecurityError, OkfParseError) as exc:
        return {
            "ok": False,
            "concept_id": concept_id,
            "job_id": str(receipt.get("job_id", "")),
            "reason": f"Failed to load OKF computation contract: {exc}",
        }

    # Layer 1 Trust Gate on the computation concept before contacting BigQuery.
    status = effective_status(doc.frontmatter)
    trust_tier = derive_trust_tier(doc.frontmatter)
    gate = check_trust_gate(concept_status=status, trust_tier=trust_tier)
    if not gate.allowed:
        return {
            "ok": False,
            "concept_id": doc.concept_id,
            "job_id": str(receipt.get("job_id", "")),
            "bytes_billed": 0,
            "reason": f"Layer 1 trust gate blocked attestation: {gate.reason}",
        }

    proj = (expected_project or "").strip() or active_cfg.project_id
    if not proj:
        return {
            "ok": False,
            "concept_id": doc.concept_id,
            "job_id": str(receipt.get("job_id", "")),
            "reason": "Missing `expected_project` / `GOOGLE_CLOUD_PROJECT` for authoritative job lookup.",
        }

    client = bq_client
    if client is None:
        try:
            from google.cloud import bigquery

            client = bigquery.Client(project=proj, location=active_cfg.bq_location)
        except Exception as exc:
            return {
                "ok": False,
                "concept_id": doc.concept_id,
                "job_id": str(receipt.get("job_id", "")),
                "reason": (
                    "Failed to initialize BigQuery client (fail-closed): "
                    f"{sanitize_text(str(exc), project_id=proj)}"
                ),
            }

    verdict = attest_sql_equality(
        doc,
        root,
        receipt,
        bq_client=client,
        expected_project=proj,
    )
    return {
        "ok": verdict.ok,
        "concept_id": verdict.concept_id,
        "job_id": verdict.job_id,
        "reason": verdict.reason,
        "stale_warning": verdict.stale_warning,
        "receipt_summary": dict(verdict.receipt_summary),
    }


def make_verify_sql_attestation_tool(
    *,
    allowed_roots: Sequence[Path] | None = None,
) -> Callable[..., dict[str, Any]]:
    """Create a host-confined `verify_sql_attestation` LLM tool without exposing `allowed_roots`."""
    pinned_roots = tuple(allowed_roots) if allowed_roots is not None else None

    @_attested_tool
    def verify_sql_attestation(
        concept_id: str,
        job_id: str,
        parameters_json: str = "{}",
        claimed_result_json: str = "[]",
        bundle_path: str = "",
        expected_project: str = "",
    ) -> dict[str, Any]:
        """Verify a BigQuery `job_id` and claimed result against an OKF `Attested Computation`."""
        try:
            root = _resolve_bundle_root(bundle_path, allowed_roots=pinned_roots)
        except PathSecurityError as exc:
            return {
                "ok": False,
                "concept_id": concept_id,
                "job_id": job_id,
                "reason": str(exc),
            }

        try:
            parsed_params = json.loads(parameters_json) if parameters_json.strip() else {}
        except json.JSONDecodeError as exc:
            return {
                "ok": False,
                "concept_id": concept_id,
                "job_id": job_id,
                "reason": f"Malformed `parameters_json`: {exc}",
            }
        if not isinstance(parsed_params, Mapping):
            return {
                "ok": False,
                "concept_id": concept_id,
                "job_id": job_id,
                "reason": "`parameters_json` must decode to a JSON object.",
            }

        try:
            parsed_rows = json.loads(claimed_result_json) if claimed_result_json.strip() else []
        except json.JSONDecodeError as exc:
            return {
                "ok": False,
                "concept_id": concept_id,
                "job_id": job_id,
                "reason": f"Malformed `claimed_result_json`: {exc}",
            }
        if not isinstance(parsed_rows, list) or not all(
            isinstance(r, Mapping) for r in parsed_rows
        ):
            return {
                "ok": False,
                "concept_id": concept_id,
                "job_id": job_id,
                "reason": "`claimed_result_json` must decode to a JSON array of row objects.",
            }

        receipt = {
            "concept_id": concept_id,
            "job_id": job_id,
            "parameters": dict(parsed_params),
            "result": [dict(r) for r in parsed_rows],
        }
        return verify_sql_attestation_receipt(
            concept_id,
            receipt,
            bundle_root=root,
            expected_project=expected_project.strip() or None,
            allowed_roots=pinned_roots,
        )

    return verify_sql_attestation


verify_sql_attestation = make_verify_sql_attestation_tool(allowed_roots=None)


def make_trust_gate_before_tool(
    cfg: OkfConfig | None = None,
    *,
    allow_unverified: bool = False,
    allowed_roots: Sequence[Path] | None = None,
) -> Callable[[Any, dict[str, Any], Any], dict[str, Any] | None]:
    """Create a fail-closed Layer 1 `before_tool_callback` enforcing trust, SQL, project, and billing caps at 0 B."""
    pinned_roots = tuple(allowed_roots) if allowed_roots is not None else None
    host_allow_unverified = bool(allow_unverified)

    def _before_tool(
        tool: Any,
        args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        del tool, tool_context
        try:
            call_args = dict(args) if isinstance(args, Mapping) else {}
            active_cfg = cfg if cfg is not None else load_config()
            # Fail closed: unset/placeholder project yields empty tuple `()`, NEVER `None`.
            allowed_projects: tuple[str, ...] = (
                (active_cfg.project_id,) if active_cfg.is_valid_project else ()
            )
            allowed_projects_lower = {p.strip().lower() for p in allowed_projects}

            raw_max_bytes = call_args.get(
                "maximum_bytes_billed",
                call_args.get("max_bytes_billed"),
            )
            if raw_max_bytes is not None:
                if isinstance(raw_max_bytes, bool):
                    return {
                        "blocked": True,
                        "stage": "trust_gate_block",
                        "bytes_billed": 0,
                        "reason": "`maximum_bytes_billed` must be an integer byte count.",
                    }
                cap_bytes = int(raw_max_bytes)
                if cap_bytes < MIN_BYTES_BILLED:
                    return {
                        "blocked": True,
                        "stage": "trust_gate_block",
                        "bytes_billed": 0,
                        "reason": (
                            f"`maximum_bytes_billed` ({cap_bytes}) is below the "
                            f"{MIN_BYTES_BILLED} byte (50 MiB) floor."
                        ),
                    }

            # Validate BigQueryToolset / attestation project_id arguments fail-closed.
            for proj_key in ("project_id", "compute_project_id", "expected_project"):
                raw_proj = call_args.get(proj_key)
                if raw_proj is not None and str(raw_proj).strip():
                    proj_val = validate_bq_identifier(str(raw_proj).strip(), kind="project")
                    if proj_val.lower() not in allowed_projects_lower:
                        return {
                            "blocked": True,
                            "stage": "trust_gate_block",
                            "bytes_billed": 0,
                            "reason": (
                                f"BigQuery `{proj_key}` ({proj_val!r}) is outside allowed "
                                f"projects {sorted(allowed_projects_lower)}."
                            ),
                        }

            # Block INFORMATION_SCHEMA metadata introspection via BigQueryToolset args.
            for ident_key in ("dataset_id", "table_id"):
                raw_ident = str(call_args.get(ident_key) or "").strip()
                if "INFORMATION_SCHEMA" in raw_ident.upper():
                    return {
                        "blocked": True,
                        "stage": "trust_gate_block",
                        "bytes_billed": 0,
                        "reason": f"INFORMATION_SCHEMA access is forbidden in `{ident_key}`.",
                    }

            arg_status = str(call_args.get("concept_status") or "").strip().lower()
            arg_tier = str(call_args.get("trust_tier") or "").strip().lower()
            require_attested = bool(call_args.get("require_attested", False))
            attested_ok = call_args.get("attested_ok")

            # Whenever `concept_id` is provided, ALWAYS load the authoritative file from the
            # confined bundle root and reject any attempt by tool args to weaken status or trust.
            concept_id = str(call_args.get("concept_id") or "").strip()
            if concept_id:
                root = _resolve_bundle_root(
                    str(call_args.get("bundle_path") or ""),
                    allowed_roots=pinned_roots,
                )
                cpath = concept_id_to_path(root, concept_id)
                if not cpath.is_file():
                    return {
                        "blocked": True,
                        "stage": "trust_gate_block",
                        "bytes_billed": 0,
                        "reason": (
                            f"Authoritative OKF concept {concept_id!r} was not found inside "
                            f"bundle {root.name!r} (fail-closed)."
                        ),
                    }
                doc = parse_okf_file(root, cpath)
                disk_status = effective_status(doc.frontmatter)
                disk_tier = derive_trust_tier(doc.frontmatter)
                concept_status = (
                    arg_status
                    if (arg_status and STATUS_RANK.get(arg_status, 0) < STATUS_RANK.get(disk_status, 0))
                    else disk_status
                )
                trust_tier = (
                    arg_tier
                    if (arg_tier and TRUST_RANK.get(arg_tier, 0) < TRUST_RANK.get(disk_tier, 0))
                    else disk_tier
                )
            else:
                concept_status = arg_status or "stable"
                trust_tier = arg_tier or "human-reviewed"

            sql = str(call_args.get("query") or call_args.get("sql") or "").strip()

            # Strictly honor host-configured `allow_unverified`; ignore any LLM-supplied flag.
            verdict = check_trust_gate(
                concept_status=concept_status,
                trust_tier=trust_tier,
                require_attested=require_attested,
                attested_ok=attested_ok,
                sql=sql or None,
                allowed_projects=allowed_projects,
                allow_unverified=host_allow_unverified,
            )
            if not verdict.allowed:
                return {
                    "blocked": True,
                    "stage": verdict.stage,
                    "bytes_billed": 0,
                    "reason": verdict.reason,
                    "audit_trace": verdict.audit_trace,
                }
            return None
        except (SqlGuardError, PathSecurityError, OkfParseError, ValueError) as exc:
            return {
                "blocked": True,
                "stage": "trust_gate_block",
                "bytes_billed": 0,
                "reason": f"Layer 1 trust gate blocked request (fail-closed): {exc}",
            }
        except Exception as exc:
            return {
                "blocked": True,
                "stage": "trust_gate_block",
                "bytes_billed": 0,
                "reason": f"Layer 1 trust gate failed closed: {exc}",
            }

    return _before_tool


def make_dlp_model_armor_after_tool(
    cfg: OkfConfig | None = None,
    *,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> Callable[[Any, dict[str, Any], Any, Any], dict[str, Any] | None]:
    """Create a fail-closed Layer 2 -> Layer 3 `after_tool_callback` (Cloud DLP v2 -> Model Armor REP)."""

    def _after_tool(
        tool: Any,
        args: dict[str, Any],
        tool_context: Any,
        tool_response: Any,
    ) -> dict[str, Any] | None:
        del tool, args, tool_context
        try:
            active_cfg = cfg if cfg is not None else load_config()
            verdict = screen_text_dlp_then_model_armor(
                tool_response,
                active_cfg,
                direction="response",
                dlp_client=dlp_client,
                ma_client=ma_client,
            )
            if not verdict.allowed:
                return {
                    "blocked": True,
                    "stage": verdict.stage,
                    "model_armor_verdict": verdict.model_armor_verdict,
                    "reason": verdict.reason,
                    "audit_trace": verdict.audit_trace,
                }
            return {
                "sanitized_output": verdict.redacted_text,
                "dlp_findings": verdict.dlp_findings_count,
                "model_armor_verdict": verdict.model_armor_verdict,
                "audit_trace": verdict.audit_trace,
            }
        except Exception as exc:
            return {
                "blocked": True,
                "stage": "error",
                "model_armor_verdict": "UNAVAILABLE",
                "reason": f"Post-tool safety screening failed closed: {exc}",
            }

    return _after_tool


trust_gate_before_tool = make_trust_gate_before_tool()
dlp_model_armor_after_tool = make_dlp_model_armor_after_tool()


def build_agent(
    model: Any | None = None,
    *,
    cfg: OkfConfig | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
    name: str = "attested_analyst",
    allow_unverified: bool = False,
    allowed_roots: Sequence[Path] | None = None,
) -> LlmAgent:
    """Build the 3-layer fail-closed Attested BigQuery Analyst `LlmAgent`."""
    max_bytes = cfg.max_bytes_billed if cfg is not None else DEFAULT_MAX_BYTES_BILLED
    before_cb = (
        trust_gate_before_tool
        if (cfg is None and not allow_unverified and allowed_roots is None)
        else make_trust_gate_before_tool(
            cfg,
            allow_unverified=allow_unverified,
            allowed_roots=allowed_roots,
        )
    )
    after_cb = (
        dlp_model_armor_after_tool
        if (cfg is None and dlp_client is None and ma_client is None)
        else make_dlp_model_armor_after_tool(cfg, dlp_client=dlp_client, ma_client=ma_client)
    )
    verify_tool = (
        verify_sql_attestation
        if allowed_roots is None
        else make_verify_sql_attestation_tool(allowed_roots=allowed_roots)
    )
    return LlmAgent(
        name=name,
        model=model if model is not None else DEFAULT_GEMINI_MODEL,
        description=(
            "Read-only parameterized BigQuery analyst governed by OKF v0.3 Attested Computations, "
            "Layer 1 Trust/SQL Gate (0 B), Cloud DLP v2, and Regional Model Armor REP."
        ),
        instruction=(
            "You are the OKF v0.3 Attested BigQuery Analyst. Execute strictly read-only "
            "`SELECT`/`WITH` queries using `BigQueryToolset` (`WriteMode.BLOCKED`) and verify "
            "every `Attested Computation` result with `verify_sql_attestation` before reporting "
            "quantitative metrics. Respect every Layer 1 trust-gate block (deprecated/unknown/"
            "unverified concepts, DML/DDL, `INFORMATION_SCHEMA`, cross-project FQNs, or caps "
            "below 50 MiB) and never invent unattested figures."
        ),
        tools=[
            build_bigquery_toolset(max_bytes_billed=max_bytes),
            verify_tool,
        ],
        before_tool_callback=before_cb,
        after_tool_callback=after_cb,
    )


root_agent: LlmAgent = build_agent()
