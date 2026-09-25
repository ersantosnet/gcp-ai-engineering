#!/usr/bin/env bash
# ==============================================================================
# Live Data Provisioning for ADK Sub-Agent Permissions Demo
# Target GCP Project: eri-bq-work (Region: us-central1)
# ==============================================================================
set -euo pipefail

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-eri-bq-work}"
LOCATION="${GOOGLE_CLOUD_LOCATION:-us-central1}"
DATASET_ID="enterprise_tier_demo"
TABLE_ID="customer_accounts"
BUCKET_NAME="${PROJECT_ID}-enterprise-tier-demo"

echo "=============================================================================="
echo " Provisioning Protected Data Resources in Project: ${PROJECT_ID}"
echo " Region: ${LOCATION}"
echo "=============================================================================="

# 1. Create BigQuery Dataset if it does not exist
echo ""
echo "[Step 1/3] Creating BigQuery Dataset '${DATASET_ID}'..."
if bq show --project_id="${PROJECT_ID}" "${DATASET_ID}" >/dev/null 2>&1; then
  echo "  Dataset '${DATASET_ID}' already exists."
else
  echo "  Creating dataset '${DATASET_ID}'..."
  bq --location="${LOCATION}" mk \
    --project_id="${PROJECT_ID}" \
    --dataset \
    --description="Enterprise Customer Accounts & Tier Registry for ADK Permissions Demo" \
    "${DATASET_ID}"
fi

# 2. Create BigQuery Table and Seed Data
echo ""
echo "[Step 2/3] Creating and Seeding BigQuery Table '${DATASET_ID}.${TABLE_ID}'..."
bq query \
  --project_id="${PROJECT_ID}" \
  --location="${LOCATION}" \
  --use_legacy_sql=false \
  "
  CREATE TABLE IF NOT EXISTS \`${PROJECT_ID}.${DATASET_ID}.${TABLE_ID}\` (
    customer_id STRING OPTIONS(description='Unique Customer Account ID'),
    company_name STRING OPTIONS(description='Customer Organization Name'),
    department STRING OPTIONS(description='Business Segment (enterprise, healthcare, finance)'),
    subscription_tier STRING OPTIONS(description='SLA Entitlement Tier (SILVER, GOLD, PLATINUM)'),
    annual_contract_value_usd NUMERIC OPTIONS(description='Annual Contract Value in USD'),
    gcs_contract_uri STRING OPTIONS(description='Cloud Storage URI to contract PDF'),
    last_modified_by STRING OPTIONS(description='Service Account or identity that last modified the record'),
    updated_at TIMESTAMP OPTIONS(description='Timestamp of last committed change')
  );

  MERGE \`${PROJECT_ID}.${DATASET_ID}.${TABLE_ID}\` T
  USING (
    SELECT 'CUST-1001' AS customer_id, 'Apex Global Logistics' AS company_name, 'enterprise' AS department, 'SILVER' AS subscription_tier, NUMERIC '145000.00' AS annual_contract_value_usd, 'gs://${BUCKET_NAME}/contracts/CUST-1001.pdf' AS gcs_contract_uri, 'system-init' AS last_modified_by, CURRENT_TIMESTAMP() AS updated_at
    UNION ALL
    SELECT 'CUST-1002', 'Nova Biotech Laboratories', 'healthcare', 'GOLD', NUMERIC '420000.00', 'gs://${BUCKET_NAME}/contracts/CUST-1002.pdf', 'system-init', CURRENT_TIMESTAMP()
    UNION ALL
    SELECT 'CUST-1003', 'Stratos Cloud FinTech', 'finance', 'PLATINUM', NUMERIC '890000.00', 'gs://${BUCKET_NAME}/contracts/CUST-1003.pdf', 'system-init', CURRENT_TIMESTAMP()
  ) S
  ON T.customer_id = S.customer_id
  WHEN MATCHED THEN
    UPDATE SET
      company_name = S.company_name,
      department = S.department,
      subscription_tier = S.subscription_tier,
      annual_contract_value_usd = S.annual_contract_value_usd,
      gcs_contract_uri = S.gcs_contract_uri,
      last_modified_by = S.last_modified_by,
      updated_at = S.updated_at
  WHEN NOT MATCHED THEN
    INSERT ROW;
  "

# 3. Create Cloud Storage Bucket and Upload Contract Placeholders
echo ""
echo "[Step 3/3] Creating Cloud Storage Bucket 'gs://${BUCKET_NAME}' & Contracts..."
if gcloud storage buckets describe "gs://${BUCKET_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  echo "  Bucket 'gs://${BUCKET_NAME}' already exists."
else
  echo "  Creating bucket 'gs://${BUCKET_NAME}'..."
  gcloud storage buckets create "gs://${BUCKET_NAME}" \
    --project="${PROJECT_ID}" \
    --location="${LOCATION}" \
    --uniform-bucket-level-access
fi

TMP_DIR=$(mktemp -d)
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "Enterprise Master Services Agreement - Apex Global Logistics (CUST-1001) - Tier: SILVER" > "${TMP_DIR}/CUST-1001.pdf"
echo "Enterprise Master Services Agreement - Nova Biotech Laboratories (CUST-1002) - Tier: GOLD" > "${TMP_DIR}/CUST-1002.pdf"
echo "Enterprise Master Services Agreement - Stratos Cloud FinTech (CUST-1003) - Tier: PLATINUM" > "${TMP_DIR}/CUST-1003.pdf"

gcloud storage cp "${TMP_DIR}/CUST-1001.pdf" "gs://${BUCKET_NAME}/contracts/CUST-1001.pdf"
gcloud storage cp "${TMP_DIR}/CUST-1002.pdf" "gs://${BUCKET_NAME}/contracts/CUST-1002.pdf"
gcloud storage cp "${TMP_DIR}/CUST-1003.pdf" "gs://${BUCKET_NAME}/contracts/CUST-1003.pdf"

echo ""
echo "✅ Protected Data Resources Provisioned Successfully!"
echo "   • BigQuery Table : ${PROJECT_ID}.${DATASET_ID}.${TABLE_ID}"
echo "   • Storage Bucket : gs://${BUCKET_NAME}/contracts/"
