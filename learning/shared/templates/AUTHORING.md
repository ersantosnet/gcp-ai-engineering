# ✍️ Authoring Guide for `learning/` Notebooks

This guide turns the [roadmap](../../roadmap.md) into concrete rules. Every notebook, README and challenge in `learning/` follows it, and [`lint_notebooks.py`](../tools/lint_notebooks.py) enforces most of it.

## 1. Workflow (one notebook)

Start from [`shared/templates/notebook_template.ipynb`](notebook_template.ipynb) and edit the notebook directly in JupyterLab or VS Code (it already carries the collapsed Apache-2.0 license cell, launch badges, clickable Author LinkedIn attribution, and guarded Colab bootstrap). If you prefer editing a percent-format text draft, round-trip a temporary file **outside** the repository, rebuild the `.ipynb`, and delete the draft:

```bash
cd learning
# 1. Copy shared/templates/notebook_template.ipynb into {folder}/NN_topic.ipynb, or round-trip an external draft:
uv run python shared/tools/py2nb.py --reverse 01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb \
  -o /tmp/01_first_look_and_eda_checklist.py
#    ...edit /tmp/01_first_look_and_eda_checklist.py, then convert back and delete the external draft:
uv run python shared/tools/py2nb.py /tmp/01_first_look_and_eda_checklist.py --outdir 01-exploratory-data-analysis
rm /tmp/01_first_look_and_eda_checklist.py
# 2. Execute on a fresh kernel and save outputs (FAST_MODE=1, ☁️ notebooks are skipped)
uv run python shared/tools/execute_notebooks.py 01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb --jobs 1
# 3. Lint + links (whole folder once all notebooks exist)
uv run python shared/tools/lint_notebooks.py 01-exploratory-data-analysis
uv run python shared/tools/check_links.py 01-exploratory-data-analysis
# 4. ⚡ notebooks only: prove they run alone from a fresh copy with an empty artifacts cache (Q17)
uv run python shared/tools/lint_notebooks.py --run-express-isolated 01-exploratory-data-analysis
```

* Notebooks in `learning/` are the single source of truth — keep any temporary percent-format drafts outside the repository and delete them once converted.
* Re-run step 2 after every edit: committed notebooks carry their outputs.
* The pytest equivalent used by CI: `FAST_MODE=1 uv run --all-groups pytest --nbmake --nbmake-timeout=900 -n 4 --ignore-glob="*scale_on_gcp*" FOLDER`.

## 2. Percent format

```python
# learning-meta: {"folder": "01", "number": 1, "title": "First look and the EDA checklist", "express": true, "cloud": false, "minutes": 60, "groups": ["eda"]}
# %% [markdown]
# # 01 · First look and the EDA checklist ⚡
# %%
import learnkit
# %% tags=["raises-exception"]
broken_call()
```

* `# learning-meta:` (before the first cell) becomes `metadata.learning`. Required keys: `folder` (`"01"`), `number`, `title`, `express` (bool), `cloud` (bool). Optional: `minutes`, `groups` (uv dependency groups), `waive` (list of anatomy sections intentionally omitted, e.g. `["play"]`, with the reason stated in the notebook).
* Markdown lines start with `# ` (blank Markdown lines are `#`).
* Tags: `raises-exception` (cell must fail — 💥 labs), `skip-execution` (never run headlessly, e.g. needs credentials), `preflight` / `cleanup` (☁️ notebooks).

## 3. Notebook rules

| Rule | Details |
| :--- | :--- |
| **File name** | `NN_snake_case.ipynb`, numbering restarts in each folder, names exactly as in the roadmap |
| **License cell** (`Cell 0`) | Collapsed form code cell (`tags=["license"]`, `cellView="form"`, `# @title Copyright & License (click to expand)`) containing comment-only Apache-2.0 text attributed to `Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)` |
| **Header card** (`Cell 1`) | H1 `# NN · Title` (+ ` ⚡` for express, + ` ☁️` for cloud), tiered launch badge `<table>` (`Open in Colab` + `View on GitHub` on CPU; `+ Open in Colab Enterprise` + `Open in Vertex AI Workbench` on ☁️), clickable `**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)`, promise line, table with 🎯 Goals, ⏱️ Time (incl. the **measured** FAST_MODE runtime), 💻 CPU budget, 📋 **Prerequisites**, 📦 Install (`uv sync --group …`), 🚀 **FAST_MODE** |
| **Anatomy** | H2 sections, in order: `## 🧠 Intuition`, `## 🔮 Predict`, `## 🛠️ Build …`, `## 🔬 Verify …`, `## 🎛️ Play`, `## 💥 Break-it lab`, `## 🏭 Where this shows up in production AI systems` (with `### Key takeaways`), `## ✅ Self-check` (≥ 3 numbered questions + 2 🧩 challenges), `## 📚 Go deeper` (official docs table + papers + a NotebookLM prompt). Sections may repeat (e.g. several Build/Verify pairs) |
| **Setup cell** (`Cell 2`) | Guarded `if importlib.util.find_spec("learnkit") is None:` sparse-checkout bootstrap (local `0.00 ms` no-op), `import learnkit` **before** `transformers`/`torch`/`datasets`, `learnkit.colab_setup(folder=..., groups=[...])`, `rng = learnkit.setup()` after imports, `FAST_MODE = learnkit.FAST_MODE` |
| **Storytelling (Q6)** | Every code cell is followed by Markdown that *interprets* the output (numbers, not vibes). Never 3+ code cells in a row. Baselines first. Bootstrap CIs (`learnkit.stats.bootstrap_ci` / `paired_bootstrap`) whenever models are compared. Slice analysis where relevant |
| **Parity (Q4)** | Every from-scratch build is checked against a library: `learnkit.assert_close(ours, theirs, rtol=…, name=…)`, `learnkit.assert_equal`, `learnkit.check(cond, msg)` |
| **Break-it (Q5)** | ≥ 1 💥 lab: seeded failure → diagnosis → fix. Real tracebacks go in `raises-exception` cells; silent failures (e.g. leakage, collapse) are shown with numbers/plots and `learnkit.check` |
| **Runtime (Q2)** | `FAST_MODE=1` ≤ 10 min on CPU — aim for 1–5 min. Subsample with `if FAST_MODE:`; state the full-run time in the header |
| **Size (Q11)** | Executed notebook ≤ 2 MB: `.head()` instead of whole DataFrames, ≤ ~15 figures, default DPI from `learnkit.setup()`, no giant prints, no embedded animations in FAST_MODE (use small multiples; `learnkit.plots.small_multiples`) |
| **Reproducibility (Q3)** | Seed 42 everywhere (`rng`, `random_state=42`, `torch.manual_seed`), deterministic results within stated tolerances |
| **Files** | Read/write produced files only via `learnkit.artifact_path("NN", "name")`; downloads via `learnkit.data.download(url, ...)` or library caches (Hugging Face, torchvision) that `import learnkit` already points at `learning/.cache/downloads` |
| **⚡ standalone (Q17)** | A ⚡ notebook may assume earlier *concepts* but never earlier *files*: anything it needs is downloaded from a public source or rebuilt in a short cell. Non-⚡ notebooks may reuse an artifact from an earlier notebook **only** with a rebuild fallback when it is missing |
| **LLM calls** | Only through `learnkit.llm(prompt, system=...)`. Default backend is `fixture` (offline): add synthetic responses with `learnkit.llm.add_fixture(prompt, response, system=..., fixture_set="NN_topic")` — fixture files live in `shared/fixtures/llm/NN_topic.jsonl` and **are committed**. Never call a paid API in a non-☁️ notebook by default |
| **Model IDs (Q10)** | Gemini / embedding model IDs come only from `os.environ["GEMINI_MODEL"]` / `["EMBEDDING_MODEL"]`. Open models (e.g. `HuggingFaceTB/SmolLM2-135M-Instruct`) may be named; prefer Apache-2.0/MIT models; gated models (Gemma) never download without `HF_TOKEN` and are always optional |
| **Secrets (Q10)** | No keys, tokens, real project IDs or service-account emails — not even in outputs. Use `my-project-id` style placeholders |
| **Safety** | `torch.load(..., weights_only=True)` / safetensors; `skops` (not pickle) for scikit-learn models; `trust_remote_code=False`; servers bind `127.0.0.1` on ports 8000–8999 and print the `http://localhost:<port>` URL; no `alert()/confirm()/prompt()` in any HTML/JS |
| **Licensing (Q15)** | State dataset/model licenses in the README data table |
| **Widgets** | `ipywidgets` sliders for 🎛️ Play, **plus a static sweep** (a loop or small-multiples plot over a few knob values) in the same cell: output printed inside `interact` lives in widget state, which is stripped on save, so only the static sweep is visible on GitHub and in headless runs. Use `_ = widgets.interact(fn, ...)` (not the decorator) |
| **pandas 3 / NumPy 2** | The environment pins very recent versions (pandas 3.x copy-on-write and the default `str` dtype, NumPy 2.x, scikit-learn 1.9, PyTorch 2.14, transformers 5.x). Verify APIs by running them — never rely on memory alone |

## 4. ☁️ "Scale it on Google Cloud" notebooks

* Last notebook of every folder, file name contains `scale_on_gcp`, `metadata.learning.cloud = true`, never ⚡.
* Sections: `## 🧠 Intuition` (what the managed service adds), `## ✈️ Pre-flight` (code cell tagged `preflight`: runs `if "google.colab" in sys.modules and os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE": auth.authenticate_user()`, exposes `PROJECT_ID` & `LOCATION` `# @param` fields falling back to `learning/.env` via `learnkit.gcp.preflight(...)`, prints a `Q10`-masked readiness summary + cost estimate, BigQuery dry run + `maximum_bytes_billed`), the steps, `## 🧹 Cleanup` (code cell tagged `cleanup`: deletes and **verifies deletion** of everything created), `## 📚 Go deeper`.
* Every created resource carries a `learning-folder` label (`{"learning-folder": "NN"}`); names include a short random suffix.
* BigQuery from notebooks: BigFrames `%%bqsql` magics (`%load_ext bigframes`, `bigframes>=2.38`), `bigframes.pandas.options.compute.maximum_bytes_billed`; never string-concatenate user input into SQL (use query parameters).
* Project, region, dataset and model IDs come from `learning/.env`. They are drafted in the folder's phase and executed for real only in Phase 6 (excluded from CI with `--ignore-glob="*scale_on_gcp*"`).

## 5. Folder deliverables

```text
NN-folder-name/
├── README.md                 # from shared/templates/folder_README_template.md
├── 01_….ipynb … 0K_scale_on_gcp_….ipynb
├── challenges/
│   ├── README.md             # all 🧩 challenges by notebook + the 🎯 mini-project brief and rubric
│   └── solutions/
│       ├── 01_solutions.py   # runnable: uv run python challenges/solutions/01_solutions.py (< 2 min, Agg backend, asserts)
│       └── mini_project_reference.py
└── assets/                   # small images/diagrams only (< 200 KB each)
```

## 6. Grounding

1. **Tier 1 — NotebookLM** (`notebooklm ask "..." -n <id> --json`): use the notebooks listed for the folder's phase in roadmap §9; record each fact you rely on in the README's Grounding block.
2. **Tier 2 — official documentation** (link it in the 📚 Go deeper table and the README documentation table).
3. **Executable verification** — the installed library is the final authority: run it, read its docstrings (`help(...)`), and keep parity asserts.
4. **Tier 3 — memory** only for pedagogy and glue code.
