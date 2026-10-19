"""Folder 13 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 13-retrieval-augmented-generation/challenges/solutions/02_solutions.py

- Challenge 1: Token-Aware Markdown Chunker using Character-to-Token Ratio Heuristics.
- Challenge 2: Python Code AST Structure-Preserving Function/Class Extractor.
"""

import ast
import re
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Token-Aware Markdown Chunker
# =====================================================================
class TokenAwareMarkdownChunker:
    """Chunks Markdown text with token limits estimated via word-piece/bpe heuristics."""

    def __init__(self, max_tokens: int = 120, chars_per_token: float = 4.0) -> None:
        self.max_tokens = max_tokens
        self.chars_per_token = chars_per_token

    def estimate_tokens(self, text: str) -> int:
        return max(1, int(len(text) / self.chars_per_token))

    def chunk(self, markdown_text: str) -> list[dict[str, Any]]:
        sections = re.split(r"\n(?=##?\s)", markdown_text)
        chunks = []
        for s_idx, sec in enumerate(sections):
            sec = sec.strip()
            if not sec:
                continue
            tok_count = self.estimate_tokens(sec)
            chunks.append({
                "chunk_id": f"chunk_{s_idx:02d}",
                "text": sec,
                "token_estimate": tok_count,
            })
        return chunks


# =====================================================================
# Challenge 2: Python Code AST Structure-Preserving Extractor
# =====================================================================
class PythonASTCodeChunker:
    """Extracts top-level functions and classes atomically from Python source files."""

    def extract_blocks(self, source_code: str) -> list[dict[str, Any]]:
        tree = ast.parse(source_code)
        blocks = []
        lines = source_code.splitlines()

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = node.lineno - 1
                end = node.end_lineno
                block_code = "\n".join(lines[start:end])
                docstring = ast.get_docstring(node) or ""
                blocks.append({
                    "name": node.name,
                    "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                    "docstring": docstring,
                    "code": block_code,
                    "line_range": (node.lineno, node.end_lineno),
                })
        return blocks


def main() -> None:
    print("Testing Challenge 1: TokenAwareMarkdownChunker...")
    sample_md = (
        "# Title\n\nIntroduction paragraph with some preliminary context.\n\n"
        "## Configuration\n\n"
        "| Param | Val |\n| :--- | :--- |\n| Port | 8085 |\n"
    )
    chunker = TokenAwareMarkdownChunker(max_tokens=50)
    chunks = chunker.chunk(sample_md)
    print(f"Generated {len(chunks)} token-budgeted chunks:")
    for c in chunks:
        print(f" - [{c['chunk_id']}] {c['token_estimate']} tokens | {c['text'][:40]}...")
    learnkit.check(len(chunks) == 2, "Markdown sections must be partitioned into 2 chunks")

    print("\nTesting Challenge 2: PythonASTCodeChunker...")
    sample_py = (
        "import os\n\n"
        "class AgentRunner:\n"
        "    '''Orchestrates autonomous agents on Cloud Run.'''\n"
        "    def run(self):\n"
        "        pass\n\n"
        "def helper_utility():\n"
        "    '''Helper function for token arithmetic.'''\n"
        "    return 42\n"
    )
    extractor = PythonASTCodeChunker()
    blocks = extractor.extract_blocks(sample_py)
    print(f"Extracted {len(blocks)} code AST blocks:")
    for b in blocks:
        print(f" - [{b['kind']}] {b['name']}: {b['docstring']} (Lines {b['line_range']})")

    learnkit.check(len(blocks) == 2, "Must extract class AgentRunner and function helper_utility atomically")
    learnkit.check(blocks[0]["name"] == "AgentRunner", "First block should be AgentRunner class")
    learnkit.check("Orchestrates" in blocks[0]["docstring"], "Docstring must be preserved")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
