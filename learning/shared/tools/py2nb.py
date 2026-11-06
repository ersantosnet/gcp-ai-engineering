#!/usr/bin/env python3
"""Convert percent-format Python sources into Jupyter notebooks (and back).

Authoring format (a subset of the Jupytext "percent" format)::

    # learning-meta: {"folder": "01", "express": true}
    # %% [markdown]
    # # Title
    # Some *markdown* text.
    # %%
    import learnkit
    # %% tags=["raises-exception"]
    1 / 0

* ``# learning-meta: {...}`` lines before the first cell become ``metadata.learning`` (JSON).
* ``# %% [markdown]`` starts a Markdown cell; its lines must start with ``# `` (or be ``#``).
* ``# %%`` starts a code cell; ``tags=[...]`` (JSON list) sets cell tags on either kind.

Usage::

    uv run python shared/tools/py2nb.py SRC.py [SRC2.py ...] [-o OUT.ipynb | --outdir DIR]
    uv run python shared/tools/py2nb.py --reverse NOTEBOOK.ipynb -o SRC.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

CELL_RE = re.compile(r"^# %%(?P<rest>.*)$")
META_RE = re.compile(r"^# learning-meta:\s*(?P<json>\{.*\})\s*$")
KERNELSPEC = {"display_name": "Python 3 (learning)", "language": "python", "name": "python3"}


def _parse_header(rest: str) -> tuple[str, list[str]]:
    rest = rest.strip()
    kind = "code"
    if rest.startswith("[markdown]") or rest.startswith("[md]"):
        kind = "markdown"
        rest = rest.split("]", 1)[1].strip()
    tags: list[str] = []
    m = re.search(r"tags\s*=\s*(\[.*\])", rest)
    if m:
        tags = json.loads(m.group(1))
    return kind, tags


def py_to_notebook(source: str, *, name: str | None = None) -> nbformat.NotebookNode:
    """Parse percent-format ``source`` into a notebook node."""
    meta: dict = {}
    cells: list[tuple[str, list[str], list[str]]] = []
    current: tuple[str, list[str], list[str]] | None = None
    for line in source.splitlines():
        m = CELL_RE.match(line)
        if m:
            kind, tags = _parse_header(m.group("rest"))
            current = (kind, tags, [])
            cells.append(current)
            continue
        if current is None:
            mm = META_RE.match(line)
            if mm:
                meta.update(json.loads(mm.group("json")))
            continue
        current[2].append(line)

    nb = new_notebook()
    nb.metadata["kernelspec"] = dict(KERNELSPEC)
    nb.metadata["language_info"] = {"name": "python"}
    colab_meta: dict[str, object] = {"toc_visible": True}
    if name:
        colab_meta["name"] = name
    nb.metadata["colab"] = colab_meta
    if meta:
        nb.metadata["learning"] = meta
    for kind, tags, lines in cells:
        while lines and not lines[-1].strip():
            lines.pop()
        while lines and not lines[0].strip():
            lines.pop(0)
        if kind == "markdown":
            text_lines = []
            for ln in lines:
                if ln.startswith("# "):
                    text_lines.append(ln[2:])
                elif ln.strip() == "#":
                    text_lines.append("")
                elif not ln.strip():
                    text_lines.append("")
                else:
                    raise ValueError(f"Markdown line must start with '# ': {ln!r}")
            cell = new_markdown_cell("\n".join(text_lines))
        else:
            cell = new_code_cell("\n".join(lines))
            if "license" in tags or (lines and lines[0].startswith("# @title")):
                cell.metadata["cellView"] = "form"
        if tags:
            cell.metadata["tags"] = list(tags)
        nb.cells.append(cell)
    nbformat.validate(nb)
    return nb


def notebook_to_py(nb: nbformat.NotebookNode) -> str:
    """Inverse of :func:`py_to_notebook` (outputs are dropped)."""
    out: list[str] = []
    meta = nb.metadata.get("learning")
    if meta:
        out.append(f"# learning-meta: {json.dumps(meta, sort_keys=True, ensure_ascii=False)}")
    for cell in nb.cells:
        tags = cell.metadata.get("tags", [])
        tag_str = f" tags={json.dumps(tags)}" if tags else ""
        src_text = "".join(cell.source) if isinstance(cell.source, list) else cell.source
        if cell.cell_type == "markdown":
            out.append(f"# %% [markdown]{tag_str}")
            out.extend(("# " + ln) if ln else "#" for ln in src_text.splitlines())
        elif cell.cell_type == "code":
            out.append(f"# %%{tag_str}")
            out.extend(src_text.splitlines())
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", type=Path)
    ap.add_argument("-o", "--output", type=Path, help="output file (single source only)")
    ap.add_argument("--outdir", type=Path, help="write <stem>.ipynb (or .py) files into this directory")
    ap.add_argument("--reverse", action="store_true", help="convert .ipynb -> percent .py")
    args = ap.parse_args(argv)
    if args.output and len(args.sources) != 1:
        ap.error("-o/--output requires exactly one source")
    for src in args.sources:
        if args.reverse:
            nb = nbformat.read(src, as_version=4)
            dest = args.output or (args.outdir or src.parent) / (src.stem + ".py")
            dest.write_text(notebook_to_py(nb), encoding="utf-8")
        else:
            dest = args.output or (args.outdir or src.parent) / (src.stem + ".ipynb")
            nb = py_to_notebook(src.read_text(encoding="utf-8"), name=dest.name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            nbformat.write(nb, dest)
        print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
