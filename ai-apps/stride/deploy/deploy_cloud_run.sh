#!/usr/bin/env bash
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

# ============================================================================
# Stride — Reproducible Personal-GCP Cloud Run, Firestore & Scheduler Deploy
# Provisions:
#   1. Required Google Cloud APIs (Cloud Run, Cloud Build, Artifact Registry,
#      Cloud Firestore, Secret Manager, Cloud Scheduler, IAM)
#   2. Dedicated least-privilege runtime & scheduler service accounts
#   3. Cloud Firestore (default) database in Native Mode
#   4. Secret Manager bindings matching stride/config.py AppConfig env names
#   5. Scale-to-zero Cloud Run service (--min-instances=0 --max-instances=2)
#   6. 3 OIDC-authenticated Cloud Scheduler HTTP POST jobs (/api/cron/{window})
# ============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Required configuration (fail fast with safe non-corporate examples)
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT to your personal GCP project ID (e.g., my-personal-gcp-project)}"
GOOGLE_OAUTH_CLIENT_ID="${GOOGLE_OAUTH_CLIENT_ID:?Set GOOGLE_OAUTH_CLIENT_ID (e.g., 1234567890-abc.apps.googleusercontent.com)}"
BOOTSTRAP_ADMIN_EMAILS="${BOOTSTRAP_ADMIN_EMAILS:?Set BOOTSTRAP_ADMIN_EMAILS (comma-separated emails, e.g., ana@example.com,eri@example.com)}"

# Optional runtime, regional, and naming configuration
REGION="${GOOGLE_CLOUD_LOCATION:-us-central1}"
SCHEDULER_LOCATION="${SCHEDULER_LOCATION:-${REGION}}"
SCHEDULER_TIME_ZONE="${SCHEDULER_TIME_ZONE:-America/Los_Angeles}"
SERVICE_NAME="${SERVICE_NAME:-stride}"
FIRESTORE_DATABASE="(default)"
FIRESTORE_COLLECTION_PREFIX="${FIRESTORE_COLLECTION_PREFIX:-stride_prod}"

# Dedicated least-privilege IAM service accounts
RUNTIME_SA_NAME="${RUNTIME_SA_NAME:-stride-runtime}"
RUNTIME_SA_EMAIL="${RUNTIME_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
SCHEDULER_SA_NAME="${SCHEDULER_SA_NAME:-stride-scheduler}"
SCHEDULER_SA_EMAIL="${SCHEDULER_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

# Secret Manager secret IDs bound to AppConfig environment variables
SESSION_SECRET_NAME="${SESSION_SECRET_NAME:-stride-session-secret}"
CSRF_SECRET_NAME="${CSRF_SECRET_NAME:-stride-csrf-secret}"
OAUTH_CLIENT_SECRET_NAME="${OAUTH_CLIENT_SECRET_NAME:-stride-google-oauth-client-secret}"
VAPID_PRIVATE_KEY_SECRET_NAME="${VAPID_PRIVATE_KEY_SECRET_NAME:-stride-vapid-private-key}"
SMTP_PASSWORD_SECRET_NAME="${SMTP_PASSWORD_SECRET_NAME:-stride-smtp-password}"

# Optional Web Push (VAPID) and SMTP reminder settings
ENABLE_WEB_PUSH="${ENABLE_WEB_PUSH:-false}"
VAPID_SUBJECT="${VAPID_SUBJECT:-mailto:admin@example.com}"
VAPID_PUBLIC_KEY="${VAPID_PUBLIC_KEY:-}"
ENABLE_SMTP_EMAIL="${ENABLE_SMTP_EMAIL:-false}"
SMTP_HOST="${SMTP_HOST:-}"
SMTP_PORT="${SMTP_PORT:-587}"
SMTP_USERNAME="${SMTP_USERNAME:-}"
SMTP_FROM_EMAIL="${SMTP_FROM_EMAIL:-stride@example.com}"
SMTP_USE_TLS="${SMTP_USE_TLS:-true}"

# Daily & Sunday digest reminder cron schedules (evaluated against SCHEDULER_TIME_ZONE;
# per-user local quiet hours and Sunday weekly accountability digests are enforced in Stride)
CRON_SCHEDULE_MORNING="${CRON_SCHEDULE_MORNING:-0 8 * * *}"
CRON_SCHEDULE_MIDDAY="${CRON_SCHEDULE_MIDDAY:-30 12 * * *}"
CRON_SCHEDULE_EVENING="${CRON_SCHEDULE_EVENING:-0 20 * * *}"

# Diagnostic thresholds & optional single-shot Vertex AI plan drafter (off by default)
DIAG_ADHERENCE_CUTOFF_PCT="${DIAG_ADHERENCE_CUTOFF_PCT:-70}"
DIAG_ON_PACE_TOLERANCE_PCT="${DIAG_ON_PACE_TOLERANCE_PCT:--10}"
ENABLE_AI_PLANNER="${ENABLE_AI_PLANNER:-false}"
STRIDE_PLAN_MODEL="${STRIDE_PLAN_MODEL:-gemini-3.8-flash}"
GOOGLE_GENAI_USE_VERTEXAI="${GOOGLE_GENAI_USE_VERTEXAI:-true}"
AI_PLANNER_MAX_REQUESTS_PER_DAY="${AI_PLANNER_MAX_REQUESTS_PER_DAY:-10}"
AI_PLANNER_TIMEOUT_SECONDS="${AI_PLANNER_TIMEOUT_SECONDS:-15}"
MODEL_ARMOR_TEMPLATE="${MODEL_ARMOR_TEMPLATE:-}"

for _val in \
  "${PROJECT_ID}" \
  "${REGION}" \
  "${SCHEDULER_LOCATION}" \
  "${SCHEDULER_TIME_ZONE}" \
  "${SERVICE_NAME}" \
  "${FIRESTORE_COLLECTION_PREFIX}" \
  "${GOOGLE_OAUTH_CLIENT_ID}" \
  "${BOOTSTRAP_ADMIN_EMAILS}" \
  "${RUNTIME_SA_EMAIL}" \
  "${SCHEDULER_SA_EMAIL}" \
  "${PUBLIC_BASE_URL:-}" \
  "${CRON_OIDC_AUDIENCE:-}" \
  "${GOOGLE_OAUTH_REDIRECT_URI:-}" \
  "${ENABLE_WEB_PUSH}" \
  "${VAPID_SUBJECT}" \
  "${VAPID_PUBLIC_KEY}" \
  "${ENABLE_SMTP_EMAIL}" \
  "${SMTP_HOST}" \
  "${SMTP_PORT}" \
  "${SMTP_USERNAME}" \
  "${SMTP_FROM_EMAIL}" \
  "${SMTP_USE_TLS}" \
  "${DIAG_ADHERENCE_CUTOFF_PCT}" \
  "${DIAG_ON_PACE_TOLERANCE_PCT}" \
  "${ENABLE_AI_PLANNER}" \
  "${STRIDE_PLAN_MODEL}" \
  "${GOOGLE_GENAI_USE_VERTEXAI}" \
  "${AI_PLANNER_MAX_REQUESTS_PER_DAY}" \
  "${AI_PLANNER_TIMEOUT_SECONDS}" \
  "${MODEL_ARMOR_TEMPLATE}"; do
  if [[ "${_val}" == *"|"* ]]; then
    echo "ERROR: Environment variable values must not contain the '|' delimiter." >&2
    exit 1
  fi
done

for _sec in \
  "${SESSION_SECRET_NAME}" \
  "${CSRF_SECRET_NAME}" \
  "${OAUTH_CLIENT_SECRET_NAME}" \
  "${VAPID_PRIVATE_KEY_SECRET_NAME}" \
  "${SMTP_PASSWORD_SECRET_NAME}"; do
  if [[ "${_sec}" == *"|"* || "${_sec}" == *","* || "${_sec}" == *":"* ]]; then
    echo "ERROR: Secret Manager secret IDs must not contain '|', ',', or ':' delimiters." >&2
    exit 1
  fi
done

generate_random_hex_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
  else
    python3 -c "import secrets; print(secrets.token_hex(32))"
  fi
}

ensure_service_account() {
  local sa_name="$1"
  local sa_email="$2"
  local display_name="$3"
  if ! gcloud iam service-accounts describe "${sa_email}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    gcloud iam service-accounts create "${sa_name}" \
      --display-name="${display_name}" \
      --project="${PROJECT_ID}"
  fi
}

ensure_generated_secret() {
  local secret_name="$1"
  if ! gcloud secrets describe "${secret_name}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    generate_random_hex_secret | tr -d "\n" | gcloud secrets create "${secret_name}" \
      --replication-policy="automatic" \
      --data-file=- \
      --project="${PROJECT_ID}"
  else
    local enabled_ver
    enabled_ver="$(gcloud secrets versions list "${secret_name}" --project="${PROJECT_ID}" --filter="state=ENABLED" --limit=1 --format="value(name)")"
    if [[ -z "${enabled_ver}" ]]; then
      generate_random_hex_secret | tr -d "\n" | gcloud secrets versions add "${secret_name}" \
        --data-file=- \
        --project="${PROJECT_ID}"
    fi
  fi
}

ensure_external_secret() {
  local secret_name="$1"
  local env_var_name="$2"
  local env_value="${3:-}"
  if ! gcloud secrets describe "${secret_name}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    if [[ -n "${env_value}" ]]; then
      printf "%s" "${env_value}" | gcloud secrets create "${secret_name}" \
        --replication-policy="automatic" \
        --data-file=- \
        --project="${PROJECT_ID}"
    else
      echo "ERROR: Secret Manager secret '${secret_name}' does not exist in project '${PROJECT_ID}'." >&2
      echo "Create it first (or pass ${env_var_name} in the environment on initial run):" >&2
      echo "  printf '%s' '<secret-value>' | gcloud secrets create ${secret_name} --replication-policy=automatic --data-file=- --project=${PROJECT_ID}" >&2
      exit 1
    fi
  else
    local enabled_ver
    enabled_ver="$(gcloud secrets versions list "${secret_name}" --project="${PROJECT_ID}" --filter="state=ENABLED" --limit=1 --format="value(name)")"
    if [[ -z "${enabled_ver}" ]]; then
      if [[ -n "${env_value}" ]]; then
        printf "%s" "${env_value}" | gcloud secrets versions add "${secret_name}" \
          --data-file=- \
          --project="${PROJECT_ID}"
      else
        echo "ERROR: Secret Manager secret '${secret_name}' has no ENABLED version." >&2
        exit 1
      fi
    fi
  fi
}

grant_secret_accessor() {
  local secret_name="$1"
  gcloud secrets add-iam-policy-binding "${secret_name}" \
    --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
    --role="roles/secretmanager.secretAccessor" \
    --project="${PROJECT_ID}" \
    --quiet >/dev/null
}

echo "==> [1/7] Enabling required GCP APIs in ${PROJECT_ID}..."
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  firestore.googleapis.com \
  secretmanager.googleapis.com \
  cloudscheduler.googleapis.com \
  iam.googleapis.com \
  --project="${PROJECT_ID}"

if [[ "${ENABLE_AI_PLANNER}" == "true" ]]; then
  gcloud services enable aiplatform.googleapis.com --project="${PROJECT_ID}"
fi

echo "==> [2/7] Provisioning least-privilege runtime and scheduler service accounts..."
ensure_service_account "${RUNTIME_SA_NAME}" "${RUNTIME_SA_EMAIL}" "Stride Cloud Run Runtime SA"
ensure_service_account "${SCHEDULER_SA_NAME}" "${SCHEDULER_SA_EMAIL}" "Stride Cloud Scheduler OIDC Invoker SA"

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
  --role="roles/datastore.user" \
  --condition=None \
  --quiet >/dev/null

if [[ "${ENABLE_AI_PLANNER}" == "true" ]]; then
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
    --role="roles/aiplatform.user" \
    --condition=None \
    --quiet >/dev/null
  if [[ -n "${MODEL_ARMOR_TEMPLATE}" ]]; then
    gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
      --member="serviceAccount:${RUNTIME_SA_EMAIL}" \
      --role="roles/modelarmor.user" \
      --condition=None \
      --quiet >/dev/null
  fi
fi

echo "==> [3/7] Ensuring Cloud Firestore Native Mode database (${FIRESTORE_DATABASE}) exists in ${REGION}..."
if gcloud firestore databases describe --database="${FIRESTORE_DATABASE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  DB_TYPE="$(gcloud firestore databases describe --database="${FIRESTORE_DATABASE}" --project="${PROJECT_ID}" --format="value(type)")"
  if [[ "${DB_TYPE}" != "FIRESTORE_NATIVE" ]]; then
    echo "ERROR: Firestore database '${FIRESTORE_DATABASE}' is '${DB_TYPE}', expected 'FIRESTORE_NATIVE'." >&2
    exit 1
  fi
  echo "    Firestore Native database '${FIRESTORE_DATABASE}' already provisioned."
else
  gcloud firestore databases create \
    --database="${FIRESTORE_DATABASE}" \
    --location="${REGION}" \
    --type=firestore-native \
    --project="${PROJECT_ID}"
fi

echo "==> [4/7] Configuring Secret Manager secrets and resource-scoped IAM bindings..."
ensure_generated_secret "${SESSION_SECRET_NAME}"
ensure_generated_secret "${CSRF_SECRET_NAME}"
ensure_external_secret "${OAUTH_CLIENT_SECRET_NAME}" "GOOGLE_OAUTH_CLIENT_SECRET" "${GOOGLE_OAUTH_CLIENT_SECRET:-}"

grant_secret_accessor "${SESSION_SECRET_NAME}"
grant_secret_accessor "${CSRF_SECRET_NAME}"
grant_secret_accessor "${OAUTH_CLIENT_SECRET_NAME}"

SECRET_BINDINGS="SESSION_SECRET_KEY=${SESSION_SECRET_NAME}:latest,CSRF_SECRET_KEY=${CSRF_SECRET_NAME}:latest,GOOGLE_OAUTH_CLIENT_SECRET=${OAUTH_CLIENT_SECRET_NAME}:latest"

if [[ "${ENABLE_WEB_PUSH}" == "true" ]] || gcloud secrets describe "${VAPID_PRIVATE_KEY_SECRET_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  ensure_external_secret "${VAPID_PRIVATE_KEY_SECRET_NAME}" "VAPID_PRIVATE_KEY" "${VAPID_PRIVATE_KEY:-}"
  grant_secret_accessor "${VAPID_PRIVATE_KEY_SECRET_NAME}"
  SECRET_BINDINGS="${SECRET_BINDINGS},VAPID_PRIVATE_KEY=${VAPID_PRIVATE_KEY_SECRET_NAME}:latest"
fi

if [[ "${ENABLE_SMTP_EMAIL}" == "true" ]] || gcloud secrets describe "${SMTP_PASSWORD_SECRET_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  ensure_external_secret "${SMTP_PASSWORD_SECRET_NAME}" "SMTP_PASSWORD" "${SMTP_PASSWORD:-}"
  grant_secret_accessor "${SMTP_PASSWORD_SECRET_NAME}"
  SECRET_BINDINGS="${SECRET_BINDINGS},SMTP_PASSWORD=${SMTP_PASSWORD_SECRET_NAME}:latest"
fi

EXISTING_SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --region="${REGION}" --project="${PROJECT_ID}" --format="value(status.url)" 2>/dev/null || true)"
if [[ "${EXISTING_SERVICE_URL}" == *"|"* ]]; then
  echo "ERROR: Cloud Run EXISTING_SERVICE_URL must not contain the '|' delimiter." >&2
  exit 1
fi
INITIAL_PUBLIC_URL="${PUBLIC_BASE_URL:-${EXISTING_SERVICE_URL}}"
INITIAL_OIDC_AUDIENCE="${CRON_OIDC_AUDIENCE:-${EXISTING_SERVICE_URL:-https://${SERVICE_NAME}.example.run.app}}"
INITIAL_OAUTH_REDIRECT_URI="${GOOGLE_OAUTH_REDIRECT_URI:-${INITIAL_PUBLIC_URL:+${INITIAL_PUBLIC_URL%/}/api/auth/google/callback}}"

ENV_VARS_SPEC="^|^APP_ENV=production|STORAGE_BACKEND=firestore|LOCAL_DEV_AUTH=false|GOOGLE_CLOUD_PROJECT=${PROJECT_ID}|GOOGLE_CLOUD_LOCATION=${REGION}|FIRESTORE_COLLECTION_PREFIX=${FIRESTORE_COLLECTION_PREFIX}|GOOGLE_OAUTH_CLIENT_ID=${GOOGLE_OAUTH_CLIENT_ID}|BOOTSTRAP_ADMIN_EMAILS=${BOOTSTRAP_ADMIN_EMAILS}|CRON_SERVICE_ACCOUNT_EMAIL=${SCHEDULER_SA_EMAIL}|CRON_OIDC_AUDIENCE=${INITIAL_OIDC_AUDIENCE}|ENABLE_WEB_PUSH=${ENABLE_WEB_PUSH}|VAPID_SUBJECT=${VAPID_SUBJECT}|VAPID_PUBLIC_KEY=${VAPID_PUBLIC_KEY}|ENABLE_SMTP_EMAIL=${ENABLE_SMTP_EMAIL}|SMTP_HOST=${SMTP_HOST}|SMTP_PORT=${SMTP_PORT}|SMTP_USERNAME=${SMTP_USERNAME}|SMTP_FROM_EMAIL=${SMTP_FROM_EMAIL}|SMTP_USE_TLS=${SMTP_USE_TLS}|DIAG_ADHERENCE_CUTOFF_PCT=${DIAG_ADHERENCE_CUTOFF_PCT}|DIAG_ON_PACE_TOLERANCE_PCT=${DIAG_ON_PACE_TOLERANCE_PCT}|ENABLE_AI_PLANNER=${ENABLE_AI_PLANNER}|STRIDE_PLAN_MODEL=${STRIDE_PLAN_MODEL}|GOOGLE_GENAI_USE_VERTEXAI=${GOOGLE_GENAI_USE_VERTEXAI}|AI_PLANNER_MAX_REQUESTS_PER_DAY=${AI_PLANNER_MAX_REQUESTS_PER_DAY}|AI_PLANNER_TIMEOUT_SECONDS=${AI_PLANNER_TIMEOUT_SECONDS}"
if [[ -n "${MODEL_ARMOR_TEMPLATE}" ]]; then
  ENV_VARS_SPEC="${ENV_VARS_SPEC}|MODEL_ARMOR_TEMPLATE=${MODEL_ARMOR_TEMPLATE}"
fi
if [[ -n "${INITIAL_PUBLIC_URL}" ]]; then
  ENV_VARS_SPEC="${ENV_VARS_SPEC}|PUBLIC_BASE_URL=${INITIAL_PUBLIC_URL}"
fi
if [[ -n "${INITIAL_OAUTH_REDIRECT_URI}" ]]; then
  ENV_VARS_SPEC="${ENV_VARS_SPEC}|GOOGLE_OAUTH_REDIRECT_URI=${INITIAL_OAUTH_REDIRECT_URI}"
fi

echo "==> [5/7] Deploying scale-to-zero Cloud Run service (${SERVICE_NAME})..."
gcloud run deploy "${SERVICE_NAME}" \
  --source="${APP_DIR}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --service-account="${RUNTIME_SA_EMAIL}" \
  --allow-unauthenticated \
  --min-instances=0 \
  --max-instances=2 \
  --concurrency=36 \
  --cpu=1 \
  --memory=512Mi \
  --cpu-throttling \
  --port=8080 \
  --set-env-vars="${ENV_VARS_SPEC}" \
  --set-secrets="${SECRET_BINDINGS}"

SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --region="${REGION}" --project="${PROJECT_ID}" --format="value(status.url)")"
if [[ -z "${SERVICE_URL}" ]]; then
  echo "ERROR: Could not resolve Cloud Run service URL for '${SERVICE_NAME}'." >&2
  exit 1
fi
if [[ "${SERVICE_URL}" == *"|"* ]]; then
  echo "ERROR: Cloud Run SERVICE_URL must not contain the '|' delimiter." >&2
  exit 1
fi
SERVICE_URL="${SERVICE_URL%/}"

echo "==> [6/7] Binding canonical OAuth redirect URI, OIDC audience, and Scheduler invoker IAM..."
RESOLVED_PUBLIC_URL="${PUBLIC_BASE_URL:-${SERVICE_URL}}"
RESOLVED_PUBLIC_URL="${RESOLVED_PUBLIC_URL%/}"
RESOLVED_OIDC_AUDIENCE="${CRON_OIDC_AUDIENCE:-${SERVICE_URL}}"
RESOLVED_OAUTH_REDIRECT_URI="${GOOGLE_OAUTH_REDIRECT_URI:-${RESOLVED_PUBLIC_URL}/api/auth/google/callback}"

if [[ "${INITIAL_PUBLIC_URL}" != "${RESOLVED_PUBLIC_URL}" || "${INITIAL_OIDC_AUDIENCE}" != "${RESOLVED_OIDC_AUDIENCE}" || "${INITIAL_OAUTH_REDIRECT_URI}" != "${RESOLVED_OAUTH_REDIRECT_URI}" ]]; then
  gcloud run services update "${SERVICE_NAME}" \
    --region="${REGION}" \
    --project="${PROJECT_ID}" \
    --update-env-vars="^|^PUBLIC_BASE_URL=${RESOLVED_PUBLIC_URL}|CRON_OIDC_AUDIENCE=${RESOLVED_OIDC_AUDIENCE}|GOOGLE_OAUTH_REDIRECT_URI=${RESOLVED_OAUTH_REDIRECT_URI}|CRON_SERVICE_ACCOUNT_EMAIL=${SCHEDULER_SA_EMAIL}"
fi

gcloud run services add-iam-policy-binding "${SERVICE_NAME}" \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --member="serviceAccount:${SCHEDULER_SA_EMAIL}" \
  --role="roles/run.invoker" \
  --quiet >/dev/null

gcloud beta services identity create \
  --service=cloudscheduler.googleapis.com \
  --project="${PROJECT_ID}" \
  --quiet >/dev/null 2>&1 || true

SCHEDULER_P4SA_BOUND="false"
PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)" 2>/dev/null || true)"
bind_scheduler_token_creator() {
  if [[ "${SCHEDULER_P4SA_BOUND}" == "true" || -z "${PROJECT_NUMBER}" ]]; then
    return 0
  fi
  if gcloud iam service-accounts add-iam-policy-binding "${SCHEDULER_SA_EMAIL}" \
    --member="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-cloudscheduler.iam.gserviceaccount.com" \
    --role="roles/iam.serviceAccountTokenCreator" \
    --project="${PROJECT_ID}" \
    --quiet >/dev/null 2>&1; then
    SCHEDULER_P4SA_BOUND="true"
  fi
  return 0
}

bind_scheduler_token_creator

echo "==> [7/7] Configuring 3 OIDC-authenticated Cloud Scheduler HTTP POST jobs..."
upsert_cron_job() {
  local window="$1"
  local route_path="$2"
  local schedule_expr="$3"
  local job_name="${SERVICE_NAME}-cron-${window}"
  local target_uri="${SERVICE_URL}${route_path}"

  if gcloud scheduler jobs describe "${job_name}" --location="${SCHEDULER_LOCATION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    gcloud scheduler jobs update http "${job_name}" \
      --location="${SCHEDULER_LOCATION}" \
      --schedule="${schedule_expr}" \
      --time-zone="${SCHEDULER_TIME_ZONE}" \
      --uri="${target_uri}" \
      --http-method=POST \
      --update-headers="Content-Type=application/json" \
      --message-body="{}" \
      --oidc-service-account-email="${SCHEDULER_SA_EMAIL}" \
      --oidc-token-audience="${RESOLVED_OIDC_AUDIENCE}" \
      --project="${PROJECT_ID}"
  else
    gcloud scheduler jobs create http "${job_name}" \
      --location="${SCHEDULER_LOCATION}" \
      --schedule="${schedule_expr}" \
      --time-zone="${SCHEDULER_TIME_ZONE}" \
      --uri="${target_uri}" \
      --http-method=POST \
      --headers="Content-Type=application/json" \
      --message-body="{}" \
      --oidc-service-account-email="${SCHEDULER_SA_EMAIL}" \
      --oidc-token-audience="${RESOLVED_OIDC_AUDIENCE}" \
      --project="${PROJECT_ID}"
  fi
}

upsert_cron_job "morning" "/api/cron/morning" "${CRON_SCHEDULE_MORNING}"
upsert_cron_job "midday"  "/api/cron/midday"  "${CRON_SCHEDULE_MIDDAY}"
upsert_cron_job "evening" "/api/cron/evening" "${CRON_SCHEDULE_EVENING}"

# Re-run P4SA token-creator binding in case the Cloud Scheduler service agent
# materialized lazily during first job creation on a brand-new GCP project.
bind_scheduler_token_creator

echo ""
echo "==> Stride deployment complete!"
echo "    Service URL:             ${SERVICE_URL}"
echo "    OAuth Redirect URI:      ${RESOLVED_OAUTH_REDIRECT_URI}"
echo "    Cron OIDC Audience:      ${RESOLVED_OIDC_AUDIENCE}"
echo "    Scheduler OIDC Identity: ${SCHEDULER_SA_EMAIL}"
echo "    IMPORTANT: Add ${RESOLVED_OAUTH_REDIRECT_URI} to your Google OAuth 2.0 Web Client Authorized redirect URIs."
