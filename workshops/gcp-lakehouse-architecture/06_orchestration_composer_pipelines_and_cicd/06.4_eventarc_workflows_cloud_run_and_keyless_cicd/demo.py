# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 06.4 (LIVE-OPT-IN): Eventarc, Cloud Workflows, Break-It #11 & Keyless CI/CD."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml

LESSON_DIR: Path = Path(__file__).resolve().parent
WORKSHOP_DIR: Path = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

EXEC_TAG = "LIVE-OPT-IN"
WORKFLOW_PATH: Path = LESSON_DIR / "workflow.yaml"
CLOUDBUILD_PATH: Path = LESSON_DIR / "cloudbuild.yaml"
ALLOWED_BINAUTHZ_TARGETS: frozenset[str] = frozenset(
    {"cloud-run-jobs", "gke-workers", "studio-containers"}
)


class EventarcRecursionLoopError(RuntimeError):
    """Raised in Break-It #11 when an unfiltered trigger emits writes back into its own scope."""


def trace_eventarc_dispatch(
    *,
    bucket: str,
    initial_object: str,
    generation: int,
    prefix_filter: str | None,
    output_prefix: str,
    seen_ledger: set[str],
    max_hops: int = 5,
) -> list[dict[str, Any]]:
    """Trace sequential GCS `object.v1.finalized` dispatches to expose Break-It #11."""
    trace: list[dict[str, Any]] = []
    queue: list[tuple[str, int]] = [(initial_object, generation)]
    hops = 0

    while queue:
        obj_name, gen = queue.pop(0)
        if prefix_filter and not obj_name.startswith(prefix_filter):
            trace.append({"object": obj_name, "generation": gen, "action": "SKIPPED_PREFIX_GUARD"})
            continue
        idem_key = f"{bucket}/{obj_name}#{gen}"
        if idem_key in seen_ledger:
            trace.append({"object": obj_name, "generation": gen, "action": "SKIPPED_DUPLICATE"})
            continue
        hops += 1
        if hops > max_hops:
            raise EventarcRecursionLoopError(
                f"Break-It #11: Eventarc recursion exceeded {max_hops} hops on {bucket}/{obj_name}! "
                "Add a strict 'bronze/incoming/' prefix filter and write Silver outputs to 'silver/curated/'."
            )
        seen_ledger.add(idem_key)
        written = f"{output_prefix.rstrip('/')}/curated_{hops}.parquet"
        trace.append({"object": obj_name, "generation": gen, "action": "DISPATCHED", "wrote": written})
        queue.append((written, gen + 1))
    return trace


def audit_keyless_cloudbuild(cloudbuild_path: Path = CLOUDBUILD_PATH) -> dict[str, Any]:
    """Verify SLSA Level 3 (`VERIFIED`), keyless WIF, zero static keys, and BinAuthz scope."""
    raw = cloudbuild_path.read_text(encoding="utf-8")
    spec = yaml.safe_load(raw)
    subs = spec.get("substitutions", {})
    opts = spec.get("options", {})
    raw_targets = str(subs.get("_BINARY_AUTH_ELIGIBLE_TARGETS", ""))
    targets = {t.strip() for t in raw_targets.split(",") if t.strip()}
    static_key_tokens = (
        "private_" + "key_id",
        "BEGIN " + "PRIVATE KEY",
        "GOOGLE_APPLICATION_CREDENTIALS",
    )
    return {
        "slsa_verified": opts.get("requestedVerifyOption") == "VERIFIED",
        "cloud_logging_only": opts.get("logging") == "CLOUD_LOGGING_ONLY",
        "has_private_pool": bool(opts.get("pool", {}).get("name")),
        "keyless_wif": (
            subs.get("_AUTH_MODE") == "workload-identity-federation"
            and "workloadIdentityPools" in str(subs.get("_WIF_PROVIDER", ""))
        ),
        "zero_static_sa_keys": not any(tok in raw for tok in static_key_tokens),
        "binauthz_targets_valid": bool(targets) and targets.issubset(ALLOWED_BINAUTHZ_TARGETS),
        "binauthz_targets": sorted(targets),
    }


def run_contract_check(cfg: LakehouseConfig) -> int:
    """Validate `workflow.yaml` + `cloudbuild.yaml` and verify Break-It #11 remediation."""
    wf = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    cb_audit = audit_keyless_cloudbuild()
    seen: set[str] = set()
    fixed_trace = trace_eventarc_dispatch(
        bucket=cfg.gcs_bucket,
        initial_object="bronze/incoming/orders_20260601.parquet",
        generation=101,
        prefix_filter="bronze/incoming/",
        output_prefix="silver/curated/",
        seen_ledger=seen,
    )
    dup_trace = trace_eventarc_dispatch(
        bucket=cfg.gcs_bucket,
        initial_object="bronze/incoming/orders_20260601.parquet",
        generation=101,
        prefix_filter="bronze/incoming/",
        output_prefix="silver/curated/",
        seen_ledger=seen,
    )
    print(f"Workflow main steps: {len(wf['main']['steps'])} | region={cfg.region}")
    print(f"Break-It #11 remediated trace: {fixed_trace}")
    print(f"At-least-once duplicate trace: {dup_trace}")
    print(f"Cloud Build keyless/SLSA L3 audit: {cb_audit}")
    ok = (
        cb_audit["slsa_verified"]
        and cb_audit["keyless_wif"]
        and cb_audit["zero_static_sa_keys"]
        and cb_audit["binauthz_targets_valid"]
        and fixed_trace[-1]["action"] == "SKIPPED_PREFIX_GUARD"
        and dup_trace[0]["action"] == "SKIPPED_DUPLICATE"
    )
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan` and offline contract validation."""
    steps = (
        ("Inspect workflow.yaml", "Check bronze/incoming/ prefix filter, idempotency ledger & MCF entries.get"),
        ("Verify Break-It #11 Fix", "Prove isolated silver/curated/ output + generation ledger stops recursion"),
        ("Audit cloudbuild.yaml", "Check WIF keyless auth, SLSA Level 3 VERIFIED & Private Pool for VPC-SC"),
        ("Check BinAuthz Scope", "Confirm enforcement targets Cloud Run Jobs, GKE workers & Studio containers only"),
    )
    return run_lesson_cli(
        lesson_id="06.4",
        title="Eventarc, Cloud Workflows, Cloud Run Jobs & Keyless CI/CD (SLSA Level 3)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=(
            "Deploying workflow.yaml and cloudbuild.yaml requires enabling Eventarc, Workflows, "
            "Cloud Run, Cloud Build, Artifact Registry, and Binary Authorization APIs in us-central1."
        ),
        live_runner=run_contract_check,
    )


if __name__ == "__main__":
    raise SystemExit(main())
