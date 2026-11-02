#!/usr/bin/env python3
"""Deterministic notebook scaffolder and header-boilerplate upgrader for gcp-ai-engineering.

Supports 5 profiles:
  * learning-cpu      -> learning/.authoring/<folder>/<stem>.py + learning/<folder>/<stem>.ipynb
  * learning-express  -> same with express=True, ⚡ in H1, Q17 standalone structure
  * learning-cloud    -> *scale_on_gcp*.ipynb with 4 GCP badges, # @param + learnkit.gcp.preflight, cleanup
  * workshop-local    -> standalone workshops/ or demos/ .ipynb with 2 badges + Dual-Mode Colab/uv setup
  * workshop-gcp      -> standalone workshops/ or demos/ .ipynb with 4 GCP badges + Colab auth/# @param preflight

Also supports --upgrade-boilerplate to non-destructively add/refresh Cell 0 (Apache-2.0 License + LinkedIn)
and Cell 1 (Launch Badges + clickable Eri Santos LinkedIn line) on any existing .ipynb file.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Sequence
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

PROFILES = (
    "learning-cpu",
    "learning-express",
    "learning-cloud",
    "workshop-local",
    "workshop-gcp",
)

DEFAULT_REPO_SLUG = "ersantosnet/gcp-ai-engineering"
DEFAULT_BRANCH = "main"
AUTHOR_NAME = "Eri Santos"
AUTHOR_LINKEDIN = "https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/"
AUTHOR_MARKDOWN = f"**Author:** [{AUTHOR_NAME}]({AUTHOR_LINKEDIN})"

COLAB_ICON_URL = "https://www.gstatic.com/pantheon/images/bigquery/welcome_page/colab-logo.svg"
COLAB_ENTERPRISE_ICON_URL = (
    "https://lh3.googleusercontent.com/JmcxdQi-qOpctIvWKgPtrzZdJJK-J3sWE1RsfjZNwshCFgE_9fULcNpuXYTilIR2hjwN"
)
WORKBENCH_ICON_URL = "https://storage.googleapis.com/github-repo/workbench-icon.svg"
BIGQUERY_STUDIO_ICON_URL = "https://www.gstatic.com/images/branding/gcpiconscolors/bigquery/v1/32px.svg"
GITHUB_ICON_URL = (
    "https://raw.githubusercontent.com/googleapis/python-bigquery-dataframes/refs/heads/main/third_party/logo/github-logo.png"
)

LICENSE_CELL_SOURCE = (
    "# @title Copyright & License (click to expand)\n"
    f"# Copyright 2026 {AUTHOR_NAME} ({AUTHOR_LINKEDIN})\n"
    "#\n"
    '# Licensed under the Apache License, Version 2.0 (the "License");\n'
    "# you may not use this file except in compliance with the License.\n"
    "# You may obtain a copy of the License at\n"
    "#\n"
    "#     https://www.apache.org/licenses/LICENSE-2.0\n"
    "#\n"
    "# Unless required by applicable law or agreed to in writing, software\n"
    '# distributed under the License is distributed on an "AS IS" BASIS,\n'
    "# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    "# See the License for the specific language governing permissions and\n"
    "# limitations under the License."
)

HEADER_BADGE_BLOCK_RE = re.compile(
    r"\n*<table>\s*<tr>.*?</tr>\s*</table>\s*(?:\n+\*\*Author:\*\*[^\n]+)?\n*",
    re.DOTALL,
)


def _detect_repo_root() -> Path:
    here = Path(__file__).resolve()
    # .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py -> repo root is parents[4]
    if len(here.parents) >= 5 and (here.parents[4] / "AGENTS.md").is_file():
        return here.parents[4]
    return Path.cwd().resolve()


def build_badge_table(
    rel_repo_path: str,
    *,
    cloud: bool = False,
    bigquery_studio: bool = False,
    repo_slug: str = DEFAULT_REPO_SLUG,
    branch: str = DEFAULT_BRANCH,
) -> str:
    rel = rel_repo_path.lstrip("/")
    colab_url = f"https://colab.research.google.com/github/{repo_slug}/blob/{branch}/{rel}"
    github_url = f"https://github.com/{repo_slug}/blob/{branch}/{rel}"
    raw_url = f"https://raw.githubusercontent.com/{repo_slug}/{branch}/{rel}"
    encoded_raw = urllib.parse.quote(raw_url, safe=":")

    items: list[tuple[str, str, str, str]] = [
        (colab_url, COLAB_ICON_URL, "Google Colaboratory logo", "Open in Colab"),
    ]
    if cloud:
        items.append((
            f"https://console.cloud.google.com/vertex-ai/colab/import/{encoded_raw}",
            COLAB_ENTERPRISE_ICON_URL,
            "Google Cloud Colab Enterprise logo",
            "Open in Colab Enterprise",
        ))
        items.append((
            f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={raw_url}",
            WORKBENCH_ICON_URL,
            "Vertex AI Workbench logo",
            "Open in Vertex AI Workbench",
        ))
    if bigquery_studio:
        items.append((
            f"https://console.cloud.google.com/bigquery/import?url={raw_url}",
            BIGQUERY_STUDIO_ICON_URL,
            "BigQuery Studio logo",
            "Open in BigQuery Studio",
        ))
    items.append((github_url, GITHUB_ICON_URL, "GitHub logo", "View on GitHub"))

    cells_html = [
        '    <td style="text-align: center">\n'
        f'      <a href="{href}">\n'
        f'        <img width="32px" src="{icon}" alt="{alt}"><br>{label}\n'
        "      </a>\n"
        "    </td>"
        for href, icon, alt, label in items
    ]
    return "<table>\n  <tr>\n" + "\n".join(cells_html) + "\n  </tr>\n</table>"


def _comment_markdown(md_text: str) -> str:
    return "\n".join(f"# {ln}" if ln else "#" for ln in md_text.splitlines())


def _build_learning_colab_bootstrap(folder_name: str, groups: Sequence[str], repo_slug: str) -> str:
    sparse_paths = [
        '"learning/pyproject.toml"',
        '"learning/.env.example"',
        '"learning/shared"',
    ]
    if folder_name:
        sparse_paths.append(f'"learning/{folder_name}"')
    sparse_args = ", ".join(sparse_paths)
    return (
        "# Setup — Colab bootstrap (no-op locally) + import learnkit FIRST (points caches at learning/.cache)\n"
        "import sys\n"
        "\n"
        'if "google.colab" in sys.modules and "/content/_gcp_ai_eng/learning/shared" not in sys.path:\n'
        "    import shutil\n"
        "    import subprocess\n"
        "\n"
        '    _git = shutil.which("git") or "/usr/bin/git"\n'
        "    subprocess.run(  # noqa: S603\n"
        '        [_git, "clone", "--depth=1", "--filter=blob:none", "--sparse",\n'
        f'         "https://github.com/{repo_slug}.git", "/content/_gcp_ai_eng"],\n'
        "        check=False,\n"
        "    )\n"
        "    subprocess.run(  # noqa: S603\n"
        '        [_git, "-C", "/content/_gcp_ai_eng", "sparse-checkout", "set",\n'
        f"         {sparse_args}],\n"
        "        check=False,\n"
        "    )\n"
        '    sys.path.insert(0, "/content/_gcp_ai_eng/learning/shared")\n'
        "\n"
        "import learnkit  # noqa: I001\n"
        "\n"
        f'learnkit.colab_setup(folder="{folder_name}", groups={json.dumps(list(groups))})'
    )


def _build_learning_percent_source(
    *,
    profile: str,
    rel_repo_path: str,
    folder_name: str,
    nb_number: int,
    title: str,
    groups: list[str],
    minutes: int,
    bigquery_studio: bool,
    repo_slug: str,
) -> str:
    is_express = profile == "learning-express"
    is_cloud = profile == "learning-cloud"
    folder_num = folder_name.split("-", 1)[0]
    effective_groups = list(groups)
    if is_cloud and "gcp" not in effective_groups:
        effective_groups.append("gcp")

    meta = {
        "folder": folder_num,
        "number": nb_number,
        "title": title,
        "express": is_express,
        "cloud": is_cloud,
        "minutes": minutes,
        "groups": effective_groups,
    }
    suffix = " ⚡" if is_express else (" ☁️" if is_cloud else "")
    badges = build_badge_table(
        rel_repo_path,
        cloud=is_cloud,
        bigquery_studio=bigquery_studio,
        repo_slug=repo_slug,
    )
    install_cmd = (
        f"`uv sync --group {effective_groups[0]}`" if effective_groups else "`uv sync`"
    )

    header_md = (
        f"# {nb_number:02d} · {title}{suffix}\n\n"
        f"{badges}\n\n"
        f"{AUTHOR_MARKDOWN}\n\n"
        f"> **Promise:** describe in one concrete sentence what the learner will build and verify.\n\n"
        "| | |\n"
        "| :--- | :--- |\n"
        "| 🎯 **Goals** | 1) understand the intuition · 2) implement and verify · 3) connect to production AI systems |\n"
        f"| ⏱️ **Time** | ≈ {minutes} min reading + doing · measured FAST_MODE run: ≈ 1 min |\n"
        "| 💻 **Compute** | `FAST_MODE=1` finishes in ≤ 10 min on CPU (☁️ requires GCP credentials when run live) |\n"
        f"| 📋 **Prerequisites** | Folder {folder_num} fundamentals (zero cross-notebook file dependencies) |\n"
        f"| 📦 **Install** | From `learning/`: {install_cmd} (or `uv sync --all-groups`) |\n"
        "| 🚀 **FAST_MODE** | `FAST_MODE=1` (default) subsamples data for fast iteration; `FAST_MODE=0` runs full scale |"
    )
    bootstrap = _build_learning_colab_bootstrap(folder_name, effective_groups, repo_slug)

    parts: list[str] = [
        f"# learning-meta: {json.dumps(meta, ensure_ascii=False)}",
        '# %% tags=["license"]',
        LICENSE_CELL_SOURCE,
        "",
        "# %% [markdown]",
        _comment_markdown(header_md),
        "",
        "# %%",
        bootstrap,
    ]
    if not is_cloud:
        parts.extend([
            "import matplotlib.pyplot as plt",
            "import numpy as np",
        ])
    parts.extend([
        "",
        "rng = learnkit.setup()",
        "FAST_MODE = learnkit.FAST_MODE",
        "",
    ])

    if is_cloud:
        parts.extend([
            "# %% [markdown]",
            _comment_markdown(
                "## 🧠 Intuition\n\n"
                "Explain what scaling this workflow to managed Google Cloud infrastructure unlocks compared to single-node CPU execution.\n\n"
                "## ✈️ Pre-flight\n\n"
                "Authenticate (in Colab), resolve `PROJECT_ID` and `LOCATION` from `# @param` or `learning/.env`, "
                "enforce `maximum_bytes_billed`, and attach `learning-folder` cost-attribution labels."
            ),
            "",
            '# %% tags=["preflight"]',
            "# ✈️ Google Cloud & Colab Pre-flight",
            "import os",
            "import secrets",
            "import sys",
            "",
            'if "google.colab" in sys.modules:',
            "    from google.colab import auth",
            "",
            "    auth.authenticate_user()",
            "",
            'PROJECT_ID = "[your-project-id]"  # @param {type: "string", placeholder: "[your-project-id]", isTemplate: true}',
            'LOCATION = "[your-gcp-location]"  # @param {type: "string", placeholder: "us-central1", isTemplate: true}',
            "",
            "gcp_cfg = learnkit.gcp.preflight(",
            f'    folder="{folder_num}",',
            "    project_id=PROJECT_ID,",
            "    location=LOCATION,",
            '    default_location="us-central1",',
            ")",
            'GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "model-placeholder")',
            "RUN_SUFFIX = secrets.token_hex(3)",
            f'RESOURCE_LABELS = {{"learning-folder": "{folder_num}", "learning-run": RUN_SUFFIX}}',
            "maximum_bytes_billed = 1 * 1024**3  # 1 GiB BigQuery safety cap",
            'print(f"Labels: {RESOURCE_LABELS} · maximum_bytes_billed={maximum_bytes_billed:,}")',
            "",
            "# %% [markdown]",
            _comment_markdown(
                "## 🛠️ Managed Cloud Workflow\n\n"
                "Implement the Google Cloud step-by-step workflow here (reading model IDs from environment variables).\n\n"
                "## 🧹 Cleanup\n\n"
                "Delete every temporary cloud resource created in this run and verify deletion."
            ),
            "",
            '# %% tags=["cleanup"]',
            "# Delete temporary cloud artifacts created with RUN_SUFFIX and confirm cleanup",
            'print(f"🧹 Verified cleanup for run suffix: {RUN_SUFFIX}")',
            "",
            "# %% [markdown]",
            _comment_markdown(
                "## 📚 Go deeper\n\n"
                "| Resource | Why read it |\n"
                "| :--- | :--- |\n"
                "| [Google Cloud Documentation](https://cloud.google.com/docs) | Official product guides and API reference |"
            ),
        ])
    else:
        parts.extend([
            "# %% [markdown]",
            _comment_markdown(
                "## 🧠 Intuition\n\n"
                "Introduce the core mental model with one concrete picture before equations.\n"
            ),
            "",
            "# %%",
            "xs = np.linspace(-2.0, 2.0, 100)",
            "fig, ax = plt.subplots(figsize=(6, 3))",
            'ax.plot(xs, xs**2, label="$f(x) = x^2$")',
            'ax.set_title("Core Intuition")',
            "ax.legend()",
            "plt.show()",
            "",
            "# %% [markdown]",
            _comment_markdown(
                "**What to notice:** interpret the figure quantitatively.\n\n"
                "## 🔮 Predict\n\n"
                "Write down what outcome you expect before running the from-scratch build."
            ),
            "",
            "# %%",
            'prediction = "Write your hypothesis here"',
            "",
            "# %% [markdown]",
            _comment_markdown("## 🛠️ Build it from scratch\n\nImplement the algorithm step-by-step in NumPy."),
            "",
            "# %%",
            "def reference_fn(values: np.ndarray) -> float:",
            "    arr = np.asarray(values, dtype=float)",
            "    return float(np.mean(arr**2))",
            "",
            "",
            "sample = rng.normal(size=64)",
            "score = reference_fn(sample)",
            'print(f"From-scratch score: {score:.6f}")',
            "",
            "# %% [markdown]",
            _comment_markdown("## 🔬 Verify against the library\n\nProve numerical parity against the reference library."),
            "",
            "# %%",
            "from sklearn.metrics import mean_squared_error",
            "",
            'learnkit.assert_close(score, mean_squared_error(np.zeros_like(sample), sample), rtol=1e-12, name="parity")',
            "",
            "# %% [markdown]",
            _comment_markdown("## 🎛️ Play\n\nRun a static parameter sweep (plus optional interactive slider)."),
            "",
            "# %%",
            "for scale in (0.25, 0.5, 1.0, 2.0):",
            '    print(f"scale={scale:.2f} -> {reference_fn(sample * scale):.4f}")',
            "",
            "# %% [markdown]",
            _comment_markdown("## 💥 Break-it lab\n\nTrigger a realistic failure mode, diagnose it, and fix it."),
            "",
            '# %% tags=["raises-exception"]',
            "mean_squared_error(sample, sample[:-1])",
            "",
            "# %% [markdown]",
            _comment_markdown("**Diagnosis & fix:** align array shapes before scoring."),
            "",
            "# %%",
            'with learnkit.expect_failure(ValueError, match="inconsistent numbers of samples"):',
            "    mean_squared_error(sample, sample[:-1])",
            "",
            "# %% [markdown]",
            _comment_markdown(
                "## 🏭 Where this shows up in production AI systems\n\n"
                "Connect the mechanism to production ML/LLM systems.\n\n"
                "### Key takeaways\n\n"
                "- Takeaway 1 grounded in the experiment above.\n"
                "- Takeaway 2.\n\n"
                "## ✅ Self-check\n\n"
                "1. What breaks when input assumptions are violated?\n"
                "2. How did we verify numerical parity?\n"
                "3. How does `FAST_MODE` trade speed for sample size?\n\n"
                "**Challenges** (see `challenges/solutions/`):\n\n"
                "- 🧩 **Challenge 1:** extend the from-scratch function.\n"
                "- 🧩 **Challenge 2:** benchmark on an additional slice.\n\n"
                "## 📚 Go deeper\n\n"
                "| Resource | Why read it |\n"
                "| :--- | :--- |\n"
                "| [scikit-learn User Guide](https://scikit-learn.org/stable/user_guide.html) | Reference implementation details |"
            ),
        ])
    return "\n".join(parts).rstrip() + "\n"


def _build_workshop_notebook(
    *,
    profile: str,
    nb_name: str,
    rel_repo_path: str,
    title: str,
    packages: list[str],
    bigquery_studio: bool,
    repo_slug: str,
) -> nbformat.NotebookNode:
    is_cloud = profile == "workshop-gcp"
    nb = new_notebook()
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python"}
    nb.metadata["colab"] = {"name": nb_name, "toc_visible": True}

    lic_cell = new_code_cell(LICENSE_CELL_SOURCE)
    lic_cell.metadata["tags"] = ["license"]
    lic_cell.metadata["cellView"] = "form"

    badges = build_badge_table(
        rel_repo_path,
        cloud=is_cloud,
        bigquery_studio=bigquery_studio,
        repo_slug=repo_slug,
    )
    header_cell = new_markdown_cell(
        f"# {title}\n\n"
        f"{badges}\n\n"
        f"{AUTHOR_MARKDOWN}\n\n"
        "> **Overview:** Hands-on interactive notebook for `gcp-ai-engineering`.\n\n"
        "### Learning Objectives\n"
        "1. Understand the architectural pattern and core API primitives.\n"
        "2. Implement and validate a reproducible workflow.\n"
        "3. Apply production security, FinOps, and governance best practices."
    )

    pkgs = packages or (
        ["google-genai", "google-cloud-bigquery"] if is_cloud else ["numpy", "pandas", "matplotlib", "scikit-learn"]
    )
    pkgs_json = json.dumps(pkgs)
    setup_lines = [
        "# Dual-Mode Environment Setup (0.00 ms no-op locally under uv; installs missing packages in Colab)",
        "import random",
        "import sys",
        "",
        'if "google.colab" in sys.modules:',
        "    import subprocess",
        "",
        f"    subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', *{pkgs_json}], check=True)  # noqa: S603",
        "",
        "SEED = 42",
        "random.seed(SEED)",
        'print(f"Environment ready · Python {sys.version.split()[0]} · seed={SEED}")',
    ]
    setup_cell = new_code_cell("\n".join(setup_lines))

    cells = [lic_cell, header_cell, setup_cell]

    if is_cloud:
        cells.extend([
            new_markdown_cell(
                "## 1. Google Cloud Authentication & Pre-Flight Configuration\n\n"
                "Fill in `PROJECT_ID` and `LOCATION` in Colab / Workbench form fields, or set them in a local `.env` file."
            ),
            new_code_cell(
                "import os\n"
                "import sys\n"
                "\n"
                'if "google.colab" in sys.modules:\n'
                "    from google.colab import auth\n"
                "\n"
                "    auth.authenticate_user()\n"
                "\n"
                'PROJECT_ID = "[your-project-id]"  # @param {type: "string", placeholder: "[your-project-id]", isTemplate: true}\n'
                'LOCATION = "[your-gcp-location]"  # @param {type: "string", placeholder: "us-central1", isTemplate: true}\n'
                "\n"
                'if PROJECT_ID in {"", "[your-project-id]"}:\n'
                '    PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "my-project-id")\n'
                'if LOCATION in {"", "[your-gcp-location]"}:\n'
                '    LOCATION = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")\n'
                'GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "model-placeholder")\n'
                "maximum_bytes_billed = 1 * 1024**3  # 1 GiB BigQuery query cap\n"
                "_masked = PROJECT_ID if PROJECT_ID == 'my-project-id' else f'{PROJECT_ID[:3]}***{PROJECT_ID[-2:]}'\n"
                'print(f"GCP configured · project={_masked} · location={LOCATION}")',
                metadata={"tags": ["preflight"]},
            ),
        ])

    cells.extend([
        new_markdown_cell("## 2. Core Implementation\n\nAdd step-by-step cells and quantitative verification below."),
        new_code_cell('# Implementation cell\nresult = {"status": "ok"}\nprint(result)'),
        new_markdown_cell(
            "## 3. Cleanup & Official Documentation\n\n"
            "- [Google Cloud Documentation](https://cloud.google.com/docs)"
        ),
    ])
    if is_cloud:
        cells.append(
            new_code_cell('# Cleanup temporary cloud resources\nprint("Cleanup complete.")', metadata={"tags": ["cleanup"]})
        )

    nb.cells = cells
    nbformat.validate(nb)
    return nb


def upgrade_existing_notebook(
    nb_path: Path,
    *,
    repo_root: Path,
    cloud: bool | None = None,
    bigquery_studio: bool = False,
    repo_slug: str = DEFAULT_REPO_SLUG,
) -> None:
    nb = nbformat.read(nb_path, as_version=4)
    rel_repo_path = (
        nb_path.resolve().relative_to(repo_root.resolve()).as_posix()
        if nb_path.resolve().is_relative_to(repo_root.resolve())
        else nb_path.name
    )
    is_cloud = cloud if cloud is not None else ("scale_on_gcp" in nb_path.name)
    nb.metadata["colab"] = {"name": nb_path.name, "toc_visible": True}

    lic_cell = new_code_cell(LICENSE_CELL_SOURCE)
    lic_cell.metadata["tags"] = ["license"]
    lic_cell.metadata["cellView"] = "form"
    if nb.cells and nb.cells[0].cell_type == "code" and "license" in nb.cells[0].metadata.get("tags", []):
        nb.cells[0] = lic_cell
    else:
        nb.cells.insert(0, lic_cell)

    if len(nb.cells) > 1 and nb.cells[1].cell_type == "markdown":
        cleaned = HEADER_BADGE_BLOCK_RE.sub("\n\n", nb.cells[1].source)
        lines = cleaned.splitlines()
        h1_idx = next((i for i, ln in enumerate(lines) if ln.startswith("# ")), 0)
        badges = build_badge_table(
            rel_repo_path,
            cloud=is_cloud,
            bigquery_studio=bigquery_studio,
            repo_slug=repo_slug,
        )
        head = lines[: h1_idx + 1]
        tail = lines[h1_idx + 1 :]
        while tail and not tail[0].strip():
            tail.pop(0)
        nb.cells[1].source = (
            "\n".join(head) + f"\n\n{badges}\n\n{AUTHOR_MARKDOWN}\n" + ("\n" + "\n".join(tail) if tail else "")
        ).rstrip()

    nbformat.validate(nb)
    nbformat.write(nb, nb_path)


def _run_verification(nb_path: Path, repo_root: Path) -> None:
    learning_root = repo_root / "learning"
    fallback_learning = _detect_repo_root() / "learning"
    tools_dir = learning_root / "shared" / "tools"
    if not (tools_dir / "lint_notebooks.py").is_file():
        tools_dir = fallback_learning / "shared" / "tools"
    if nb_path.resolve().is_relative_to(learning_root.resolve()) and (tools_dir / "lint_notebooks.py").is_file():
        subprocess.run(  # noqa: S603
            [sys.executable, str(tools_dir / "lint_notebooks.py"), "--allow-unexecuted", str(nb_path)],
            check=True,
        )
    if (tools_dir / "check_links.py").is_file():
        subprocess.run(  # noqa: S603
            [sys.executable, str(tools_dir / "check_links.py"), str(nb_path)],
            check=True,
        )
    ruff_bin = learning_root / ".venv" / "bin" / "ruff"
    pyproject_cfg = learning_root / "pyproject.toml"
    if not ruff_bin.is_file():
        ruff_bin = fallback_learning / ".venv" / "bin" / "ruff"
    if not pyproject_cfg.is_file():
        pyproject_cfg = fallback_learning / "pyproject.toml"
    if ruff_bin.is_file():
        cfg_args = ["--config", str(pyproject_cfg)] if pyproject_cfg.is_file() else []
        subprocess.run(  # noqa: S603
            [str(ruff_bin), "check", *cfg_args, str(nb_path)],
            check=True,
        )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=PROFILES, help="notebook template profile")
    ap.add_argument("--upgrade-boilerplate", action="store_true", help="upgrade Cell 0 + Cell 1 on an existing .ipynb")
    ap.add_argument("--path", required=True, type=Path, help="target .ipynb path")
    ap.add_argument("--title", default="Untitled Notebook", help="H1 notebook title (without NN prefix)")
    ap.add_argument("--groups", default="", help="comma-separated uv dependency groups (learning-* profiles)")
    ap.add_argument("--packages", default="", help="comma-separated pip packages for Colab (workshop-* profiles)")
    ap.add_argument("--minutes", type=int, default=45, help="estimated reading + lab minutes")
    ap.add_argument("--bigquery-studio", action="store_true", help="include Open in BigQuery Studio badge")
    ap.add_argument("--cloud-badges", action="store_true", help="with --upgrade-boilerplate: emit 4 GCP badges")
    ap.add_argument("--repo-root", type=Path, default=None, help="override repository root path")
    ap.add_argument("--repo-slug", default=DEFAULT_REPO_SLUG, help="GitHub owner/repo slug for launch badges")
    ap.add_argument("--overwrite", action="store_true", help="overwrite existing target when scaffolding")
    ap.add_argument("--verify", action="store_true", help="run lint_notebooks, check_links, and ruff on output")
    args = ap.parse_args(argv)

    repo_root = (args.repo_root or _detect_repo_root()).resolve()
    nb_path = args.path if args.path.is_absolute() else (repo_root / args.path)
    nb_path = nb_path.resolve()

    if args.upgrade_boilerplate:
        if not nb_path.is_file():
            ap.error(f"--upgrade-boilerplate target does not exist: {nb_path}")
        upgrade_existing_notebook(
            nb_path,
            repo_root=repo_root,
            cloud=True if args.cloud_badges else None,
            bigquery_studio=args.bigquery_studio,
            repo_slug=args.repo_slug,
        )
        print(f"Upgraded boilerplate in {nb_path}")
        if args.verify:
            _run_verification(nb_path, repo_root)
        return 0

    if not args.profile:
        ap.error("--profile is required unless --upgrade-boilerplate is set")
    if nb_path.exists() and not args.overwrite:
        ap.error(f"Target already exists (pass --overwrite to replace): {nb_path}")

    rel_repo_path = (
        nb_path.relative_to(repo_root).as_posix()
        if nb_path.is_relative_to(repo_root)
        else nb_path.name
    )
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    packages = [p.strip() for p in args.packages.split(",") if p.strip()]

    nb_path.parent.mkdir(parents=True, exist_ok=True)

    if args.profile.startswith("learning-"):
        if args.profile == "learning-cloud" and "scale_on_gcp" not in nb_path.name:
            ap.error("learning-cloud notebooks must include 'scale_on_gcp' in the file name")
        m_num = re.match(r"^(\d{2})_", nb_path.name)
        if not m_num:
            ap.error("learning-* notebook file names must start with NN_snake_case.ipynb")
        nb_number = int(m_num.group(1))
        folder_name = nb_path.parent.name
        learning_root = nb_path.parents[1]

        percent_src = _build_learning_percent_source(
            profile=args.profile,
            rel_repo_path=rel_repo_path,
            folder_name=folder_name,
            nb_number=nb_number,
            title=args.title,
            groups=groups,
            minutes=args.minutes,
            bigquery_studio=args.bigquery_studio,
            repo_slug=args.repo_slug,
        )
        authoring_path = learning_root / ".authoring" / folder_name / f"{nb_path.stem}.py"
        authoring_path.parent.mkdir(parents=True, exist_ok=True)
        authoring_path.write_text(percent_src, encoding="utf-8")

        tools_dir = (repo_root / "learning" / "shared" / "tools")
        if not (tools_dir / "py2nb.py").is_file():
            tools_dir = Path(__file__).resolve().parents[4] / "learning" / "shared" / "tools"
        sys.path.insert(0, str(tools_dir))
        import py2nb  # noqa: E402

        nb = py2nb.py_to_notebook(percent_src, name=nb_path.name)
        nbformat.write(nb, nb_path)
        print(f"Scaffolded {authoring_path} -> {nb_path}")
    else:
        nb = _build_workshop_notebook(
            profile=args.profile,
            nb_name=nb_path.name,
            rel_repo_path=rel_repo_path,
            title=args.title,
            packages=packages,
            bigquery_studio=args.bigquery_studio,
            repo_slug=args.repo_slug,
        )
        nbformat.write(nb, nb_path)
        print(f"Scaffolded {nb_path}")

    if args.verify:
        _run_verification(nb_path, repo_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
