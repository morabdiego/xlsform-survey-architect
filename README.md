# xlsform-survey-architect

An AI agent skill and Python validation toolkit for designing, building, testing, and documenting production **XLSForm** surveys (**KoboToolbox**, **ODK**, and **Enketo**).

Born from real-world household, labor, and financial-inclusion field surveys, this skill goes far beyond XLSForm syntax — it encodes a **form-as-code** methodology that prevents polymorphic variables, XPath 1.0 / Enketo runtime bugs, mobile interview friction, and cross-wave schema breaks.

## Install as an Agent Skill

```bash
npx skills add morabdiego/xlsform-survey-architect
```

Or install globally for all projects:

```bash
npx skills add morabdiego/xlsform-survey-architect -g
```

## What's Inside

| Path | Purpose |
|---|---|
| [`SKILL.md`](./SKILL.md) | 6-phase workflow & non-negotiable XLSForm architecture rules (progressive disclosure) |
| [`references/xpath1-enketo-gotchas.md`](./references/xpath1-enketo-gotchas.md) | Battle-tested XPath 1.0, `pyxform`, and Enketo traps (empty XML nodes, `'10' < '6'`, `select_multiple`, flat 2-stage repeats, DAG order) |
| [`references/canonical-aggregation-patterns.md`](./references/canonical-aggregation-patterns.md) | Capture vs. canonical layers, orthogonal axes, uniform `$100k` range rescues, normalized monthly flows, math-first derivation |
| [`references/field-ux-and-human-export.md`](./references/field-ux-and-human-export.md) | Mobile field ergonomics, zero negative sentinel codes, soft `acknowledge` checks, and zero-code Markdown export standard |
| [`scripts/validate_xlsform.py`](./scripts/validate_xlsform.py) | Standalone CLI validator (`pyxform` compile + 0 warnings + static XPath/choice/reference/v1 checks + JSON report) |
| [`scripts/export_readable_md.py`](./scripts/export_readable_md.py) | Automated scaffolder that converts any `survey.xlsx` into a zero-code human-readable Markdown questionnaire |
| [`examples/builder_template.py`](./examples/builder_template.py) | Minimal runnable Python form-as-code builder demonstrating 2-stage flat repeats and canonical aggregation |
| [`examples/test_xlsform_template.py`](./examples/test_xlsform_template.py) | Behavioral TDD contract test template using `pytest` + `pyxform` |

## CLI Toolkit Usage

Requires Python 3.11+ (managed with [`uv`](https://docs.astral.sh/uv/)):

```bash
# Validate any XLSForm (.xlsx -> compiled XML + full static checks)
uv run python scripts/validate_xlsform.py \
  --xlsx path/to/survey.xlsx \
  --xml-out path/to/survey.xml \
  --json-out path/to/validation_report.json

# Optional: verify non-empty choice_filter metadata and v1 code preservation
uv run python scripts/validate_xlsform.py \
  --xlsx path/to/survey_v2.xlsx \
  --v1-xlsx path/to/survey_v1.xlsx \
  --preserve-lists region,yes_no \
  --require-choice-cols modalities:allowed_types,card_modes

# Scaffold a non-technical Markdown questionnaire from an XLSForm
uv run python scripts/export_readable_md.py \
  --xlsx path/to/survey.xlsx \
  --out path/to/QUESTIONNAIRE.md
```

## Development & Tests

```bash
uv run ruff check .
uv run pytest -q
```

## License

MIT — see [`LICENSE`](./LICENSE).
