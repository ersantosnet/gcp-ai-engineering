-- ============================================================================
-- Exercise 05.3: PCA & LogisticRegression in bigframes.ml (`solution.py`)
-- ============================================================================
-- Python BigFrames Reference Solution:
--
-- import bigframes.pandas as bpd
-- from bigframes.ml.decomposition import PCA
-- from bigframes.ml.linear_model import LogisticRegression
--
-- bpd.options.bigquery.ordering_mode = "partial"
-- df = bpd.read_gbq("bq_ai_workshop.v_ecommerce_products").dropna(subset=["retail_price", "cost"])
--
-- # 1. Fit PCA (Remember: NO random_state, and use .predict() instead of .transform()!)
-- pca = PCA(n_components=2)
-- pca.fit(df[["retail_price", "cost"]])
-- projected_df = pca.predict(df[["retail_price", "cost"]])
-- print(projected_df.peek(5))
--
-- # 2. Persist model to BigQuery
-- pca.to_gbq("bq_ai_workshop.bf_pca_model", replace=True)

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
