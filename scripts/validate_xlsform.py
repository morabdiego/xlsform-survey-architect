"""Reusable XLSForm validator: pyxform compilation + static XPath/schema checks."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd
from pyxform.xls2xform import convert

_VAR_REF_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
_LEX_CMP_RE = re.compile(r"\$\{[^}]+\}\s*(?:<=|>=|<|>)\s*'\d+'")
_LOGIC_COLS = ("relevant", "constraint", "calculation", "choice_filter", "repeat_count")


def _max_repeat_depth(survey: pd.DataFrame) -> int:
    depth = 0
    max_depth = 0
    for row_type in survey["type"].str.strip():
        if row_type == "begin_repeat":
            depth += 1
            max_depth = max(max_depth, depth)
        elif row_type == "end_repeat":
            depth = max(0, depth - 1)
    return max_depth


def _find_bad_select_multiple_exprs(survey: pd.DataFrame) -> list[tuple[str, str, str, str]]:
    sm_vars = set(
        survey.loc[survey["type"].str.strip().str.startswith("select_multiple "), "name"].str.strip()
    )
    findings: list[tuple[str, str, str, str]] = []
    for _, row in survey.iterrows():
        for col in ("relevant", "constraint"):
            expr = str(row.get(col, ""))
            if not expr:
                continue
            for var in sm_vars:
                if re.search(rf"\$\{{{re.escape(var)}\}}\s*(!?=)\s*'[^']+'", expr):
                    findings.append((str(row["name"]), col, var, expr))
    return findings


def _find_lexicographic_comparisons(survey: pd.DataFrame) -> list[tuple[str, str, str]]:
    findings: list[tuple[str, str, str]] = []
    for _, row in survey.iterrows():
        for col in ("relevant", "constraint", "calculation"):
            expr = str(row.get(col, ""))
            if expr and _LEX_CMP_RE.search(expr):
                findings.append((str(row["name"]), col, expr))
    return findings


def _find_missing_choice_lists(survey: pd.DataFrame, choices: pd.DataFrame) -> list[tuple[str, str]]:
    valid_lists = set(choices["list_name"].str.strip()) if len(choices) else set()
    missing: list[tuple[str, str]] = []
    for _, row in survey.iterrows():
        row_type = str(row["type"]).strip()
        if row_type.startswith(("select_one ", "select_multiple ")):
            target = row_type.split(None, 1)[1].strip()
            if not target.startswith("${") and target not in valid_lists:
                missing.append((str(row["name"]), target))
    return missing


def _find_duplicate_choice_codes(choices: pd.DataFrame) -> list[tuple[str, str]]:
    if not len(choices):
        return []
    seen: set[tuple[str, str]] = set()
    duplicates: list[tuple[str, str]] = []
    for _, row in choices.iterrows():
        pair = (str(row["list_name"]).strip(), str(row["name"]).strip())
        if not pair[0] or not pair[1]:
            continue
        if pair in seen and pair not in duplicates:
            duplicates.append(pair)
        seen.add(pair)
    return duplicates


def _find_reference_issues(
    survey: pd.DataFrame,
) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    first_index: dict[str, int] = {}
    for idx, row in survey.iterrows():
        name = str(row["name"]).strip()
        if name and name not in first_index:
            first_index[name] = int(idx)

    undefined: list[tuple[str, str, str]] = []
    forward: list[tuple[str, str, str]] = []
    for idx, row in survey.iterrows():
        row_name = str(row["name"]).strip()
        for col in _LOGIC_COLS:
            expr = str(row.get(col, ""))
            if not expr:
                continue
            for ref in _VAR_REF_RE.findall(expr):
                if ref not in first_index:
                    undefined.append((row_name, col, ref))
                elif first_index[ref] >= int(idx):
                    forward.append((row_name, col, ref))
    return undefined, forward


def _find_missing_choice_metadata(
    choices: pd.DataFrame,
    require_choice_cols: dict[str, tuple[str, ...]] | None,
) -> dict[str, int]:
    if not require_choice_cols:
        return {}
    missing: dict[str, int] = {}
    for list_name, cols in require_choice_cols.items():
        subset = choices[choices["list_name"].str.strip() == list_name] if len(choices) else pd.DataFrame()
        for col in cols:
            if col not in subset.columns:
                missing[f"{list_name}.{col}"] = len(subset) if len(subset) else 1
                continue
            empty_count = int((subset[col].astype(str).str.strip() == "").sum())
            if empty_count:
                missing[f"{list_name}.{col}"] = empty_count
    return missing


def _find_missing_v1_codes(
    choices: pd.DataFrame,
    v1_xlsx: Path | None,
    preserve_lists: tuple[str, ...],
) -> list[tuple[str, list[str]]]:
    if v1_xlsx is None or not preserve_lists:
        return []
    choices_v1 = pd.read_excel(v1_xlsx, sheet_name="choices", dtype=str).fillna("")
    missing: list[tuple[str, list[str]]] = []
    for list_name in preserve_lists:
        v1_codes = set(choices_v1.loc[choices_v1["list_name"].str.strip() == list_name, "name"].str.strip())
        v2_codes = set(choices.loc[choices["list_name"].str.strip() == list_name, "name"].str.strip())
        diff = sorted(v1_codes - v2_codes)
        if diff:
            missing.append((list_name, diff))
    return missing


def _compile_pyxform(xlsx_path: Path, xml_out: Path | None) -> tuple[int, list[str], str]:
    try:
        res = convert(xlsform=str(xlsx_path), validate=False)
    except Exception as exc:
        return 0, [], str(exc)
    if xml_out is not None:
        xml_out.parent.mkdir(parents=True, exist_ok=True)
        xml_out.write_text(res.xform, encoding="utf-8")
    return len(res.xform.encode("utf-8")), list(res.warnings), ""


def validate_xlsform(
    xlsx_path: Path,
    *,
    xml_out: Path | None = None,
    v1_xlsx: Path | None = None,
    preserve_lists: tuple[str, ...] = (),
    max_repeat_depth: int = 1,
    require_choice_cols: dict[str, tuple[str, ...]] | None = None,
) -> dict:
    """Run pyxform compilation and static XLSForm/XPath integrity checks."""
    survey = pd.read_excel(xlsx_path, sheet_name="survey", dtype=str).fillna("")
    choices = pd.read_excel(xlsx_path, sheet_name="choices", dtype=str).fillna("")
    settings = pd.read_excel(xlsx_path, sheet_name="settings", dtype=str).fillna("")

    xml_bytes, pyx_warnings, pyx_error = _compile_pyxform(xlsx_path, xml_out)

    names = [n for n in survey["name"].str.strip() if n]
    duplicate_names = sorted({n for n in names if names.count(n) > 1})
    repeat_depth = _max_repeat_depth(survey)
    bad_sm = _find_bad_select_multiple_exprs(survey)
    lex_cmp = _find_lexicographic_comparisons(survey)
    missing_lists = _find_missing_choice_lists(survey, choices)
    dup_choice_codes = _find_duplicate_choice_codes(choices)
    undef_refs, fwd_refs = _find_reference_issues(survey)
    missing_meta = _find_missing_choice_metadata(choices, require_choice_cols)
    missing_v1 = _find_missing_v1_codes(choices, v1_xlsx, preserve_lists)

    passed = (
        not pyx_error
        and not pyx_warnings
        and not duplicate_names
        and repeat_depth <= max_repeat_depth
        and not bad_sm
        and not lex_cmp
        and not missing_lists
        and not dup_choice_codes
        and not undef_refs
        and not fwd_refs
        and not missing_meta
        and not missing_v1
    )

    return {
        "status": "PASS" if passed else "FAIL",
        "xlsx": xlsx_path.name,
        "version": str(settings["version"].iloc[0]) if "version" in settings.columns and len(settings) else "",
        "form_title": str(settings["form_title"].iloc[0]) if "form_title" in settings.columns and len(settings) else "",
        "xml_bytes": xml_bytes,
        "pyxform_error": pyx_error,
        "pyxform_warnings": pyx_warnings,
        "survey_rows": len(survey),
        "choices_rows": len(choices),
        "duplicate_names": duplicate_names,
        "max_repeat_depth": repeat_depth,
        "bad_select_multiple_exprs": bad_sm,
        "lexicographic_string_comparisons": lex_cmp,
        "missing_choice_lists": missing_lists,
        "duplicate_choice_codes": dup_choice_codes,
        "undefined_references": undef_refs,
        "forward_references": fwd_refs,
        "missing_choice_metadata": missing_meta,
        "missing_v1_codes": missing_v1,
    }


def _parse_choice_col_specs(specs: list[str] | None) -> dict[str, tuple[str, ...]]:
    out: dict[str, tuple[str, ...]] = {}
    for spec in specs or []:
        list_name, cols_raw = spec.split(":", 1)
        out[list_name.strip()] = tuple(c.strip() for c in cols_raw.split(",") if c.strip())
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an XLSForm workbook with pyxform + static checks.")
    parser.add_argument("--xlsx", type=Path, required=True, help="Path to the XLSForm .xlsx file")
    parser.add_argument("--xml-out", type=Path, default=None, help="Optional output path for compiled XForm XML")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional output path for JSON report")
    parser.add_argument("--v1-xlsx", type=Path, default=None, help="Optional baseline XLSForm for code preservation")
    parser.add_argument("--preserve-lists", type=str, default="", help="Comma-separated choice list names to preserve")
    parser.add_argument("--max-repeat-depth", type=int, default=1, help="Maximum allowed repeat nesting depth")
    parser.add_argument(
        "--require-choice-cols",
        nargs="*",
        default=[],
        help="Required non-empty metadata columns formatted as list_name:col1,col2",
    )
    args = parser.parse_args(argv)

    preserve = tuple(x.strip() for x in args.preserve_lists.split(",") if x.strip())
    req_cols = _parse_choice_col_specs(args.require_choice_cols)
    rep = validate_xlsform(
        args.xlsx,
        xml_out=args.xml_out,
        v1_xlsx=args.v1_xlsx,
        preserve_lists=preserve,
        max_repeat_depth=args.max_repeat_depth,
        require_choice_cols=req_cols,
    )

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"STATUS: {rep['status']} (v{rep['version']}) | xml={rep['xml_bytes']}B "
        f"| warnings={len(rep['pyxform_warnings'])} | dup={len(rep['duplicate_names'])} "
        f"| depth={rep['max_repeat_depth']} | bad_sm={len(rep['bad_select_multiple_exprs'])} "
        f"| lex={len(rep['lexicographic_string_comparisons'])} | undef={len(rep['undefined_references'])} "
        f"| fwd={len(rep['forward_references'])} | meta_miss={len(rep['missing_choice_metadata'])}"
    )
    return 0 if rep["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
