---
name: repo-notebook-creator
description: "Scaffolds, upgrades, and validates Jupyter notebooks (.ipynb and learning/.authoring/*.py) across learning/, workshops/, and demos/ in gcp-ai-engineering. Enforces Cell 0 collapsed Apache-2.0 license, Eri Santos LinkedIn attribution, tiered 5-runtime launch badges (Colab, Colab Enterprise, Vertex AI Workbench, BigQuery Studio, GitHub), Cell 2 tags=['setup'] portability, guarded GCP pre-flight, and Q1-Q17 gates."
---

# `repo-notebook-creator` — Repository Notebook Authoring & 5-Runtime Boilerplate Skill

Use this workspace skill whenever creating a new `.ipynb` notebook or standardizing beginning-of-notebook boilerplate across all **334 curriculum & workshop notebooks** (`188` in [`workshops/`](../../../workshops/README.md) + `146` in [`learning/`](../../../learning/README.md)) and [`demos/`](../../../demos/README.md).

For exact cell templates, badge icon URLs, workshop badge tiers, and quality-gate rules, read [`references/notebook-standards.md`](references/notebook-standards.md).

---

## 1. Profile Selection & Badge Tier Matrix

| Profile / Mode | Target Directory | Launch Badges (`Cell 1`) | `Cell 2` (`tags=["setup"]`) & Pre-Flight Contract |
| :--- | :--- | :--- | :--- |
| **`learning-cpu`** | `learning/<NN-topic>/<MM_slug>.ipynb` (+ `.authoring/`) | **2 badges:** `Colab`, `GitHub` | `find_spec("learnkit")` sparse-checkout into `tempfile.gettempdir()/_gcp_ai_eng` + `learnkit.colab_setup(...)` + `learnkit.setup()` + 9-part anatomy (`🧠` → `📚`) |
| **`learning-express`** | `learning/<NN-topic>/<MM_slug>.ipynb` (+ `.authoring/`) | **2 badges:** `Colab`, `GitHub` (`⚡` in H1) | Same as `learning-cpu` with `metadata.learning.express = true`; verified via `Q17` (`--run-express-isolated`) |
| **`learning-cloud`** | `learning/<NN-topic>/<MM_scale_on_gcp_*>.ipynb` (+ `.authoring/`) | **4 badges:** `Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `GitHub` (+ optional `--bigquery-studio`; `☁️` in H1) | `Cell 2` `learnkit.colab_setup(..., groups=[..., "gcp"])` + `tags=["preflight"]` (`VERTEX_PRODUCT != "COLAB_ENTERPRISE"` auth guard, `# @param` + `learnkit.gcp.preflight`) + `tags=["cleanup"]` |
| **`workshop-local`** | `workshops/machine-learning/**` or local `demos/**` | **2 badges:** `Colab`, `GitHub` | Zero-overhead local `uv` (`LESSON_DIR` + `WORKSHOP_DIR` on `sys.path`, `.env` loader) + remote `tempfile.gettempdir()/_gcp_ai_eng` sparse-checkout & missing-dist installer |
| **`workshop-gcp`** | GCP `workshops/<ws>/**` or cloud `demos/**` | **5 badges** (`bigquery-ai-ml-bigframes`, `bigquery-graph`, `apache-spark-ml`) or **4 badges** (`agent-platform-mlops`, `model-armor`, `ai-native-harness-engineering`) | Same 5-runtime `Cell 2` (`tags=["setup"]`) + guarded Colab auth (`VERTEX_PRODUCT != "COLAB_ENTERPRISE"`), `# @param` `PROJECT_ID`/`LOCATION` (`us-central1` + `BQ_LOCATION="US"` on `apache-spark-ml`), `.env`/ADC fallback, and masked project print |
| **`--upgrade-boilerplate`** | Existing `.ipynb` (file or directory) in `workshops/`, `learning/`, or `demos/` | Auto-detects `5` / `4` / `2` badge tier from `workshops/<ws>/` | Idempotently stamps `Cell 0` (`license`, empty outputs), updates `Cell 1` (badges + single `Author` line), inserts/updates `Cell 2` (`tags=["setup"]`), preserves `Cell 1+` outputs on `PRESERVE_EXECUTED_OUTPUTS_WORKSHOPS` (`apache-spark-ml`) or `--preserve-outputs`, and normalizes cell `id`s |

---

## 2. Mandatory Boilerplate & 5-Runtime Portability Rules

Every standardized notebook in `gcp-ai-engineering` MUST provide:

1. **`Cell 0` — Collapsed Apache-2.0 License (`code`, `tags=["license"]`, `cellView="form"`):**
   - 100% `#` comment/blank lines starting with `# @title Copyright & License (click to expand)` and `# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)`.
2. **`Cell 1` — `# H1`, Non-Floating Badge `<table>` & Single Author Attribution (`markdown`):**
   - Standard `<table>` (**never** `<table align="left">`) targeting `ersantosnet/gcp-ai-engineering` (`main`) at the exact repo-relative path, followed by **exactly one** `**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)` line.
3. **`Cell 2` — 5-Runtime Setup (`code`, `tags=["setup"]`):**
   - Works identically across **Local `uv`**, **Consumer Google Colab**, **Colab Enterprise**, **Vertex AI Workbench**, and **BigQuery Studio** with `0.00 ms` local network/subprocess overhead.
   - Calls `auth.authenticate_user()` **only** when `"google.colab" in sys.modules and os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE"`.
4. **Hygiene, Guarded `__file__` & Masked Project IDs:**
   - Never use unguarded `Path(__file__)` in notebook code cells (guard with `if "__file__" in globals()`); never load `.env.example` as active config; print only masked project IDs (`eri***45`).

---

## 3. Running `scripts/scaffold_notebook.py`

Always use [`scaffold_notebook.py`](scripts/scaffold_notebook.py) to scaffold or upgrade notebooks:

```bash
# 1. Scaffold an ⚡ Express notebook in learning/ (.authoring/*.py + .ipynb)
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --profile learning-express \
  --path learning/01-exploratory-data-analysis/08_new_concept.ipynb \
  --title "New concept from scratch" \
  --groups eda --verify

# 2. Scaffold a ☁️ Scale-on-GCP notebook in learning/
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --profile learning-cloud \
  --path learning/01-exploratory-data-analysis/09_scale_on_gcp_feature_analysis.ipynb \
  --title "Scale feature analysis on BigQuery" \
  --groups eda,gcp --bigquery-studio --verify

# 3. Scaffold a GCP workshop notebook
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --profile workshop-gcp \
  --path workshops/bigquery-ai-ml-bigframes/01-intro/demo.ipynb \
  --title "BigQuery AI Quickstart" --bigquery-studio

# 4. Idempotently upgrade Cell 0 + Cell 1 + Cell 2 on any existing workshop notebook
learning/.venv/bin/python .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py \
  --upgrade-boilerplate \
  --path workshops/model-armor/00_setup/00_setup_model_armor_environment.ipynb
```

---

## 4. Verification Suites

```bash
# Workshop notebooks, links, SQL/GQL, retired models & strict Markdown
uv run --project tools python tools/verify_workshop.py all --strict-docs
uv run --project tools pytest tests -q

# Learning curriculum Q1-Q17 linter, isolated express runner, links & Ruff
learning/.venv/bin/python learning/shared/tools/lint_notebooks.py learning
learning/.venv/bin/python learning/shared/tools/check_links.py learning .gemini/skills/repo-notebook-creator
learning/.venv/bin/ruff check --config learning/pyproject.toml .gemini/skills/repo-notebook-creator tools
```
