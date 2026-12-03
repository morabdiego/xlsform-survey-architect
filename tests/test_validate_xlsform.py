"""Behavioral tests for `scripts/validate_xlsform.py` (positive, negative, and real-world)."""
from __future__ import annotations

from pathlib import Path

import openpyxl

from scripts.validate_xlsform import main as validate_cli
from scripts.validate_xlsform import validate_xlsform

SURVEY_COLS = [
    "type",
    "name",
    "label",
    "hint",
    "relevant",
    "constraint",
    "constraint_message",
    "appearance",
    "repeat_count",
    "calculation",
    "required",
    "choice_filter",
]

CHOICES_COLS = ["list_name", "name", "label", "allowed_types"]


def _write_form(
    path: Path,
    survey_rows: list[dict],
    choice_rows: list[dict],
    version: str = "1.0",
) -> Path:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    ws_s = wb.create_sheet("survey")
    ws_s.append(SURVEY_COLS)
    for r in survey_rows:
        ws_s.append([r.get(c, "") for c in SURVEY_COLS])

    ws_c = wb.create_sheet("choices")
    ws_c.append(CHOICES_COLS)
    for r in choice_rows:
        ws_c.append([r.get(c, "") for c in CHOICES_COLS])

    ws_set = wb.create_sheet("settings")
    ws_set.append(["form_title", "form_id", "version", "style"])
    ws_set.append(["Test Survey", "test_survey", version, "pages"])

    wb.save(path)
    return path


def _valid_fixture(path: Path) -> Path:
    survey = [
        {"type": "select_one yesno", "name": "has_loan", "label": "Do you have a loan?", "required": "yes"},
        {
            "type": "integer",
            "name": "amount",
            "label": "Amount?",
            "relevant": "${has_loan} = '1'",
            "constraint": ". > 0",
        },
        {
            "type": "calculate",
            "name": "amount_safe",
            "calculation": "if(${amount} != '', ${amount}, 0)",
        },
    ]
    choices = [
        {"list_name": "yesno", "name": "1", "label": "Yes", "allowed_types": "all"},
        {"list_name": "yesno", "name": "2", "label": "No", "allowed_types": "all"},
    ]
    return _write_form(path, survey, choices)


def test_valid_form_passes_and_writes_xml(tmp_path: Path) -> None:
    xlsx = _valid_fixture(tmp_path / "valid.xlsx")
    xml_out = tmp_path / "valid.xml"

    rep = validate_xlsform(
        xlsx,
        xml_out=xml_out,
        require_choice_cols={"yesno": ("allowed_types",)},
    )

    assert rep["status"] == "PASS"
    assert rep["pyxform_warnings"] == []
    assert rep["duplicate_names"] == []
    assert rep["bad_select_multiple_exprs"] == []
    assert rep["lexicographic_string_comparisons"] == []
    assert rep["missing_choice_lists"] == []
    assert rep["duplicate_choice_codes"] == []
    assert rep["undefined_references"] == []
    assert rep["forward_references"] == []
    assert rep["missing_choice_metadata"] == {}
    assert xml_out.exists() and rep["xml_bytes"] > 0


def test_catches_select_multiple_equals_and_lexicographic_comparison(tmp_path: Path) -> None:
    survey = [
        {"type": "select_multiple opts", "name": "reasons", "label": "Reasons?"},
        {
            "type": "text",
            "name": "bad_sm",
            "label": "Bad SM",
            "relevant": "${reasons} = '1'",
        },
        {
            "type": "text",
            "name": "bad_lex",
            "label": "Bad Lex",
            "relevant": "${reasons} >= '6' and ${reasons} <= '10'",
        },
    ]
    choices = [
        {"list_name": "opts", "name": "1", "label": "A", "allowed_types": "all"},
        {"list_name": "opts", "name": "6", "label": "B", "allowed_types": "all"},
        {"list_name": "opts", "name": "10", "label": "C", "allowed_types": "all"},
    ]
    xlsx = _write_form(tmp_path / "bad_xpath.xlsx", survey, choices)

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "FAIL"
    assert len(rep["bad_select_multiple_exprs"]) == 1
    assert rep["bad_select_multiple_exprs"][0][0] == "bad_sm"
    assert len(rep["lexicographic_string_comparisons"]) == 1
    assert rep["lexicographic_string_comparisons"][0][0] == "bad_lex"


def test_catches_duplicates_missing_list_empty_metadata_and_nested_repeat(tmp_path: Path) -> None:
    survey = [
        {"type": "begin_repeat", "name": "r1", "label": "Outer"},
        {"type": "begin_repeat", "name": "r2", "label": "Inner"},
        {"type": "select_one ghost_list", "name": "dup_q", "label": "Ghost"},
        {"type": "text", "name": "dup_q", "label": "Duplicate"},
        {"type": "end_repeat", "name": ""},
        {"type": "end_repeat", "name": ""},
    ]
    choices = [
        {"list_name": "yesno", "name": "1", "label": "Yes", "allowed_types": "all"},
        {"list_name": "yesno", "name": "1", "label": "Yes again", "allowed_types": ""},
    ]
    xlsx = _write_form(tmp_path / "structural.xlsx", survey, choices)

    rep = validate_xlsform(xlsx, require_choice_cols={"yesno": ("allowed_types",)})
    assert rep["status"] == "FAIL"
    assert rep["duplicate_names"] == ["dup_q"]
    assert rep["max_repeat_depth"] == 2
    assert ("dup_q", "ghost_list") in rep["missing_choice_lists"]
    assert ("yesno", "1") in rep["duplicate_choice_codes"]
    assert rep["missing_choice_metadata"] == {"yesno.allowed_types": 1}


def test_catches_undefined_and_forward_references(tmp_path: Path) -> None:
    survey = [
        {"type": "text", "name": "q1", "label": "Q1", "relevant": "${q2} = '1'"},
        {"type": "text", "name": "q2", "label": "Q2", "relevant": "${does_not_exist} = '1'"},
    ]
    xlsx = _write_form(tmp_path / "refs.xlsx", survey, [])

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "FAIL"
    assert any(ref == "does_not_exist" for _, _, ref in rep["undefined_references"])
    assert any(row == "q1" and ref == "q2" for row, _, ref in rep["forward_references"])


def test_catches_dropped_v1_codes_and_cli_exit_codes(tmp_path: Path) -> None:
    v1 = _write_form(
        tmp_path / "v1.xlsx",
        [{"type": "select_one status", "name": "st", "label": "Status"}],
        [
            {"list_name": "status", "name": "1", "label": "Active", "allowed_types": "all"},
            {"list_name": "status", "name": "2", "label": "Closed", "allowed_types": "all"},
        ],
    )
    v2 = _write_form(
        tmp_path / "v2.xlsx",
        [{"type": "select_one status", "name": "st", "label": "Status"}],
        [{"list_name": "status", "name": "1", "label": "Active", "allowed_types": "all"}],
        version="2.0",
    )

    rep = validate_xlsform(v2, v1_xlsx=v1, preserve_lists=("status",))
    assert rep["status"] == "FAIL"
    assert rep["missing_v1_codes"] == [("status", ["2"])]

    json_out = tmp_path / "report.json"
    assert validate_cli(["--xlsx", str(v2), "--v1-xlsx", str(v1), "--preserve-lists", "status", "--json-out", str(json_out)]) == 1
    assert json_out.exists()

    valid = _valid_fixture(tmp_path / "ok.xlsx")
    assert validate_cli(["--xlsx", str(valid)]) == 0
