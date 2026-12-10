# deal_model.py: Input Specification

One JSON file per deal. Amounts are annual and in whole currency units.
Rates and percentages are decimals (0.105 = 10.5%). Worked examples for
every deal type live in the repo's `examples/` folder.

## Common fields

| Field | Required | Default | Meaning |
|---|---|---|---|
| `deal_type` | yes | | `franchise`, `business`, `real_estate` or `stake` |
| `name`, `currency` | no | | Display |
| `hold_years` | no | 7 | Years until sale (not used for stakes) |
| `hurdles` | no | per type | Override any of `irr`, `max_payback_years`, `min_cash_on_cash`, `min_dscr`, `max_loss_probability` |
| `uses` | yes (not stake) | | `{name: amount}`. Must include `purchase_price` (0 for a new franchise unit; then the max-price search scales the whole investment). |
| `loans` | no | [] | List of loans, below. Equity = total uses − loans. Loans may not exceed total uses. |
| `tax_rate` | no | 0 | Applied to (operating profit − interest − `depreciation_per_year`). 0 means a pre-tax view. |
| `depreciation_per_year` | no | 0 | Tax-only deduction |
| `selling_costs_pct` | no | 5% (6% RE) | Of exit value |

### Loan

| Field | Required | Meaning |
|---|---|---|
| `name` | no | Label |
| `amount` **or** `ltv` | yes | Fixed amount, or a fraction of `purchase_price` (scales in the max-price search) |
| `rate` | yes | Annual interest rate |
| `amort_years` | yes | Amortisation period (monthly payments) |
| `interest_only_years` | no (0) | Interest-only (or standby) years before amortisation starts |
| `term_years` | no | Maturity. If it falls before the end of the hold, a balloon and refinance warning is raised; the model assumes the loan rolls on the same terms. |

## Operating businesses (`franchise`, `business`)

| Field | Meaning |
|---|---|
| `operations.revenue` | List of annual revenue, one per hold year (for ramps) **or** |
| `operations.revenue_year1` + `revenue_growth` | Year-1 revenue and growth (number or list per year) |
| `operations.variable_costs_pct` | `{name: % of revenue}`: COGS, royalty, ad fund, card fees… |
| `operations.fixed_costs` | `{name: year-1 amount}`: labour, manager, rent, utilities, insurance… |
| `operations.fixed_cost_growth` | Default 3% |
| `operations.capex_pct_revenue` | Maintenance capex, % of revenue |
| `operations.manager_salary` | The manager cost included in `fixed_costs`; added back to report SDE |
| `exit_basis` | `ebitda` (default) or `sde` |
| `exit_multiple` | × final-year EBITDA or SDE. 0 = no sale value. |

## Real estate (`real_estate`)

| Field | Default | Meaning |
|---|---|---|
| `operations.gross_rent_year1` | required | Annual rent at 100% occupancy |
| `operations.other_income_year1` | 0 | Laundry, parking, fees |
| `operations.rent_growth` | 3% | Number or list (hold + 1 years) |
| `operations.vacancy_pct` | 5% | Vacancy and credit loss |
| `operations.management_pct` | 8% | Of effective gross income |
| `operations.opex` | {} | `{name: year-1 amount}`. Use the **reassessed** property tax. |
| `operations.opex_growth` | 3% | |
| `operations.capex_reserve` | 0 | Per year, below NOI |
| `exit_cap_rate` | required | Applied to the year after the hold's NOI |

## Stakes (`stake`)

| Field | Default | Meaning |
|---|---|---|
| `check` | required | Your investment |
| `entry_post_money` | required | Post-money valuation, or the SAFE cap |
| `dilution_to_exit` | 0 | Total dilution from later rounds |
| `annual_distribution_pct` | 0 | Cash yield per year (syndications) |
| `fees` | 0s | `mgmt_fee_pct` (of check, per year), `carry_pct`, `pref_pct` |
| `scenarios` | required | `[{name, probability, exit_value, years}]`. `exit_value` = total company equity at exit, after preferences ahead of you. Probabilities sum to 1. |

## Output JSON (stdout)

All types:
- `irr`, `moic`
- `screen` (Pursue / Negotiate / Pass) and `screen_reasons`
- `max_price_for_hurdle` (IRR only)
- `max_price_all_hurdles`: the highest price at which the screen says
  Pursue (IRR, DSCR, payback and cash-on-cash all pass). Null when no price
  passes every bar, for example DSCR failing on a fixed loan amount.
- `warnings`: balloon or refinance, possible multiple IRR roots, pre-tax
  view, simplified waterfall
- `sensitivity`
- `hurdles`

Operating and real estate:
- `equity`, `total_uses`, `loans`
- `cash_payback_years` (excluding the exit; null = not within the hold)
- `cash_on_cash_year1`, `cash_on_cash_avg`
- `min_dscr`, `dscr_year1`
- `exit_value`, `net_exit_proceeds`, `cashflows`

Operating only:
- `break_even_revenue`
- `margin_of_safety_revenue`
- `price_to_ebitda`, `price_to_sde`

Real estate only:
- `going_in_cap_rate`
- `break_even_occupancy`
- `price_per_noi`

Stake:
- `ownership_at_entry`, `ownership_at_exit`
- `loss_probability`
- per-scenario proceeds, fees, carry, IRR and MOIC

## Workbook

**Summary**, **Inputs** (blue, editable), **Projection** (operating and real
estate, formula-driven) or **Scenarios** (stake), and **Sensitivity**
(green, static).

The max price, screen and sensitivity are script values. Rebuild after
changing inputs to refresh them.
