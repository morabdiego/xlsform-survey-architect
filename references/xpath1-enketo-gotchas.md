# XPath 1.0, `pyxform`, Enketo, and JavaRosa (KoboCollect) Gotchas

Hard-won runtime traps encountered when compiling XLSForms with `pyxform` and running them in **Enketo Express** and **KoboCollect / ODK Collect (JavaRosa)** on Android devices, along with verified safe patterns.

> [!IMPORTANT]
> Passing `pyxform` with `0` warnings and working cleanly in Enketo Express does **not** guarantee compatibility with KoboCollect (JavaRosa). Always enforce the static validator checks below and run an end-to-end submission walk-through on KoboCollect Android.

---

## 1. Empty `choices` Cells Disappear in Compiled XML (`choice_filter` Trap)

- **Symptom:** A `choice_filter` such as `requires_card = '' or requires_card = ${has_card}` hides valid rows in Enketo even though the Excel cell is blank.
- **Root cause:** `pyxform` omits XML tags for empty cells in `choices`. In XPath 1.0, comparing a missing node against `''` evaluates to `FALSE`.
- **Safe pattern:** Always populate every filter column in `choices` with explicit space-delimited tokens (never leave a cell blank), and match with `selected()`:
  ```xpath
  selected(allowed_types, ${entity_type}) and selected(card_modes, ${emits_card})
  ```
  Example values for `card_modes`: `"none own network"` (always visible), `"own network"` (only card issuers), `"network"` (only network issuers).
- **Guardrail:** Validate with `--require-choice-cols modalities:allowed_types,card_modes` in `scripts/validate_xlsform.py`.

---

## 2. Lexicographic String Comparisons (`'10' < '6'`)

- **Symptom:** `${reason} >= '6' and ${reason} <= '10'` silently fails when `${reason}` is `'10'` (or triggers on `'2'` when testing `>= '10'`).
- **Root cause:** In XPath 1.0, quoted literals are compared as strings alphabetically (`'10'` comes before `'2'` and `'6'`).
- **Safe pattern:** Use `selected()` against an explicit space-delimited allowlist:
  ```xpath
  selected('1 6 7 8 9 10', ${reason})
  ```
  For genuinely numeric comparisons on integer fields, compare against unquoted numbers (`${age} >= 14 and ${age} <= 65`), never quoted digits.

---

## 3. Comparing `select_multiple` with `=`

- **Symptom:** `${sources} = '3'` works only when option `3` is the sole selection, and breaks as soon as the respondent selects `3` together with any other option (`"1 3"`).
- **Safe pattern:** Always use `selected(${sources}, '3')`. The only valid `=` / `!=` checks on a `select_multiple` are emptiness checks (`${sources} = ''` / `${sources} != ''`).
- **Exclusivity pattern for "None of the above" (`99`)**:
  ```xpath
  count-selected(.) = 1 or not(selected(., '99'))
  ```
  With two mutually exclusive options (e.g., `"Always paid in full"` = `4` and `"Don't know"` = `99`):
  ```xpath
  count-selected(.) = 1 or (not(selected(., '4')) and not(selected(., '99')))
  ```

---

## 4. Hiding One Option Without Adding Extra `choices` Columns

When a single choice item (e.g., option `'3'` = *"No fixed due date"*) should appear only on one route (e.g., `open` balance debts), filter directly on `name` — which is guaranteed non-empty for every choice row:

```xpath
name != '3' or ${item_route} = 'open'
```

---

## 5. Avoiding Nested Repeats (`max_repeat_depth == 1`)

- **Why:** Nested repeats complicate Kobo/ODK exports (3-level joins), break several Enketo widgets, and cause data-loss bugs when editing repeat counts backward.
- **2-Stage Flat Repeat Pattern:**
  1. **Repeat 1 (`repeat_entity`):** Loops over selected entities (`repeat_count="${n_entities}"`). Inside, the respondent picks modalities (and counts up to `k`) and a `calculate` emits space-delimited dot tokens:
     `bank_a.visa.1 bank_a.loan.1 bank_a.loan.2`
  2. **Between repeats (in `main`):** Flatten all tokens into one list:
     ```xpath
     lista_items = normalize-space(join(' ', ${entity_tokens}))
     n_items     = if(${lista_items} = '', 0, count-selected(${lista_items}))
     ```
  3. **Repeat 2 (`repeat_item`):** Loops `repeat_count="${n_items}"` and parses each token purely with string functions:
     ```xpath
     item_code     = selected-at(${lista_items}, position(..) - 1)
     item_entity   = substring-before(${item_code}, '.')
     item_rest     = substring-after(${item_code}, '.')
     item_modality = substring-before(${item_rest}, '.')
     item_index    = substring-after(${item_rest}, '.')
     ```
  Result: clean 1-level relational tables (`main` → `repeat_entity`, `main` → `repeat_item`) with deterministic keys and zero nested repeats.

### Avoiding Positional Shifting in Checklist-Driven Repeats
- **Trap:** When `repeat_count` is driven by a prior `select_multiple` via `selected-at(${lista_items}, position(..) - 1)`, swiping back to add or remove an entity shifts the indices of already-entered repeat rows, cross-wiring answers between items.
- **Structural solution (Free Rescue Repeat):** After the module's final summary screen, ask a binary gate (e.g., `has_extra_item`: *"Did you remember any other item that was missed?"*) and open an **unbounded rescue repeat** (`repeat_item_extra`) with category → `autocomplete` entity picker → modality → the exact same item schema cloned from one Python factory with a distinct prefix (e.g., `dx_`). Consolidate both repeats in `main` (`sum(${i_balance_for_sum}) + sum(${dx_balance_for_sum})`) without ever mutating earlier repeat rows.

---

## 6. Dynamic Labels with `jr:choice-name()`

- `jr:choice-name(${code}, '${ref_field}')` requires a `select_one` question pointing to the target list.
- If the code came from a `calculate` or parsed token (not a direct `select_one`), place a hidden anchor question in `survey` with `type: select_one my_list`, `name: ref_my_list`, `relevant: false()`.
- Keep interpolated labels short (`item_modality_short`) so dynamic labels read naturally when spoken aloud by interviewers.

---

## 7. DAG Evaluation Order (No Forward References)

Inside a `repeat`, XForms engines evaluate calculations in document order on initial load.
- Never reference `${x}` in a `calculate`, `relevant`, or `constraint` above the row that defines `x`.
- **Example:** Always place route classification (`scheme_preg` → `scheme` → `route`) **before** `amount_prompt` and `amount`, and place cross-route consolidation variables (like `has_interest` depending on both installment math and card revolving history) at the **end** of the repeat.

---

## 8. Bare `appearance="search"` Ignored in KoboCollect (Use `autocomplete` Outside `field-list`)

- **Symptom:** `appearance="search"` (without CSV parameters) works in some web renderers, but in **KoboCollect / ODK Collect** it is silently ignored and renders the entire list as radio buttons with no search box.
- **Secondary trap:** Packing `autocomplete` inside a multi-question `begin_group` with `appearance="field-list"` can break dropdown rendering or steal scroll focus.
- **Rule:** Always use **`appearance="autocomplete"`** (never bare `search`) for searchable catalogs (25+ sectors, occupations, or entities), and place it on its **own screen outside `field-list`**.
- **Guardrail:** Enforced automatically by `bare_search_appearances` in `scripts/validate_xlsform.py`.

---

## 9. `substring()` Crashes JavaRosa / KoboCollect (Use `substr()`)

- **Symptom:** KoboCollect shows a blocking error dialog (`XPath evaluation: cannot handle function 'substring'`) even though `pyxform` compiled with `0` warnings and Enketo Express ran cleanly.
- **Root cause:** Enketo implements XPath 1.0 `substring(string, start_1based, length)`, whereas **JavaRosa (ODK Collect / KoboCollect) does NOT implement `substring()`**. JavaRosa only supports:
  - `substr(string, start_0based, end_0based)` *(0-based indices, `end` exclusive)*
  - `substring-before(string, delimiter)`
  - `substring-after(string, delimiter)`
- **Safe pattern:**
  ```xpath
  # BAD (crashes KoboCollect / JavaRosa):
  if(string-length(${raw}) > 1, substring(${raw}, 1, string-length(${raw}) - 1), ${raw})

  # GOOD (works in both KoboCollect/JavaRosa and Enketo):
  if(string-length(${raw}) > 1, substr(${raw}, 0, string-length(${raw}) - 1), ${raw})
  ```
- **Guardrail:** Enforced automatically by `javarosa_unsupported_substring` in `scripts/validate_xlsform.py` (blocks `substring(` while permitting `substring-before(` and `substring-after(`).

---

## 10. `appearance="quick"` Inside `field-list` Causes Auto-Skipping in KoboCollect

- **Symptom:** Tapping an answer on the first `select_one` inside a `field-list` screen in KoboCollect immediately jumps to the next screen, skipping remaining questions (including dynamically `relevant` follow-ups on the same screen) and leaving downstream calculates broken.
- **Root cause:** Enketo ignores `quick` inside `field-list`, but in KoboCollect / ODK Collect `quick` literally triggers **immediate screen advance on tap** for the entire `field-list` screen.
- **Strict rules:**
  1. **FORBIDDEN** inside any `begin_group` with `appearance="field-list"` (including nested child groups).
  2. **FORBIDDEN** on any question type other than `select_one`.
  3. **FORBIDDEN** combined with `minimal`, `search`, or `likert`.
  4. **ALLOWED** only on standalone `select_one` screens outside `field-list` (1 question = 1 screen in `style = pages`).
- **Guardrail:** Enforced automatically by `bad_quick_appearances` in `scripts/validate_xlsform.py`.

---

## 11. `calculate` Inside a Conditional `begin_group` Evaluates to Empty (`''`)

- **Symptom:** A `calculate` with an explicit fallback branch (e.g., `if(${e_type} = 'informal', 'loan', ${e_mod_preg})`) placed inside a `begin_group` that has `relevant="${e_type} != 'informal'"` silently evaluates to `''`, causing downstream items to vanish from `join(' ', ...)` lists and repeats.
- **Root cause:** In XForms (both **JavaRosa/KoboCollect** and **Enketo**), when a `begin_group` is non-relevant, **every child node inside it — including `calculate` rows — becomes non-relevant and evaluates to `''`**.
- **Rule:** **Never place a `calculate` inside a `begin_group` that has a `relevant` expression.** Always move `calculate` rows outside the conditional group (immediately after `end_group`), while keeping the `relevant` on the `begin_group` itself to prevent empty note-only screens.
- **Guardrail:** Enforced automatically by `calculates_in_conditional_groups` in `scripts/validate_xlsform.py`.

---

## 12. Windows Excel Lock Files (`~$*.xlsx`)

When a reviewer leaves `survey.xlsx` open in Excel on Windows, writing to it raises `PermissionError` and leaves a `~$survey.xlsx` lock file.
- Always run `pytest` compilation tests against `tmp_path` so validation never depends on overwriting a potentially locked output file.
- Add `~$*.xlsx` to `.gitignore` so temporary lock files are never committed.
