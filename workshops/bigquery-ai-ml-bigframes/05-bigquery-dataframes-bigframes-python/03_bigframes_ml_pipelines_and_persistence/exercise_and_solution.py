#!/usr/bin/env python3
"""Hands-On BigFrames Exercise & Reference Solution for Sub-Module 05.3: bigframes.ml Pipelines (Linear, KMeans, PCA, ARIMAPlus) & Model Persistence."""

# ============================================================================
# BIGFRAMESBEST PRACTICES CHECKLIST (`bigquery-bigframes` Skill):
# 1. Always enable `bpd.options.bigquery.ordering_mode = "partial"`
# 2. Never call `.to_pandas()` on full tables; use `.peek(5)` or aggregate first
# 3. Do NOT pass `random_state` to `bigframes.ml` estimators
# 4. Remember `PCA.predict()` is used instead of `PCA.transform()`
# ============================================================================

def reference_bigframes_workflow_code() -> str:
    return """
import bigframes.pandas as bpd
import bigframes.bigquery as bbq
from bigframes.ml.decomposition import PCA
from bigframes.ml.cluster import KMeans

bpd.options.bigquery.ordering_mode = "partial"
bpd.options.display.repr_mode = "deferred"

df = bpd.read_gbq("bq_ai_workshop.v_ecommerce_products").dropna(subset=["retail_price", "cost"])
kmeans = KMeans(n_clusters=4)
kmeans.fit(df[["retail_price", "cost"]])
predictions_df = kmeans.predict(df[["retail_price", "cost"]])
print(predictions_df.peek(5))
"""

if __name__ == "__main__":
    print(reference_bigframes_workflow_code().strip())
