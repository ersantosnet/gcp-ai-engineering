#!/usr/bin/env bash
# ==============================================================================
# Least-Privilege IAM Provisioning for ADK Root Agent & Tiered Sub-Agents
# Target Project: eri-bq-work
#
# Creates 3 distinct Google Cloud Service Accounts:
#   1. sa-root-router      : Tier 0 Root Orchestrator (0 BQ/GCS data permissions;
#                            holds roles/aiplatform.user and TokenCreator on
#                            the two sub-agent Service Accounts).
#   2. sa-analyst-readonly : Tier 1 Analyst Sub-Agent (Read-Only access:
#                            roles/bigquery.dataViewer, roles/storage.objectViewer,
#                            roles/bigquery.jobUser).
#   3. sa-admin-readwrite  : Tier 2 Admin Sub-Agent (Read/Write access:
#                            roles/bigquery.dataEditor, roles/storage.objectAdmin,
#                            roles/bigquery.jobUser).
# ==============================================================================
set -euo pipefail

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-eri-bq-work}"
LOCATION="${GOOGLE_CLOUD_LOCATION:-us-central1}"
DRY_RUN_MODE="${1:---dry-run}"
CALLER_ACCOUNT=$(gcloud config get-value account 2>/dev/null || echo "")

ROOT_SA_NAME="sa-root-router"
ANALYST_SA_NAME="sa-analyst-readonly"
ADMIN_SA_NAME="sa-admin-readwrite"

ROOT_SA="${ROOT_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
ANALYST_SA="${ANALYST_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
ADMIN_SA="${ADMIN_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

run_cmd() {
  echo "  \$ $*"
  if [[ "${DRY_RUN_MODE}" == "--live" ]]; then
    "$@"
  fi
}

echo "=============================================================================="
echo " Provisioning 3-Tier Agent Platform Service Accounts in Project: ${PROJECT_ID}"
echo " Mode: ${DRY_RUN_MODE} (pass '--live' to execute against Google Cloud IAM)"
echo " Caller: ${CALLER_ACCOUNT}"
echo "=============================================================================="

echo ""
echo "[Step 1/4] Creating Dedicated Service Accounts for Root & Sub-Agents..."
for SA_NAME in "${ROOT_SA_NAME}" "${ANALYST_SA_NAME}" "${ADMIN_SA_NAME}"; do
  if [[ "${DRY_RUN_MODE}" == "--live" ]] && gcloud iam service-accounts describe "${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "  Service Account '${SA_NAME}' already exists."
  else
    run_cmd gcloud iam service-accounts create "${SA_NAME}" \
      --project="${PROJECT_ID}" \
      --display-name="ADK ${SA_NAME}"
  fi
done

echo ""
echo "[Step 2/4] Granting Tier 0 (Root Router) Orchestration & Token Impersonation Rights..."
# Root Agent can invoke Vertex AI / Agent Runtime endpoints
run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ROOT_SA}" \
  --role="roles/aiplatform.user"

# Allow Root Agent and active developer account to mint short-lived tokens for Sub-Agents
for TARGET_SA in "${ROOT_SA}" "${ANALYST_SA}" "${ADMIN_SA}"; do
  run_cmd gcloud iam service-accounts add-iam-policy-binding "${TARGET_SA}" \
    --project="${PROJECT_ID}" \
    --member="serviceAccount:${ROOT_SA}" \
    --role="roles/iam.serviceAccountTokenCreator"
  
  if [[ -n "${CALLER_ACCOUNT}" ]]; then
    run_cmd gcloud iam service-accounts add-iam-policy-binding "${TARGET_SA}" \
      --project="${PROJECT_ID}" \
      --member="user:${CALLER_ACCOUNT}" \
      --role="roles/iam.serviceAccountTokenCreator"
  fi
done

echo ""
echo "[Step 3/4] Granting Tier 1 (Analyst Sub-Agent) Read-Only Permissions ONLY..."
run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ANALYST_SA}" \
  --role="roles/bigquery.dataViewer"

run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ANALYST_SA}" \
  --role="roles/bigquery.jobUser"

run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ANALYST_SA}" \
  --role="roles/storage.objectViewer"

echo ""
echo "[Step 4/4] Granting Tier 2 (Admin Sub-Agent) Read/Write Permissions..."
run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ADMIN_SA}" \
  --role="roles/bigquery.dataEditor"

run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ADMIN_SA}" \
  --role="roles/bigquery.jobUser"

run_cmd gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${ADMIN_SA}" \
  --role="roles/storage.objectAdmin"

echo ""
echo "✅ 3-Tier Service Account Provisioning Complete!"
echo "   • Tier 0 Root Agent    : ${ROOT_SA} (0 BQ/GCS Data Roles)"
echo "   • Tier 1 Analyst Agent : ${ANALYST_SA} (bigquery.dataViewer, storage.objectViewer, bigquery.jobUser)"
echo "   • Tier 2 Admin Agent   : ${ADMIN_SA} (bigquery.dataEditor, storage.objectAdmin, bigquery.jobUser)"
