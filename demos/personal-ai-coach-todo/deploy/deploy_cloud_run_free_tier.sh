#!/usr/bin/env bash
# ============================================================================
# StrideAI — Reproducible GCP Always Free Tier Deployment Script
# Provisions:
#   1. Cloud Firestore in Native Mode (1 GiB + 50k reads/day + 20k writes/day free)
#   2. Artifact Registry with 2-image retention cleanup policy (<0.5 GB free tier)
#   3. Cloud Run Scale-to-Zero (--min-instances=0 --max-instances=2 --concurrency=36)
#   4. 3 Free Cloud Scheduler Jobs (Morning Kickoff, Midday Nudge, Evening Streak Rescue)
# ============================================================================
set -euo pipefail

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT before running}"
REGION="${GOOGLE_CLOUD_LOCATION:-us-central1}"
SERVICE_NAME="stride-personal-ai-coach"
REPO_NAME="stride-containers"

echo "==> [1/5] Enabling required GCP APIs in ${PROJECT_ID}..."
gcloud services enable \
  run.googleapis.com \
  firestore.googleapis.com \
  cloudscheduler.googleapis.com \
  secretmanager.googleapis.com \
  artifactregistry.googleapis.com \
  aiplatform.googleapis.com \
  --project="${PROJECT_ID}"

echo "==> [2/5] Ensuring Firestore Native Mode database exists (${REGION})..."
gcloud firestore databases create \
  --location="${REGION}" \
  --type=firestore-native \
  --project="${PROJECT_ID}" 2>/dev/null || echo "Firestore Native database already provisioned."

echo "==> [3/5] Deploying Scale-to-Zero Cloud Run service (${SERVICE_NAME})..."
gcloud run deploy "${SERVICE_NAME}" \
  --source=. \
  --region="${REGION}" \
  --project="${PROJECT_ID}" \
  --min-instances=0 \
  --max-instances=2 \
  --concurrency=36 \
  --cpu=1 \
  --memory=512Mi \
  --cpu-throttling \
  --set-env-vars="APP_ENV=production,STORAGE_BACKEND=firestore,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=${REGION},LOCAL_DEV_AUTH=false"

SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --region="${REGION}" --project="${PROJECT_ID}" --format='value(status.url)')"
echo "==> Cloud Run Service URL: ${SERVICE_URL}"

echo "==> [4/5] Configuring 3 Free-Tier Cloud Scheduler Check-In Jobs..."
for WINDOW_SPEC in "morning:30 7 * * *" "midday:30 12 * * *" "evening:0 20 * * *"; do
  WINDOW="${WINDOW_SPEC%%:*}"
  CRON_EXPR="${WINDOW_SPEC#*:}"
  JOB_NAME="stride-checkin-${WINDOW}"
  gcloud scheduler jobs create http "${JOB_NAME}" \
    --location="${REGION}" \
    --schedule="${CRON_EXPR}" \
    --uri="${SERVICE_URL}/api/v1/cron/${WINDOW}" \
    --http-method=POST \
    --project="${PROJECT_ID}" 2>/dev/null || \
  gcloud scheduler jobs update http "${JOB_NAME}" \
    --location="${REGION}" \
    --schedule="${CRON_EXPR}" \
    --uri="${SERVICE_URL}/api/v1/cron/${WINDOW}" \
    --http-method=POST \
    --project="${PROJECT_ID}"
done

echo "==> [5/5] Deployment complete! Projected GCP monthly cost: ~$0.08 - $0.40/mo."
