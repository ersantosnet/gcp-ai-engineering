"""Unit tests for tools/check_markdown.py."""

from __future__ import annotations

import json
from pathlib import Path

from tools import check_markdown

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_negative_markdown_fixture_fails_all_guards() -> None:
    errors = check_markdown.check_markdown_file(FIXTURES_DIR / "bad_markdown.md")
    joined = "\n".join(errors)
    assert "****" in joined
    assert "**— " in joined
    assert "[668, 675]" in joined
    assert "CommonMark-stripped `\\&`" in joined
    assert "CommonMark-stripped `\\%`" in joined
    assert "CommonMark-stripped `\\{` or `\\}`" in joined
    assert "CommonMark-stripped `\\`" in joined or "CommonMark-stripped `\\_" in joined
    assert "CommonMark-stripped `\\|`" in joined
    assert "punctuation spacing escape" in joined
    assert "`\\$` inside math" in joined
    assert "dangling operator" in joined
    assert "bare `frac{`" in joined
    assert "unescaped currency `$` collision" in joined
    assert "unescaped `($$)`" in joined
    assert "unknown raw HTML tag `<FLOAT64>`" in joined
    assert "GFM table column mismatch" in joined
    assert "invalid GFM alert type" in joined
    assert "raw `<Double>` angle brackets inside Mermaid label" in joined
    assert "unquoted special chars in Mermaid rect node" in joined


def test_documentation_theme_and_adk_ml_boilerplate_detected() -> None:
    fake_adk_path = Path("workshops/google-adk-basics/01_hello/README.md")
    md = "# Lesson\nDocumentation Theme\nWatch out for uncalibrated outputs and data leakage.\n"
    errors = check_markdown.check_markdown_text(md, fake_adk_path)
    joined = "\n".join(errors)
    assert "Documentation Theme" in joined
    assert "copy-pasted ML boilerplate" in joined


def test_clean_markdown_passes() -> None:
    clean_md = (
        "# Clean Lesson\n\n"
        "> [!NOTE]\n"
        "> **Theme:** Multi-Agent Systems\n\n"
        "Normal prose with `code[0, 1]` inside backticks.\n"
        "Math intervals $T(k) \\in [0, 1]$ and $n \\in [50, 800]$ and standalone $\\ge$ pass.\n"
        "Escaped currency \\$0.10 per million tokens and \\$118 raw against \\$13 cleaned pass.\n"
        "Portable TeX: $\\lbrace 0, 1 \\rbrace$, $\\Vert x \\Vert_2$, $q(z \\mid x)$, $1{,}000$, and $2p(1-p)$.\n\n"
        "$$\n"
        "f(x) = \\begin{cases} 1 & \\text{if } x \\ge 0 \\cr 0 & \\text{otherwise} \\end{cases}\n"
        "$$\n\n"
        "| Header 1 | Header 2 |\n"
        "| :--- | :--- |\n"
        "| `a \\| b` | $\\pi_\\theta(y \\mid x)$ |\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        '    subgraph S1["Group"]\n'
        '        A["Spark Array&lt;Double&gt;<br/><b>ok</b>"] --> B["Pipeline(stages=[Imputer])"]\n'
        "    end\n"
        "```\n"
    )
    errors = check_markdown.check_markdown_text(clean_md, Path("workshops/google-adk-basics/README.md"))
    assert errors == []


def test_control_chars_and_tab_latex_detected() -> None:
    md = "Corrupted math: $\x07lpha$, $\x08eta$, $\x0b$, $\x0crac{1}{2}$, and $\times$ with $\text{ms}$ and $\to$.\n"
    errors = check_markdown.check_markdown_text(md, Path("doc.md"))
    joined = "\n".join(errors)
    assert "`\\a`" in joined
    assert "`\\b`" in joined
    assert "`\\v`" in joined
    assert "`\\f`" in joined
    assert "`\\t` tab character corrupting LaTeX" in joined


def test_gfm_math_and_piecewise_single_line_row_break_detected() -> None:
    md = (
        "Single line cases: $$\\begin{cases} 1 \\\\ 0 \\end{cases}$$\n"
        "Bare amp outside align: $a & b$ and inside text: $$\\begin{aligned} \\text{a & b} \\end{aligned}$$\n"
        "Bare percent and hash: $50%$ and $x # y$ and unbalanced ${x$ and $\\begin{aligned} x \\end{matrix}$.\n"
        "Unclosed display math: $$x + y\n"
    )
    errors = check_markdown.check_markdown_text(md, Path("doc.md"))
    joined = "\n".join(errors)
    assert "single `\\\\` row break" in joined
    assert "bare `&` in math outside alignment" in joined
    assert "bare `&` inside `\\text{a & b}`" in joined
    assert "bare `%` comment in math" in joined
    assert "bare `#` macro parameter in math" in joined
    assert "unbalanced `{` / `}` braces" in joined
    assert "mismatched `\\begin` / `\\end`" in joined
    assert "unclosed `$$` display math" in joined


def test_fences_alerts_and_mermaid_guards() -> None:
    nested_fence_md = "```markdown\n```python\nx = 1\n```\n```\n"
    fence_errors = "\n".join(check_markdown.check_markdown_text(nested_fence_md, Path("fence.md")))
    assert "code fence collision prematurely closed" in fence_errors

    unclosed_fence_md = "```python\nx = 1\n"
    unclosed_errors = "\n".join(check_markdown.check_markdown_text(unclosed_fence_md, Path("unclosed.md")))
    assert "unclosed fenced code block" in unclosed_errors

    md = (
        "> [!WARNING] Same-line text not allowed\n\n"
        "> [!TIP]\n"
        "Missing blockquote continuation.\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        "    subgraph S1\n"
        '    A["Unbalanced quote] --> B\n'
        "    B -->|unquoted (edge)| C(Unquoted (round))\n"
        "    D{Unquoted (diamond)} --> end\n"
        "```\n\n"
        "```mermaid\n"
        "sequenceDiagram\n"
        "    Alice->>Bob: Hello; world\n"
        "```\n"
    )
    errors = check_markdown.check_markdown_text(md, Path("doc.md"))
    joined = "\n".join(errors)
    assert "same-line text after GFM alert" in joined
    assert "missing `>` continuation line" in joined
    assert "mismatched Mermaid `subgraph`" in joined
    assert "unbalanced quotes in Mermaid" in joined
    assert "unquoted special chars in Mermaid edge label" in joined
    assert "unquoted special chars in Mermaid round node" in joined
    assert "unquoted special chars in Mermaid diamond node" in joined
    assert "reserved `end` node ID in Mermaid" in joined
    assert "unescaped `;` in Mermaid sequenceDiagram" in joined


def test_notebook_markdown_cell_scanning(tmp_path: Path) -> None:
    nb_path = tmp_path / "sample.ipynb"
    nb = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {
                "id": "cell-0",
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# Title\n",
                    "Math with bare frac: $frac{1}{2}$ and currency ($10) vs ($20) and $\\$5$.\n",
                    "Display math with escaped dollar: $$\\$100$$\n",
                ],
            }
        ],
    }
    nb_path.write_text(json.dumps(nb, indent=1), encoding="utf-8")
    errors = check_markdown.check_markdown_file(nb_path)
    joined = "\n".join(errors)
    assert f"{nb_path}#cell-0:2" in joined
    assert f"{nb_path}#cell-0:3" in joined
    assert "bare `frac{`" in joined
    assert "unescaped currency `$` collision" in joined
    assert "Found `\\$` inside math expression (`\\$5`)" in joined
    assert "Found `\\$` inside math expression (`\\$100`)" in joined


from tests.conftest import make_unittest_loader  # noqa: E402

load_tests = make_unittest_loader(__file__)

