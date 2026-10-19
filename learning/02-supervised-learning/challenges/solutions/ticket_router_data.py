"""Shared data helpers for the Folder 02 ticket-router scripts (06_solutions.py, mini_project_reference.py).

The functions below are a verbatim copy of the dataset cell in
``06_supervised_learning_for_ai_engineers.ipynb`` (the fixture generator checks that both copies build
identical tickets). Templates live in ``../../assets/ticket_router_templates.json``; the zero-shot LLM
answers come from the committed, clearly labelled synthetic fixture
``learning/shared/fixtures/llm/02_ticket_router.jsonl`` through ``learnkit.llm``.

Run this file directly to self-check determinism and fixture coverage.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ASSETS = Path(__file__).resolve().parents[2] / "assets"

# --- verbatim copy of the notebook's dataset cell (keep in sync) ------------------------------
TEMPLATES = json.loads((ASSETS / "ticket_router_templates.json").read_text(encoding="utf-8"))
INTENTS: list[str] = TEMPLATES["intents"]
LEVELS = ["simple", "moderate", "complex"]


def fill_template(template: str, rng: np.random.Generator, *, framed: bool = True, **extra: str) -> str:
    """Fill the {plan}/{amount}/{product}/... slots; `framed` adds an optional greeting and sign-off."""
    values = {key: str(rng.choice(options)) for key, options in TEMPLATES["fill"].items()}
    values["order"] = f"#{rng.integers(100000, 999999)}"
    values["days"] = str(int(rng.integers(3, 21)))
    values.update(extra)
    text = template.format(**values)
    if framed:
        text = f"{rng.choice(TEMPLATES['openers'])}{text}{rng.choice(TEMPLATES['closers'])}"
    return text


def zipf_choice(options: list[str], rng: np.random.Generator) -> str:
    """Pick a template with Zipf-like odds (1, 1/2, 1/3, ...): a few phrasings are common, most are rare."""
    weights = 1.0 / np.arange(1, len(options) + 1)
    return str(rng.choice(options, p=weights / weights.sum()))


def noisy_complexity(intent: str, rng: np.random.Generator, noise: float) -> str:
    """The answer tier a ticket needs: set by its intent, moved one level for a `noise` share of tickets."""
    level = LEVELS.index(TEMPLATES["complexity"][intent])
    if rng.random() < noise:
        level = int(np.clip(level + rng.choice([-1, 1]), 0, 2))
    return LEVELS[level]


def make_router_dataset(n: int = 600, *, seed: int = 42, tail_rate: float = 0.35,
                        multi_rate: float = 0.1, complexity_noise: float = 0.1) -> pd.DataFrame:
    """learnkit's templated tickets plus long-tail paraphrases and two-intent tickets, in time order."""
    base = learnkit.data.make_support_tickets(n, seed=seed, typo_rate=0.02)
    rng = np.random.default_rng(seed + 1)
    rows = []
    columns = (base["ticket_id"], base["created_at"], base["text"], base["intent"])
    for ticket_id, created_at, text, intent in zip(*columns, strict=True):
        kind = "head"
        if rng.random() < tail_rate:  # same intent, words the head templates never use
            kind, text = "tail", fill_template(zipf_choice(TEMPLATES["tail_templates"][intent], rng), rng)
        if rng.random() < multi_rate:  # a second, confusable concern; the label stays the first one
            other = TEMPLATES["confusable"][intent]
            second = fill_template(zipf_choice(TEMPLATES["tail_templates"][other], rng), rng, framed=False)
            kind, text = "multi", f"{text} Also: {second}"
        rows.append({"ticket_id": ticket_id, "created_at": created_at, "text": text, "intent": intent,
                     "complexity": noisy_complexity(intent, rng, complexity_noise), "kind": kind})
    return pd.DataFrame(rows)


def make_shifted_tickets(n: int = 64, *, seed: int = 7, complexity_noise: float = 0.1) -> pd.DataFrame:
    """Tickets about two products launched after training, written with new vocabulary."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        intent = INTENTS[i % len(INTENTS)]
        new = str(rng.choice(TEMPLATES["new_products"]))
        text = fill_template(str(rng.choice(TEMPLATES["shift_templates"][intent])), rng, new=new)
        rows.append({"ticket_id": f"S{i:04d}", "created_at": pd.NaT, "text": text, "intent": intent,
                     "complexity": noisy_complexity(intent, rng, complexity_noise), "kind": "shift"})
    return pd.DataFrame(rows)
# --- end of the verbatim copy -----------------------------------------------------------------


ROUTER_SYSTEM = (
    "Classify the support ticket into one intent: " + ", ".join(INTENTS) + ". "
    'Reply with JSON only: {"intent": "<intent>", "confidence": <0-1>}'
)
N_TRAIN, N_VAL = 300, 100


def router_prompt(text: str) -> str:
    return f"Ticket:\n{text}"


def load_splits() -> dict[str, pd.DataFrame]:
    """Time-ordered train/validation/test splits plus the distribution-shift set."""
    tickets = make_router_dataset()
    return {
        "train": tickets.iloc[:N_TRAIN].reset_index(drop=True),
        "val": tickets.iloc[N_TRAIN:N_TRAIN + N_VAL].reset_index(drop=True),
        "test": tickets.iloc[N_TRAIN + N_VAL:].reset_index(drop=True),
        "shift": make_shifted_tickets(),
    }


def parse_intent(text: str) -> str | None:
    """Robust parse of the LLM reply: JSON first, then a lone known label in free text; None = unusable."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        label = json.loads(cleaned).get("intent")
    except (json.JSONDecodeError, AttributeError):
        found = {name for name in INTENTS if re.search(rf"\b{name}\b", cleaned)}
        label = found.pop() if len(found) == 1 else None
    return label if label in INTENTS else None


def ask_llm(df: pd.DataFrame) -> pd.DataFrame:
    """Zero-shot LLM intent for every ticket (fixture backend by default) with tokens and latency."""
    rows = []
    for text in df["text"]:
        response = learnkit.llm(router_prompt(text), system=ROUTER_SYSTEM, fixture_set="02_ticket_router")
        rows.append({"llm_raw": response.text, "llm_intent": parse_intent(response.text),
                     "llm_latency_s": response.latency_s, "llm_input_tokens": response.input_tokens,
                     "llm_output_tokens": response.output_tokens})
    return pd.DataFrame(rows, index=df.index)


if __name__ == "__main__":
    splits = load_splits()
    again = load_splits()
    for name, frame in splits.items():
        pd.testing.assert_frame_equal(frame, again[name])
    sizes = {name: len(frame) for name, frame in splits.items()}
    print("splits:", sizes)
    assert sizes == {"train": 300, "val": 100, "test": 200, "shift": 64}, sizes
    assert set(splits["train"]["intent"]) == set(INTENTS)
    assert splits["shift"]["text"].str.contains("Quasar|Helix").all()
    missing = 0
    for name in ("val", "test", "shift"):
        for text in splits[name]["text"]:
            try:
                learnkit.llm(router_prompt(text), system=ROUTER_SYSTEM, fixture_set="02_ticket_router", backend="fixture")
            except learnkit.llm.FixtureNotFoundError:
                missing += 1
    print(f"fixture coverage: {364 - missing}/364")
    assert missing == 0, f"{missing} prompts have no fixture"
    assert parse_intent('```json\n{"intent": "outage", "confidence": 0.9}\n```') == "outage"
    assert parse_intent("Sure! This looks like a bug_report to me.") == "bug_report"
    assert parse_intent('{"intent": "technical_issue", "confidence": 0.8}') is None
    print("✅ ticket_router_data self-check passed (deterministic splits, 100% fixture coverage, robust parser)")
