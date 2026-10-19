"""Solutions to the 🧩 challenges of 05_structured_and_constrained_generation.ipynb.

Run from learning/:  uv run --offline python 11-llm-internals-and-generation/challenges/solutions/05_solutions.py
"""

from __future__ import annotations

import re
from typing import Literal

import learnkit  # import FIRST: seeds RNG and points caches at learning/.cache
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04, Q13)

import torch  # noqa: E402
from pydantic import BaseModel, ConfigDict  # noqa: E402

rng = learnkit.setup()

# ---------------------------------------------------------------------------------------------
# Challenge 1 — NestedSchemaMasker: Hierarchical JSON Schema Constrained Decoding
# ---------------------------------------------------------------------------------------------

class SubsystemMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: Literal["us-east", "us-west", "eu-west"]
    cluster_id: Literal[1, 2, 3]

class NestedTicket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    meta: SubsystemMeta
    tag: Literal["latency", "outage", "security"]

REGIONS = ["us-east", "us-west", "eu-west"]
CLUSTERS = [1, 2, 3]
TAGS = ["latency", "outage", "security"]

CANONICAL_NESTED = [
    f'{{"meta": {{"region": "{r}", "cluster_id": {c}}}, "tag": "{t}"}}'
    for r in REGIONS for c in CLUSTERS for t in TAGS
]

NESTED_VOCAB = [
    '{"meta": {"region": "',
    '", "cluster_id": ',
    '1', '2', '3',
    '}, "tag": "',
    'us-east', 'us-west', 'eu-west',
    'latency', 'outage', 'security',
    '"}',
    '<eos>',
    # distractors
    '```json\n', '```', '\n', 'null', '"error"', 'us-central', 'billing'
]

class NestedSchemaMasker:
    """Grammar prefix masker for nested JSON schemas."""
    def __init__(self, canonical_targets: list[str], vocab: list[str]):
        self.targets = list(canonical_targets)
        self.vocab = list(vocab)
        self.target_set = set(self.targets)

    def mask_logits(self, logits: torch.Tensor, prefix: str) -> torch.Tensor:
        is_complete = prefix in self.target_set
        allowed = torch.zeros(len(self.vocab), dtype=torch.bool)
        for idx, tok in enumerate(self.vocab):
            if tok == '<eos>':
                if is_complete:
                    allowed[idx] = True
            elif not is_complete:
                cand = prefix + tok
                if any(w.startswith(cand) for w in self.targets):
                    allowed[idx] = True
        masked = logits.clone()
        masked[~allowed] = -torch.inf
        return masked

def test_challenge_1():
    print("--- Challenge 1: NestedSchemaMasker ---")
    masker = NestedSchemaMasker(CANONICAL_NESTED, NESTED_VOCAB)
    passed = 0
    total = 30
    for trial in range(total):
        prefix = ""
        g = torch.Generator().manual_seed(2000 + trial)
        for _ in range(25):
            raw_logits = torch.randn(len(NESTED_VOCAB), generator=g)
            logits = masker.mask_logits(raw_logits, prefix)
            probs = torch.softmax(logits, dim=-1)
            tok_id = torch.multinomial(probs, 1).item()
            tok = NESTED_VOCAB[tok_id]
            if tok == '<eos>':
                break
            prefix += tok
            if prefix in CANONICAL_NESTED:
                break
        parsed = NestedTicket.model_validate_json(prefix)
        assert parsed.meta.region in REGIONS
        assert parsed.meta.cluster_id in CLUSTERS
        assert parsed.tag in TAGS
        passed += 1

    assert passed == total, f"Expected {total}/{total} nested validations, got {passed}"
    print(f"✅ Challenge 1 passed: {passed}/{total} nested schemas validated with Pydantic.")

# ---------------------------------------------------------------------------------------------
# Challenge 2 — RegexConstrainedDecoder: Regular Expression Pattern Masking
# ---------------------------------------------------------------------------------------------

REGEX_PATTERN = r"^[A-Z]{3}-\d{4}$"  # Airport/ticket code format: e.g. SFO-1024

REGEX_VOCAB = [
    # Letters
    "SFO", "JFK", "LAX", "ORD", "BOS", "SEA",
    "A", "B", "C",
    # Separator
    "-",
    # Numbers
    "1024", "9901", "4040", "8821", "1234",
    "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
    "<eos>",
    # Distractors
    "invalid", "sfo", "--", "12345", "XXXX", " "
]

def is_valid_regex_prefix(prefix: str) -> bool:
    """Checks whether the prefix can be completed into a string matching ^[A-Z]{3}-\\d{4}$."""
    n = len(prefix)
    if n > 8:
        return False
    for i, char in enumerate(prefix):
        if i < 3:
            if not char.isupper():
                return False
        elif i == 3:
            if char != "-":
                return False
        elif i > 3:
            if not char.isdigit():
                return False
    return True

class RegexMasker:
    """Masker enforcing regex prefix compliance."""
    def __init__(self, vocab: list[str]):
        self.vocab = list(vocab)

    def mask_logits(self, logits: torch.Tensor, prefix: str) -> torch.Tensor:
        is_complete = bool(re.fullmatch(REGEX_PATTERN, prefix))
        allowed = torch.zeros(len(self.vocab), dtype=torch.bool)
        for idx, tok in enumerate(self.vocab):
            if tok == '<eos>':
                if is_complete:
                    allowed[idx] = True
            elif not is_complete:
                cand = prefix + tok
                if is_valid_regex_prefix(cand):
                    allowed[idx] = True
        masked = logits.clone()
        masked[~allowed] = -torch.inf
        return masked

def test_challenge_2():
    print("--- Challenge 2: RegexConstrainedDecoder ---")
    masker = RegexMasker(REGEX_VOCAB)
    passed = 0
    total = 30
    for trial in range(total):
        prefix = ""
        g = torch.Generator().manual_seed(3000 + trial)
        for _ in range(15):
            raw_logits = torch.randn(len(REGEX_VOCAB), generator=g)
            logits = masker.mask_logits(raw_logits, prefix)
            probs = torch.softmax(logits, dim=-1)
            tok_id = torch.multinomial(probs, 1).item()
            tok = REGEX_VOCAB[tok_id]
            if tok == '<eos>':
                break
            prefix += tok
            if re.fullmatch(REGEX_PATTERN, prefix):
                break
        assert re.fullmatch(REGEX_PATTERN, prefix), f"Prefix {prefix!r} failed regex {REGEX_PATTERN}"
        passed += 1

    assert passed == total, f"Expected {total}/{total} regex matches, got {passed}"
    print(f"✅ Challenge 2 passed: {passed}/{total} outputs strictly matched {REGEX_PATTERN}.")

if __name__ == "__main__":
    test_challenge_1()
    test_challenge_2()
    print("✅ All 05 challenges solved")
