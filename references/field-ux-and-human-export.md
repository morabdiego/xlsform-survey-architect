# Mobile Field Ergonomics & Non-Technical Questionnaire Standard

Practical standards for keeping mobile/tablet interviews fast, clear, and error-resistant in the field, plus the standard format for exporting a zero-code review questionnaire.

---

## 1. Widget & Appearance Selection

| Situation | Recommended Appearance | Why |
|---|---|---|
| Standalone binary or 3–5 short options (`select_one` **outside `field-list`**) | `quick` | Auto-advances on tap in KoboCollect/Enketo on 1-question screens (`style = pages`). **Never** use inside `field-list` (causes KoboCollect to skip the whole screen) or with `minimal`, `search`, `likert`, or `select_multiple`. |
| Long ordered lists (>8 options, e.g., 18 income/balance ranges) | `minimal` | Renders as a compact dropdown instead of an endless vertical scroll |
| Searchable catalogs (25+ sectors/occupations/entities) | `autocomplete` (on its **own screen**, outside `field-list`) | Supported natively in KoboCollect and Enketo; **never** use bare `search` (ignored in KoboCollect) |
| Short cohesive cards (e.g., 5–7 fields of a household member) | `begin_group` with `appearance="field-list"` | One screen per person instead of 7 swipe screens. Inside repeats, gate the `begin_group` itself with `relevant` if all interactive inputs can be hidden so no note-only empty screen renders (and keep `calculate` rows outside the conditional group). |
| Month/year dates (start of loan/job) | `month-year` | Respondents rarely remember exact calendar days |

### Mobile Catalog Density (`select_multiple` in `field-list`)
- Keep option labels short and scannable on small Android screens; trim verbose parenthetical explanations.
- Consolidate redundant *"Other…"* options per category rather than repeating near-duplicates.
- Order checklist categories by field frequency so the most common items appear on earlier screens with less scrolling.

---

## 2. Eliminating Numeric Entry Friction

1. **Zero negative sentinel codes (`-9`, `-8`, `99`) for interviewers:**
   - Never instruct interviewers to type `-9` into an integer field for "Don't know". It causes constraint conflicts (e.g., `. >= 500` rejecting `99`) and pollutes sums.
   - Instead, leave numeric fields optional (`required=""`). When blank (`${x} = ''`), trigger either:
     - A compact `minimal` range dropdown (for monetary amounts) whose last two options are `dont_know` and `refused`, OR
     - A 2-option blank-reason prompt (`*_nsnc`) **only** for mission-critical non-monetary fields (e.g., start date).
2. **Eliminate secondary `*_nsnc` fatigue:**
   - Do not attach `*_nsnc` screens to secondary counts (total installments, paid installments, overdue count, months remaining). Leaving them blank is already unambiguous missing data.
3. **Prefer soft `acknowledge` checks over hostile hard blocks:**
   - Hard `constraint` for physically impossible values (e.g., negative age, `paid > total`, `overdue > total`, future start date).
   - Soft `acknowledge` for suspicious-but-possible values (amount < $5,000, `n × installment < principal`, `total_card_debt < last_statement` when not paid in full, `paid == total` on an active debt).

---

## 3. Copy & Tone Audit Checklist

Before freezing a version, audit every visible `label`, `hint`, and `choice` for:
- **Consistent voice:** `label` = direct spoken question to the respondent (consistent 2nd person); `hint` = concise instruction to the interviewer (never switch from 2nd to 3rd person mid-sentence).
- **Natural dynamic interpolations:** Use short modality names (`Loan`, `Credit card VISA`) and neutral prepositions (`for **[Entity — Modality]**`) so sentences read naturally for both institutions (*Bank X*) and people (*Relative outside the household*).
- **Route-appropriate vocabulary:**
  - Use dynamic prompts when terms differ by route (e.g., *"How many overdue **statements**"* for cards vs. *"How many overdue **installments**"* for loans).
  - Avoid legalistic words like *"garnishment"* or *"lawsuit"* in informal neighborhood/family contexts; prefer neutral wording (*"demanded, withheld, or seized"*) and gate legal-action questions strictly to formal entities.
- **Verification checkpoint & rescue repeat:** At the end of any major repeat module, display a read-only summary screen (`field-list` note) listing each recorded item, its key amount, and computed household totals. For checklist-driven repeats (`repeat_count` + `selected-at`), follow the summary with an optional **free rescue repeat** (*"Did you remember any other item that was missed?"*) instead of instructing interviewers to swipe back and edit the checklist, which avoids positional shifting across already-entered rows.

---

## 4. Non-Technical Markdown Questionnaire Standard (`QUESTIONNAIRE.md`)

Field coordinators, sociologists, economists, and institutional reviewers need to audit routing and wording **without seeing a single variable name, `${ref}`, or XPath expression**.

### Rules for the Human-Readable Document
1. **Zero code artifacts:** Strip all `calculate` rows, hidden `relevant="false()"` anchors, variable names, and XPath syntax. Replace interpolations (`${entity_display}`) with clean bracketed placeholders (`[Entity]`, `[Member Name]`).
2. **Explicit visual markers:**
   - `📌 When asked:` plain-language condition explaining exactly when the question appears.
   - `👉 Routing:` plain-language jump instruction (*"If Yes → skip to 2.5"*).
   - `🔁 Repeating block:` explains what drives the loop (one card per household member / per job / per debt product).
   - `⚠️ Screen warning:` soft consistency check shown to the interviewer.
3. **Separate multi-route modules visually:** Present each operational route (e.g., Route A: Credit Cards, Route B: Installment Loans, Route C: Open-Balance Debts) as its own numbered subsection, followed by the shared convergence blocks.
4. **Workflow:** Run `scripts/export_readable_md.py` to scaffold 100% of visible questions and choices automatically from the compiled `.xlsx`, then perform a final editorial pass to polish all skip conditions into natural prose.
