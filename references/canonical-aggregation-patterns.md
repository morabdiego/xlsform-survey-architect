# Canonical Aggregation & Survey Data Modeling Patterns

Design rules ensuring that heterogeneous field records (e.g., formal loans, credit cards, store installments, unpaid bills, informal neighborhood credit, family loans) can be aggregated in a single line of analysis code without brittle route-specific branching.

---

## 1. Capture Layer vs. Canonical Layer

Every complex survey module has **two distinct layers** inside the same `repeat`:

| Layer | Purpose | Characteristics |
|---|---|---|
| **Capture layer** (`*_preg`, route-specific inputs) | Match how respondents actually think and speak in the field | Tailored wording, skips irrelevant items, avoids repetitive questions |
| **Canonical layer** (`calculate` outputs) | Represent one exact economic/social construct across **100% of rows** | Uniform unit, uniform scale, uniform coding, directly summable or comparable |

**Anti-pattern (Polymorphic Column):**
Using one input column `amount` to collect *original loan principal* for loans and *current remaining balance* for credit cards or store tabs (`fiado`). Summing `amount` across a household's debts mixes historical principal with current stock and overstates debt burden.

**Canonical Pattern:**
Keep one ergonomic input `amount` (with dynamic prompt), and emit **separate, unambiguous canonical columns**:
- `balance` — **Current remaining stock today** (100% of rows; summed into household `total_balance`).
- `balance_source` — Audit trail (`exact_amount` | `calculated_installments` | `exact_balance` | `range_rescue` | `missing`).
- `original_principal` — Populated **only** when an initial loan/purchase amount exists; blank for revolving lines or open tabs.

---

## 2. Two Orthogonal Axes Instead of Ad-Hoc Skip Trees

When skip logic drifts across versions, it is usually because two independent dimensions are conflated. Model them explicitly as separate variables:

1. **Operational / Financial Axis (`item_route`):** *How the obligation behaves mechanically.*
   - `card`: revolving monthly statement (`statement_amount` = monthly flow; `amount` = total stock including future installments).
   - `installments`: fixed periodic payments (`original_principal` + `n_installments` + `n_paid` + `installment_value` + `frequency` → auto-calculated `balance_calc = (n_installments - n_paid) * installment_value`).
   - `open`: no fixed installment schedule (open tabs, unpaid utility bills without a payment plan, overdrafts, informal open loans).
2. **Institutional / Contextual Axis (`entity_type` + `formality`):** *Who the counterparty is.*
   - Governs questions like collateral/guarantors, payroll auto-deduction, judicial/legal collection (restricted to formal creditors: `formality != 'Informal'`), or non-monetary repayment (goods/favors in personal networks).

**Key Ordering Rule:** Resolve the operational axis (`scheme_preg` → `scheme` → `item_route`) **before** asking any amount question. That guarantees the prompt, validation warnings, and balance logic never contradict each other.

---

## 3. Single Source of Truth for Choice Tables & Midpoints

Whenever a `select_one` range list has numeric midpoints used in `calculate` expressions, define the table **once** in Python as an immutable tuple `(code, label, midpoint)`:

```python
BALANCE_RANGES: tuple[tuple[str, str, int | None], ...] = (
    ("1", "Up to $100,000", 50_000),
    ("2", "Over $100,000 to $200,000", 150_000),
    # ...
    ("16", "Over $1,500,000", 1_800_000),
    ("dont_know", "Don't know / Don't remember", None),
    ("refused", "Prefer not to answer", None),
)
```

Generate **both** the `choices` rows and the nested XPath `if(...)` expression from the exact same tuple via a pure helper (`_expr_punto_medio_tabla`). Never duplicate 16-branch `if(...)` chains by hand.

### Uniform Rescue Granularity
Use the **same bin width and same top-bracket midpoint** across every stock/amount rescue in the survey. Mixing 7 coarse unfolding brackets on one route with 16 fine brackets on another injects artificial measurement bias between subgroups.

---

## 4. Normalizing Flows to a Common Period

To compute household debt-service-to-income ratios across cards and loans with different payment frequencies:
1. Compute `installment_value_est` (exact input or midpoint of rescue bracket).
2. Compute canonical **`monthly_payment_est`** across all routes using a fixed 30-day month convention:
   - `card` → `statement_amount_est`
   - `installments` → `daily × 30`, `weekly × 4.33`, `biweekly × 2`, `monthly × 1`, `semiannual ÷ 6`
   - `open` → `''` (no fixed monthly installment)
3. Aggregate in `main`: `total_monthly_payment = if(${n_items} = 0, 0, sum(${monthly_payment_for_sum}))`.

---

## 5. Mathematical Derivation First, Fallback Question Only When Needed

When an indicator (such as *whether a loan carries interest* or *current remaining balance*) can be derived mathematically from already-collected inputs:
1. **Compute it first** (`balance_calc = (n - paid) * cuota`, `total_to_pay = n * cuota`, `markup_pct = round(((total_to_pay - principal) div principal) * 100, 1)`).
2. **Show the direct fallback question ONLY when the formula cannot fire** (e.g., `balance_in` only when `balance_calc = ''`; `has_interest_preg` only when `total_to_pay = ''` or on open personal/informal loans where math does not apply).
3. **Consolidate into one canonical variable** (`has_interest` = `'1'` / `'2'` / `'99'`) at the end of the repeat.

This eliminates both interview redundancy and respondent-vs-math contradictions.

---

## 6. Auto-Resolution of Self-Describing Attributes

Avoid asking absurd questions when the selected entity already determines the answer (e.g., asking *"What did you spend your unpaid electricity bill on?"* or *"Does a store installment plan have installments?"*):
- Compute `attr_auto` via `calculate`.
- Ask `attr_preg` with `relevant="${attr_auto} = ''"`.
- Consolidate `attr = if(${attr_auto} != '', ${attr_auto}, ${attr_preg})`.

Downstream datasets remain 100% populated while field interviews stay natural.

---

## 7. Cross-Question Consistency & Wave-to-Wave Compatibility

- **Temporal consistency constraints:** If a respondent reports paying less than the minimum on the *most recent* statement, add a constraint preventing them from selecting *"Always paid in full over the last 12 months"* on the follow-up question.
- **Consolidated binary flags:** If an earlier question already captures a state (e.g., `card_limit = '3'` *"Blocked"*), skip the redundant follow-up (`card_blocked`) AND emit a consolidated calculate (`card_blocked_final`) so analysts never lose those cases to blanks.
- **Checklist repeat + free rescue repeat consolidation:** When pairing a checklist-driven repeat (`repeat_item`) with an unbounded rescue repeat at the end (`repeat_item_extra`) to prevent positional shifting, generate both repeats from the **same Python block factory** with a distinct variable prefix (e.g., `i_` vs `dx_`) and consolidate totals in `main` (`total_balance = if(${n_items} = 0, 0, sum(${i_balance_for_sum})) + if(${n_extra} = 0, 0, sum(${dx_balance_for_sum}))`). Downstream analysts simply concatenate the two homogeneous tables.
- **Wave compatibility (v1 → v2):**
  - Never change existing choice `name` codes; normalize typos/capitalization only in `label`.
  - Never reuse retired codes from previous waves — allocate fresh codes (`11..18` instead of overwriting `1..5`).
  - Verify preserved code sets automatically in CI (`--v1-xlsx` in `validate_xlsform.py`).
