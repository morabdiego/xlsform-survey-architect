"""Export a zero-code, human-readable Markdown questionnaire scaffold from any XLSForm .xlsx."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

_SKIP_TYPES = {"start", "end", "today", "deviceid", "username", "audit", "calculate"}
_INTERP_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
_SIMPLE_FILTER_RE = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*'([^']+)'$")


def _humanize_placeholder(text: str) -> str:
    """Replace `${var_name}` with a clean bracketed label placeholder `[var name]`."""
    return _INTERP_RE.sub(lambda m: f"[{m.group(1).replace('_', ' ')}]", text)


def _humanize_relevant(expr: str) -> str:
    """Produce a clean draft condition string free of raw `${...}` syntax."""
    cleaned = _humanize_placeholder(expr.strip())
    return cleaned.replace("!=", "≠")


def _extract_choice_labels(
    choices: pd.DataFrame,
    list_name: str,
    choice_filter: str,
) -> list[str]:
    if not len(choices) or list_name.startswith("${"):
        return []
    subset = choices[choices["list_name"].str.strip() == list_name]
    match = _SIMPLE_FILTER_RE.match(choice_filter.strip())
    if match and match.group(1) in subset.columns:
        col, val = match.group(1), match.group(2)
        subset = subset[subset[col].astype(str).str.strip() == val]
    return [str(lbl).strip() for lbl in subset["label"] if str(lbl).strip()]


def _type_badge(row_type: str, required: str) -> str:
    req_txt = "Required" if required.lower() in ("yes", "true", "1") else "Optional"
    if row_type.startswith("select_one"):
        return f"Single choice — {req_txt}"
    if row_type.startswith("select_multiple"):
        return f"Multiple choice — {req_txt}"
    if row_type == "integer":
        return f"Number — {req_txt}"
    if row_type == "decimal":
        return f"Decimal — {req_txt}"
    if row_type == "date":
        return f"Date — {req_txt}"
    if row_type == "text":
        return f"Free text — {req_txt}"
    return f"{row_type} — {req_txt}"


def build_readable_markdown(xlsx_path: Path) -> str:
    """Generate a human-readable, zero-code Markdown questionnaire draft from an XLSForm."""
    survey = pd.read_excel(xlsx_path, sheet_name="survey", dtype=str).fillna("")
    choices = pd.read_excel(xlsx_path, sheet_name="choices", dtype=str).fillna("")
    settings = pd.read_excel(xlsx_path, sheet_name="settings", dtype=str).fillna("")

    title = str(settings["form_title"].iloc[0]).strip() if "form_title" in settings.columns and len(settings) else xlsx_path.stem
    version = str(settings["version"].iloc[0]).strip() if "version" in settings.columns and len(settings) else ""
    header = f"# {title} (v{version})" if version else f"# {title}"

    lines = [
        header,
        "",
        "> Auto-generated human-readable questionnaire draft (no variable names or XPath code).",
        "",
    ]

    q_num = 0
    group_depth = 0
    for _, row in survey.iterrows():
        row_type = str(row.get("type", "")).strip()
        relevant = str(row.get("relevant", "")).strip()
        label = _humanize_placeholder(str(row.get("label", "")).strip())
        hint = _humanize_placeholder(str(row.get("hint", "")).strip())
        required = str(row.get("required", "")).strip()
        choice_filter = str(row.get("choice_filter", "")).strip()

        if not row_type or row_type in _SKIP_TYPES or relevant.lower() == "false()":
            continue

        if row_type == "begin_group":
            group_depth += 1
            hashes = "#" * min(group_depth + 1, 4)
            lines.append(f"{hashes} {label or 'Section'}")
            if relevant:
                lines.append(f"📌 *When asked:* {_humanize_relevant(relevant)}")
            lines.append("")
            continue
        if row_type == "end_group":
            group_depth = max(0, group_depth - 1)
            continue
        if row_type == "begin_repeat":
            lines.append(f"### 🔁 Repeating block: {label or 'Repeated section'}")
            if relevant:
                lines.append(f"📌 *When asked:* {_humanize_relevant(relevant)}")
            lines.append("")
            continue
        if row_type == "end_repeat":
            lines.append("---")
            lines.append("")
            continue
        if row_type == "note":
            if label:
                lines.append(f"> {label}")
                if relevant:
                    lines.append(f"> 📌 *Shown when:* {_humanize_relevant(relevant)}")
                lines.append("")
            continue
        if row_type == "acknowledge":
            lines.append(f"- ⚠️ **Screen warning:** {label}")
            if relevant:
                lines.append(f"  📌 *Triggered when:* {_humanize_relevant(relevant)}")
            lines.append("")
            continue

        q_num += 1
        badge = _type_badge(row_type, required)
        lines.append(f"**Q{q_num}. {label}** *({badge})*")
        if relevant:
            lines.append(f"📌 *When asked:* {_humanize_relevant(relevant)}")
        if hint:
            lines.append(f"*Interviewer note:* {hint}")
        if row_type.startswith(("select_one ", "select_multiple ")):
            list_name = row_type.split(None, 1)[1].strip()
            for opt in _extract_choice_labels(choices, list_name, choice_filter):
                lines.append(f"- {opt}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a zero-code Markdown questionnaire from an XLSForm.")
    parser.add_argument("--xlsx", type=Path, required=True, help="Path to the XLSForm .xlsx file")
    parser.add_argument("--out", type=Path, required=True, help="Destination .md file path")
    args = parser.parse_args(argv)

    md = build_readable_markdown(args.xlsx)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")
    print(f"Exported readable questionnaire: {args.out} ({len(md)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
