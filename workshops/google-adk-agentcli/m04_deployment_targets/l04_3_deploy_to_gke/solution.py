# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 4.3: GKE Autopilot & Preview GKE Agent Gateway manifest validation."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.offline import activate_offline_mode, is_offline_mode

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
MANIFESTS_DIR = WORKSHOP_DIR / "infra" / "manifests"
_REQUIRED_GATEWAY_KINDS = frozenset({"GCPAgentGateway", "GCPAuthzPolicy", "GCPExtensionBinding"})
_RESERVED_HEALTH_PATH = "/" + "healthz"


def validate_gke_agent_gateway_manifests(
    documents: list[dict[str, Any]],
    *,
    region: str = "us-central1",
) -> list[str]:
    """Validate GKE Workload Identity & Preview `networking.gke.io/v1` Agent Gateway manifests."""
    violations: list[str] = []
    clean_region = region.strip().lower()
    if not clean_region or clean_region == "global":
        violations.append("GKE Agent Gateway region must be regional (e.g. 'us-central1'), not 'global'.")
        clean_region = "us-central1"

    expected_ma_endpoint = f"modelarmor.{clean_region}.rep.googleapis.com"
    seen_gateway_kinds: set[str] = set()
    ingress_content_authz_count = 0
    has_wi_sa = False
    has_deployment = False

    for doc in documents:
        if not isinstance(doc, dict):
            continue
        kind = str(doc.get("kind", "")).strip()
        api_version = str(doc.get("apiVersion", "")).strip()
        meta = doc.get("metadata") or {}
        spec = doc.get("spec") or {}

        if kind in _REQUIRED_GATEWAY_KINDS:
            if api_version != "networking.gke.io/v1":
                violations.append(
                    f"{kind} must use apiVersion 'networking.gke.io/v1' (got {api_version!r})."
                )
            else:
                seen_gateway_kinds.add(kind)

        if kind == "GCPAgentGateway":
            egress_policies = spec.get("egressPolicies") or []
            if isinstance(egress_policies, list) and len(egress_policies) > 4:
                violations.append(
                    f"GCPAgentGateway defines {len(egress_policies)} egressPolicies (max 4 allowed)."
                )

        elif kind == "GCPExtensionBinding":
            direction = str(spec.get("direction", "INGRESS")).upper()
            ext_type = str(spec.get("extensionType", "")).upper()
            proc_mode = str(spec.get("processingMode", "")).upper()
            producer = str(spec.get("producerExtension", "")).strip()

            if direction == "INGRESS" and ext_type == "CONTENT_AUTHZ":
                ingress_content_authz_count += 1
            if proc_mode and proc_mode != "FULL_DUPLEX_STREAMED":
                violations.append(
                    f"GCPExtensionBinding processingMode must be 'FULL_DUPLEX_STREAMED' (got {proc_mode!r})."
                )
            if "modelarmor" in producer.lower() and producer != expected_ma_endpoint:
                violations.append(
                    f"Model Armor producerExtension must use regional endpoint {expected_ma_endpoint!r} "
                    f"(got {producer!r})."
                )

        elif kind == "ServiceAccount":
            annotations = meta.get("annotations") or {}
            if annotations.get("iam.gke.io/gcp-service-account"):
                has_wi_sa = True

        elif kind == "Deployment":
            has_deployment = True
            pod_spec = (spec.get("template") or {}).get("spec") or {}
            containers = pod_spec.get("containers") or []
            if not containers:
                violations.append("GKE Deployment defines zero containers.")
            for container in containers:
                env_map = {
                    str(e.get("name", "")): str(e.get("value", ""))
                    for e in (container.get("env") or [])
                    if isinstance(e, dict)
                }
                if env_map.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").lower() != "false":
                    violations.append(
                        "GKE Deployment container must set ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS='false'."
                    )
                for probe_name in ("readinessProbe", "livenessProbe"):
                    probe = container.get(probe_name) or {}
                    path = str((probe.get("httpGet") or {}).get("path", "")).strip()
                    if path == _RESERVED_HEALTH_PATH or path != "/health":
                        violations.append(
                            f"GKE Deployment {probe_name} must target '/health' (got {path!r})."
                        )

    missing_kinds = sorted(_REQUIRED_GATEWAY_KINDS - seen_gateway_kinds)
    if missing_kinds:
        violations.append(f"Missing Preview networking.gke.io/v1 CRD(s): {missing_kinds}")
    if ingress_content_authz_count > 1:
        violations.append(
            f"Ingress gateway defines {ingress_content_authz_count} CONTENT_AUTHZ policies (max 1 allowed; "
            "Model Armor and Semantic Governance cannot share an ingress gateway)."
        )
    if not has_wi_sa:
        violations.append("Missing ServiceAccount with 'iam.gke.io/gcp-service-account' Workload Identity annotation.")
    if not has_deployment:
        violations.append("Missing GKE Deployment manifest.")

    return violations


def load_workshop_gke_manifests(manifests_dir: Path | None = None) -> list[dict[str, Any]]:
    """Parse both dry-run GKE manifests from `infra/manifests/` using `yaml.safe_load_all`."""
    mdir = manifests_dir or MANIFESTS_DIR
    docs: list[dict[str, Any]] = []
    for fname in ("gke_deployment_workload_identity.yaml", "gke_agent_gateway.yaml"):
        fpath = mdir / fname
        if fpath.is_file():
            for doc in yaml.safe_load_all(fpath.read_text(encoding="utf-8")):
                if isinstance(doc, dict):
                    docs.append(doc)
    return docs


def run_checks(*, offline: bool = True) -> None:
    """Validate real workshop GKE manifests and reject malformed Preview Gateway configs."""
    if offline:
        activate_offline_mode(True)

    docs = load_workshop_gke_manifests()
    violations = validate_gke_agent_gateway_manifests(docs, region="us-central1")
    assert violations == [], f"Unexpected GKE manifest violations: {violations}"

    # Negative check: 2 ingress CONTENT_AUTHZ bindings + global Model Armor endpoint
    bad_docs = list(docs) + [
        {
            "apiVersion": "networking.gke.io/v1",
            "kind": "GCPExtensionBinding",
            "metadata": {"name": "second-ingress-policy"},
            "spec": {
                "direction": "INGRESS",
                "extensionType": "CONTENT_AUTHZ",
                "processingMode": "FULL_DUPLEX_STREAMED",
                "producerExtension": "modelarmor.googleapis.com",
            },
        }
    ]
    bad_violations = validate_gke_agent_gateway_manifests(bad_docs, region="us-central1")
    assert any("max 1 allowed" in v for v in bad_violations), f"Expected ingress limit violation: {bad_violations}"
    assert any("regional endpoint" in v for v in bad_violations), f"Expected regional endpoint violation: {bad_violations}"

    print("[PASS] l04_3_deploy_to_gke solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
