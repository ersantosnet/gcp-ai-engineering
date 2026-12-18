# Attesters

Deterministic non-LLM verifier scripts used by OKF consumers to attest runtime receipts.

- [sql_equality.py](sql_equality.py) — Authoritative BigQuery job re-read attester delegating to `okf_lab.attestation.attest_sql_equality`.
