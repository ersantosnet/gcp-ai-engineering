# Lesson 4.3 — Deploy to GKE Autopilot and Preview Agent Gateway

**Estimated Time:** 35 minutes | **Level:** Production / Advanced Ops | **Preview Badge:** GKE Agent Gateway CRDs (`networking.gke.io/v1`) are in Preview | **Measured Live Cost:** 0.00 USD (Terraform + Dry-Run ONLY per R5 safe defaults; live GKE Autopilot cluster disabled by default) | **GCP Services:** GKE Autopilot, Workload Identity, GKE Gateway API, Preview GKE Agent Gateway, Regional Model Armor

## Why This Matters

Platform engineering teams running multi-agent fleets alongside existing Kubernetes microservices deploy ADK containers onto **GKE Autopilot** to unify Workload Identity (`iam.gke.io/gcp-service-account`), rolling updates with instant revision rollbacks, and Layer-7 MCP/A2A governance through the **Preview GKE Agent Gateway**. Because provisioning a live GKE Autopilot cluster takes 8–12 minutes and incurs ongoing control-plane and pod spend, this lesson enforces a strict dry-run and Terraform-validation workflow by default (`enable_gke_autopilot = false` in `infra/variables.tf`).

## Learning Objectives

By completing this lesson, you will be able to:

1. Validate GKE Autopilot Workload Identity (`ServiceAccount` annotation `iam.gke.io/gcp-service-account`), non-root container security contexts, `/health` probes, and `registry.gke.io/functional-type: "AGENT"` Service annotations.
2. Validate **Preview GKE Agent Gateway** Custom Resource Definitions (`networking.gke.io/v1`: `GCPAgentGateway`, `GCPAuthzPolicy`, and `GCPExtensionBinding`) wired to regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) via `ext_proc` (`FULL_DUPLEX_STREAMED`).
3. Enforce documented Gateway policy limits before `kubectl apply`: at most **1** ingress `CONTENT_AUTHZ` policy (Model Armor XOR Semantic Governance) and at most **4** unordered egress policies.
4. Execute safe rolling updates and instant rollbacks (`kubectl rollout undo`) while keeping `enable_gke_autopilot = false` on the default smoke path.

## Intuition First

Think of the Preview GKE Agent Gateway as an Envoy-powered security perimeter sitting directly in front of your GKE agent pods. Instead of re-implementing MCP tool allowlists or prompt-injection checks inside every container, Kubernetes CRDs enforce identity (`GCPAuthzPolicy`) and regional Model Armor inspection (`GCPExtensionBinding`) uniformly at Layer 7.

```python
# RollingUpdate availability intuition for replicas=2, maxUnavailable=0, maxSurge=1
min_ready_pods_during_rollout = 2 - 0  # Zero downtime during image promotion
max_pods_during_rollout = 2 + 1        # 3 pods transiently during canary swap
```

## Architecture

```mermaid
flowchart LR
    Client["External / Internal Client"]
    GW["Gateway (gateway.networking.k8s.io/v1)<br/>gke-l7-regional-external-managed"]
    AGW["GCPAgentGateway (networking.gke.io/v1)<br/>Preview | Protocol: MCP_AND_A2A"]
    Authz["GCPAuthzPolicy<br/>L7 Identity + MCP tools/list & tools/call RBAC"]
    Ext["GCPExtensionBinding (max 1 ingress CONTENT_AUTHZ)<br/>FULL_DUPLEX_STREAMED -> modelarmor.us-central1.rep.googleapis.com"]
    Svc["Kubernetes Service<br/>registry.gke.io/functional-type: AGENT"]
    Pod["GKE Autopilot Deployment (replicas: 2)<br/>Workload Identity + /health + non-root"]

    Client --> GW --> AGW
    AGW --> Authz
    AGW --> Ext
    AGW --> Svc --> Pod
```

## What Changed

Compared to Lesson 4.2 (Cloud Run managed container hosting), Lesson 4.3 introduces Kubernetes declarative manifests and Preview L7 Gateway governance:

- **Committed dry-run manifests (`infra/manifests/`):** Adds `gke_deployment_workload_identity.yaml` (`ServiceAccount`, `Deployment`, `Service`) and `gke_agent_gateway.yaml` (`Gateway`, `GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding`).
- **R5 cost guardrail:** Verifies programmatically that `infra/variables.tf` keeps `enable_gke_autopilot = false` and never provisions a live GKE cluster during standard or smoke execution.
- **Automated CRD policy linter:** `validate_gke_agent_gateway_manifests()` blocks policy-limit violations and global Model Armor misconfigurations before `kubectl apply`.

## Code Walkthrough

### 1. Preview GKE Agent Gateway CRDs (`infra/manifests/gke_agent_gateway.yaml`)

```yaml
# illustrative
apiVersion: networking.gke.io/v1
kind: GCPExtensionBinding
metadata:
  name: thelook-model-armor-ingress-binding
spec:
  targetRef:
    group: networking.gke.io
    kind: GCPAgentGateway
    name: thelook-agent-gateway-profile
  direction: INGRESS
  extensionType: CONTENT_AUTHZ
  processingMode: FULL_DUPLEX_STREAMED
  producerExtension: "modelarmor.us-central1.rep.googleapis.com"
```

### 2. CRD & Workload Identity Validator (`solution.py`)

```python
def validate_gke_agent_gateway_manifests(
    documents: list[dict[str, Any]],
    *,
    region: str = "us-central1",
) -> list[str]:
    ...
```

The validator checks all five enterprise invariants across every parsed YAML document:
1. All three Preview CRDs (`GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding`) declare `apiVersion: networking.gke.io/v1`.
2. At most `1` ingress `CONTENT_AUTHZ` binding is attached (Model Armor and Semantic Governance cannot share an ingress gateway).
3. At most `4` egress policies are attached to `GCPAgentGateway` (evaluated in no guaranteed order).
4. Model Armor `producerExtension` matches the regional endpoint `modelarmor.{region}.rep.googleapis.com`.
5. `ServiceAccount` carries `iam.gke.io/gcp-service-account` and `Deployment` enforces `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `/health` probes.

## Run It

### Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_3_deploy_to_gke/demo.py --offline
```

### Terraform & `agents-cli 1.15.0` Dry-Run Validation (Zero Live GKE Cluster)

```bash
terraform -chdir=workshops/google-adk-agentcli/infra validate
python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run
```

Preview `agents-cli` GKE deployment command (never mutates a cluster with `--dry-run`):

```bash
cd workshops/google-adk-agentcli/reference_app
agents-cli deploy --deployment-target gke --cluster-name adk-agentcli-autopilot --region us-central1 --dry-run
```

## Break-It

Stage 5 (`run_break_it`) appends a second ingress `CONTENT_AUTHZ` `GCPExtensionBinding` pointing at global `modelarmor.googleapis.com`. Running `validate_gke_agent_gateway_manifests(...)` immediately flags both violations (exceeding the max-1 ingress limit and using a non-regional Model Armor endpoint) before any cluster state is touched.

## Cost and Cleanup

- **Safe Default (0.00 USD):** `enable_gke_autopilot` defaults to `false` in `infra/variables.tf` and Lesson 4.3 is intentionally excluded from `tests/live_smoke.txt`.
- **Opt-In Cluster Warning:** Only set `enable_gke_autopilot = true` when testing on a dedicated cluster and always run `terraform -chdir=workshops/google-adk-agentcli/infra destroy` afterward.
- **Verify Clean State:**

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `validate_gke_agent_gateway_manifests(...)` to enforce all five Workload Identity and Preview GKE Agent Gateway invariants.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_3_deploy_to_gke/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson 4.2 — Deploy to Cloud Run with Triggers and IAP](../l04_2_deploy_to_cloud_run_with_triggers/README.md).
- **Next Module:** [Module 05 — Publish, Observe, and Operate](../../m05_publish_observe_operate/README.md) -> [Lesson 5.1 — Publish to Gemini Enterprise and Agent Registry](../../m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry/README.md).

## Official Documentation

- [ADK Deploy to GKE](https://adk.dev/deploy/gke/)
- [GKE Agent Workloads Concepts](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/machine-learning/agent-workloads)
- [GKE Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/gke-overview)
- [Set Up GKE Agent Gateway Ingress](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-ingress)
- [Set Up GKE Agent Gateway Egress](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-egress)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime (Notebook)](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Architecture 04 — Multi-Target Deployment and GKE Agent Gateway Topology](../../architectures/04_multi_target_deployment_and_gke_agent_gateway_topology.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
