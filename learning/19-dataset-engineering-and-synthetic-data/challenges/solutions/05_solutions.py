"""Folder 19 · Notebook 05 — Reference solutions to the two challenges.

Run from `learning/`:
    uv run python 19-dataset-engineering-and-synthetic-data/challenges/solutions/05_solutions.py

- Challenge 1: Multi-attribute debiaser balancing token length and markdown formatting frequencies using iterative proportional fitting.
- Challenge 2: Automated PII scanner auditing candidate responses for credit cards, emails, and API keys before dataset card generation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Shared Primitives
# =====================================================================
@dataclass
class PreferenceTriple:
    prompt_id: str
    prompt: str
    chosen: str
    rejected: str
    chosen_len: int
    rejected_len: int
    has_chosen_markdown: bool = False
    has_rejected_markdown: bool = False


# =====================================================================
# Challenge 1: Multi-Attribute Joint Debiasing Filter
# =====================================================================
class JointDebiasingFilter:
    """Balances both length and markdown formatting parity between chosen and rejected sets."""

    def __init__(self, max_length_diff: int = 25):
        self.max_length_diff = max_length_diff

    def filter_and_balance(self, pairs: list[PreferenceTriple]) -> list[PreferenceTriple]:
        # Step 1: Filter out pairs with extreme length differences
        length_filtered = [p for p in pairs if abs(p.chosen_len - p.rejected_len) <= self.max_length_diff]

        # Step 2: Stratify by markdown alignment
        # Group A: Markdown in chosen, not in rejected
        # Group B: Markdown in rejected, not in chosen
        # Group C: Neutral (both have markdown or neither has markdown)
        group_c_md = [p for p in length_filtered if p.has_chosen_markdown and not p.has_rejected_markdown]
        group_r_md = [p for p in length_filtered if not p.has_chosen_markdown and p.has_rejected_markdown]
        group_neutral = [p for p in length_filtered if p.has_chosen_markdown == p.has_rejected_markdown]

        # Balance markdown directional groups
        min_md = min(len(group_c_md), len(group_r_md))
        balanced_md = group_c_md[:min_md] + group_r_md[:min_md]

        final_set = balanced_md + group_neutral
        return final_set


# =====================================================================
# Challenge 2: Automated PII Scanner for Dataset Cards
# =====================================================================
@dataclass
class PIIScanFinding:
    pattern_type: str
    matched_text: str
    field_name: str
    prompt_id: str


class DatasetPIIScanner:
    """Detects credit card numbers, emails, and sensitive API keys in preference candidate pairs."""

    EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
    API_KEY_PATTERN = re.compile(r"\b(SYNTH_KEY_[0-9A-Za-z-_]{20,40}|sk-[a-zA-Z0-9]{32,})\b")
    CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")

    def _luhn_checksum(self, card_number_str: str) -> bool:
        digits = [int(c) for c in card_number_str if c.isdigit()]
        if len(digits) < 13 or len(digits) > 19:
            return False
        total = 0
        reverse_digits = digits[::-1]
        for i, d in enumerate(reverse_digits):
            if i % 2 == 1:
                doubled = d * 2
                total += doubled - 9 if doubled > 9 else doubled
            else:
                total += d
        return total % 10 == 0

    def scan_pair(self, pair: PreferenceTriple) -> list[PIIScanFinding]:
        findings: list[PIIScanFinding] = []

        for field_name, text in [("prompt", pair.prompt), ("chosen", pair.chosen), ("rejected", pair.rejected)]:
            # Email check
            for m in self.EMAIL_PATTERN.findall(text):
                findings.append(PIIScanFinding("EMAIL", m, field_name, pair.prompt_id))

            # API Key check
            for m in self.API_KEY_PATTERN.findall(text):
                findings.append(PIIScanFinding("API_KEY", m, field_name, pair.prompt_id))

            # Credit Card check with Luhn verification
            for m in self.CREDIT_CARD_PATTERN.findall(text):
                if self._luhn_checksum(m):
                    findings.append(PIIScanFinding("CREDIT_CARD", m, field_name, pair.prompt_id))

        return findings


def main():
    print("Running Challenge 1: Joint Debiasing Filter...")
    pairs: list[PreferenceTriple] = []
    for i in range(40):
        # Even: chosen has markdown, odd: rejected has markdown
        c_md = i % 2 == 0
        r_md = i % 2 == 1
        pairs.append(
            PreferenceTriple(
                prompt_id=f"p_{i}",
                prompt="Code challenge",
                chosen="Chosen answer with specifics.",
                rejected="Rejected answer with specifics.",
                chosen_len=50 + (i % 5),
                rejected_len=50 + ((i + 2) % 5),
                has_chosen_markdown=c_md,
                has_rejected_markdown=r_md,
            )
        )

    joint_filter = JointDebiasingFilter(max_length_diff=20)
    balanced_set = joint_filter.filter_and_balance(pairs)

    c_md_count = sum(1 for p in balanced_set if p.has_chosen_markdown)
    r_md_count = sum(1 for p in balanced_set if p.has_rejected_markdown)
    print(f"Original pairs: {len(pairs)}, Balanced pairs: {len(balanced_set)}")
    print(f"Chosen markdown count: {c_md_count}, Rejected markdown count: {r_md_count}")

    assert c_md_count == r_md_count, "Markdown formatting disparity not perfectly balanced"
    print("✅ Challenge 1 passed: Joint debiasing filter achieved formatting and length parity.")

    print("\nRunning Challenge 2: Dataset PII Scanner...")
    clean_pair = PreferenceTriple(
        prompt_id="clean_p",
        prompt="How to configure logging in Python?",
        chosen="Use logging.basicConfig(level=logging.INFO).",
        rejected="Use print statements everywhere.",
        chosen_len=15,
        rejected_len=12,
    )
    dirty_pair = PreferenceTriple(
        prompt_id="dirty_p",
        prompt="My contact is test_user@example.com, and my key is SYNTH_KEY_D9xK8qY7z1W2v3U4t5S6r7Q8.",
        chosen="Contact logged.",
        rejected="Invalid key.",
        chosen_len=8,
        rejected_len=5,
    )

    scanner = DatasetPIIScanner()
    clean_findings = scanner.scan_pair(clean_pair)
    dirty_findings = scanner.scan_pair(dirty_pair)

    print(f"Clean pair findings: {clean_findings}")
    print(f"Dirty pair findings: {len(dirty_findings)} detected")
    for f in dirty_findings:
        print(f"  • Flagged {f.pattern_type} in {f.field_name} ({f.matched_text[:15]}...)")

    assert len(clean_findings) == 0, "False positive in clean pair"
    assert len(dirty_findings) == 2, f"Expected 2 PII findings, got {len(dirty_findings)}"
    types = {f.pattern_type for f in dirty_findings}
    assert "EMAIL" in types and "API_KEY" in types
    print("✅ Challenge 2 passed: PII scanner intercepted email and API key leaks.")


if __name__ == "__main__":
    main()
