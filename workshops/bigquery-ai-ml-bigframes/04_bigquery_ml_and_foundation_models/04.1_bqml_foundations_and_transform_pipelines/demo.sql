-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 04.1 (Demo): BQML Foundations, ML.DESCRIBE_DATA & TRANSFORM Pipelines
-- Vertical: FinTech Credit Underwriting (`fintech_credit_applications`)
-- Namespace: `demo_` model/table prefixes (distinct from `solution_`)
-- ============================================================================

-- 1. Pre-Training Data Profiling with ML.DESCRIBE_DATA (Quantiles & Top-K Categories)
SELECT *
FROM ML.DESCRIBE_DATA(
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      loan_amount_usd,
      delinquencies_2y,
      employment_years,
      loan_purpose,
      region,
      default_flag
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
  ),
  STRUCT(4 AS num_quantiles, 5 AS top_k)
);

-- 2. Multicollinearity Sanity Check & Standalone Vector Norm / Normalization Preview
--    Note: `ML.LP_NORM` and `ML.NORMALIZER` are standalone SQL preprocessing functions
--    used in SELECT queries (BigQuery ML does not support them inside TRANSFORM(...)).
SELECT
  ROUND(CORR(annual_income_usd, loan_amount_usd), 4) AS corr_income_loan,
  ROUND(CORR(debt_to_income, credit_score), 4) AS corr_dti_score,
  ROUND(
    AVG(ML.LP_NORM([debt_to_income, loan_amount_usd / 100000.0], 2.0)),
    4
  ) AS avg_risk_vector_l2_norm,
  ROUND(
    AVG(ML.NORMALIZER([debt_to_income, loan_amount_usd / 100000.0], 2.0)[OFFSET(0)]),
    4
  ) AS avg_normalized_dti_component
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 3. Standalone Reusable Feature Pipeline (`TRANSFORM_ONLY`) Covering Scalers, Encoders,
--    Bucketizers, Interactions, and Text N-Grams/BOW/TF-IDF
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_feature_pipeline`
TRANSFORM(
  ML.IMPUTER(annual_income_usd, 'median') OVER () AS income_imputed,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS income_robust,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.MIN_MAX_SCALER(employment_years) OVER () AS tenure_minmax,
  ML.MAX_ABS_SCALER(loan_amount_usd) OVER () AS loan_maxabs,
  ML.BUCKETIZE(credit_score, [620, 680, 740]) AS score_band,
  ML.QUANTILE_BUCKETIZE(annual_income_usd, 4) OVER () AS income_quartile,
  ML.HASH_BUCKETIZE(region, 4) AS region_hash,
  ML.ONE_HOT_ENCODER(loan_purpose, 'none', 10, 0) OVER () AS purpose_ohe,
  ML.MULTI_HOT_ENCODER([region, loan_purpose], 12, 0) OVER () AS region_purpose_mhe,
  ML.LABEL_ENCODER(region, 10, 0) OVER () AS region_idx,
  ML.FEATURE_CROSS(STRUCT(region, loan_purpose)) AS region_x_purpose,
  ML.POLYNOMIAL_EXPAND(
    STRUCT(debt_to_income, CAST(credit_score AS FLOAT64) AS credit_score_f),
    2
  ) AS dti_score_poly,
  ML.BAG_OF_WORDS(ML.NGRAMS(SPLIT(loan_purpose, '_'), [1, 2])) OVER () AS purpose_bow,
  ML.TF_IDF(ML.NGRAMS(SPLIT(loan_purpose, '_'), [1, 2])) OVER () AS purpose_tfidf
)
OPTIONS (
  model_type = 'TRANSFORM_ONLY'
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  loan_amount_usd,
  employment_years,
  loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 4. Replay Frozen Training-Fold Transform Graph on Holdout Applicants
SELECT *
FROM ML.TRANSFORM(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_feature_pipeline`,
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      loan_amount_usd,
      employment_years,
      loan_purpose,
      region
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
    LIMIT 5
  )
);

-- 5. Train Calibrated Logistic Regression Scorecard with Inline TRANSFORM & Statistical P-Values
-- Note: `calculate_p_values = TRUE` requires `category_encoding_method = 'DUMMY_ENCODING'` and `l1_reg = 0`.
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_logistic_glm`
TRANSFORM(
  ML.STANDARD_SCALER(debt_to_income) OVER () AS dti_zscore,
  ML.STANDARD_SCALER(CAST(credit_score AS FLOAT64)) OVER () AS score_zscore,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS income_robust,
  ML.MIN_MAX_SCALER(CAST(delinquencies_2y AS FLOAT64)) OVER () AS delinq_minmax,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  data_split_method = 'NO_SPLIT',
  category_encoding_method = 'DUMMY_ENCODING',
  calculate_p_values = TRUE,
  l1_reg = 0,
  l2_reg = 0,
  max_iterations = 20
) AS
SELECT
  debt_to_income,
  credit_score,
  annual_income_usd,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96;

-- 6. Audit Coefficient Standard Errors & Wald P-Values via ML.ADVANCED_WEIGHTS
SELECT
  processed_input,
  weight,
  standard_error,
  p_value
FROM ML.ADVANCED_WEIGHTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_logistic_glm`)
ORDER BY p_value ASC NULLS LAST
LIMIT 15;

-- 7. Evaluate on Chronological Holdout Split (seq > 96) & Score Sample Applicants
SELECT *
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_logistic_glm`,
  (
    SELECT
      debt_to_income,
      credit_score,
      annual_income_usd,
      delinquencies_2y,
      loan_purpose,
      region,
      default_flag
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
  )
);

SELECT
  application_id,
  debt_to_income,
  credit_score,
  default_flag,
  predicted_default_flag,
  ROUND(
    (SELECT p.prob FROM UNNEST(predicted_default_flag_probs) AS p WHERE p.label = 1),
    4
  ) AS p_default
FROM ML.PREDICT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_logistic_glm`,
  (
    SELECT *
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
    LIMIT 10
  )
)
ORDER BY p_default DESC;
