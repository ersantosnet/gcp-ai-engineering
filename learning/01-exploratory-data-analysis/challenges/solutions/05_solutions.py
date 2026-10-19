"""Solutions to the 🧩 challenges of 05_eda_for_text_and_llm_datasets.ipynb.

Run from learning/:  uv run --offline python 01-exploratory-data-analysis/challenges/solutions/05_solutions.py
"""

from __future__ import annotations

import re
from collections import Counter

import learnkit  # import FIRST: points every cache (matplotlib, datasets) at learning/.cache
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from datasketch import MinHash, MinHashLSH  # noqa: E402

DOLLY_URL = "https://huggingface.co/datasets/databricks/databricks-dolly-15k/resolve/main/databricks-dolly-15k.jsonl"
WORD_RE = re.compile(r"\w+")
TERMINAL_PUNCT = (".", "!", "?", '"', "'", ")", "…", "。", "！", "？")
GOPHER_STOP_WORDS = {"the", "be", "to", "of", "and", "that", "have", "with"}  # Rae et al. (2021), MassiveText
KINDS = ["clean", "near_duplicate", "exact_duplicate", "boilerplate_heavy", "spam", "code", "foreign", "too_short", "pii_leak"]


# ---------------------------------------------------------------------------------------------
# Challenge 1 — Gopher-style document filters vs FineWeb's line filters on make_web_corpus kinds
# ---------------------------------------------------------------------------------------------
def gopher_flags(text: str) -> dict[str, bool]:
    """Gopher/MassiveText document rules: True means 'this rule would drop the document'."""
    words = text.split()  # Gopher counts whitespace-separated words
    n = len(words)
    mean_len = float(np.mean([len(w) for w in words])) if words else 0.0
    hashes, ellipses = text.count("#"), text.count("...") + text.count("…")
    stop_hits = sum(w.strip(".,!?;:\"'()").lower() in GOPHER_STOP_WORDS for w in words)
    return {
        "words ∉ [50, 100k]": not 50 <= n <= 100_000,
        "mean word length ∉ [3, 10]": not 3 <= mean_len <= 10,
        "symbol-to-word ≥ 0.1": n == 0 or max(hashes, ellipses) / n >= 0.1,
        "< 2 stop words": stop_hits < 2,
    }


def fineweb_line_flag(text: str) -> bool:
    """FineWeb's three line rules (same definitions as the notebook's Step 6)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return True
    counts = Counter(lines)
    repeated = sum(len(ln) * (c - 1) for ln, c in counts.items())
    punct = np.mean([ln.endswith(TERMINAL_PUNCT) for ln in lines])
    short = np.mean([len(ln) < 30 for ln in lines])
    return bool(punct <= 0.12 or repeated / sum(len(ln) for ln in lines) >= 0.1 or short >= 0.67)


def challenge_1() -> pd.DataFrame:
    """Score Gopher's four document rules next to FineWeb's line rules on every hidden document kind."""
    web = learnkit.data.make_web_corpus(1500)
    flags = pd.DataFrame([gopher_flags(t) for t in web["text"]])
    flags["any Gopher rule"] = flags.any(axis=1)
    flags["FineWeb line rules"] = [fineweb_line_flag(t) for t in web["text"]]
    rates = flags.groupby(web["kind"]).mean().loc[KINDS]
    print("Challenge 1 — share of each document kind flagged (%):")
    print((100 * rates).round(1).to_string())
    clean = web["kind"] == "clean"
    words_per_clean_doc = web.loc[clean, "text"].str.split().str.len()
    print(f"clean documents: median {words_per_clean_doc.median():.0f} words → the 50-word minimum discards "
          f"{int(flags.loc[clean.to_numpy(), 'words ∉ [50, 100k]'].sum())} of {int(clean.sum())} "
          f"({rates.loc['clean', 'words ∉ [50, 100k]']:.0%})")

    learnkit.check(rates.loc["too_short", "words ∉ [50, 100k]"] == 1.0, "every too_short page fails the 50-word minimum")
    learnkit.check(rates.loc["spam", "< 2 stop words"] == 1.0, "every spam page lacks Gopher's stop words")
    learnkit.check(rates.loc["code", "< 2 stop words"] == 1.0, "every code page lacks Gopher's stop words")
    learnkit.check(rates.loc["foreign", "< 2 stop words"] >= 0.9, "≥ 90% of foreign pages lack English stop words")
    learnkit.check(rates.loc["boilerplate_heavy", "FineWeb line rules"] == 1.0,
                   "the FineWeb line rules catch every boilerplate page (it ends without punctuation)")
    learnkit.check(rates.loc["boilerplate_heavy", "any Gopher rule"] == 0.0,
                   "no Gopher document rule catches a boilerplate page: document and line rules are complementary")
    clean_discard = rates.loc["clean", "words ∉ [50, 100k]"]
    learnkit.check(clean_discard >= 0.25,
                   f"the 50-word minimum alone would discard {clean_discard:.0%} of the clean pages of this short-page "
                   "crawl: thresholds are corpus-specific")
    return rates


# ---------------------------------------------------------------------------------------------
# Challenge 2 — exact + MinHash near-duplicate instructions in Dolly-15k
# ---------------------------------------------------------------------------------------------
def normalize(text: str) -> str:
    """Lower-case and collapse whitespace."""
    return " ".join(text.lower().split())


def shingles(text: str, n: int = 3) -> set[str]:
    """Word n-grams (3-grams: instructions are short)."""
    words = WORD_RE.findall(text.lower())
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def jaccard(a: set, b: set) -> float:
    """|A ∩ B| / |A ∪ B| (1.0 for two empty sets)."""
    return len(a & b) / len(a | b) if a | b else 1.0


def connected_groups(pairs: list[tuple[int, int]]) -> list[list[int]]:
    """Connected components of the graph whose edges are `pairs` (union–find)."""
    parent: dict[int, int] = {}

    def root(x: int) -> int:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for x, y in pairs:
        parent[root(x)] = root(y)
    groups: dict[int, list[int]] = {}
    for x in parent:
        groups.setdefault(root(x), []).append(x)
    return [sorted(g) for g in groups.values()]


def challenge_2(threshold: float = 0.7) -> pd.DataFrame:
    """Exact + near-duplicate Dolly instructions: rate per category and groups with different responses."""
    dolly = pd.read_json(learnkit.data.download(DOLLY_URL, "databricks-dolly-15k.jsonl", subdir="text"), lines=True)
    keys = dolly["instruction"].map(normalize)
    exact_pairs = [(g[0], other) for g in dolly.groupby(keys).indices.values() if len(g) > 1 for other in g[1:]]

    sets = [shingles(t) for t in dolly["instruction"]]
    idx = [i for i, s in enumerate(sets) if s]
    minhashes = MinHash.bulk([[s.encode("utf-8") for s in sets[i]] for i in idx], num_perm=128, seed=1)
    lsh = MinHashLSH(threshold=threshold, num_perm=128)
    for i, mh in zip(idx, minhashes, strict=True):
        lsh.insert(i, mh)
    candidates = {(min(i, j), max(i, j)) for i, mh in zip(idx, minhashes, strict=True) for j in lsh.query(mh) if j != i}
    near_pairs = [(i, j) for i, j in candidates if jaccard(sets[i], sets[j]) >= threshold]
    groups = [g for g in connected_groups(exact_pairs + near_pairs) if len(g) > 1]

    copy = np.zeros(len(dolly), dtype=bool)
    for g in groups:
        copy[g[1:]] = True
    responses = dolly["response"].map(normalize)
    contexts = dolly["context"].map(normalize)
    differing = [g for g in groups if responses.iloc[g].nunique() > 1]

    def responses_differ(g: list[int], by: list[str]) -> bool:
        """True when rows of group g that agree on every column in `by` still carry different responses."""
        rows = pd.DataFrame({"instruction": keys.iloc[g], "context": contexts.iloc[g], "response": responses.iloc[g]})
        return bool((rows.groupby(by)["response"].nunique() > 1).any())

    # Different answers are expected when near-identical instructions ask about different things ("founder of House
    # X" vs "of House Y") or one template instruction is applied to different contexts. Only rows with the SAME prompt
    # (identical instruction + identical context) and different responses need a review — and even then different
    # wording ≠ disagreement: compare the meaning before calling it label noise.
    same_instruction = [g for g in differing if responses_differ(g, ["instruction"])]
    same_prompt = [g for g in same_instruction if responses_differ(g, ["instruction", "context"])]
    per_category = (pd.DataFrame({"category": dolly["category"], "removable copy": copy})
                    .groupby("category")["removable copy"].agg(["sum", "mean"])
                    .rename(columns={"sum": "copies", "mean": "share"}).sort_values("share", ascending=False))
    print(f"\nChallenge 2 — {len(exact_pairs)} exact-duplicate copies · {len(candidates)} LSH candidates → "
          f"{len(near_pairs)} verified near-duplicate pairs (3-gram Jaccard ≥ {threshold})")
    print(f"{len(groups)} duplicate groups · {copy.sum()} removable copies ({copy.mean():.1%} of rows) · "
          f"{len(differing)} groups with different responses:")
    print(f"  {len(differing) - len(same_instruction)} differ only between near-identical instructions about different things")
    print(f"  {len(same_instruction) - len(same_prompt)} differences disappear once you compare the contexts too "
          "(one template instruction over different contexts)")
    print(f"  {len(same_prompt)} groups: same instruction + context, differently worded responses → review "
          "(different wording ≠ disagreement)")
    print(per_category.round(3).to_string())
    answers = pd.DataFrame({"i": keys, "c": contexts, "r": responses}).groupby(["i", "c"])["r"].agg(["size", "nunique"])
    most = answers["nunique"].max()
    tied = answers[answers["nunique"] == most].sort_values("size", ascending=False)  # idxmax would silently pick one
    shown = [f"{instruction[:60]!r} ({rows} rows)" for (instruction, _), rows in tied["size"].items()]
    print(f"  {len(tied)} prompts tie for the most distinct responses ({most} each): "
          f"{', '.join(shown[:3])}{' …' if len(shown) > 3 else ''}")

    learnkit.check(len(exact_pairs) >= 200, f"{len(exact_pairs)} exact duplicate instructions after normalization")
    learnkit.check(copy.sum() > len(exact_pairs), "MinHash finds near-duplicates beyond the exact ones")
    learnkit.check(all(jaccard(sets[i], sets[j]) == 1.0 for i, j in exact_pairs if sets[i]),
                   "every exact pair has 3-gram Jaccard 1.0 (sanity check)")
    learnkit.check(len(differing) > 0.5 * len(groups), "most duplicate groups carry different responses: review them before fine-tuning")
    learnkit.check(0 < len(same_prompt) < len(same_instruction),
                   "comparing contexts explains part of the differences; same-prompt groups remain for a meaning-level review")
    learnkit.check(len(tied) > 1 and "why is the sky blue?" in tied.index.get_level_values("i"),
                   f"the maximum of {most} distinct responses is a {len(tied)}-way tie that includes the notebook's 'why is the sky blue?'")
    return per_category


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ All 05 challenges solved")
