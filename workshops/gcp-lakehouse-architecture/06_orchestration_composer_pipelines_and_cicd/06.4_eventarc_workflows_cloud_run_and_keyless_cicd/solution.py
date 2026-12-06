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
"""Lesson 06.4 Reference Solution (LIVE-OPT-IN): Eventarc & Supply-Chain Auditor."""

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
BINAUTHZ_ELIGIBLE: frozenset[str] = frozenset(
    {"cloud-run-jobs", "gke-workers", "studio-containers"}
)
BINAUTHZ_INELIGIBLE: frozenset[str] = frozenset(
    {"managed-spark", "dataproc-serverless", "dataflow", "composer", "composer3"}
)


def evaluate_event_and_supply_chain(
    workflow_path: Path,
    cloudbuild_path: Path,
) -> dict[str, Any]:
    """Audit `workflow.yaml` and `cloudbuild.yaml` against Break-It #11 and SLSA L3 rules."""
    findings: list[str] = []
    wf_raw = workflow_path.read_text(encoding="utf-8")
    wf_spec = yaml.safe_load(wf_raw)
    if not isinstance(wf_spec, dict) or "main" not in wf_spec:
        findings.append("workflow.yaml missing top-level 'main' block")
    else:
        step_names = [next(iter(step.keys())) for step in wf_spec["main"].get("steps", [])]
        for req_step in (
            "enforce_prefix_recursion_guard",
            "check_idempotency_ledger",
            "record_idempotency_claim",
            "launch_cloud_run_micro_etl",
            "handle_metadata_change_feed",
        ):
            if req_step not in step_names:
                findings.append(f"workflow.yaml missing step {req_step!r}")
        if (
            "check_idempotency_ledger" in step_names
            and "launch_cloud_run_micro_etl" in step_names
            and step_names.index("check_idempotency_ledger")
            >= step_names.index("launch_cloud_run_micro_etl")
        ):
            findings.append("Idempotency ledger check must execute before Cloud Run Job dispatch")

    for wf_token in (
        "bronze/incoming/",
        "silver/curated/",
        "event_idempotency_ledger",
        "dataplex.googleapis.com/v1/",
        "x-goog-user-project",
    ):
        if wf_token not in wf_raw:
            findings.append(f"workflow.yaml missing required safeguard token: {wf_token}")

    cb_raw = cloudbuild_path.read_text(encoding="utf-8")
    cb_spec = yaml.safe_load(cb_raw)
    if not isinstance(cb_spec, dict):
        findings.append("cloudbuild.yaml is not a YAML mapping")
    else:
        opts = cb_spec.get("options", {})
        subs = cb_spec.get("substitutions", {})
        if opts.get("requestedVerifyOption") != "VERIFIED":
            findings.append("options.requestedVerifyOption must be 'VERIFIED' for SLSA Level 3")
        if opts.get("logging") != "CLOUD_LOGGING_ONLY":
            findings.append("options.logging must be 'CLOUD_LOGGING_ONLY'")
        if subs.get("_AUTH_MODE") != "workload-identity-federation":
            findings.append("_AUTH_MODE must be 'workload-identity-federation'")
        if "workloadIdentityPools" not in str(subs.get("_WIF_PROVIDER", "")):
            findings.append("_WIF_PROVIDER must reference a Workload Identity Pool provider")

        targets = {
            t.strip()
            for t in str(subs.get("_BINARY_AUTH_ELIGIBLE_TARGETS", "")).split(",")
            if t.strip()
        }
        if not targets or not targets.issubset(BINAUTHZ_ELIGIBLE) or (targets & BINAUTHZ_INELIGIBLE):
            findings.append(
                f"Binary Authorization targets out of scope: {sorted(targets)} "
                f"(allowed strictly: {sorted(BINAUTHZ_ELIGIBLE)})"
            )

    for banned_tok in (
        "private_" + "key_id",
        "BEGIN " + "PRIVATE KEY",
        "iam service-accounts keys create",
    ):
        if banned_tok in cb_raw:
            findings.append(f"Static service account key pattern prohibited in cloudbuild.yaml: {banned_tok}")

    return {"ok": len(findings) == 0, "findings": findings}


def route_gcs_object_event(
    *,
    bucket: str,
    object_name: str,
    generation: int,
    processed_keys: set[str],
    allowed_prefix: str = "bronze/incoming/",
    output_prefix: str = "silver/curated/",
) -> dict[str, Any]:
    """Idempotent single-event router remediating Break-It #11."""
    if allowed_prefix.rstrip("/") == output_prefix.rstrip("/") or output_prefix.startswith(allowed_prefix):
        raise ValueError("output_prefix must be strictly disjoint from allowed_prefix")
    if not object_name.startswith(allowed_prefix):
        return {"status": "SKIPPED_PREFIX_GUARD", "object_name": object_name}
    if not object_name.endswith((".parquet", ".jsonl", ".csv")):
        return {"status": "SKIPPED_EXTENSION", "object_name": object_name}
    key = f"{bucket}/{object_name}#{generation}"
    if key in processed_keys:
        return {"status": "SKIPPED_DUPLICATE_IDEMPOTENT", "idempotency_key": key}
    processed_keys.add(key)
    stem = Path(object_name).stem
    return {
        "status": "DISPATCHED",
        "idempotency_key": key,
        "source_uri": f"gs://{bucket}/{object_name}",
        "target_uri": f"gs://{bucket}/{output_prefix.rstrip('/')}/{stem}.parquet",
    }


def run_solution(cfg: LakehouseConfig) -> int:
    """Run full Eventarc + Cloud Build audit and idempotent router check."""
    audit = evaluate_event_and_supply_chain(LESSON_DIR / "workflow.yaml", LESSON_DIR / "cloudbuild.yaml")
    ledger: set[str] = set()
    first = route_gcs_object_event(
        bucket=cfg.gcs_bucket,
        object_name="bronze/incoming/events_001.parquet",
        generation=42,
        processed_keys=ledger,
    )
    second = route_gcs_object_event(
        bucket=cfg.gcs_bucket,
        object_name="bronze/incoming/events_001.parquet",
        generation=42,
        processed_keys=ledger,
    )
    silver_echo = route_gcs_object_event(
        bucket=cfg.gcs_bucket,
        object_name="silver/curated/events_001.parquet",
        generation=43,
        processed_keys=ledger,
    )
    print(f"Supply-Chain & Eventarc Audit: {audit}")
    print(f"First delivery  : {first}")
    print(f"Duplicate retry : {second}")
    print(f"Silver writeback: {silver_echo}")
    return 0 if audit["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Lesson 06.4 reference solution."""
    audit = evaluate_event_and_supply_chain(LESSON_DIR / "workflow.yaml", LESSON_DIR / "cloudbuild.yaml")
    steps = (
        ("Audit workflow.yaml", "Check prefix recursion guard, idempotency ledger ordering & MCF hydration"),
        ("Audit cloudbuild.yaml", f"Keyless WIF + SLSA L3 VERIFIED + BinAuthz scope ok={audit['ok']}"),
        ("Test Idempotent Router", "Confirm first=DISPATCHED, retry=SKIPPED_DUPLICATE, silver=SKIPPED_PREFIX_GUARD"),
    )
    rc = run_lesson_cli(
        lesson_id="06.4-solution",
        title="Eventarc Recursion Guard & Keyless CI/CD Auditor (Reference Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note="Enable Eventarc, Workflows, Cloud Run, Cloud Build, Artifact Registry & BinAuthz for live deploy.",
        live_runner=run_solution,
    )
    return rc if audit["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
