#!/usr/bin/env python3
r"""Markdown, MathJax/KaTeX, GFM Table, Raw HTML & Mermaid Validator (`tools/check_markdown.py`).

Checks across all git-tracked `.md` files and `.ipynb` markdown cells (`path.ipynb#cell-N:line`):
1. Zero `Documentation Theme` find-and-replace corruption strings.
2. Zero `**— ` or `# — ` leading em-dash title artifacts.
3. Zero empty bold `****` artifacts.
4. Zero raw numeric NotebookLM citation brackets like `[668, 675]` outside code and math spans.
5. Zero `NotebookLM` mentions inside student-facing `workshops/**/*.{md,ipynb}` files.
6. Zero ML boilerplate mismatch phrases (`uncalibrated outputs`, `data leakage`) inside `workshops/google-adk-*` READMEs.
7. Code-fence integrity (no unclosed fences or nested 3-backtick fence collisions).
8. GFM Alert syntax (`> [!NOTE|TIP|IMPORTANT|WARNING|CAUTION]`, no same-line text, `>` continuation line).
9. Raw unknown `<tag>` HTML tags outside fenced code, inline code, HTML comments, autolinks, and math.
10. GFM Table column-count parity (splitting on unescaped `(?<!\\)\|` before inline code/math per `cmark-gfm` §4.10).
11. ASCII control-character LaTeX corruptions (`\x07`, `\x08`, `\x0b`, `\x0c`, and `\t` + LaTeX command suffixes).
12. GFM + MathJax/KaTeX integrity (unclosed `$$`, `($$)` slang, truncated binary operators, CommonMark-stripped escapes in `.md` math, bare `&`/`%`/`#`, `\$` inside math, bare `frac{`, unbalanced `{`/`}`, mismatched `\begin`/`\end`, table-pipe splits inside inline math, and unescaped currency `$` collisions).
13. Mermaid syntax & DOMPurify label hygiene (no literal `\n`, balanced `subgraph`/`end`, balanced quotes, no unquoted special chars in shapes/edges, no reserved `end` node IDs, no sequence-diagram `;`, and no raw `<Type>` tags inside quoted labels).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})([^\n]*)$")
INLINE_CODE_RE = re.compile(r"(`+)([^`]|(?!(?<!`)\1(?!`))`)*?\1")
MERMAID_BLOCK_RE = re.compile(r"```mermaid[ \t]*\n(.*?)```", re.DOTALL)
MATH_SPAN_RE = re.compile(
    r"(?<!\\)\$\$([\s\S]*?)(?<!\\)\$\$|(?<!\\)\$((?:\\\$|[^\$\n])+?)(?<!\\)\$"
)
RAW_CITATION_RE = re.compile(r"\[(\d{1,4}(?:\s*,\s*\d{1,4})+)\]")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
AUTOLINK_RE = re.compile(r"<(?:https?://|mailto:)[^>]+>")
RAW_TAG_RE = re.compile(r"</?([a-zA-Z][a-zA-Z0-9_\-\.]*)(?:\s[^>\n]*)?>")
SEP_CELL_RE = re.compile(r"^\s*:?-{2,}:?\s*$")
DANGLING_OP_RE = re.compile(r"\S\s+\\(?:in|le|ge|neq|subset|subseteq)\s*$")
TAB_LATEX_RE = re.compile(r"\t(?:imes|ext\b|ext\{|heta|au\b|op\b|ilde|anh|frac|o\b)")

ALLOWED_HTML_TAGS = {
    "a", "b", "i", "u", "s", "em", "strong", "code", "pre", "br", "hr",
    "p", "div", "span", "table", "thead", "tbody", "tr", "th", "td",
    "ul", "ol", "li", "dl", "dt", "dd", "h1", "h2", "h3", "h4", "h5", "h6",
    "details", "summary", "sup", "sub", "kbd", "mark", "blockquote", "img",
    "picture", "source", "figure", "figcaption", "small", "ins", "del",
    "section", "article", "header", "footer", "nav", "main", "aside",
    "col", "colgroup", "caption", "abbr", "cite", "dfn", "var", "samp", "q",
    "ruby", "rt", "rp", "bdi", "bdo", "wbr", "time", "progress", "meter",
}

ALLOWED_MERMAID_HTML_TAGS = {
    "br", "b", "i", "u", "s", "strong", "em", "code", "sub", "sup", "small",
}

VALID_GFM_ALERTS = {"NOTE", "TIP", "IMPORTANT", "WARNING", "CAUTION"}

ALIGN_ENVS = {
    "align", "align*", "aligned", "alignedat", "array", "matrix",
    "pmatrix", "bmatrix", "Bmatrix", "vmatrix", "Vmatrix", "smallmatrix",
    "cases", "dcases", "rcases", "split", "gather", "gather*",
    "gathered", "eqnarray", "eqnarray*",
}


def _mask_preserving_newlines(m: re.Match) -> str:
    return "".join("\n" if c == "\n" else "C" for c in m.group(0))


def strip_code(md_text: str) -> str:
    text = FENCED_CODE_RE.sub("", md_text)
    return INLINE_CODE_RE.sub("CODE", text)


def strip_code_and_math(md_text: str) -> str:
    text = strip_code(md_text)
    return MATH_SPAN_RE.sub("MATH", text)


def split_markdown_blocks(md_text: str):
    lines = md_text.splitlines(keepends=True)
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_info = ""
    fence_start = 1
    buf: list[str] = []
    prose_start = 1

    for idx, line in enumerate(lines, start=1):
        stripped_nl = line.rstrip("\r\n")
        if not in_fence:
            m = FENCE_OPEN_RE.match(stripped_nl)
            if m and ("`" not in m.group(2) if m.group(1)[0] == "`" else True):
                if buf:
                    yield ("prose", prose_start, "".join(buf))
                    buf = []
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                fence_info = m.group(2).strip()
                fence_start = idx
            else:
                if not buf:
                    prose_start = idx
                buf.append(line)
        else:
            close_m = re.match(
                rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$",
                stripped_nl,
            )
            if close_m:
                yield ("fence", fence_start, fence_info, "".join(buf), True)
                buf = []
                in_fence = False
                prose_start = idx + 1
            else:
                buf.append(line)

    if in_fence:
        yield ("fence", fence_start, fence_info, "".join(buf), False)
    elif buf:
        yield ("prose", prose_start, "".join(buf))


def _mask_inline_code_and_html(text: str) -> str:
    out = INLINE_CODE_RE.sub(_mask_preserving_newlines, text)
    out = HTML_COMMENT_RE.sub(_mask_preserving_newlines, out)
    out = re.sub(r"\]\(([^)\n]+)\)", lambda m: "](" + "U" * len(m.group(1)) + ")", out)
    out = AUTOLINK_RE.sub(_mask_preserving_newlines, out)
    out = re.sub(r"<span>\$</span>", "SSSSSSSSSSSSSS", out)
    return out


def _is_likely_currency_span(expr: str, raw_line: str, p1: int, p2: int) -> bool:
    if not re.match(r"^\d", expr):
        return False
    after_close = raw_line[p2 + 1 :] if p2 + 1 < len(raw_line) else ""
    if after_close and after_close[0].isdigit():
        return True
    if "|" in expr and "\\" not in expr:
        return True
    if "**" in expr:
        return True
    if "\\" not in expr and re.search(
        r"\b(?:vs\.?|order|cost|costs|per|million|hour|month|external|metadata|fee|storage|instead|i\.e\.)\b",
        expr,
        re.IGNORECASE,
    ):
        return True
    if (
        ")" in expr
        and "(" in expr
        and "\\" not in expr
        and expr.find(")") < expr.rfind("(")
        and not any(op in expr for op in ("=", "+", "^", "_"))
    ):
        return True
    return False


def _extract_math_spans(masked_prose: str, base_line: int, source_ref: str):
    errors: list[str] = []
    math_spans: list[tuple[str, int, str]] = []

    def line_at(pos: int) -> int:
        return base_line + masked_prose.count("\n", 0, pos)

    chars = list(masked_prose)
    n = len(masked_prose)
    i = 0
    while i < n - 1:
        if masked_prose[i] == "\\" and i + 1 < n:
            i += 2
            continue
        if masked_prose[i : i + 2] == "$$":
            start = i
            if start > 0 and masked_prose[start - 1] == "(" and i + 2 < n and masked_prose[i + 2] == ")":
                errors.append(f"{source_ref}:{line_at(start)}: Found unescaped `($$)` double-dollar collision")
                chars[start] = "S"
                chars[start + 1] = "S"
                i += 2
                continue
            j = i + 2
            while j < n - 1:
                if masked_prose[j] == "\\" and j + 1 < n and masked_prose[j + 1] == "$":
                    j += 2
                    continue
                if masked_prose[j : j + 2] == "$$":
                    break
                j += 1
            if j < n - 1 and masked_prose[j : j + 2] == "$$":
                expr = masked_prose[start + 2 : j]
                math_spans.append(("display", line_at(start), expr))
                for k in range(start, j + 2):
                    if chars[k] != "\n":
                        chars[k] = "M"
                i = j + 2
                continue
            else:
                errors.append(f"{source_ref}:{line_at(start)}: Found unclosed `$$` display math block")
                break
        i += 1

    rem = "".join(chars)
    for rel_ln_idx, raw_line in enumerate(rem.splitlines()):
        ln_no = base_line + rel_ln_idx
        s_line = raw_line.strip()
        if s_line.startswith(">"):
            s_line = re.sub(r"^(?:>\s*)+", "", s_line).strip()
        is_table_row = s_line.startswith("|") and s_line.endswith("|")

        dollar_positions = []
        k = 0
        while k < len(raw_line):
            if raw_line[k] == "\\":
                k += 2
                continue
            if raw_line[k] == "$":
                dollar_positions.append(k)
            k += 1

        if len(dollar_positions) >= 2:
            idx_d = 0
            while idx_d + 1 < len(dollar_positions):
                p1 = dollar_positions[idx_d]
                if p1 + 1 < len(raw_line) and raw_line[p1 + 1] in {" ", "\t"}:
                    idx_d += 1
                    continue
                matched = False
                for idx_close in range(idx_d + 1, len(dollar_positions)):
                    p2 = dollar_positions[idx_close]
                    if raw_line[p2 - 1] in {" ", "\t"}:
                        continue
                    expr = raw_line[p1 + 1 : p2]
                    if _is_likely_currency_span(expr, raw_line, p1, p2):
                        errors.append(
                            f"{source_ref}:{ln_no}: Found unescaped currency `$` collision (`${expr[:40]}$`)"
                        )
                        idx_d = idx_close + 1
                        matched = True
                        break
                    after_close = raw_line[p2 + 1] if p2 + 1 < len(raw_line) else ""
                    if after_close.isdigit():
                        errors.append(
                            f"{source_ref}:{ln_no}: Found unescaped currency `$` collision (`${expr[:40]}$`)"
                        )
                        idx_d = idx_close + 1
                        matched = True
                        break
                    if is_table_row and "|" in expr:
                        errors.append(
                            f"{source_ref}:{ln_no}: Found unescaped `|` or `\\|` inside inline math in Markdown table row (`{expr[:60]}`)"
                        )
                    math_spans.append(("inline", ln_no, expr))
                    idx_d = idx_close + 1
                    matched = True
                    break
                if not matched:
                    idx_d += 1

    paragraphs = re.split(r"\n\s*\n", rem)
    cur_line = base_line
    for para in paragraphs:
        if "\n" in para:
            p_lines = para.splitlines()
            non_table_lines = [
                (cur_line + off, pl)
                for off, pl in enumerate(p_lines)
                if not (pl.lstrip().startswith("|") and pl.rstrip().endswith("|"))
                and not pl.lstrip().startswith(("#", "- ", "* ", "+ "))
                and not re.match(r"^\s*\d+\.\s", pl)
            ]
            if len(non_table_lines) >= 2:
                odd_lines = []
                any_dollar_lines = []
                for pln, pl in non_table_lines:
                    cnt = len(re.findall(r"(?<!\\)\$", pl))
                    if cnt > 0:
                        any_dollar_lines.append((pln, pl))
                    if cnt % 2 == 1:
                        odd_lines.append((pln, pl))
                if odd_lines and len(any_dollar_lines) >= 2:
                    errors.append(
                        f"{source_ref}:{odd_lines[0][0]}: Found multi-line paragraph unescaped currency `$` collision"
                    )
        cur_line += para.count("\n") + 2

    return math_spans, errors


def _analyze_math_expr(kind: str, ln_no: int, expr: str, is_ipynb: bool, source_ref: str) -> list[str]:
    errors: list[str] = []
    if DANGLING_OP_RE.search(expr.strip()):
        errors.append(f"{source_ref}:{ln_no}: Found truncated math expression ending in dangling operator (`{expr.strip()[:80]}`)")
    if re.search(r"(?<!\\)\\\$", expr):
        errors.append(f"{source_ref}:{ln_no}: Found `\\$` inside math expression (`{expr.strip()[:80]}`); move currency `\\$` outside `$...$`")
    if re.search(r"(?<!\\)\bfrac\{", expr):
        errors.append(f"{source_ref}:{ln_no}: Found bare `frac{{` missing leading backslash in math (`{expr.strip()[:80]}`)")

    if not is_ipynb:
        if re.search(r"(?<!\\)\\&", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped `\\&` inside `.md` math (`{expr.strip()[:80]}`)")
        if re.search(r"(?<!\\)\\%", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped `\\%` inside `.md` math (`{expr.strip()[:80]}`)")
        if re.search(r"(?<!\\)\\#", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped `\\#` inside `.md` math (`{expr.strip()[:80]}`)")
        if re.search(r"(?<!\\)\\[\{\}]", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped `\\{{` or `\\}}` inside `.md` math (`{expr.strip()[:80]}`); use `\\lbrace`/`\\rbrace`")
        if re.search(r"(?<!\\)\\_", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped `\\_` inside `.md` math (`{expr.strip()[:80]}`)")
        if re.search(r"(?<!\\)\\\|", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped `\\|` inside `.md` math (`{expr.strip()[:80]}`); use `\\Vert` or `\\mid`")
        if re.search(r"(?<!\\)\\[,;:!]", expr):
            errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped punctuation spacing escape (`\\,`, `\\;`, `\\:`, `\\!`) inside `.md` math (`{expr.strip()[:80]}`)")
        if re.search(r"(?<!\\)\\\\(?![\\a-zA-Z])", expr):
            for m_bs in re.finditer(r"(?<!\\)\\\\(.)?", expr, flags=re.DOTALL):
                nxt = m_bs.group(1) or ""
                if nxt not in {"&", "%", "#", "{", "}", "_", "$", "\\", "|", ",", ";", ":", "!"}:
                    errors.append(f"{source_ref}:{ln_no}: Found CommonMark-stripped single `\\\\` row break inside `.md` math (`{expr.strip()[:80]}`); use `\\cr`")
                    break

    has_align_env = any(f"\\begin{{{env}}}" in expr for env in ALIGN_ENVS)
    bare_amp_check = re.sub(r"\\+&", "", expr)
    if "&" in bare_amp_check:
        if not has_align_env:
            errors.append(f"{source_ref}:{ln_no}: Found bare `&` in math outside alignment environment (`{expr.strip()[:80]}`)")
        else:
            for tm in re.finditer(r"\\text(?:rm|bf|it|tt|sf)?\{([^{}]*)\}", bare_amp_check):
                if "&" in tm.group(1):
                    errors.append(f"{source_ref}:{ln_no}: Found bare `&` inside `{tm.group(0)}`")

    bare_pct_check = re.sub(r"\\+%", "", expr)
    if "%" in bare_pct_check:
        errors.append(f"{source_ref}:{ln_no}: Found bare `%` comment in math (`{expr.strip()[:80]}`)")

    bare_hash_check = re.sub(r"\\+#", "", expr)
    if "#" in bare_hash_check:
        errors.append(f"{source_ref}:{ln_no}: Found bare `#` macro parameter in math (`{expr.strip()[:80]}`)")

    brace_check = re.sub(r"\\+[\{\}]", "", expr)
    depth = 0
    unbalanced = False
    for ch in brace_check:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                unbalanced = True
                break
    if unbalanced or depth != 0:
        errors.append(f"{source_ref}:{ln_no}: Found unbalanced `{{` / `}}` braces in math (`{expr.strip()[:80]}`)")

    begins = re.findall(r"\\begin\{([^}]+)\}", expr)
    ends = re.findall(r"\\end\{([^}]+)\}", expr)
    if begins != ends:
        errors.append(f"{source_ref}:{ln_no}: Found mismatched `\\begin` / `\\end` environments (`{begins}` vs `{ends}`)")

    return errors


def _analyze_mermaid(ln_no: int, body: str, source_ref: str) -> list[str]:
    errors: list[str] = []
    if "\\n" in body:
        errors.append(f"{source_ref}:{ln_no}: Found literal `\\n` inside ```mermaid block")

    lines = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("%%")]
    if not lines:
        errors.append(f"{source_ref}:{ln_no}: Found empty ```mermaid block")
        return errors

    kind = lines[0].split()[0]
    if kind in {"flowchart", "graph"}:
        subgraphs = sum(1 for ln in lines if re.match(r"^subgraph\b", ln))
        ends = sum(1 for ln in lines if re.match(r"^end$", ln))
        if subgraphs != ends:
            errors.append(
                f"{source_ref}:{ln_no}: Found mismatched Mermaid `subgraph` ({subgraphs}) vs `end` ({ends}) count"
            )

        for i, raw in enumerate(body.splitlines(), start=1):
            s = raw.strip()
            if (
                not s
                or s.startswith("%%")
                or s == "end"
                or s.startswith(("subgraph ", "style ", "classDef ", "class ", "linkStyle ", "click ", "direction "))
            ):
                continue
            cur_ln = ln_no + i - 1
            if s.count('"') % 2 == 1:
                errors.append(f"{source_ref}:{cur_ln}: Found unbalanced quotes in Mermaid line `{s[:80]}`")
                continue
            for qm in re.finditer(r'"([^"]*)"', s):
                qtxt = qm.group(1)
                for tag_m in re.finditer(r"<([A-Za-z_][A-Za-z0-9_,\s<>]*)>", qtxt):
                    tname = tag_m.group(1).strip().rstrip("/").strip().lower()
                    if tname not in ALLOWED_MERMAID_HTML_TAGS:
                        errors.append(
                            f"{source_ref}:{cur_ln}: Found raw `<{tag_m.group(1)}>` angle brackets inside Mermaid label (use `&lt;...&gt;`)"
                        )
            masked = re.sub(r'"[^"]*"', '"QQQQ"', s)
            for em in re.finditer(r"\|([^|]+)\|", masked):
                elbl = em.group(1).strip()
                if elbl != '"QQQQ"' and any(c in elbl for c in "[]{}()"):
                    errors.append(f"{source_ref}:{cur_ln}: Found unquoted special chars in Mermaid edge label `{s[:80]}`")
            masked_no_edge = re.sub(r"\|[^|]*\|", " ", masked)
            for m in re.finditer(r"\b([A-Za-z0-9_-]+)\[(?![\"(\[/\\])([^\]]+)\]", masked_no_edge):
                if any(c in m.group(2) for c in "()[]{};"):
                    errors.append(f"{source_ref}:{cur_ln}: Found unquoted special chars in Mermaid rect node `{s[:80]}`")
            for m in re.finditer(r"\b([A-Za-z0-9_-]+)\{(?![\"{])([^\}]+)\}", masked_no_edge):
                if any(c in m.group(2) for c in "()[]{};"):
                    errors.append(f"{source_ref}:{cur_ln}: Found unquoted special chars in Mermaid diamond node `{s[:80]}`")
            for m in re.finditer(r"\b([A-Za-z0-9_-]+)\((?![\"(\[])([^\)]+)\)", masked_no_edge):
                if any(c in m.group(2) for c in "()[]{};"):
                    errors.append(f"{source_ref}:{cur_ln}: Found unquoted special chars in Mermaid round node `{s[:80]}`")
            if re.search(r"(?:-->|---|-.->|==>)\s*end\b|\bend\s*[\[\(\{]", masked_no_edge):
                errors.append(f"{source_ref}:{cur_ln}: Found reserved `end` node ID in Mermaid diagram `{s[:80]}`")
    elif kind == "sequenceDiagram":
        for i, raw in enumerate(body.splitlines(), start=1):
            s = raw.strip()
            if ":" in s and not s.startswith("%%"):
                msg = s.split(":", 1)[1]
                if ";" in msg and not re.search(r"&[a-zA-Z0-9#]+;", msg):
                    errors.append(f"{source_ref}:{ln_no + i - 1}: Found unescaped `;` in Mermaid sequenceDiagram `{s[:80]}`")
    return errors


def _count_gfm_cells(line: str) -> int:
    s = line.strip()
    if s.startswith(">"):
        s = re.sub(r"^(?:>\s*)+", "", s).strip()
    if not s.startswith("|") or not s.endswith("|"):
        return -1
    return len(re.split(r"(?<!\\)\|", s[1:-1]))


def _is_separator_row(line: str) -> bool:
    s = line.strip()
    if s.startswith(">"):
        s = re.sub(r"^(?:>\s*)+", "", s).strip()
    if not s.startswith("|") or not s.endswith("|"):
        return False
    parts = re.split(r"(?<!\\)\|", s[1:-1])
    return bool(parts) and all(SEP_CELL_RE.match(p) for p in parts)


def check_markdown_text(md_text: str, source_path: Path | str, *, is_ipynb: bool | None = None) -> list[str]:
    """Validate `md_text` from `source_path` and return a list of errors."""
    errors: list[str] = []
    source_ref = str(source_path)
    path_str = source_ref.replace("\\", "/")
    if is_ipynb is None:
        is_ipynb = ".ipynb" in path_str

    cleaned = strip_code(md_text)
    cleaned_no_math = strip_code_and_math(md_text)

    if "Documentation Theme" in md_text:
        errors.append(f"{source_ref}: Found `Documentation Theme` find-and-replace corruption artifact")

    if not is_ipynb and "****" in cleaned:
        errors.append(f"{source_ref}: Found empty bold `****` markdown artifact")

    if "**— " in md_text or re.search(r"^#+\s+—\s+", md_text, flags=re.MULTILINE):
        errors.append(f"{source_ref}: Found leading em-dash title typo (`**— ` or `# — `)")

    if not is_ipynb:
        for m in RAW_CITATION_RE.finditer(cleaned_no_math):
            errors.append(f"{source_ref}: Found raw numeric citation `[{m.group(1)}]` in prose")

    if "workshops/" in path_str and "notebooklm" in md_text.lower():
        errors.append(f"{source_ref}: Found prohibited `NotebookLM` string in student-facing workshop file")

    if "workshops/google-adk-" in path_str:
        lower = cleaned.lower()
        if "uncalibrated outputs" in lower or "data leakage" in lower:
            errors.append(f"{source_ref}: Found copy-pasted ML boilerplate (`data leakage` / `uncalibrated outputs`) in ADK README")

    # 1. Control-character & tab+LaTeX corruption check
    for ln_no, line in enumerate(md_text.split("\n"), start=1):
        for ch, name in [("\x07", "\\a"), ("\x08", "\\b"), ("\x0b", "\\v"), ("\x0c", "\\f")]:
            if ch in line:
                errors.append(f"{source_ref}:{ln_no}: Found ASCII control character `{name}` LaTeX corruption")
        if TAB_LATEX_RE.search(line):
            errors.append(f"{source_ref}:{ln_no}: Found ASCII `\\t` tab character corrupting LaTeX command")

    # 2. Nested fence collision check
    lines = md_text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_start = 0
    saw_inner_open = False
    for idx, line in enumerate(lines, start=1):
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m and ("`" not in m.group(2) if m.group(1)[0] == "`" else True):
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                fence_start = idx
                saw_inner_open = False
        else:
            if re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[a-zA-Z0-9_-]+", line):
                saw_inner_open = True
            elif re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", line):
                if saw_inner_open:
                    errors.append(
                        f"{source_ref}:{fence_start}: Found nested `{fence_char * fence_len}` code fence collision prematurely closed at line {idx}"
                    )
                in_fence = False

    # 3. GFM table column-count parity check (cmark-gfm splits on unescaped | before inline code/math)
    masked_for_tables = FENCED_CODE_RE.sub(_mask_preserving_newlines, md_text)
    masked_for_tables = re.sub(r"\$\$.*?\$\$", _mask_preserving_newlines, masked_for_tables, flags=re.DOTALL)
    tlines = masked_for_tables.splitlines()
    ti = 0
    while ti < len(tlines):
        if ti + 1 < len(tlines) and _count_gfm_cells(tlines[ti]) >= 2 and _is_separator_row(tlines[ti + 1]):
            hdr_cols = _count_gfm_cells(tlines[ti])
            sep_cols = _count_gfm_cells(tlines[ti + 1])
            if hdr_cols != sep_cols:
                errors.append(
                    f"{source_ref}:{ti + 1}: GFM table column mismatch: header has {hdr_cols} cells but separator has {sep_cols}"
                )
            tj = ti + 2
            while tj < len(tlines) and _count_gfm_cells(tlines[tj]) >= 2:
                row_cols = _count_gfm_cells(tlines[tj])
                if row_cols != hdr_cols:
                    errors.append(
                        f"{source_ref}:{tj + 1}: GFM table column mismatch: row has {row_cols} cells but header has {hdr_cols} (check unescaped `|` in inline code or math)"
                    )
                tj += 1
            ti = tj
        else:
            ti += 1

    # 4. Raw unknown HTML <tag> check outside fenced code, HTML comments, inline code, autolinks, and math
    cleaned_html = FENCED_CODE_RE.sub(_mask_preserving_newlines, md_text)
    cleaned_html = HTML_COMMENT_RE.sub(_mask_preserving_newlines, cleaned_html)
    cleaned_html = INLINE_CODE_RE.sub(_mask_preserving_newlines, cleaned_html)
    cleaned_html = AUTOLINK_RE.sub(_mask_preserving_newlines, cleaned_html)
    cleaned_html = MATH_SPAN_RE.sub(_mask_preserving_newlines, cleaned_html)
    for lineno, line in enumerate(cleaned_html.splitlines(), 1):
        for m in RAW_TAG_RE.finditer(line):
            tag = m.group(1).lower()
            if tag not in ALLOWED_HTML_TAGS:
                errors.append(f"{source_ref}:{lineno}: Found unknown raw HTML tag `{m.group(0)}` outside code/math")

    # 5. Block-level checks: unclosed code fences, Mermaid diagrams, GFM alerts, and MathJax/KaTeX spans
    for block in split_markdown_blocks(md_text):
        if block[0] == "fence":
            _, ln_no, info, body, closed = block
            if not closed:
                errors.append(f"{source_ref}:{ln_no}: Found unclosed fenced code block (`{info}`)")
            lang = info.split()[0].lower() if info else ""
            if lang == "mermaid":
                errors.extend(_analyze_mermaid(ln_no, body, source_ref))
            elif lang == "math":
                errors.extend(_analyze_math_expr("fenced_math", ln_no, body, True, source_ref))
        else:
            _, base_ln, prose = block
            plines = prose.splitlines()
            for idx, line in enumerate(plines):
                ln_no = base_ln + idx
                m_alert = re.match(r"^[ ]{0,3}>\s*\[!([A-Za-z]+)\](.*)$", line)
                if m_alert:
                    atype = m_alert.group(1)
                    rest = m_alert.group(2).strip()
                    if atype not in VALID_GFM_ALERTS:
                        errors.append(f"{source_ref}:{ln_no}: Found invalid GFM alert type `[!{atype}]`")
                    elif rest:
                        errors.append(f"{source_ref}:{ln_no}: Found same-line text after GFM alert `[!{atype}]`")
                    elif idx + 1 >= len(plines) or not re.match(r"^[ ]{0,3}>", plines[idx + 1]):
                        errors.append(f"{source_ref}:{ln_no}: GFM alert `[!{atype}]` missing `>` continuation line")
            masked = _mask_inline_code_and_html(prose)
            math_spans, span_errors = _extract_math_spans(masked, base_ln, source_ref)
            errors.extend(span_errors)
            for kind, m_ln, expr in math_spans:
                errors.extend(_analyze_math_expr(kind, m_ln, expr, is_ipynb, source_ref))

    return errors


def check_notebook_markdown(fpath: Path) -> list[str]:
    """Validate all markdown cells in a `.ipynb` notebook, reporting `path.ipynb#cell-N:line`."""
    if not fpath.exists():
        return [f"{fpath}: File does not exist"]
    try:
        nb = json.loads(fpath.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"{fpath}: Invalid notebook JSON: {exc}"]
    errors: list[str] = []
    for idx, cell in enumerate(nb.get("cells", [])):
        if cell.get("cell_type") == "markdown":
            src = cell.get("source", "")
            text = "".join(src) if isinstance(src, list) else str(src)
            errors.extend(check_markdown_text(text, f"{fpath}#cell-{idx}", is_ipynb=True))
    return errors


def check_markdown_file(fpath: Path) -> list[str]:
    if not fpath.exists():
        return [f"{fpath}: File does not exist"]
    if fpath.suffix == ".ipynb":
        return check_notebook_markdown(fpath)
    return check_markdown_text(fpath.read_text(encoding="utf-8"), fpath, is_ipynb=False)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate Markdown files and Notebook markdown cells for formatting, MathJax/KaTeX, GFM table, raw HTML, and Mermaid hygiene."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Explicit `.md` or `.ipynb` files to check (defaults to all git-tracked `.md` and `.ipynb` files)",
    )
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    args = parser.parse_args()

    if args.files:
        targets: list[Path] = []
        for f in args.files:
            p = Path(f)
            if p.is_dir():
                cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", str(p)]
                out = subprocess.check_output(cmd, cwd=REPO_ROOT, text=True).splitlines()  # noqa: S603
                targets.extend(
                    REPO_ROOT / item
                    for item in out
                    if (item.endswith(".md") or item.endswith(".ipynb"))
                    and not item.startswith(("tests/fixtures/", ".agents/"))
                    and (REPO_ROOT / item).exists()
                )
            else:
                targets.append(p)
    else:
        cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard"]
        if args.workshop:
            wpath = args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}"
            cmd.append(wpath)
        out = subprocess.check_output(cmd, cwd=REPO_ROOT, text=True).splitlines()  # noqa: S603
        targets = [
            REPO_ROOT / f
            for f in out
            if (f.endswith(".md") or f.endswith(".ipynb"))
            and not f.startswith(("tests/fixtures/", ".agents/"))
            and (REPO_ROOT / f).exists()
        ]

    all_errors: list[str] = []
    for t in targets:
        all_errors.extend(check_markdown_file(t))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} markdown error(s) across {len(targets)} scanned files.", file=sys.stderr)
        return 1

    print(f"OK: 0 markdown errors across {len(targets)} scanned files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
