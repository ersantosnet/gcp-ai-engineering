"""Folder 10 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 10-nlp-foundations/challenges/solutions/05_solutions.py

- Challenge 1 — From-Scratch IBAN Modulo-97 Checksum Validator:
  Implement International Bank Account Number (IBAN) validation using ISO 7064 Modulo 97-10.
  Re-arrange country code and check digits to the end, convert letters to numbers (A=10 .. Z=35),
  and compute integer modulo 97 == 1. Verify on valid and corrupted European IBANs.
- Challenge 2 — Deterministic Reversible Pseudonymization & De-Anonymization:
  Implement reversible entity pseudonymization where identical entity texts receive consistent
  unique identifiers (<PERSON_1>, <PERSON_2>) across the document. Verify that a mocked LLM
  response referring to <PERSON_1> can be accurately de-anonymized back to the original entity text.
"""

from __future__ import annotations

import re

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: ISO 7064 Modulo 97-10 IBAN Validator
# ---------------------------------------------------------------------------------------------------------------------
def validate_iban(iban: str) -> bool:
    """Validate an International Bank Account Number (IBAN) using ISO 7064 Modulo 97-10.

    1. Remove all spaces and convert to uppercase.
    2. Check length (between 15 and 34 characters).
    3. Move the first 4 characters (country code + check digits) to the end.
    4. Convert each letter to two digits (A=10, B=11, ..., Z=35).
    5. Compute the remainder of the resulting large integer divided by 97.
       A valid IBAN yields a remainder of exactly 1.
    """
    clean = re.sub(r"\s+", "", iban).upper()
    if not (15 <= len(clean) <= 34):
        return False
    if not clean[:2].isalpha() or not clean[2:4].isdigit():
        return False

    # Rearrange: first 4 characters move to the end
    rearranged = clean[4:] + clean[:4]

    # Convert letters to digits: A=10, B=11, ... Z=35
    digit_string = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged)

    # Compute modulo 97
    return int(digit_string) % 97 == 1


# Test cases: known valid vs invalid IBANs
VALID_IBANS = [
    "GB82 WEST 1234 5698 7654 32",  # UK
    "DE89 3704 0044 0532 0130 00",  # Germany
    "FR14 2004 1010 0505 0001 3M02 606",  # France
]

INVALID_IBANS = [
    "GB82 WEST 1234 5698 7654 33",  # Altered check digit
    "DE89 3704 0044 0532 0130 01",  # Altered account number
    "SHORT1234",                     # Too short
    "1234 5678 9012 3456",          # Pure digits
]

print("--- Challenge 1: IBAN Validator ---")
for iban in VALID_IBANS:
    is_valid = validate_iban(iban)
    print(f"Valid IBAN:   {iban[:16]}... -> {is_valid}")
    learnkit.check(is_valid, f"Expected {iban} to be valid")

for iban in INVALID_IBANS:
    is_valid = validate_iban(iban)
    print(f"Invalid IBAN: {iban[:16]}... -> {is_valid}")
    learnkit.check(not is_valid, f"Expected {iban} to be rejected")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Deterministic Reversible Pseudonymization
# ---------------------------------------------------------------------------------------------------------------------
class DeterministicPseudonymizer:
    """Consistently maps identical entity values to the same placeholder token and back."""

    def __init__(self) -> None:
        self.entity_to_token: dict[tuple[str, str], str] = {}
        self.token_to_entity: dict[str, str] = {}
        self.type_counters: dict[str, int] = {}

    def pseudonymize(self, text: str, entities: list[tuple[str, str, int, int]]) -> str:
        """entities: list of (entity_type, entity_text, start, end)."""
        # Sort in reverse text offset order
        sorted_entities = sorted(entities, key=lambda e: e[2], reverse=True)
        chars = list(text)

        for etype, etext, start, end in sorted_entities:
            key = (etype, etext.lower())
            if key not in self.entity_to_token:
                count = self.type_counters.get(etype, 0) + 1
                self.type_counters[etype] = count
                token = f"<{etype}_{count}>"
                self.entity_to_token[key] = token
                self.token_to_entity[token] = etext
            else:
                token = self.entity_to_token[key]

            chars[start:end] = list(token)

        return "".join(chars)

    def de_anonymize(self, generated_text: str) -> str:
        """Replace placeholder tokens in generated model output back with original values."""
        result = generated_text
        for token, original in self.token_to_entity.items():
            result = result.replace(token, original)
        return result


print("\n--- Challenge 2: Deterministic Pseudonymization ---")
dp = DeterministicPseudonymizer()

raw_text = (
    "Dr. Alice Smith met with patient Robert Taylor. "
    "Later, Dr. Alice Smith reviewed the medical chart with Robert Taylor."
)

# Entities: (type, text, start, end)
detected = [
    ("PERSON", "Alice Smith", 4, 15),
    ("PERSON", "Robert Taylor", 33, 46),
    ("PERSON", "Alice Smith", 59, 70),
    ("PERSON", "Robert Taylor", 103, 116),
]

pseudonymized = dp.pseudonymize(raw_text, detected)
print("Raw text:\n ", raw_text)
print("Pseudonymized:\n ", pseudonymized)

# Verify consistent token allocation
learnkit.check("<PERSON_1>" in pseudonymized and "<PERSON_2>" in pseudonymized, "Must use indexed tokens")
learnkit.check(pseudonymized.count("<PERSON_1>") == 2, "Alice Smith must be mapped to <PERSON_1> both times")
learnkit.check(pseudonymized.count("<PERSON_2>") == 2, "Robert Taylor must be mapped to <PERSON_2> both times")

# Simulate LLM response referencing the tokens
llm_reply = "Summary: <PERSON_1> prescribed physical therapy to <PERSON_2>."
de_anonymized = dp.de_anonymize(llm_reply)
print("LLM reply:\n ", llm_reply)
print("De-anonymized reply:\n ", de_anonymized)

learnkit.check("Alice Smith" in de_anonymized and "Robert Taylor" in de_anonymized, "De-anonymization must restore names")
print("\n✅ All Challenge solutions for Notebook 05 passed cleanly.")
