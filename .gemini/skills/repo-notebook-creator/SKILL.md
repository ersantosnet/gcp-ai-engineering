---
name: repo-notebook-creator
description: Scaffolds, upgrades, and validates Jupyter notebooks (.ipynb and learning/.authoring/*.py) across learning/, workshops/, and demos/ in the gcp-ai-engineering repository. Enforces Google Cloud GitHub beginning boilerplate: collapsed Apache-2.0 Copyright & License cell (Cell 0), Eri Santos + LinkedIn attribution, tiered one-click launch badges (Colab, Colab Enterprise, Vertex AI Workbench, BigQuery Studio, GitHub), guarded zero-overhead Colab bootstrap, hybrid # @param + .env GCP pre-flight, and Q1-Q17 quality gates. Use whenever creating a new notebook or standardizing notebook headers in this repository.
---

# `repo-notebook-creator` — Repository Notebook Authoring & Boilerplate Skill

Use this workspace skill whenever creating a new `.ipynb` notebook or upgrading beginning-of-notebook boilerplate in **`gcp-ai-engineering`** across [`learning/`](../../../learning/README.md), [`workshops/`](../../../workshops), or [`demos/`](../../../demos/README.md).

For full cell templates, badge icon URLs, and quality-gate edge cases, read [`references/notebook-standards.md`](references/notebook-standards.md).

---

## 1. Profile Selection Matrix

| Profile | Target Directory | Launch Badges (`Cell 1`) | Setup & Pre-Flight Contract |
| :--- | :--- | :--- | :--- |
| **`learning-cpu`** | `learning/<NN-topic>/<MM_slug>.ipynb` (+ `.authoring/`) | **2 badges:** `Open in Colab` + `View on GitHub` | Guarded Colab sparse-checkout + `learnkit.colab_setup(...)` + `learnkit.setup()` + full 9-part anatomy (`🧠` → `📚`) |
| **`learning-express`** | `learning/<NN-topic>/<MM_slug>.ipynb` (+ `.authoring/`) | **2 badges:** `Open in Colab` + `View on GitHub` (+ `⚡` in H1) | Same as `learning-cpu`, plus `metadata.learning.express = true`; must pass `Q17` (`--run-express-isolated`) with zero cross-notebook file dependencies |
| **`learning-cloud`** | `learning/<NN-topic>/<MM_scale_on_gcp_*>.ipynb` (+ `.authoring/`) | **4 GCP badges:** `Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `GitHub` (+ optional `--bigquery-studio`; `☁️` in H1) | `Cell 2` Setup (`learnkit.colab_setup(..., groups=[..., "gcp"])`) + `tags=["preflight"]` (`auth.authenticate_user()`, `# @param` `PROJECT_ID`/`LOCATION`, `learnkit.gcp.preflight`) + `tags=["cleanup"]` |
| **`workshop-local`** | `workshops/**/<name>.ipynb` or `demos/**/<name>.ipynb` | **2 badges:** `Open in Colab` + `View on GitHub` | Standalone `.ipynb` with `metadata.colab`, guarded `if "google.colab" in sys.modules:` `%pip install --quiet` cell, deterministic seed `42` |
| **`workshop-gcp`** | `workshops/**/<name>.ipynb` or `demos/**/<name>.ipynb` | **4 GCP badges** (+ optional `--bigquery-studio`) | Standalone `.ipynb` with guarded `%pip install`, `auth.authenticate_user()`, `# @param` + `.env` fallback, `Q10`-masked project print, and cleanup section |

---

## 2. Mandatory Author, License & Boilerplate Rules

Every notebook in this repository MUST include:

1. **`Cell 0` — Collapsed Apache-2.0 License & LinkedIn Attribution (`tags=["license"]`):**
   - Code cell with `metadata.cellView = "form"` and **100% `#` comment lines** (never executable code).
   - Starts with `# @title Copyright & License (click to expand)` and `# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)`.
2. **`Cell 1` — Header Card, Non-Floating Launch Badge `<table>` & Clickable Author Line:**
   - Render badges inside a standard `<table>` (**never** `<table align="left">`, which causes float-wrapping in GitHub and JupyterLab) pointing to `ersantosnet/gcp-ai-engineering/blob/main/<rel_repo_path>`.
   - Immediately below `</table>`, include the visible clickable attribution line:
     `**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)`
3. **Zero Local Overhead & Zero `kernel.do_shutdown(True)`:**
   - Guard all Colab-only bootstrap/install/auth logic behind `if "google.colab" in sys.modules:` so local `uv` runs stay `0.00 ms` offline no-ops.
   - Never call `IPython.Application.instance().kernel.do_shutdown(True)`.
4. **Strict `Q10` Security & Model-ID Hygiene:**
   - Never hardcode Gemini or embedding model literals (`"gemini-2.5-flash"`, `"gemini-embedding-001"`) in code — read `GEMINI_MODEL` / `EMBEDDING_MODEL` from `.env` / `os.environ`.
   - Never print unmasked real `GOOGLE_CLOUD_PROJECT` IDs, service-account emails, or credentials into saved outputs (use `learnkit.gcp.mask_project_id()`).

---

## 3. Running the Scaffolder (`scripts/scaffold_notebook.py`)

Always start from [`scaffold_notebook.py`](scripts/scaffold_notebook.py) rather than hand-crafting `.ipynb` JSON:

```bash
# 1. Scaffold an ⚡ Express notebook in learning/ (writes .authoring/*.py AND .ipynb + runs static checks)
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --profile learning-express \
  --path learning/01-exploratory-data-analysis/08_new_concept.ipynb \
  --title "New concept from scratch" \
  --groups eda \
  --verify

# 2. Scaffold a ☁️ Scale-on-GCP notebook in learning/
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --profile learning-cloud \
  --path learning/01-exploratory-data-analysis/09_scale_on_gcp_feature_analysis.ipynb \
  --title "Scale feature analysis on BigQuery" \
  --groups eda,gcp \
  --bigquery-studio \
  --verify

# 3. Scaffold a GCP workshop notebook in workshops/
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --profile workshop-gcp \
  --path workshops/bigquery-ai-ml-bigframes/01-intro/demo.ipynb \
  --title "BigQuery AI Quickstart" \
  --packages google-cloud-bigquery,bigframes,google-genai \
  --bigquery-studio

# 4. Upgrade Cell 0 (License) + Cell 1 (Badges + Author LinkedIn) on an existing workshop/demo notebook
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --upgrade-boilerplate \
  --path workshops/machine-learning/01-foundations/01-intro/demo.ipynb
```

---

## 4. Authoring & Verification Workflow (`learning/`)

1. **Edit `.authoring/<folder>/<stem>.py`**, then regenerate `.ipynb`:
   ```bash
   learning/.venv/bin/python learning/shared/tools/py2nb.py \
     learning/.authoring/<folder>/<stem>.py --outdir learning/<folder>
   ```
2. **Execute headlessly & save outputs** (CPU notebooks only; `FAST_MODE=1`):
   ```bash
   learning/.venv/bin/python learning/shared/tools/execute_notebooks.py \
     learning/<folder>/<stem>.ipynb --jobs 1
   ```
3. **Run all quality gates (`Q1`–`Q17`, links, and `ruff`):**
   ```bash
   learning/.venv/bin/python learning/shared/tools/lint_notebooks.py learning/<folder>
   learning/.venv/bin/python learning/shared/tools/check_links.py learning/<folder>
   uv --directory learning run --offline ruff check <folder>
   # Required when touching any ⚡ express notebook:
   learning/.venv/bin/python learning/shared/tools/lint_notebooks.py --run-express-isolated learning/<folder>
   ```
