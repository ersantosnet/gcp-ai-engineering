"""Deploy Root ADK Agent & Tiered Sub-Agents to Gemini Enterprise Agent Platform.

Grounded in NotebookLM P1 (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) &
NotebookLM P2 (`4c2513f7-3c12-47ec-8328-447594171368`):

Supports two production deployment topologies on Agent Platform (`reasoningEngines`):
1. `--mode single-engine` (Default / Simplest):
   Deploys `root_agent` (with bundled `analyst_subagent` and `admin_subagent`) to a
   single `ReasoningEngine` instance running as `sa-root-router`. Each sub-agent
   mints short-lived `google.auth.impersonated_credentials` tokens for its own
   dedicated Service Account (`sa-analyst-readonly` vs `sa-admin-readwrite`).
2. `--mode multi-engine` (Hard Container & SPIFFE Identity Boundary):
   Deploys 3 separate `ReasoningEngine` instances:
   - `analyst-readonly-engine` (`spec.serviceAccount = sa-analyst-readonly`)
   - `admin-readwrite-engine`   (`spec.serviceAccount = sa-admin-readwrite`)
   - `root-router-engine`      (`spec.serviceAccount = sa-root-router`, invoking
     the sub-agents over A2A with resource-level `reasoningEngines.setIamPolicy`).
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any, Dict, List

from subagent_permissions_agent.agent import (
    admin_subagent,
    analyst_subagent,
    root_agent,
)
from subagent_permissions_agent.permissions import build_permission_matrix


def build_reasoning_engine_specs(
    project_id: str,
    location: str,
    mode: str,
    identity_type: str = "SERVICE_ACCOUNT",
) -> List[Dict[str, Any]]:
    """Constructs the exact Gemini Enterprise Agent Platform `ReasoningEngine` REST payloads."""
    matrix = build_permission_matrix()
    root_spec = matrix["root_router_agent"]
    analyst_spec = matrix["analyst_subagent"]
    admin_spec = matrix["admin_subagent"]

    requirements = [
        "google-adk>=1.0.0",
        "google-auth>=2.35.0",
        "google-cloud-aiplatform[adk,agent_engines]>=1.80.0",
        "google-cloud-bigquery>=3.25.0",
        "google-cloud-storage>=2.18.0",
        "pydantic>=2.7.0",
    ]

    if mode == "single-engine":
        spec_payload: Dict[str, Any] = {
            "displayName": "enterprise-tiered-permissions-root-agent",
            "description": (
                "Root ADK Orchestrator (0 direct data access) with per-sub-agent "
                "Service Account impersonation for Analyst (Read-Only) and Admin (Read/Write)."
            ),
            "spec": {
                "identityType": identity_type,
                "packageSpec": {
                    "pythonVersion": "3.12",
                    "requirements": requirements,
                },
                "deploymentSpec": {
                    "env": [
                        {"name": "PERMISSION_MODE", "value": "impersonation"},
                        {"name": "DRY_RUN", "value": "false"},
                        {
                            "name": "ROOT_AGENT_SA",
                            "value": root_spec.service_account,
                        },
                        {
                            "name": "ANALYST_SUBAGENT_SA",
                            "value": analyst_spec.service_account,
                        },
                        {
                            "name": "ADMIN_SUBAGENT_SA",
                            "value": admin_spec.service_account,
                        },
                    ]
                },
            },
        }
        if identity_type == "SERVICE_ACCOUNT":
            spec_payload["spec"]["serviceAccount"] = root_spec.service_account
        return [spec_payload]

    # Mode B: 3 Independent ReasoningEngines with dedicated Service Accounts / AGENT_IDENTITY
    engines: List[Dict[str, Any]] = []
    for key, display_name in [
        ("analyst_subagent", "enterprise-tier1-analyst-readonly-subagent"),
        ("admin_subagent", "enterprise-tier2-admin-readwrite-subagent"),
        ("root_router_agent", "enterprise-tier0-root-router-agent"),
    ]:
        item = matrix[key]
        engine_body: Dict[str, Any] = {
            "displayName": display_name,
            "description": item.description,
            "spec": {
                "identityType": identity_type,
                "packageSpec": {
                    "pythonVersion": "3.12",
                    "requirements": requirements,
                },
                "deploymentSpec": {
                    "env": [
                        {"name": "PERMISSION_MODE", "value": "multi_engine_a2a"},
                        {"name": "DRY_RUN", "value": "false"},
                    ],
                    "agentGatewayConfig": {
                        "clientToAgentConfig": {
                            "governedAccessPath": "CLIENT_TO_AGENT",
                            "agentGateway": f"projects/{project_id}/locations/{location}/agentGateways/enterprise-inbound-gw",
                        },
                        "agentToAnywhereConfig": {
                            "governedAccessPath": "AGENT_TO_ANYWHERE",
                            "agentGateway": f"projects/{project_id}/locations/{location}/agentGateways/enterprise-egress-gw",
                        },
                    },
                },
                "resourceIamPolicyBinding": {
                    "endpoint": f"POST https://{location}-aiplatform.googleapis.com/v1/projects/{project_id}/locations/{location}/reasoningEngines/{display_name}:setIamPolicy",
                    "policy": {
                        "bindings": [
                            {
                                "role": "roles/aiplatform.user",
                                "members": [
                                    f"serviceAccount:{root_spec.service_account}",
                                    root_spec.spiffe_agent_identity,
                                ],
                            }
                        ]
                    },
                },
            },
        }
        if identity_type == "SERVICE_ACCOUNT":
            engine_body["spec"]["serviceAccount"] = item.service_account
        engines.append(engine_body)

    return engines


def deploy_live_to_agent_platform(
    project_id: str,
    location: str,
    staging_bucket: str,
    mode: str,
) -> None:
    """Deploys the ADK agent(s) to Vertex AI Agent Runtime (`vertexai.agent_engines`)."""
    import vertexai
    from vertexai import agent_engines
    from vertexai.preview import reasoning_engines

    vertexai.init(
        project=project_id, location=location, staging_bucket=staging_bucket
    )
    matrix = build_permission_matrix()
    requirements = [
        "google-adk>=1.0.0",
        "google-auth>=2.35.0",
        "google-cloud-aiplatform[adk,agent_engines]>=1.80.0",
        "google-cloud-bigquery>=3.25.0",
        "google-cloud-storage>=2.18.0",
        "pydantic>=2.7.0",
    ]

    if mode == "single-engine":
        app = reasoning_engines.AdkApp(agent=root_agent, enable_tracing=True)
        remote_agent = agent_engines.create(
            agent_engine=app,
            display_name="enterprise-tiered-permissions-root-agent",
            description=matrix["root_router_agent"].description,
            service_account=matrix["root_router_agent"].service_account,
            requirements=requirements,
            extra_packages=["./subagent_permissions_agent"],
            env_vars={
                "PERMISSION_MODE": "impersonation",
                "DRY_RUN": "false",
                "ROOT_AGENT_SA": matrix["root_router_agent"].service_account,
                "ANALYST_SUBAGENT_SA": matrix["analyst_subagent"].service_account,
                "ADMIN_SUBAGENT_SA": matrix["admin_subagent"].service_account,
            },
        )
        print(f"Deployed Single-Engine Hierarchy: {remote_agent.resource_name}")
        return

    # Multi-Engine mode: deploy Analyst, Admin, and Root as separate ReasoningEngines
    for key, adk_obj, display_name in [
        (
            "analyst_subagent",
            analyst_subagent,
            "enterprise-tier1-analyst-readonly-subagent",
        ),
        (
            "admin_subagent",
            admin_subagent,
            "enterprise-tier2-admin-readwrite-subagent",
        ),
        (
            "root_router_agent",
            root_agent,
            "enterprise-tier0-root-router-agent",
        ),
    ]:
        spec = matrix[key]
        app = reasoning_engines.AdkApp(agent=adk_obj, enable_tracing=True)
        deployed = agent_engines.create(
            agent_engine=app,
            display_name=display_name,
            description=spec.description,
            service_account=spec.service_account,
            requirements=requirements,
            extra_packages=["./subagent_permissions_agent"],
            env_vars={"PERMISSION_MODE": "multi_engine_a2a", "DRY_RUN": "false"},
        )
        print(
            f"Deployed {display_name} as {spec.service_account}: {deployed.resource_name}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deploy ADK Root Agent & Sub-Agents with Tiered Permissions to Gemini Enterprise Agent Platform."
    )
    parser.add_argument(
        "--mode",
        choices=["single-engine", "multi-engine"],
        default="single-engine",
        help="Deployment topology: 'single-engine' (SA impersonation) or 'multi-engine' (3 ReasoningEngines via A2A).",
    )
    parser.add_argument(
        "--identity-type",
        choices=["SERVICE_ACCOUNT", "AGENT_IDENTITY"],
        default="SERVICE_ACCOUNT",
        help="ReasoningEngineSpec.identityType ('SERVICE_ACCOUNT' or SPIFFE 'AGENT_IDENTITY').",
    )
    parser.add_argument(
        "--project",
        default=os.getenv("GOOGLE_CLOUD_PROJECT", "my-enterprise-gcp-project"),
        help="Google Cloud Project ID.",
    )
    parser.add_argument(
        "--location",
        default=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
        help="Google Cloud region (default: us-central1).",
    )
    parser.add_argument(
        "--staging-bucket",
        default=os.getenv(
            "STAGING_BUCKET", "gs://my-enterprise-gcp-project-agent-staging"
        ),
        help="GCS staging bucket for ReasoningEngine artifacts.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Execute live deployment to Vertex AI Agent Runtime (default is --dry-run).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Validate and print ReasoningEngineSpec JSON & Gemini Enterprise publish commands.",
    )
    args = parser.parse_args()

    specs = build_reasoning_engine_specs(
        project_id=args.project,
        location=args.location,
        mode=args.mode,
        identity_type=args.identity_type,
    )

    print("=" * 88)
    print(
        f"🚀 GEMINI ENTERPRISE AGENT PLATFORM DEPLOYMENT SPEC ({args.mode.upper()} | {args.identity_type})"
    )
    print("=" * 88)
    print(json.dumps(specs, indent=2))

    print("\n" + "=" * 88)
    print("📢 GEMINI ENTERPRISE CATALOG REGISTRATION COMMAND (`agents-cli publish`)")
    print("=" * 88)
    print(
        f"""agents-cli publish gemini-enterprise \\
  --registration-type adk \\
  --agent-runtime-id projects/{args.project}/locations/{args.location}/reasoningEngines/enterprise-tiered-permissions-root-agent \\
  --gemini-enterprise-app-id projects/{args.project}/locations/global/collections/default_collection/engines/enterprise-assistant \\
  --display-name "Enterprise Tiered Data Assistant (Root + Read-Only Analyst + Read/Write Admin)" \\
  --description "Demonstrates least-privilege IAM isolation between Root Agent and Sub-Agents" """
    )

    if args.live:
        print("\n[LIVE MODE] Deploying to Vertex AI Agent Runtime...")
        deploy_live_to_agent_platform(
            project_id=args.project,
            location=args.location,
            staging_bucket=args.staging_bucket,
            mode=args.mode,
        )
    else:
        print(
            "\n✅ [DRY-RUN VALIDATED] Pass `--live` after running `./scripts/setup_iam.sh --live` to deploy to GCP."
        )


if __name__ == "__main__":
    main()
