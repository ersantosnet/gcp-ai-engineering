# Reference Manual: `gcp-ai-engineering` Notebook Boilerplate & Quality Gates

This reference accompanies [`SKILL.md`](../SKILL.md) and documents the exact beginning-of-notebook patterns grounded in Google Cloud's official GitHub repositories (`GoogleCloudPlatform/generative-ai`, `GoogleCloudPlatform/vertex-ai-samples`, `google/bigframes`, `GoogleCloudPlatform/applied-ai-engineering-samples`, and `GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK`) adapted for local `uv` determinism and cloud portability.

---

## 1. Opening Cell Sequence (`Cell 0` → `Cell 3`)

Every notebook in `learning/` (and newly scaffolded `workshops/` / `demos/` notebooks) follows this opening cell order so `Q6` (never `3+` consecutive code cells) and `Q1` (executed output validation) always hold:

1. **`Cell 0` (`code`, `tags=["license"]`, `metadata.cellView = "form"`):**
   - Collapsed one-line Copyright & License bar in Google Colab and Colab Enterprise.
   - Contains **only** `#` comments and blank lines (enforced by [`lint_notebooks.py`](../../../../learning/shared/tools/lint_notebooks.py)):
     ```python
     # @title Copyright & License (click to expand)
     # Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
     ```
2. **`Cell 1` (`markdown` — Header Card, Launch Badges & Visible Author Attribution):**
   - Starts with `# NN · Title` (`+ ⚡` on express, `+ ☁️` on cloud).
   - Non-floating HTML `<table>` (do **not** add `align="left"`):
     - **CPU / Local notebooks:** `Open in Colab` + `View on GitHub`.
     - **☁️ GCP notebooks:** `Open in Colab` + `Open in Colab Enterprise` + `Open in Vertex AI Workbench` + (`Open in BigQuery Studio` when `--bigquery-studio`) + `View on GitHub`.
   - Visible clickable attribution line immediately below `</table>`:
     ```markdown
     **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
     ```
3. **`Cell 2` (`code` — Guarded Remote Bootstrap & Deterministic Setup):**
   - In `learning/`, uses git sparse-checkout (`learning/pyproject.toml`, `learning/.env.example`, `learning/shared`, `learning/<folder>`) + `learnkit.colab_setup(folder=..., groups=[...])` only when `"google.colab" in sys.modules`.
   - Outside Colab (`"google.colab" not in sys.modules`), executes in `0.00 ms` with zero network calls and zero `.venv` changes.
4. **`Cell 3` (`markdown` — `## 🧠 Intuition` / Overview):**
   - Ensures `Cell 2` is immediately followed by narrative Markdown (`Q6`).

---

## 2. Canonical Badge Icon & Launch URL Templates

For relative repo path `<REL>` (e.g. `learning/01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb`) and URL-encoded raw URL `<ENC_RAW>` (`https:%2F%2Fraw.githubusercontent.com%2Fersantosnet%2Fgcp-ai-engineering%2Fmain%2F<url_encoded_REL>`):

| Badge Label | Target `href` | Icon `src` (`width="32px"`) |
| :--- | :--- | :--- |
| **Open in Colab** | `https://colab.research.google.com/github/ersantosnet/gcp-ai-engineering/blob/main/<REL>` | `https://www.gstatic.com/pantheon/images/bigquery/welcome_page/colab-logo.svg` |
| **Open in Colab Enterprise** | `https://console.cloud.google.com/vertex-ai/colab/import/<ENC_RAW>` | `https://lh3.googleusercontent.com/JmcxdQi-qOpctIvWKgPtrzZdJJK-J3sWE1RsfjZNwshCFgE_9fULcNpuXYTilIR2hjwN` |
| **Open in Vertex AI Workbench** | `https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url=https://raw.githubusercontent.com/ersantosnet/gcp-ai-engineering/main/<REL>` | `https://storage.googleapis.com/github-repo/workbench-icon.svg` |
| **Open in BigQuery Studio** *(optional)* | `https://console.cloud.google.com/bigquery/import?url=https://raw.githubusercontent.com/ersantosnet/gcp-ai-engineering/main/<REL>` | `https://www.gstatic.com/images/branding/gcpiconscolors/bigquery/v1/32px.svg` |
| **View on GitHub** | `https://github.com/ersantosnet/gcp-ai-engineering/blob/main/<REL>` | `https://raw.githubusercontent.com/googleapis/python-bigquery-dataframes/refs/heads/main/third_party/logo/github-logo.png` |

---

## 3. Hybrid GCP Pre-Flight Pattern (`☁️` Notebooks)

All ☁️ notebooks combine Colab interactive `# @param` fields with local `learning/.env` loading and `Q10`-masked project output:

```python
# %% tags=["preflight"]
import sys

if "google.colab" in sys.modules:
    from google.colab import auth

    auth.authenticate_user()

PROJECT_ID = "[your-project-id]"  # @param {type: "string", placeholder: "[your-project-id]", isTemplate: true}
LOCATION = "[your-gcp-location]"  # @param {type: "string", placeholder: "us-central1", isTemplate: true}

gcp_cfg = learnkit.gcp.preflight(
    folder="01",
    project_id=PROJECT_ID,
    location=LOCATION,
    default_location="us-central1",
)
```

- `learnkit.gcp.preflight(...)` synchronizes both `GOOGLE_CLOUD_LOCATION` and `GOOGLE_CLOUD_REGION` in `os.environ` and prints `gcp_cfg.masked_project` (e.g. `eri***45`) so real project IDs never appear in committed cell outputs (`Q10`).

---

## 4. Prohibited Anti-Patterns

- **No `kernel.do_shutdown(True)`:** Modern pip/Colab runtimes reload wheels without crashing headless `nbclient` or `execute_notebooks.py` runners; Google's `generative-ai` repo deprecated `kernel.do_shutdown(True)` for the same reason.
- **No unguarded `%pip install`:** Never mutate `learning/.venv` during local runs; guard package installation strictly inside `if "google.colab" in sys.modules:`.
- **No `<table align="left">`:** Floating HTML tables cause subsequent Markdown paragraphs (`**Author:**` and `> **Promise:**`) to wrap awkwardly beside the badge bar.
- **No hardcoded model literals or native JS dialogs:** Enforced by `Q10` (`MODEL_ID_LITERAL`) and `Q14` (`alert()`/`confirm()`/`prompt()`, `0.0.0.0` binds).
