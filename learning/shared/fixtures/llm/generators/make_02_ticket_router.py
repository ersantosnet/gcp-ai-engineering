"""Generate the synthetic zero-shot LLM fixture for notebook 06 (the support-ticket router).

Output: ``learning/shared/fixtures/llm/02_ticket_router.jsonl`` — one record per validation, test and
distribution-shift ticket (364 records). Every response is a **seeded simulation** of a zero-shot LLM
router, *not* a real model output; each record says so in its ``note`` field and ``model`` is
``"synthetic"``. The simulation is deliberately plausible rather than flattering:

* accuracy ~95 % on templated tickets, ~93 % on long-tail paraphrases, ~92 % on the new products
  (an LLM has read about VR headsets and thermostats; our TF-IDF model has not), and only ~55 % on
  two-intent tickets (it often picks the second concern);
* errors go to a confusable intent (refund ↔ cancel, bug ↔ outage, upgrade ↔ feature request, ...);
* verbalized confidence is over-confident (0.86–0.99 when right, still 0.72–0.97 when wrong);
* ~1.5 % malformed replies (free text, an invented label, a truncated JSON object, a hedge between two
  labels) and ~4 % JSON wrapped in a Markdown code fence;
* lognormal latency (median ≈ 0.8 s) with a 2 % slow tail; tokens estimated with ``approx_tokens``.

The dataset code is imported from ``02-supervised-learning/challenges/solutions/ticket_router_data.py``.
When the (git-ignored) percent source ``.authoring/02-supervised-learning/06_supervised_learning_for_ai_engineers.py``
exists, it is also checked against the notebook's own dataset cell, so the notebook's assertion
"fixture coverage = 100 %" holds by construction. The output is deterministic (fixed seed).

Run from ``learning/``::

    uv run --offline python shared/fixtures/llm/generators/make_02_ticket_router.py
"""

import learnkit  # noqa: F401, I001  (deliberately first: it points every cache at learning/.cache)

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from learnkit.llm import fixture_key
from learnkit.meters import approx_tokens

HERE = Path(__file__).resolve().parent  # learning/shared/fixtures/llm/generators
LEARNING = HERE.parents[3]
FOLDER = LEARNING / "02-supervised-learning"
NOTEBOOK_SOURCE = LEARNING / ".authoring" / "02-supervised-learning" / "06_supervised_learning_for_ai_engineers.py"
OUT = LEARNING / "shared" / "fixtures" / "llm" / "02_ticket_router.jsonl"
sys.path.insert(0, str(FOLDER / "challenges" / "solutions"))

import ticket_router_data as trd  # noqa: E402

SEED = 2026
NOTE = "synthetic: seeded simulation of a zero-shot LLM router, not a real model output"
P_CORRECT = {"head": 0.955, "tail": 0.935, "multi": 0.55, "shift": 0.92}
P_MALFORMED = 0.015
P_FENCED = 0.04


def notebook_dataset_cell() -> str:
    """Source of the percent-format cell that defines make_router_dataset in the notebook source."""
    text = NOTEBOOK_SOURCE.read_text(encoding="utf-8")
    cells, current = [], []
    for line in text.splitlines():
        if line.startswith("# %%"):
            cells.append("\n".join(current))
            current = []
        else:
            current.append(line)
    cells.append("\n".join(current))
    matches = [c for c in cells if "def make_router_dataset(" in c]
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one dataset cell in {NOTEBOOK_SOURCE.name}, found {len(matches)}")
    return matches[0]


def check_notebook_copy(splits: dict[str, pd.DataFrame]) -> None:
    """Execute the notebook's dataset cell and require identical tickets to the module copy."""
    if not NOTEBOOK_SOURCE.exists():
        print(f"⚠️  {NOTEBOOK_SOURCE.name} not found — skipping the notebook/module identity check")
        return
    namespace = {"learnkit": learnkit, "np": np, "pd": pd, "json": json, "Path": Path}
    cwd = os.getcwd()
    os.chdir(FOLDER)  # the notebook reads assets/ relative to its own folder
    try:
        exec(compile(notebook_dataset_cell(), str(NOTEBOOK_SOURCE), "exec"), namespace)  # noqa: S102 - our own notebook source
        tickets = namespace["make_router_dataset"]()
        shifted = namespace["make_shifted_tickets"]()
    finally:
        os.chdir(cwd)
    pd.testing.assert_frame_equal(tickets, pd.concat([splits["train"], splits["val"], splits["test"]], ignore_index=True))
    pd.testing.assert_frame_equal(shifted, splits["shift"])
    print("✅ notebook dataset cell and ticket_router_data.py build identical tickets")


def malformed_reply(intent: str, rng: np.random.Generator) -> str:
    """Four realistic ways a zero-shot classifier reply goes wrong (two are recoverable by a lenient parser)."""
    other = trd.TEMPLATES["confusable"][intent]
    options = [
        f"The intent of this ticket is {intent}.",  # free text, recoverable
        json.dumps({"intent": "technical_issue", "confidence": 0.81}),  # invented label
        '{"intent": "' + intent[: len(intent) // 2],  # truncated JSON
        f"It could be {intent} or {other}; I am not sure.",  # hedge between two labels
    ]
    return str(options[int(rng.integers(len(options)))])


def simulate_reply(kind: str, intent: str, rng: np.random.Generator) -> str:
    if rng.random() < P_MALFORMED:
        return malformed_reply(intent, rng)
    if rng.random() < P_CORRECT[kind]:
        label, confidence = intent, rng.uniform(0.86, 0.99)
    else:
        if kind == "multi" or rng.random() < 0.75:
            label = trd.TEMPLATES["confusable"][intent]
        else:
            label = str(rng.choice([name for name in trd.INTENTS if name != intent]))
        confidence = rng.uniform(0.72, 0.97)
    reply = json.dumps({"intent": label, "confidence": round(float(confidence), 2)})
    if rng.random() < P_FENCED:
        reply = f"```json\n{reply}\n```"
    return reply


def simulate_latency(output_tokens: int, rng: np.random.Generator) -> float:
    latency = rng.lognormal(np.log(0.75), 0.35) + 0.01 * output_tokens
    if rng.random() < 0.02:
        latency *= rng.uniform(2.5, 4.5)
    return round(float(latency), 3)


def main() -> None:
    splits = trd.load_splits()
    check_notebook_copy(splits)
    rng = np.random.default_rng(SEED)
    records: dict[str, dict] = {}  # identical tickets share one record (same prompt → same reply)
    outcomes = []
    for split in ("val", "test", "shift"):
        for text, intent, kind in zip(splits[split]["text"], splits[split]["intent"], splits[split]["kind"], strict=True):
            prompt = trd.router_prompt(text)
            key = fixture_key(prompt, trd.ROUTER_SYSTEM)
            if key not in records:
                reply = simulate_reply(kind, intent, rng)
                output_tokens = approx_tokens(reply)
                records[key] = {
                    "key": key,
                    "system": trd.ROUTER_SYSTEM,
                    "prompt": prompt,
                    "response": reply,
                    "input_tokens": approx_tokens(trd.ROUTER_SYSTEM + prompt),
                    "output_tokens": output_tokens,
                    "latency_s": simulate_latency(output_tokens, rng),
                    "model": "synthetic",
                    "note": NOTE,
                }
            reply = records[key]["response"]
            outcomes.append({"split": split, "kind": kind, "correct": trd.parse_intent(reply) == intent,
                             "unusable": trd.parse_intent(reply) is None})
    n_tickets = len(outcomes)
    records = list(records.values())
    print(f"{n_tickets} tickets → {len(records)} unique prompts ({n_tickets - len(records)} exact repeats)")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    size_kb = OUT.stat().st_size / 1024
    print(f"wrote {len(records)} records, {size_kb:.1f} KB → {OUT.relative_to(LEARNING)}")
    assert len(records) <= 400 and size_kb <= 300, "fixture budget: ≤ 400 records and ≤ 300 KB"
    summary = pd.DataFrame(outcomes)
    print(summary.groupby(["split", "kind"])[["correct", "unusable"]].mean().round(3))
    print("overall simulated accuracy by split:", summary.groupby("split")["correct"].mean().round(3).to_dict())


if __name__ == "__main__":
    main()
