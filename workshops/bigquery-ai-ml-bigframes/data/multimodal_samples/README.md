# Multi-Industry Multimodal Workshop Fixtures (`data/multimodal_samples/`)

This package provides a **pure-Python, deterministic fixture generator** (`generate_samples.py`) using only the Python standard library (`zlib`, `struct`, `wave`, `csv`, `json`, `math`, `random`). Generated binaries live under the gitignored `generated/` subdirectory locally and are uploaded to `gs://<bucket>/multimodal_samples/` during `infra/bootstrap_bigquery_ai.py`.

## Artifact Inventory by Modality & Industry

| Subdirectory | Generated Artifacts | Vertical & Workshop Modules |
| :--- | :--- | :--- |
| **`pdfs/`** | `insurance_claim_auto_001.pdf` (2 pages), `sec_10k_acme_q4.pdf` (3 pages with financial table), `telecom_tower_inspection_042.pdf` (2 pages) | Insurance (`02`), Capital Markets (`02`, `03`, `09`), Telecom (`06`) |
| **`images/`** | `retail_product_jacket.png`, `insurance_bumper_damage.png`, `earnings_revenue_chart.png`, `tower_antenna_inspection.png` | Retail (`01`), Insurance (`02`), Capital Markets (`03`), Telecom (`06`) |
| **`audio/`** | `claims_call_center_001.wav` (1-second 8 kHz 16-bit mono PCM WAV) | Insurance Call-Center Speech (`02`) |
| **`tabular/`** | `retail_multilingual_reviews.csv` (80 rows), `fintech_credit_applications.csv` (150 rows), `healthcare_readmissions.csv` (120 rows), `media_user_ratings.csv` (180 rows), `energy_iot_grid_telemetry.csv` (240 rows), `telecom_churn_events.csv` (120 rows), `logistics_shipments.csv` (100 rows), `banking_customer_narratives_pii.csv` (60 rows) | All 9 Industry Verticals (`01`–`09`) |

## Synthetic Data & Privacy Guarantee

All records are deterministically seeded (`random.Random(42)`) and contain **zero real PII**. Synthetic customer narratives in `banking_customer_narratives_pii.csv` and claim dossiers use strictly RFC 2606 `@example.com` email addresses and reserved North American `555-01xx` phone numbers to test Cloud DLP v2 de-identification before Regional Model Armor screening.

## CLI Usage

```bash
# Preview planned relative paths with zero disk writes
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/data/multimodal_samples/generate_samples.py --dry-run

# Generate all fixtures into a custom directory
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/data/multimodal_samples/generate_samples.py \
  --output-dir /tmp/bq_ai_samples
```
