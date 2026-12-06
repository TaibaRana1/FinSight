# Missing-priority item review (Phase 5)

Source: `data/processed/validation_report_all.csv` (`missing_priority_item` warnings).

## Priority items reviewed

### Total liabilities

- **Often not reported as a single labeled line** on PSX faces that present equity and liabilities in a cascading format ending at “Total equity and liabilities” without an explicit “Total liabilities” subtotal.
- Pipeline rule: extract `total_liabilities` **only when explicitly labeled** (never inferred from equity + liabilities identity).
- Classification: predominantly **not reported under that label** / **reported under another label** (`Total equity and liabilities`), not silent extraction failure when assets/equity are present.

### Capital expenditure

- Capex frequently appears in **notes**, PPE movement schedules, or investing-activity detail lines rather than a single CF face label matching the controlled vocabulary.
- Some CF faces extract investing cash flow but not a discrete capex line.
- Classification mix: **reported under another label**, **not reported on face**, and occasional **extraction failure** on empty CF faces (see extraction log).

### Long-term borrowings

- Label variants include long-term financing / finances / loans; many are mapped.
- Remaining gaps often reflect presentation inside notes, zero balances omitted, or complex multi-line liability blocks.
- Classification: **label variant / not on face** more often than inventable missingness. Explicit `is_missing=yes` rows are rare and retained only when the face marks a blank mapped line.

### Operating profit

- Many issuers present “Profit from operations” (mapped) or jump from gross profit to finance cost without an operating-profit subtotal.
- Classification: **not reported** or **reported under another label** (`Profit from operations` already aliased when present).

## Hard rules retained

- Do **not** invent missing figures.
- Do **not** back-solve totals to fabricate `total_liabilities` or operating profit.
- Warnings remain warnings; they do not alter stored observations.
