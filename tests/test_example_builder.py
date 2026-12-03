"""End-to-end verification that the bundled examples build, validate, and export cleanly."""
from __future__ import annotations

from pathlib import Path

from examples.builder_template import export_xlsform
from scripts.export_readable_md import build_readable_markdown
from scripts.validate_xlsform import validate_xlsform


def test_example_builder_validates_and_exports_readable_md(tmp_path: Path) -> None:
    xlsx = export_xlsform(tmp_path / "example.xlsx")
    xml_out = tmp_path / "example.xml"

    rep = validate_xlsform(
        xlsx,
        xml_out=xml_out,
        require_choice_cols={"modalities": ("allowed_types", "card_modes")},
    )
    assert rep["status"] == "PASS"
    assert rep["pyxform_warnings"] == []
    assert rep["max_repeat_depth"] == 1
    assert xml_out.exists()

    md = build_readable_markdown(xlsx)
    assert "# Sample Canonical Debt Survey (v1.0)" in md
    assert "${" not in md
    assert "i_balance_for_sum" not in md
