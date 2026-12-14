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
    assert rep["javarosa_unsupported_substring"] == []
    assert rep["bad_quick_appearances"] == []
    assert rep["calculates_in_conditional_groups"] == []
    assert rep["bare_search_appearances"] == []
    assert rep["potential_empty_repeat_screens"] == []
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


def test_catches_javarosa_substring_but_allows_substr_and_before_after(tmp_path: Path) -> None:
    survey = [
        {"type": "text", "name": "raw_code", "label": "Code"},
        {
            "type": "calculate",
            "name": "ok_substr",
            "calculation": "substr(${raw_code}, 0, 2)",
        },
        {
            "type": "calculate",
            "name": "ok_before_after",
            "calculation": "concat(substring-before(${raw_code}, '.'), '-', substring-after(${raw_code}, '.'))",
        },
        {
            "type": "calculate",
            "name": "bad_substr",
            "calculation": "if(string-length(${raw_code}) > 1, substring(${raw_code}, 1, 2), ${raw_code})",
        },
    ]
    xlsx = _write_form(tmp_path / "substring.xlsx", survey, [])

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "FAIL"
    assert len(rep["javarosa_unsupported_substring"]) == 1
    assert rep["javarosa_unsupported_substring"][0][0] == "bad_substr"
    assert rep["javarosa_unsupported_substring"][0][1] == "calculation"


def test_catches_bad_quick_appearances_and_allows_standalone_select_one(tmp_path: Path) -> None:
    survey = [
        # Valid: standalone select_one outside field-list
        {
            "type": "select_one yesno",
            "name": "ok_quick",
            "label": "Standalone quick?",
            "appearance": "quick",
        },
        # Invalid: quick inside field-list
        {
            "type": "begin_group",
            "name": "g_fl",
            "label": "Group",
            "appearance": "field-list",
        },
        {
            "type": "select_one yesno",
            "name": "bad_quick_fl",
            "label": "Inside field-list",
            "appearance": "quick",
        },
        {"type": "end_group", "name": ""},
        # Invalid: quick on select_multiple
        {
            "type": "select_multiple yesno",
            "name": "bad_quick_sm",
            "label": "Multi quick",
            "appearance": "quick",
        },
        # Invalid: quick combined with minimal / likert
        {
            "type": "select_one yesno",
            "name": "bad_quick_min",
            "label": "Quick minimal",
            "appearance": "quick minimal",
        },
        {
            "type": "select_one yesno",
            "name": "bad_quick_likert",
            "label": "Quick likert",
            "appearance": "likert quick",
        },
    ]
    choices = [
        {"list_name": "yesno", "name": "1", "label": "Yes", "allowed_types": "all"},
        {"list_name": "yesno", "name": "2", "label": "No", "allowed_types": "all"},
    ]
    xlsx = _write_form(tmp_path / "quick.xlsx", survey, choices)

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "FAIL"
    by_field = {row: reason for row, _, reason in rep["bad_quick_appearances"]}
    assert "ok_quick" not in by_field
    assert "quick_inside_field_list" in by_field["bad_quick_fl"]
    assert "quick_not_select_one" in by_field["bad_quick_sm"]
    assert "quick_incompatible_widget" in by_field["bad_quick_min"]
    assert "quick_incompatible_widget" in by_field["bad_quick_likert"]


def test_catches_calculate_inside_conditional_begin_group(tmp_path: Path) -> None:
    survey = [
        {"type": "select_one yesno", "name": "e_tipo", "label": "Type"},
        {
            "type": "begin_group",
            "name": "g_config",
            "label": "Config",
            "relevant": "${e_tipo} != '2'",
        },
        {"type": "text", "name": "e_detail", "label": "Detail"},
        {
            "type": "calculate",
            "name": "e_mod_final",
            "calculation": "if(${e_tipo} = '2', 'fixed', ${e_detail})",
        },
        {"type": "end_group", "name": ""},
        # Valid: calculate outside conditional group
        {
            "type": "calculate",
            "name": "e_mod_safe",
            "calculation": "if(${e_tipo} = '2', 'fixed', ${e_detail})",
        },
    ]
    choices = [
        {"list_name": "yesno", "name": "1", "label": "Bank", "allowed_types": "all"},
        {"list_name": "yesno", "name": "2", "label": "Informal", "allowed_types": "all"},
    ]
    xlsx = _write_form(tmp_path / "cond_calc.xlsx", survey, choices)

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "FAIL"
    assert rep["calculates_in_conditional_groups"] == [
        ("e_mod_final", "g_config", "${e_tipo} != '2'")
    ]


def test_catches_bare_search_appearance_but_allows_autocomplete(tmp_path: Path) -> None:
    survey = [
        {
            "type": "select_one yesno",
            "name": "ok_auto",
            "label": "Autocomplete",
            "appearance": "autocomplete",
        },
        {
            "type": "select_one yesno",
            "name": "bad_search",
            "label": "Bare search",
            "appearance": "search",
        },
    ]
    choices = [
        {"list_name": "yesno", "name": "1", "label": "Yes", "allowed_types": "all"},
        {"list_name": "yesno", "name": "2", "label": "No", "allowed_types": "all"},
    ]
    xlsx = _write_form(tmp_path / "search.xlsx", survey, choices)

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "FAIL"
    assert rep["bare_search_appearances"] == [("bad_search", "search")]


def test_warns_potential_empty_field_list_screen_in_repeat(tmp_path: Path) -> None:
    survey = [
        {"type": "select_one yesno", "name": "kind", "label": "Kind"},
        {"type": "begin_repeat", "name": "r_items", "label": "Items", "repeat_count": "1"},
        # Risky: field-list in repeat with unconditional note + only conditional inputs + no group relevant
        {
            "type": "begin_group",
            "name": "g_risky",
            "label": "Risky Screen",
            "appearance": "field-list",
        },
        {"type": "note", "name": "n_hdr", "label": "Header note"},
        {
            "type": "text",
            "name": "q_cond",
            "label": "Conditional input",
            "relevant": "${kind} = '1'",
        },
        {"type": "end_group", "name": ""},
        # Safe: group itself has relevant gating it
        {
            "type": "begin_group",
            "name": "g_safe",
            "label": "Safe Screen",
            "appearance": "field-list",
            "relevant": "${kind} = '1'",
        },
        {"type": "note", "name": "n_safe", "label": "Safe header"},
        {
            "type": "text",
            "name": "q_safe",
            "label": "Safe input",
            "relevant": "${kind} = '1'",
        },
        {"type": "end_group", "name": ""},
        {"type": "end_repeat", "name": ""},
    ]
    choices = [
        {"list_name": "yesno", "name": "1", "label": "Yes", "allowed_types": "all"},
        {"list_name": "yesno", "name": "2", "label": "No", "allowed_types": "all"},
    ]
    xlsx = _write_form(tmp_path / "empty_screen.xlsx", survey, choices)

    rep = validate_xlsform(xlsx)
    assert rep["status"] == "PASS"
    assert rep["potential_empty_repeat_screens"] == [
        ("g_risky", "field_list_in_repeat_all_inputs_conditional_without_group_relevant")
    ]
