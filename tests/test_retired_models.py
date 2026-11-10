"""Unit tests for tools/check_retired_models.py and tools/bq_dry_run.py."""

from __future__ import annotations

from pathlib import Path

from tools import bq_dry_run, check_retired_models

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_negative_fixture_retired_model_detected() -> None:
    retired = check_retired_models.load_retired_models()
    hits = check_retired_models.scan_file(FIXTURES_DIR / "bad_markdown.md", retired)
    assert any("gemini-2.5-" in m and "gemini-2.5-flash" in line for _, m, line in hits), "Expected gemini-2.5-flash to be flagged"


def test_negative_fixture_two_arg_ai_if_and_default_connection_detected() -> None:
    _, errors = bq_dry_run.validate_sql_file(FIXTURES_DIR / "bad_query.sql")
    joined = "\n".join(errors)
    assert "2-argument AI.IF/AI.SCORE" in joined
    assert "connection_id => 'DEFAULT'" in joined


def test_clean_sql_passes() -> None:
    sql = """
    SELECT
      AI.IF(('Is this ticket urgent? ', ticket_text)) AS is_urgent
    FROM `my_project.my_dataset.tickets`;
    """
    errors = bq_dry_run.validate_sql_text(sql, "clean.sql")
    assert errors == []


from tests.conftest import make_unittest_loader  # noqa: E402

load_tests = make_unittest_loader(__file__)

