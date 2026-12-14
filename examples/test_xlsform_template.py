"""Behavioral TDD contract test template for a Python-generated XLSForm."""
from __future__ import annotations

from pathlib import Path

from examples.builder_template import build_survey, export_xlsform
from scripts.validate_xlsform import validate_xlsform


def _by_name() -> dict[str, dict[str, str]]:
    return {row["name"]: row for row in build_survey() if row.get("name")}


def test_route_classified_before_amount() -> None:
    names = [row["name"] for row in build_survey() if row.get("name")]
    assert names.index("i_route") < names.index("i_amount_is_balance") < names.index("i_amount")


def test_canonical_balance_and_principal_separated() -> None:
    by_name = _by_name()
    assert by_name["i_original_principal"]["calculation"] == "if(${i_amount_is_balance} = '0', ${i_amount_est}, '')"
    assert "${i_balance_calc}" in by_name["i_balance"]["calculation"]
    assert by_name["total_balance"]["calculation"] == "if(${n_items} = 0, 0, sum(${i_balance_for_sum}))"


def test_template_compiles_with_zero_warnings(tmp_path: Path) -> None:
    xlsx = export_xlsform(tmp_path / "sample.xlsx")
    rep = validate_xlsform(
        xlsx,
        xml_out=tmp_path / "sample.xml",
        require_choice_cols={"modalities": ("allowed_types", "card_modes")},
    )
    assert rep["status"] == "PASS"
    assert rep["max_repeat_depth"] == 1
    assert rep["pyxform_warnings"] == []
    assert rep["javarosa_unsupported_substring"] == []
    assert rep["bad_quick_appearances"] == []
    assert rep["calculates_in_conditional_groups"] == []
    assert rep["bare_search_appearances"] == []
