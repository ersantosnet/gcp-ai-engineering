# 🎓 `learning/` — Applied AI Engineering, One Concept at a Time

> **Build every core AI concept from scratch, break it on purpose, apply it the way production AI systems do — then scale it on Google Cloud.**

| | |
| :--- | :--- |
| **What** | Concept folders, each with a README, 6–8 runnable notebooks (three marked ⚡ **express**), challenges with solutions, and one optional ☁️ Google Cloud notebook |
| **Who** | Engineers moving into applied AI engineering: comfortable with Python, rusty on math, want intuition *and* working code |
| **Compute** | CPU-first. Every notebook finishes in ≤ 10 minutes on a laptop or Cloudtop CPU with `FAST_MODE=1` (the default) |
| **Design** | [`roadmap.md`](roadmap.md) — the full plan: notebook-by-notebook contents, build phases, quality gates and grounding |

## 🚀 Quick start

```bash
cd learning
uv sync --all-groups          # or just what one folder needs, e.g. `uv sync --group eda`
cp .env.example .env          # optional — only ☁️ notebooks and the Gemini backend need real values
uv run jupyter lab --ip 127.0.0.1 --port 8888 --no-browser   # then open http://localhost:8888
```

In VS Code, pick `learning/.venv` as the notebook kernel instead — or click the **Open in Colab** / **Colab Enterprise** / **Vertex AI Workbench** badge at the top of any notebook to launch it directly in the browser. Every notebook starts with a collapsed Apache-2.0 Copyright & License cell (`Cell 0`), launch badges + clickable author attribution (`Cell 1`), and `import learnkit` + `learnkit.colab_setup(...)` + `learnkit.setup()` (`Cell 2`): seed 42, a consistent plot style, zero-overhead local runs (`0.00 ms` Colab guard), and all downloads cached in `learning/.cache/` (git-ignored).

| Dependency group | Used by |
| :--- | :--- |
| *(default)* | NumPy, pandas, matplotlib, scikit-learn 1.9, ipywidgets — every folder |
| `eda` | 00 (nb 07), 01 (skrub, seaborn, pandera, polars, pyarrow, SciPy, datasketch, 🤗 datasets) |
| `deep-learning` | 04–06 and 09 (PyTorch CPU wheels, torchvision, safetensors, TensorBoard, ONNX + ONNX Runtime) |
| `tokenization` | 07 (tiktoken, 🤗 tokenizers, SentencePiece, 🤗 transformers) |
| `embeddings` | 03, 08 (sentence-transformers, FAISS, UMAP, bm25s) |
| `rl` | 09 (Gymnasium, Stable-Baselines3, TRL, PEFT) |
| `jax` | optional JAX / Flax NNX / Keras 3 sidebars |
| `gcp` | ☁️ notebooks (google-genai, Agent Platform SDK, BigQuery, BigFrames) |
| `dev` | JupyterLab, nbmake, pytest, ruff (installed by default) |

## 🗺️ Folders and build status

Each folder answers one core question in the same rhythm: **👀 See → 🛠️ Build → 💥 Break → 🏭 Apply → ☁️ Scale**.

### Track 0 — Optional Math Primer

| # | Folder | Core question | ⚡ Express notebooks | Status |
| :---: | :--- | :--- | :--- | :--- |
| 00 | [`00-math-for-ai/`](00-math-for-ai/) | What are the ~12 mathematical & computational ideas behind every folder in this curriculum? | *(all 7 self-contained)* | ✅ Ready |

### Track 1 — Data and classical ML

| # | Folder | Core question | ⚡ Express notebooks | Status |
| :---: | :--- | :--- | :--- | :--- |
| 01 | [`01-exploratory-data-analysis/`](01-exploratory-data-analysis/) | What is really in this data, and can I trust it? | 01 · 03 · 05 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 02 | [`02-supervised-learning/`](02-supervised-learning/) | How do models learn from labeled examples — and will they generalize? | 02 · 05 · 06 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 03 | [`03-unsupervised-learning/`](03-unsupervised-learning/) | What structure exists when nobody gave us labels? | 01 · 03 · 06 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 04 | [`04-gradient-descent/`](04-gradient-descent/) | How does "learning" actually happen? | 01 · 05 · 06 | ✅ Ready (☁️ 07 runs in Phase 6) |

### Track 2 — Deep learning and model internals

| # | Folder | Core question | ⚡ Express notebooks | Status |
| :---: | :--- | :--- | :--- | :--- |
| 05 | [`05-deep-learning/`](05-deep-learning/) | How do deep networks learn representations — and how do I ship one? | 01 · 02 · 06 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 06 | [`06-attention-and-transformers/`](06-attention-and-transformers/) | How does attention work, and how does a transformer become a language model? | 02 · 04 · 07 | ✅ Ready (☁️ 08 runs in Phase 6) |
| 07 | [`07-tokenization/`](07-tokenization/) | How does text become integers — and what breaks because of it? | 02 · 03 · 05 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 08 | [`08-embeddings/`](08-embeddings/) | How do we turn meaning into vectors and search millions of them fast? | 01 · 03 · 04 | ✅ Ready (☁️ 08 runs in Phase 6) |
| 09 | [`09-reinforcement-learning/`](09-reinforcement-learning/) | How do agents learn from rewards — and how are LLMs aligned with them? | 01 · 05 · 06 | ✅ Ready (☁️ 08 runs in Phase 6) |

### Tracks 3–4 — NLP, LLMs, RAG, Evals, Fine-Tuning, Agents, Serving, Guardrails, Datasets & Multimodal AI

| # | Folder | Core question | ⚡ Express notebooks | Status |
| :---: | :--- | :--- | :--- | :--- |
| 10 | [`10-nlp-foundations/`](10-nlp-foundations/) | What did NLP figure out before LLMs — and which parts do production AI systems still depend on every day? | 02 · 04 · 05 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 11 | [`11-llm-internals-and-generation/`](11-llm-internals-and-generation/) | What happens inside an LLM between prompt tokens in and generated tokens out? | 03 · 04 · 05 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 12 | [`12-prompt-and-context-engineering/`](12-prompt-and-context-engineering/) | How do we reliably steer a language model through its context window — and prove a change actually helped? | 01 · 02 · 04 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 13 | [`13-retrieval-augmented-generation/`](13-retrieval-augmented-generation/) | How do we ground an LLM in external knowledge — and prove it is neither missing facts nor making them up? | 01 · 03 · 04 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 14 | [`14-evaluation-and-llm-as-judge/`](14-evaluation-and-llm-as-judge/) | How do we know if an AI system is good when there is no single right answer? | 01 · 03 · 05 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 15 | [`15-fine-tuning-and-post-training/`](15-fine-tuning-and-post-training/) | When is changing the weights worth it — and how do we do it on a single GPU or CPU without breaking what the model already knows? | 01 · 03 · 05 | ✅ Ready (☁️ 06 runs in Phase 6) |
| 16 | [`16-agents-and-tool-use/`](16-agents-and-tool-use/) | How does a language model perceive, plan, call tools, remember and collaborate — safely and within a budget? | 01 · 02 · 05 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 17 | [`17-inference-optimization-and-serving/`](17-inference-optimization-and-serving/) | Why is LLM serving slow and expensive — and what makes it fast and affordable? | 01 · 02 · 06 | ✅ Ready (☁️ 07 runs in Phase 6) |
| 18 | [`18-guardrails-security-and-llmops/`](18-guardrails-security-and-llmops/) | How are AI systems attacked, how do we defend them, and how do we operate them reliably in production? | 02 · 03 · 04 | ✅ Ready (☁️ 06 runs in Phase 6) |
| 19 | [`19-dataset-engineering-and-synthetic-data/`](19-dataset-engineering-and-synthetic-data/) | How do we build, clean, decontaminate and grow the datasets that make models and evaluations good? | 01 · 02 · 04 | ✅ Ready (☁️ 06 runs in Phase 6) |
| 20 | [`20-multimodal-ai/`](20-multimodal-ai/) | How does the same transformer architecture see images, read documents and hear audio? | 01 · 03 · 05 | ✅ Ready (☁️ 06 runs in Phase 6) |

## 🧭 Learning paths

| Path | Sequence | Approx. effort |
| :--- | :--- | :--- |
| **Full foundations** (recommended) | 01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09 (all notebooks) | ≈ 11–14 weeks at 5–6 h/week |
| **⚡ Express track** | The three ⚡ notebooks of each folder, 01 → 09 — every ⚡ notebook runs standalone | ≈ 5–6 weeks |
| **LLM application builder** | 01 (nb 1, 5) → 02 (nb 4, 6) → 04 (nb 1, 3), then the ⚡ notebooks of 06 → 07 → 08 → 10 → 11 → 12 → 13 → 14 → 16 | ≈ 6–7 weeks |
| **Post-training specialist** | 04 ⚡ → 05 ⚡ → 06 (all) → 07 ⚡ → 09 (all) → 15 (all) → 14 ⚡ → 17 ⚡ | ≈ 6–7 weeks |
| **Data / analytics engineer → AI** | 01, 02, 03 (all) → 08 ⚡ → 10 ⚡ → the ☁️ BigQuery notebooks → 13 ⚡ → 14 ⚡ | ≈ 6–7 weeks |

The ⚡ marks sit inside the full sequence, so switching from express to full later costs nothing. ☁️ notebooks are always optional.

## 🏆 Capstone projects

See [`capstones/README.md`](capstones/README.md) for the four cross-folder capstone projects (**A. nano-ChatGPT on a laptop**, **B. Support Copilot**, **C. "Ask this repo"**, and **D. Analytics copilot on BigQuery**) and the shared grading rubric.

## 📓 How every notebook works

| Section | What you do |
| :--- | :--- |
| Header card | Goals, time, measured `FAST_MODE` CPU runtime, prerequisites, which `uv sync --group` to run |
| 🧠 Intuition | One picture, one analogy, no jargon |
| 🔮 Predict | Write down a guess *before* running the experiment |
| 🛠️ Build | Implement the idea from scratch in small, tested NumPy functions |
| 🔬 Verify | Prove parity with the library (`learnkit.assert_close`) |
| 🎛️ Play | Turn the knobs (sliders, sweeps) |
| 💥 Break-it lab | A seeded failure → diagnosis → fix |
| 🏭 Production | Where the concept shows up in LLM, RAG, agent and data systems — with key takeaways |
| ✅ Self-check | Questions + 🧩 challenges (solutions in each folder's `challenges/solutions/`) |
| 📚 Go deeper | Official documentation, papers and a NotebookLM study prompt |

Notebooks are committed **with outputs**, so they read well on GitHub before you run anything.

## 🧰 Shared tooling

| Path | What it is |
| :--- | :--- |
| [`shared/learnkit/`](shared/learnkit/) | Tiny helper package: `setup()` / seeding, `colab_setup()` remote Colab bootstrap, `gcp.preflight()` hybrid `# @param` + `.env` cloud config, parity checks and `expect_failure`, bootstrap CIs, latency/token/cost meters, plotting style, cached dataset loaders and synthetic datasets (support tickets, PII samples, a messy web crawl), and `learnkit.llm()` — one interface over an offline **fixture** backend (default), a small **local** Hugging Face model and the **Gemini** API (model name from `.env`) |
| [`shared/tools/`](shared/tools/) | `py2nb.py` (percent-format source ↔ notebook), `execute_notebooks.py` (headless execution with saved outputs), `lint_notebooks.py` (quality gates, incl. the ⚡ standalone check), `check_links.py` |
| [`shared/templates/`](shared/templates/) | The notebook template, the folder README template and the [authoring guide](shared/templates/AUTHORING.md) (paired with the [`.gemini/skills/repo-notebook-creator/`](../.gemini/skills/repo-notebook-creator/SKILL.md) workspace skill) |
| [`shared/fixtures/llm/`](shared/fixtures/llm/) | Recorded and synthetic LLM responses, so notebooks that "call an LLM" run offline and in CI |

## ✅ Running the checks

```bash
cd learning
uv run pytest -q                       # learnkit + tools unit tests
uv run ruff check shared
# Execute a folder's notebooks headlessly (☁️ notebooks need credentials and are excluded)
FAST_MODE=1 uv run --all-groups pytest --nbmake --nbmake-timeout=900 -n 4 --ignore-glob="*scale_on_gcp*" 01-exploratory-data-analysis
uv run python shared/tools/lint_notebooks.py 01-exploratory-data-analysis
uv run python shared/tools/lint_notebooks.py --run-express-isolated 01-exploratory-data-analysis   # ⚡ notebooks run alone
uv run python shared/tools/check_links.py .
```

## 🔐 Safety and cost

- **Secrets stay local:** `.env` is git-ignored; only [`.env.example`](.env.example) (placeholders) is committed. Google Cloud access uses Application Default Credentials.
- **No surprise bills:** core notebooks never call a paid API by default (`LEARNKIT_LLM_BACKEND=fixture`). ☁️ notebooks run a pre-flight check, cap BigQuery bytes billed, label every resource with `learning-folder` and end with a cleanup cell that verifies deletion.
- **Model IDs are configuration:** Gemini and embedding model names come only from `GEMINI_MODEL` / `EMBEDDING_MODEL` in `.env`.
- **Safe loading:** safetensors and `torch.load(weights_only=True)` for PyTorch, `skops` instead of pickle for scikit-learn; local servers bind `127.0.0.1`.

## 🔗 How this differs from `workshops/`

[`workshops/`](../workshops/) teach a product or library API end to end. `learning/` teaches **concepts from first principles** and keeps asking two questions: *"How does this work, step by step in code?"* and *"Where does an AI engineer use it in LLM, RAG, agent and production systems?"* Workshops and [`demos/`](../demos/) appear as optional "go deeper" links — never as prerequisites.
