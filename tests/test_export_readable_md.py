"""Behavioral tests for `scripts/export_readable_md.py`."""
from __future__ import annotations

from pathlib import Path

from scripts.export_readable_md import build_readable_markdown
from scripts.export_readable_md import main as export_cli
from tests.test_validate_xlsform import _write_form


def test_exports_zero_code_readable_markdown(tmp_path: Path) -> None:
    survey = [
        {"type": "start", "name": "start"},
        {"type": "select_one yn", "name": "ref_yn", "label": "Hidden", "relevant": "false()"},
        {"type": "begin_group", "name": "g1", "label": "Section 1: Household"},
        {
            "type": "select_one yn",
            "name": "has_debt",
            "label": "Do you have any active debt?",
            "hint": "Read options aloud.",
            "required": "yes",
        },
        {"type": "calculate", "name": "calc_hidden", "calculation": "if(${has_debt} = '1', 1, 0)"},
        {"type": "begin_repeat", "name": "rep_debt", "label": "Debt details", "relevant": "${has_debt} = '1'"},
        {
            "type": "integer",
            "name": "debt_amount",
            "label": "How much do you owe for **${entity_name}**?",
            "relevant": "${has_debt} = '1'",
        },
        {
            "type": "acknowledge",
            "name": "low_warning",
            "label": "You entered $${debt_amount}. Confirm?",
            "relevant": "${debt_amount} < 5000",
        },
        {"type": "end_repeat", "name": ""},
        {"type": "end_group", "name": ""},
    ]
    choices = [
        {"list_name": "yn", "name": "1", "label": "Yes", "allowed_types": "all"},
        {"list_name": "yn", "name": "2", "label": "No", "allowed_types": "all"},
    ]
    xlsx = _write_form(tmp_path / "sample.xlsx", survey, choices, version="2.0")

    md = build_readable_markdown(xlsx)

    assert "# Test Survey (v2.0)" in md
    assert "Section 1: Household" in md
    assert "Do you have any active debt?" in md
    assert "- Yes" in md and "- No" in md
    assert "🔁" in md
    assert "⚠️" in md
    assert "📌" in md
    # Must omit hidden/technical rows and raw ${...} syntax
    assert "calc_hidden" not in md
    assert "ref_yn" not in md
    assert "${" not in md

    out_md = tmp_path / "QUESTIONNAIRE.md"
    assert export_cli(["--xlsx", str(xlsx), "--out", str(out_md)]) == 0
    assert out_md.read_text(encoding="utf-8") == md
