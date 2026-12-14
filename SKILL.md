---
name: xlsform-survey-architect
description: >-
  Use when designing, building, refactoring, auditing, validating, or documenting
  production XLSForm surveys for KoboToolbox, ODK, or Enketo. Enforces form-as-code
  authoring in Python, canonical aggregable data modeling across heterogeneous routes,
  XPath 1.0 / Enketo safety, mobile field ergonomics, automated pyxform validation,
  and non-technical Markdown questionnaire exports.
---

# XLSForm Survey Architect

Build field-ready social and economic XLSForm surveys that are **trivial to aggregate downstream**, **bug-free in Enketo/Kobo/ODK**, and **low-friction for interviewers**.

## Core Workflow (6 Phases)

Follow these phases in order whenever creating or refactoring a survey:

### Phase 1 — Define the Canonical Data Model First
Before writing a single question, lock the **analytical contract**:
1. List the **canonical variables** that downstream tables/dashboards must aggregate uniformly across all records (e.g., current balance, normalized monthly flow, binary status flags, unified category codes).
2. Separate **orthogonal axes** instead of writing tangled ad-hoc skip conditions:
   - **Operational/structural axis** (how the item works: e.g., revolving vs. fixed installments vs. open balance).
   - **Institutional/contextual axis** (who/what the actor is: e.g., formal vs. informal).
3. Classify the route **before** asking polymorphic numeric questions so no column mixes incompatible concepts (such as original principal vs. current remaining balance).

Read [Canonical Aggregation Patterns](./references/canonical-aggregation-patterns.md) when designing multi-route modules, rescue brackets, or cross-wave schemas.

### Phase 2 — Author the Form as Code (Python)
Never hand-edit XPath formulas in Excel. Treat Python as the single source of truth and `.xlsx`/`.xml` as deterministic generated artifacts:
- Use row builders (`_q()`, `_ch()`) and single-source-of-truth tuples `(code, label, midpoint)` to generate both `choices` rows and XPath midpoint expressions (`_expr_punto_medio_tabla()`).
- Decompose large repeats into pure sub-block functions (identification/routing, core numeric inputs, contextual conditions, status/outcomes, canonical consolidation).
- Keep sheets clean: `survey`, `choices`, `settings` (`style: pages`, `version`, `instance_name`), and `changelog`.
- Start from [builder_template.py](./examples/builder_template.py) for new surveys.

### Phase 3 — Separate Capture from Consolidation
- Use the `*_preg` → `calculate` pattern whenever a canonical variable can be auto-resolved for some routes and asked explicitly for others (e.g., `scheme_preg` → `scheme`, `purpose_auto` + `purpose_preg` → `purpose`).
- **Avoid nested repeats** (`max_repeat_depth == 1`). Flatten parent × child loops using a 2-stage flat repeat with dot-separated tokens (`entity.modality.index`) joined via `join(' ', ...)` and unpacked via `selected-at(..., position(..) - 1)`. Pair checklist-driven repeats with an optional **free rescue repeat** at the end (`repeat_*_extra`, cloned from the same Python block factory) so interviewers can add forgotten items without swiping back and causing positional shifting.
- Store static entity metadata in `choices` columns and query via `instance('catalog')/root/item[name=${code}]/col`.

Read [XPath 1.0 & Enketo Gotchas](./references/xpath1-enketo-gotchas.md) before writing `choice_filter`, `relevant`, `constraint`, or `calculation` expressions.

### Phase 4 — Apply Field Ergonomics & Consistent Copy
- Never ask interviewers to type negative sentinel codes (`-9`, `-8`, `99`) into numeric fields. Leave numeric inputs optional and rescue blanks via a single-step `appearance="minimal"` range dropdown (same bin granularity and top midpoint across the entire survey).
- Drop secondary `*_nsnc` screens on non-critical numeric fields to cut interview fatigue; keep them only on mission-critical fields without range rescues (e.g., dates).
- Use soft `acknowledge` checks for suspicious-but-possible combinations instead of hostile hard blocks.
- Keep `label` (spoken aloud to respondent) and `hint` (instruction to interviewer) grammatically consistent, and use short display tokens in dynamic interpolations.
- Add a final review note (`field-list`) summarizing every repeat item and computed household totals, followed by a free rescue repeat (`has_extra_*` → `repeat_*_extra`) when repeats are driven by an earlier checklist.
- Gate `begin_group` (`field-list`) screens inside repeats with `relevant` whenever all interactive inputs can be hidden, so interviewers never swipe through note-only empty screens (and keep all `calculate` rows outside the conditional group).

Read [Field UX & Human-Readable Exports](./references/field-ux-and-human-export.md) for appearance rules, copy audits, and non-technical export standards.

### Phase 5 — Enforce Automated Validation (TDD + `pyxform`)
1. Write behavioral contract tests first using [test_xlsform_template.py](./examples/test_xlsform_template.py) (verify route order, skip logic, constraints, canonical calculations, and `pyxform` compilation on `tmp_path`).
2. Run the standalone validator:
   ```bash
   uv run python scripts/validate_xlsform.py --xlsx path/to/survey.xlsx --xml-out path/to/survey.xml
   ```
   Require `STATUS: PASS` with **0 `pyxform` warnings**, **0 duplicate names**, `max_repeat_depth <= 1`, **0 `select_multiple` `=` comparisons**, **0 lexicographic numeric-string comparisons**, **0 JavaRosa-unsupported `substring()` calls**, **0 invalid `appearance="quick"` usages**, **0 `calculate` rows inside conditional `begin_group`s**, **0 bare `appearance="search"` usages**, **0 missing choice lists**, **0 duplicate choice codes**, **0 undefined/forward `${var}` references**, and (when upgrading waves) **0 dropped v1 codes**; also review any `potential_empty_repeat_screens` warnings.
3. Perform a full end-to-end pilot submission in **both Enketo Express and KoboCollect (Android / JavaRosa)** covering every extreme route — passing `pyxform` (`0` warnings) and Enketo does **not** guarantee JavaRosa compatibility.

### Phase 6 — Produce Non-Technical Deliverables
Always ship a zero-code Markdown questionnaire for field coordinators, researchers, and reviewers who do not read XLSForms:
```bash
uv run python scripts/export_readable_md.py --xlsx path/to/survey.xlsx --out path/to/QUESTIONNAIRE.md
```
Then refine the generated draft so every skip rule, loop, and warning is written in natural language (`📌`, `👉`, `🔁`, `⚠️`) with zero `${var}` or XPath syntax.

## Non-Negotiable Rules
- **Never** rely on `col = ''` in a `choice_filter` — `pyxform` omits empty choice cells from XML, making `= ''` evaluate to `FALSE` in Enketo. Always populate explicit tokens and use `selected(col, ${var})`.
- **Never** use string range comparisons like `${x} >= '6' and ${x} <= '10'` in XPath 1.0 (`'10' < '6'` lexicographically). Always use `selected('6 7 8 9 10', ${x})` or `number(...)`.
- **Never** compare a `select_multiple` variable with `= 'code'` in `relevant`/`constraint` — always use `selected(${var}, 'code')`.
- **Never** use `substring()` — JavaRosa / KoboCollect does not implement it and crashes at runtime. Always use `substr(s, start0, end0)` (0-based, end exclusive), `substring-before()`, or `substring-after()`.
- **Never** place `appearance="quick"` inside a `field-list` group, on non-`select_one` types, or combined with `minimal`, `search`, or `likert` — in KoboCollect it auto-skips the entire `field-list` screen on tap.
- **Never** place a `calculate` inside a `begin_group` with a `relevant` expression — when the group is non-relevant, all child `calculate` nodes become non-relevant and evaluate to `''`.
- **Never** use bare `appearance="search"` on `select_one`/`select_multiple` — KoboCollect ignores it; use `appearance="autocomplete"` on its own screen outside `field-list`.
- **Never** reuse retired choice codes from earlier survey waves; preserve codes and normalize labels only.
- **Never** commit Excel temporary lock files (`~$*.xlsx`).
