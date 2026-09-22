# 🔐 Lesson 08.2: Zero-Pickle Model Serialization & Governance Model Cards (`skops`)

> **Theme:** Scikit-Learn — P1


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 08.2: Zero-Pickle Model Serialization & Governance Model Cards (`skops`)** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 08.2: Zero-Pickle Model Serialization & Governance Model Cards (`skops`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 08.2: Zero-Pickle Model Serialization & Governance Model Cards (`skops`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Executive Summary & Architectural Motivation

For over a decade, `pickle` and `joblib` were the default serialization mechanisms for Scikit-Learn models. In modern enterprise security (SLSA, SOC2, NIST AI RMF), **loading a `.pkl` or `.joblib` file from an external registry or untrusted bucket is classified as a Critical Remote Code Execution (RCE) vulnerability (CWE-502)**:

1. **Why `pickle` is a Virtual Machine**: The Python `pickle` protocol is not a passive data format like JSON or Parquet—it is a stack-based bytecode interpreter. Any object implementing `__reduce__()` can instruct the unpickler to call `os.system`, `subprocess.Popen`, or `eval` the instant `pickle.loads()` or `joblib.load()` is invoked—*before* a single line of your validation code runs.
2. **Zero-Pickle Persistence with `skops.io`**: Maintained by the Scikit-Learn / Hugging Face ecosystem, `skops.io` serializes pipelines into a transparent ZIP container of JSON schema definitions and raw `.npy` arrays. When loading, `skops.io.get_untrusted_types()` inspects every class path inside the archive **without instantiating anything**, requiring explicit allowlisting (`trusted=[...]`) before reconstruction.
3. **Automated Model Governance (`skops.card`)**: Regulatory frameworks require every production model artifact to be paired with an immutable **Model Card** documenting intended use, evaluation slices, quantitative metrics, and operational limitations.

---

## 2. Security Architecture: `pickle.__reduce__` vs `skops.io`

```mermaid
flowchart LR
    subgraph PICKLE["Legacy Pickle / Joblib (Unsafe CWE-502)"]
        P1["Untrusted .pkl Artifact"] --> P2["pickle.loads() Invokes<br/>__reduce__() Bytecode"]
        P2 --> P3["Arbitrary Shell / Network Execution<br/>BEFORE Model Returns!"]
    end

    subgraph SKOPS["Modern skops.io (Zero-Pickle Architecture)"]
        S1[".skops Archive<br/>(JSON Schema + .npy Weights)"] --> S2["get_untrusted_types()<br/>(Static JSON Inspection)"]
        S2 --> S3{"All Types in<br/>Allowlist?"}
        S3 -->|"Yes"| S4["Safe Reconstruction<br/>via skops.io.load()"]
        S3 -->|"No (Custom/Malicious Type)"| S5["SecurityError Raised!<br/>Zero Code Executed"]
    end
```

---

## 3. Production Scikit-Learn & `skops` Implementation Pattern

```python
from pathlib import Path
from skops import card, io
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# 1. Train production pipeline
pipe = Pipeline([
    ("scaler", StandardScaler()),
    ("clf", HistGradientBoostingClassifier(max_iter=100, random_state=42)),
])
pipe.fit(X_train, y_train)

# 2. Serialize securely using skops.io (never pickle/joblib)
artifact_path = Path("churn_pipeline.skops")
io.dump(pipe, artifact_path)

# 3. Audit untrusted types statically before loading
untrusted = io.get_untrusted_types(file=artifact_path)
assert len(untrusted) == 0, f"Blocked untrusted types: {untrusted}"
loaded_pipe = io.load(artifact_path, trusted=untrusted)

# 4. Generate an automated Governance Model Card
model_card = card.Card(
    pipe,
    metadata=card.metadata_from_config(Path(".")),
)
model_card.add(
    model_description="Enterprise Customer Churn Prediction Pipeline.",
    limitations="Calibrated on North America / EMEA B2B cohorts ($1k-$250k ARR).",
)
model_card.add_metrics(
    **{"ROC-AUC (Test)": 0.914, "Brier Score": 0.089, "Latency p99 (ms)": 1.8}
)
markdown_report = model_card.render()
```

---

## 4. Production Pitfalls & Engineering Checklist

> [!CAUTION]
> **Never Pass `trusted=get_untrusted_types(...)` Blindly**: Calling `io.load(path, trusted=io.get_untrusted_types(file=path))` defeats the security boundary! Instead, validate `untrusted_types` against an explicit, immutable organizational allowlist (`ALLOWED_TYPES = {"my_company.transformers.LogClipper"}`) and raise a `SecurityError` if any unexpected module appears.

* **Avoid Lambda Functions in `FunctionTransformer`**: Anonymous `lambda` functions cannot be inspected or safely reconstructed by `skops.io`. Always define named, top-level functions in an importable module or use native Scikit-Learn transformers.
* **Cryptographic Artifact Signing**: Pair `.skops` serialization with a SHA-256 digest (`hashlib.sha256`) stored in your Model Registry metadata to guarantee artifact integrity between CI/CD build and inference container startup.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1 (`ab0f0742-...`) & P5

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Zero-Pickle Persistence (`skops.io`) & Model Cards (`skops.card`)**: Python's `pickle` / `joblib` executes arbitrary code via `__reduce__` upon deserialization. `skops.io.get_untrusted_types()` inspects the zip/JSON schema before instantiating any object.
- **Hardware Portability & Array API Dispatch (`array_api_dispatch=True`)**: Enabling `SCIPY_ARRAY_API=1` and `sklearn.set_config(array_api_dispatch=True)` allows supported Scikit-Learn estimators (`PCA`, `Ridge`, `LinearDiscriminantAnalysis`, scorers) to execute directly on PyTorch/CuPy GPU tensors without host-device round-trips.

### Official User Guide Links
- [Model persistence (Security, skops, ONNX)](https://scikit-learn.org/stable/model_persistence.html)
- [Array API support (experimental GPU/Tensor dispatch)](https://scikit-learn.org/stable/modules/array_api.html)

### Primary API Reference Links
- [`sklearn.set_config`](https://scikit-learn.org/stable/modules/generated/sklearn.set_config.html)
- [`sklearn.config_context`](https://scikit-learn.org/stable/modules/generated/sklearn.config_context.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Array API support in scikit-learn](https://scikit-learn.org/stable/modules/array_api.html)
