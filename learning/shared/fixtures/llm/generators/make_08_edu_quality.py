"""Generate the synthetic FineWeb-Edu-style educational quality fixture for notebook 08/06.

Output: ``learning/shared/fixtures/llm/08_edu_quality.jsonl`` (150 records).
Every response is a seeded simulation of an LLM educational quality judge,
scoring technical and general text snippets from 0 to 5 following the FineWeb-Edu rubric.

Run from ``learning/``:
    uv run --offline python shared/fixtures/llm/generators/make_08_edu_quality.py
"""

from __future__ import annotations

import json
from pathlib import Path

import learnkit  # noqa: F401, I001  (deliberately first: it points every cache at learning/.cache)
import numpy as np
from learnkit.llm import fixture_key
from learnkit.meters import approx_tokens
from sklearn.datasets import fetch_20newsgroups

HERE = Path(__file__).resolve().parent
LEARNING = HERE.parents[3]
OUT = LEARNING / "shared" / "fixtures" / "llm" / "08_edu_quality.jsonl"

SEED = 2026
NOTE = "synthetic: seeded simulation of FineWeb-Edu 0-5 educational quality evaluation"

EDU_SYSTEM = (
    "You are an expert evaluator assessing the educational value of web and technical text "
    "on a scale from 0 to 5, following the FineWeb-Edu rubric."
)


def format_edu_prompt(text: str) -> str:
    cleaned = text.strip()
    return (
        "Evaluate the educational quality of the following text snippet for students and engineers "
        "learning computer science and AI engineering.\n"
        "Assign an integer score from 0 to 5:\n"
        "- 0: Completely uneducational (noise, spam, meaningless fragments, rants)\n"
        "- 1: Very low educational quality (shallow chatter, flame wars, basic informal rants)\n"
        "- 2: Low educational quality (informal discussion with minimal technical insight)\n"
        "- 3: Moderate educational quality (clear explanation, basic how-to, standard FAQ reply)\n"
        "- 4: High educational quality (detailed tutorial, well-structured documentation, deep conceptual breakdown)\n"
        "- 5: Outstanding educational quality (rigorous academic paper, foundational textbook excerpt, exhaustive engineering guide)\n\n"
        f'Text:\n"""\n{cleaned}\n"""\n\n'
        "Respond strictly in JSON format:\n"
        '{"score": <int 0-5>, "reason": "<one sentence justification>"}'
    )


def load_edu_corpus(n: int = 150, seed: int = SEED) -> list[dict[str, str | int]]:
    """Load a reproducible slice of 20 Newsgroups balanced across technical and casual categories."""
    ng = fetch_20newsgroups(subset="train", remove=("headers", "footers", "quotes"))
    rng = np.random.default_rng(seed)

    # Categories classified by intrinsic educational / technical depth
    high_tech = {
        "sci.crypt", "sci.electronics", "sci.med", "sci.space",
        "comp.graphics", "comp.os.ms-windows.misc", "comp.sys.ibm.pc.hardware", "comp.windows.x"
    }
    mid_tech = {
        "comp.sys.mac.hardware", "rec.autos", "rec.motorcycles",
        "rec.sport.baseball", "rec.sport.hockey"
    }

    # Gather candidate documents between 120 and 380 characters
    candidates: list[tuple[int, str, str, str]] = []
    for i, (text, target_idx) in enumerate(zip(ng.data, ng.target, strict=True)):
        cleaned = " ".join(text.split())
        if 120 <= len(cleaned) <= 380:
            cat_name = ng.target_names[target_idx]
            tier = "high" if cat_name in high_tech else ("mid" if cat_name in mid_tech else "low")
            candidates.append((i, cleaned, cat_name, tier))

    rng.shuffle(candidates)
    by_tier: dict[str, list[tuple[int, str, str, str]]] = {"high": [], "mid": [], "low": []}
    for item in candidates:
        by_tier[item[3]].append(item)

    # Sample balanced across tiers: 40% high, 30% mid, 30% low
    n_high = int(n * 0.40)
    n_mid = int(n * 0.30)
    n_low = n - n_high - n_mid

    selected = by_tier["high"][:n_high] + by_tier["mid"][:n_mid] + by_tier["low"][:n_low]
    # Re-sort deterministically by doc id
    selected.sort(key=lambda x: x[0])

    records = []
    for doc_id, text, cat_name, tier in selected:
        records.append({
            "doc_id": doc_id,
            "text": text,
            "category": cat_name,
            "tier": tier,
        })
    return records


REASONS = {
    0: "Noise, classified listing, or fragmented text with zero pedagogical value.",
    1: "Informal, conversational banter or emotional exchange without technical substance.",
    2: "General discussion touching on practical topics but lacking structured technical explanation.",
    3: "Informative overview with clear explanation of mechanisms or troubleshooting steps.",
    4: "Detailed technical tutorial with structured concepts, practical depth, and clear reasoning.",
    5: "Exemplary educational exposition demonstrating rigorous theoretical principles and foundational insights.",
}


def simulate_edu_score(record: dict[str, str | int], rng: np.random.Generator) -> tuple[int, str]:
    tier = record["tier"]
    text = str(record["text"]).lower()

    # Technical markers
    tech_keywords = [
        "algorithm", "function", "system", "code", "memory", "data", "circuit",
        "orbit", "encryption", "protocol", "signal", "frequency", "disease",
        "patient", "processor", "hardware", "software", "network", "theory"
    ]
    keyword_hits = sum(1 for kw in tech_keywords if kw in text)

    if tier == "high":
        base = 4 if keyword_hits >= 2 else 3
        if keyword_hits >= 4 and rng.random() < 0.45:
            base = 5
        elif rng.random() < 0.20:
            base = min(5, base + 1)
    elif tier == "mid":
        base = 2 if keyword_hits <= 1 else 3
        if rng.random() < 0.20:
            base = max(1, base - 1)
    else:  # low
        base = 0 if any(w in text for w in ["for sale", "asking price", "condition", "obo", "call"]) else 1
        if keyword_hits >= 2:
            base = 2
        elif rng.random() < 0.25:
            base = min(2, base + 1)

    score = int(np.clip(base, 0, 5))
    reason = REASONS[score]
    return score, reason


def main() -> None:
    rng = np.random.default_rng(SEED)
    docs = load_edu_corpus(n=150, seed=SEED)
    print(f"Loaded {len(docs)} documents from 20 Newsgroups.")

    records = []
    scores = []
    for doc in docs:
        prompt = format_edu_prompt(str(doc["text"]))
        key = fixture_key(prompt, EDU_SYSTEM)
        score, reason = simulate_edu_score(doc, rng)
        scores.append(score)

        reply_obj = {"score": score, "reason": reason}
        reply_str = json.dumps(reply_obj)

        out_tokens = approx_tokens(reply_str)
        record = {
            "key": key,
            "system": EDU_SYSTEM,
            "prompt": prompt,
            "response": reply_str,
            "input_tokens": approx_tokens(EDU_SYSTEM + prompt),
            "output_tokens": out_tokens,
            "latency_s": round(float(rng.lognormal(np.log(0.45), 0.25)), 3),
            "model": "synthetic",
            "note": NOTE,
        }
        records.append(record)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    size_kb = OUT.stat().st_size / 1024
    print(f"Wrote {len(records)} records, {size_kb:.1f} KB -> {OUT}")
    print(f"Score distribution (0-5): {dict(zip(*np.unique(scores, return_counts=True), strict=True))}")
    assert len(records) == 150
    assert size_kb <= 300, f"Size {size_kb:.1f} KB exceeds 300 KB budget"


if __name__ == "__main__":
    main()
