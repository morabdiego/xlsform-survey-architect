# xlsform-survey-architect

[![Release](https://img.shields.io/github/v/release/morabdiego/xlsform-survey-architect?style=flat-square)](https://github.com/morabdiego/xlsform-survey-architect/releases)
[![skills.sh](https://img.shields.io/badge/skills.sh-xlsform--survey--architect-black?style=flat-square)](https://skills.sh/morabdiego/xlsform-survey-architect/xlsform-survey-architect)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![XLSForm](https://img.shields.io/badge/XLSForm-Kobo%20%7C%20ODK%20%7C%20Enketo-2E7D32?style=flat-square)](https://xlsform.org/)
[![License: MIT](https://img.shields.io/github/license/morabdiego/xlsform-survey-architect?style=flat-square)](./LICENSE)

An AI agent skill and Python validation toolkit for designing, building, testing, and documenting production **XLSForm** surveys (**KoboToolbox**, **ODK**, and **Enketo**).

Born from real-world household, labor, and financial-inclusion field surveys, this skill goes far beyond XLSForm syntax — it encodes a **form-as-code** methodology that prevents polymorphic variables, XPath 1.0 / Enketo runtime bugs, mobile interview friction, and cross-wave schema breaks.

## Quick Install (`skills.sh`)

Install directly into Antigravity, Claude Code, Cursor, Codex, or any supported agent with a single command:

```bash
npx skills add morabdiego/xlsform-survey-architect
```

Or install globally for all projects:

```bash
npx skills add morabdiego/xlsform-survey-architect -g
```

> Direct skill link: [skills.sh/morabdiego/xlsform-survey-architect](https://skills.sh/morabdiego/xlsform-survey-architect/xlsform-survey-architect)

## What's Inside

| Path | Purpose |
|---|---|
| [`SKILL.md`](./SKILL.md) | 6-phase workflow & non-negotiable XLSForm architecture rules (progressive disclosure) |
| [`references/xpath1-enketo-gotchas.md`](./references/xpath1-enketo-gotchas.md) | Battle-tested XPath 1.0, `pyxform`, Enketo, and JavaRosa/KoboCollect traps (empty XML nodes, `'10' < '6'`, `select_multiple`, `substring()` vs `substr()`, `quick` in `field-list`, `calculate` in conditional groups, bare `search`, flat 2-stage + rescue repeats, DAG order) |
| [`references/canonical-aggregation-patterns.md`](./references/canonical-aggregation-patterns.md) | Capture vs. canonical layers, orthogonal axes, uniform `$100k` range rescues, normalized monthly flows, math-first derivation, rescue repeat consolidation |
| [`references/field-ux-and-human-export.md`](./references/field-ux-and-human-export.md) | Mobile field ergonomics (`quick` / `autocomplete` / `field-list` rules, compact catalogs, rescue repeats), zero negative sentinel codes, soft `acknowledge` checks, and zero-code Markdown export standard |
| [`scripts/validate_xlsform.py`](./scripts/validate_xlsform.py) | Standalone CLI validator (`pyxform` compile + 0 warnings + static XPath/JavaRosa/KoboCollect/choice/reference/v1 checks + JSON report) |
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
