# Reference Manual: `gcp-ai-engineering` 5-Runtime Notebook Standards

This reference accompanies [`SKILL.md`](../SKILL.md) and defines the canonical `Cell 0` / `Cell 1` / `Cell 2` contract enforced by [`tools/check_notebooks.py`](../../../../tools/check_notebooks.py) and [`learning/shared/tools/lint_notebooks.py`](../../../../learning/shared/tools/lint_notebooks.py) across all **334 repository notebooks** (`188` in `workshops/` + `146` in `learning/`).

---

## 1. Opening Cell Sequence (`Cell 0` → `Cell 3+`)

1. **`Cell 0` (`code`, `metadata={"tags": ["license"], "cellView": "form"}`, `outputs=[]`, `execution_count=None`):**
   - Collapsed Copyright & License header in Colab and Colab Enterprise; **100% `#` comment/blank lines**:
     ```python
     # @title Copyright & License (click to expand)
     # Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
     #
     # Licensed under the Apache License, Version 2.0 (the "License");
     # ...
     ```
2. **`Cell 1` (`markdown` — `# H1`, Non-Floating Launch Badge `<table>` & Single Author Line):**
   - Preserves `# H1` title (`+ ⚡` on express, `+ ☁️` on cloud `learning/` notebooks) and lesson overview.
   - Non-floating `<table>` (**never** `<table align="left">`) targeting `ersantosnet/gcp-ai-engineering` (`main`) at exact `<REL>` path:
     - **5 badges** (`Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `BigQuery Studio`, `GitHub`): `workshops/bigquery-ai-ml-bigframes` (`32`), `workshops/apache-spark-ml` (`26`), `workshops/bigquery-graph` (`21`).
     - **4 badges** (`Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `GitHub`): `workshops/agent-platform-mlops` (`25`), `workshops/model-armor` (`25`), `workshops/ai-native-harness-engineering` (`25`), and `learning/` `☁️ scale_on_gcp` (`20`).
     - **2 badges** (`Colab`, `GitHub`): `workshops/machine-learning` (`34`) and `learning/` CPU / `⚡` (`126`).
   - Followed immediately by **exactly one** clickable attribution line (`c1.count("**Author:**") == 1`):
     ```markdown
     **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
     ```
3. **`Cell 2` (`code`, `metadata={"tags": ["setup"]}` — 5-Runtime Portability Bootstrap):**
   - Inserted as a standalone cell before existing lesson cells so `from __future__ import annotations` and `%%bigquery` magics in `Cell 3+` remain intact at line 1 of their cells.
   - **In `learning/`:** Checks `if importlib.util.find_spec("learnkit") is None:` (a `0.00 ms` local no-op), sparse-clones into `Path(tempfile.gettempdir()) / "_gcp_ai_eng"`, adds `learning/shared` to `sys.path`, and calls `learnkit.colab_setup(folder=..., groups=[...])` (active when `"google.colab" in sys.modules`, `VERTEX_PRODUCT in {"COLAB_ENTERPRISE", "WORKBENCH_INSTANCE"}`, or `DL_ANACONDA_HOME` is set).
   - **In `workshops/`:**
     - **Local `uv` checkout:** Zero subprocess/network overhead; locates `workshops/<ws>/pyproject.toml` (honoring optional `GCP_AI_ENG_REPO_ROOT`), puts `LESSON_DIR` (`sys.path[0]`) and `WORKSHOP_DIR` (`sys.path[1]`) on `sys.path`, and loads real `.env` files (**never** `.env.example`).
     - **Remote single-file import (`Colab`, `Colab Enterprise`, `Workbench`, `BigQuery Studio`):** Sparse-clones `workshops/<ws>` into `Path(tempfile.gettempdir()) / "_gcp_ai_eng"` (`sparse-checkout add` if `.git` already exists), `chdir`s to `LESSON_DIR`, parses `[project.dependencies]` via `tomllib` + workshop cloud extras, and `pip install -q`s only missing distributions via `importlib.metadata.distribution`.
     - **GCP pre-flight (6 GCP workshops; omitted on `machine-learning`):** Calls `auth.authenticate_user()` **only** when `"google.colab" in sys.modules and os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE"`, exposes `# @param` `PROJECT_ID` and `LOCATION` (`"US"` for BigQuery SQL workshops, `"us-central1"` + `BQ_LOCATION="US"` for `apache-spark-ml`, `"global"` for `ai-native-harness-engineering`, `"us-central1"` otherwise), resolves `# @param` → `.env` → `GOOGLE_CLOUD_PROJECT` → `GCP_PROJECT_ID` → `CLOUDSDK_CORE_PROJECT` → remote Colab `userdata` / `google.auth.default()`, exports `GOOGLE_CLOUD_PROJECT`, `GCP_PROJECT_ID`, `GOOGLE_CLOUD_LOCATION`, and `GOOGLE_CLOUD_REGION` (+ `MODEL_ARMOR_LOCATION` in `model-armor`, `BQ_LOCATION` in `apache-spark-ml`), and prints only a masked project ID (`eri***45`). Workshops in `ALLOW_EXECUTED_OUTPUTS_WORKSHOPS` (`apache-spark-ml`) retain sanitized live GCP execution outputs on `Cell 1+` validated by `check_executed_output_hygiene` (`Cell 0` outputs are always empty).

---

## 2. Canonical Badge Icon & Launch URL Templates

For repo-relative path `<REL>` and URL-encoded raw URL `<ENC_RAW>` (`https:%2F%2Fraw.githubusercontent.com%2Fersantosnet%2Fgcp-ai-engineering%2Fmain%2F<encoded_REL>`):

| Badge Label | Target `href` | Icon `src` (`width="32px"`) |
| :--- | :--- | :--- |
| **Open in Colab** | `https://colab.research.google.com/github/ersantosnet/gcp-ai-engineering/blob/main/<REL>` | `https://www.gstatic.com/pantheon/images/bigquery/welcome_page/colab-logo.svg` |
| **Open in Colab Enterprise** | `https://console.cloud.google.com/vertex-ai/colab/import/<ENC_RAW>` | `https://lh3.googleusercontent.com/JmcxdQi-qOpctIvWKgPtrzZdJJK-J3sWE1RsfjZNwshCFgE_9fULcNpuXYTilIR2hjwN` |
| **Open in Vertex AI Workbench** | `https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url=https://raw.githubusercontent.com/ersantosnet/gcp-ai-engineering/main/<REL>` | `https://storage.googleapis.com/github-repo/workbench-icon.svg` |
| **Open in BigQuery Studio** | `https://console.cloud.google.com/bigquery/import?url=https://raw.githubusercontent.com/ersantosnet/gcp-ai-engineering/main/<REL>` | `https://www.gstatic.com/images/branding/gcpiconscolors/bigquery/v1/32px.svg` |
| **View on GitHub** | `https://github.com/ersantosnet/gcp-ai-engineering/blob/main/<REL>` | `https://raw.githubusercontent.com/googleapis/python-bigquery-dataframes/refs/heads/main/third_party/logo/github-logo.png` |

---

## 3. Prohibited Anti-Patterns

- **No unguarded `__file__`:** Jupyter kernels do not define `__file__`; always guard via `Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()` (enforced via AST inspection in `tools/check_notebooks.py`).
- **No unguarded `auth.authenticate_user()` in Colab Enterprise:** Always check `os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE"`.
- **No `<table align="left">`, `kernel.do_shutdown(True)`, or unguarded `%pip install`.**
- **No `.env.example` loading, unmasked real project IDs (`Q10`), retired model literals, or native JS alerts (`Q14`).**
