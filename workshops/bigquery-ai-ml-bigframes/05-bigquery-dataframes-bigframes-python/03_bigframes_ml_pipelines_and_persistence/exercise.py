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
    # TODO: Implement `reference_bigframes_workflow_code` (see solution.py for the reference implementation).
    raise NotImplementedError("TODO: Implement reference_bigframes_workflow_code in exercise.py")


if __name__ == "__main__":
    print(reference_bigframes_workflow_code().strip())
