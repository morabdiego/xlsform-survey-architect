"""Minimal runnable form-as-code XLSForm builder demonstrating canonical aggregation and flat 2-stage repeats."""
from __future__ import annotations

from pathlib import Path

import openpyxl

SURVEY_COLS = [
    "type",
    "name",
    "label",
    "hint",
    "relevant",
    "constraint",
    "constraint_message",
    "appearance",
    "repeat_count",
    "calculation",
    "required",
    "choice_filter",
]

CHOICES_COLS = ["list_name", "name", "label", "entity_type", "emits_card", "allowed_types", "card_modes"]

# Single source of truth for range choices AND XPath midpoint calculations.
AMOUNT_RANGES: tuple[tuple[str, str, int | None], ...] = (
    ("1", "Up to $100,000", 50_000),
    ("2", "Over $100,000 to $200,000", 150_000),
    ("3", "Over $200,000 to $300,000", 250_000),
    ("4", "Over $300,000", 400_000),
    ("dont_know", "Don't know / Don't remember", None),
    ("refused", "Prefer not to answer", None),
)


def _q(row_type: str, name: str, label: str = "", **extra: str) -> dict[str, str]:
    row = {c: "" for c in SURVEY_COLS}
    row["type"] = row_type
    row["name"] = name
    row["label"] = label
    for key, val in extra.items():
        if key in row:
            row[key] = val
    return row


def _ch(list_name: str, name: str, label: str, **extra: str) -> dict[str, str]:
    row = {c: "" for c in CHOICES_COLS}
    row["list_name"] = list_name
    row["name"] = name
    row["label"] = label
    for key, val in extra.items():
        if key in row:
            row[key] = val
    return row


def midpoint_xpath(var_name: str, ranges: tuple[tuple[str, str, int | None], ...]) -> str:
    """Build a nested XPath midpoint expression from a single `(code, label, midpoint)` table."""
    expr = "''"
    for code, _, midpoint in reversed(ranges):
        if midpoint is not None:
            expr = f"if(${{{var_name}}} = '{code}', {midpoint}, {expr})"
    return expr


def build_choices() -> list[dict[str, str]]:
    rows = [
        _ch("entities", "bank_a", "National Bank", entity_type="bank", emits_card="network"),
        _ch("entities", "shop_a", "Neighborhood Grocery", entity_type="shop", emits_card="none"),
        _ch("entities", "none", "None of the above", entity_type="none", emits_card="none"),
        _ch("modalities", "card", "Credit card", allowed_types="bank", card_modes="network"),
        _ch("modalities", "loan", "Installment loan", allowed_types="bank", card_modes="none network"),
        _ch("modalities", "tab", "Open store tab", allowed_types="shop", card_modes="none network"),
        _ch("scheme", "installments", "Fixed installments"),
        _ch("scheme", "open", "Open balance (pay when possible)"),
    ]
    rows.extend(_ch("amount_range", code, label) for code, label, _ in AMOUNT_RANGES)
    return rows


def build_survey() -> list[dict[str, str]]:
    return [
        _q("start", "start"),
        _q("end", "end"),
        _q("today", "today"),
        # Hidden anchors for jr:choice-name() inside repeats
        _q("select_one entities", "ref_entity", "ref_entity", relevant="false()"),
        _q("select_one modalities", "ref_modality", "ref_modality", relevant="false()"),
        _q("begin_group", "g_select", "Step 1: Select Creditors", appearance="field-list"),
        _q(
            "select_multiple entities",
            "sel_entities",
            "Which entities do you currently owe money to?",
            hint="Select all that apply, or 'None of the above'.",
            constraint="count-selected(.) = 1 or not(selected(., 'none'))",
            constraint_message="'None of the above' cannot be combined with other options.",
            required="yes",
        ),
        _q("end_group", ""),
        _q("calculate", "active_entities", calculation="if(selected(${sel_entities}, 'none'), '', ${sel_entities})"),
        _q("calculate", "n_entities", calculation="if(${active_entities} = '', 0, count-selected(${active_entities}))"),
        # Stage 1 flat repeat: pick products per entity -> emit dot-separated tokens
        _q("begin_repeat", "repeat_entity", "Products per entity", relevant="${n_entities} > 0", repeat_count="${n_entities}"),
        _q("calculate", "e_code", calculation="selected-at(${active_entities}, position(..) - 1)"),
        _q("calculate", "e_type", calculation="instance('entities')/root/item[name=${e_code}]/entity_type"),
        _q("calculate", "e_card", calculation="instance('entities')/root/item[name=${e_code}]/emits_card"),
        _q("calculate", "e_name", calculation="jr:choice-name(${e_code}, '${ref_entity}')"),
        _q(
            "select_multiple modalities",
            "e_modalities",
            "Which products do you hold with **${e_name}**?",
            choice_filter="selected(allowed_types, ${e_type}) and selected(card_modes, ${e_card})",
            required="yes",
        ),
        _q("calculate", "tok_card", calculation="if(selected(${e_modalities}, 'card'), concat(${e_code}, '.card.1'), '')"),
        _q("calculate", "tok_loan", calculation="if(selected(${e_modalities}, 'loan'), concat(${e_code}, '.loan.1'), '')"),
        _q("calculate", "tok_tab", calculation="if(selected(${e_modalities}, 'tab'), concat(${e_code}, '.tab.1'), '')"),
        _q("calculate", "e_tokens", calculation="normalize-space(concat(${tok_card}, ' ', ${tok_loan}, ' ', ${tok_tab}))"),
        _q("end_repeat", ""),
        _q("calculate", "item_list", calculation="normalize-space(join(' ', ${e_tokens}))"),
        _q("calculate", "n_items", calculation="if(${item_list} = '', 0, count-selected(${item_list}))"),
        # Stage 2 flat repeat: one homogeneous row per product
        _q("begin_repeat", "repeat_item", "Item details", relevant="${n_items} > 0", repeat_count="${n_items}"),
        _q("calculate", "i_code", calculation="selected-at(${item_list}, position(..) - 1)"),
        _q("calculate", "i_entity", calculation="substring-before(${i_code}, '.')"),
        _q("calculate", "i_rest", calculation="substring-after(${i_code}, '.')"),
        _q("calculate", "i_modality", calculation="substring-before(${i_rest}, '.')"),
        _q("calculate", "i_name", calculation="jr:choice-name(${i_entity}, '${ref_entity}')"),
        # Classify route BEFORE asking any monetary amount
        _q("calculate", "i_route", calculation="if(${i_modality} = 'card', 'card', if(${i_modality} = 'loan', 'installments', 'open'))"),
        _q("calculate", "i_amount_is_balance", calculation="if(${i_route} = 'card' or ${i_route} = 'open', '1', '0')"),
        _q(
            "calculate",
            "i_amount_prompt",
            calculation="if(${i_amount_is_balance} = '1', concat('What is your current balance with **', ${i_name}, '**?'), concat('What was the original loan amount with **', ${i_name}, '**?'))",
        ),
        _q("integer", "i_amount", "${i_amount_prompt}", hint="Leave blank if unknown to pick a range.", constraint=". > 0"),
        _q("select_one amount_range", "i_amount_range", "Approximate amount range?", relevant="${i_amount} = ''", appearance="minimal", required="yes"),
        _q("calculate", "i_amount_est", calculation=f"if(${{i_amount}} != '', ${{i_amount}}, {midpoint_xpath('i_amount_range', AMOUNT_RANGES)})"),
        _q("integer", "i_n_inst", "Total number of installments?", relevant="${i_route} = 'installments'", constraint=". >= 1 and . <= 240"),
        _q("integer", "i_n_paid", "Installments already paid?", relevant="${i_route} = 'installments' and ${i_n_inst} != ''", constraint=". >= 0 and . <= ${i_n_inst}"),
        _q("integer", "i_inst_val", "Value of each monthly installment?", relevant="${i_route} = 'installments'", constraint=". > 0"),
        _q("calculate", "i_balance_calc", calculation="if(${i_route} = 'installments' and ${i_n_inst} != '' and ${i_n_paid} != '' and ${i_inst_val} != '', (${i_n_inst} - ${i_n_paid}) * ${i_inst_val}, '')"),
        _q("integer", "i_balance_in", "How much do you still owe today?", relevant="${i_amount_is_balance} != '1' and ${i_balance_calc} = ''", constraint=". >= 0"),
        _q("select_one amount_range", "i_balance_range", "Approximate remaining balance?", relevant="${i_amount_is_balance} != '1' and ${i_balance_calc} = '' and ${i_balance_in} = ''", appearance="minimal", required="yes"),
        # Canonical aggregable columns
        _q("calculate", "i_balance", calculation=f"if(${{i_amount_is_balance}} = '1', ${{i_amount_est}}, if(${{i_balance_calc}} != '', ${{i_balance_calc}}, if(${{i_balance_in}} != '', ${{i_balance_in}}, {midpoint_xpath('i_balance_range', AMOUNT_RANGES)})))"),
        _q("calculate", "i_original_principal", calculation="if(${i_amount_is_balance} = '0', ${i_amount_est}, '')"),
        _q("calculate", "i_balance_for_sum", calculation="if(${i_balance} != '', ${i_balance}, 0)"),
        _q("end_repeat", ""),
        _q("calculate", "total_balance", calculation="if(${n_items} = 0, 0, sum(${i_balance_for_sum}))"),
        _q("note", "n_summary", "Total current balance across ${n_items} item(s): $${total_balance}", relevant="${n_items} > 0"),
    ]


def export_xlsform(out_path: Path) -> Path:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    ws_s = wb.create_sheet("survey")
    ws_s.append(SURVEY_COLS)
    for row in build_survey():
        ws_s.append([row.get(c, "") for c in SURVEY_COLS])

    ws_c = wb.create_sheet("choices")
    ws_c.append(CHOICES_COLS)
    for row in build_choices():
        ws_c.append([row.get(c, "") for c in CHOICES_COLS])

    ws_set = wb.create_sheet("settings")
    ws_set.append(["form_title", "form_id", "version", "style"])
    ws_set.append(["Sample Canonical Debt Survey", "sample_canonical_v1", "1.0", "pages"])

    ws_log = wb.create_sheet("changelog")
    ws_log.append(["version", "changes"])
    ws_log.append(["1.0", "Initial canonical template with 2-stage flat repeats."])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path


if __name__ == "__main__":
    dest = Path("sample_survey.xlsx")
    export_xlsform(dest)
    print(f"Generated {dest}")
