# equity_model.py: Input Specification

One JSON file per company. Monetary amounts use one unit throughout
(millions, say). `price` is per share in currency units, and `shares_out`
uses the same scale as the money amounts (millions of shares if money is in
millions).

## Top level

| Field | Required | Default | Meaning |
|---|---|---|---|
| `company` | yes | | Display name |
| `ticker` | no | | |
| `as_of` | no | | Date of price, shares and net debt (YYYY-MM-DD). Always set it. |
| `currency`, `units` | no | `USD`, millions | Shown in the workbook |
| `price` | yes | | Current share price |
| `shares_out` | yes | | Diluted shares outstanding |
| `net_debt` | yes | | Debt (+ material leases) − cash and investments. Negative = net cash. |
| `base_revenue` | yes | | Last fiscal year (or trailing 12 months) revenue |
| `base_fcf_margin` | yes | | **Unlevered** FCF / revenue for the base year: operating cash flow + after-tax interest − capex (normalised; negative allowed). For net-cash companies, CFO − capex is close enough. |
| `hurdle_rate` | no | 0.10 | Required annual return |
| `horizon_years` | no | 5 | Holding period. Structural: changes the number of year columns. |
| `margin_of_safety` | no | 0.20 | Discount to value for the buy-below price |
| `terminal_growth` | no | 0.03 | Used only by the reverse DCF |
| `annual_after_tax_interest` | no | 0 | Interest × (1 − tax rate) on the net debt, held constant. Owners receive FCF minus this each year; the exit subtracts net debt. Leave 0 for net-cash companies. |
| `historicals` | no | | `{"years": [...], "<metric>": [...]}`. The `edgar.py financials` output can be pasted in after dropping non-list keys. Recognised for margins: `revenue`, `gross_profit`, `operating_income`, `net_income`, `fcf`. |
| `scenarios` | yes | | List (usually 3), below |

## Scenario

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | e.g. Bear / Base / Bull. Becomes the sheet name. |
| `probability` | yes | All scenarios sum to 1 |
| `revenue_growth_start` | yes | Year-1 growth |
| `revenue_growth_end` | yes | Final-year growth (linear fade between) |
| `fcf_margin_end` | yes | Final-year FCF margin (linear path from `base_fcf_margin`) |
| `exit_multiple` | yes | EV / FCF at the horizon |
| `annual_dilution` | no (0) | Net share-count growth per year from SBC (0.01 = 1%) |
| `thesis` | no | One-line story; ignored by the script, kept for the memo |

## Output JSON (stdout)

| Field | Meaning |
|---|---|
| `weighted_value_per_share` | Probability-weighted intrinsic value at the hurdle |
| `expected_irr` | IRR of probability-weighted cash flows at today's price |
| `buy_below_price` | Weighted value × (1 − margin of safety) |
| `target_12m` | 12-month target |
| `upside_to_value` | Weighted value / price − 1 |
| `worst_case` | Lowest-value scenario, its value and change vs price |
| `screen` | Buy / Watch / Pass on price tests only |
| `reverse_dcf_growth` | 10-year FCF growth implied by the price at the hurdle |
| `sensitivity` | Expected IRR grid: rows = price −20%…+20%, cols = exit multiple −30%…+30% |
| `scenarios[]` | Per-scenario value, IRR, MOIC, upside |
| `warnings` | Not-meaningful reverse DCF, missing IRR, possible multiple IRR roots. Read these before trusting the headline numbers. |

## Workbook

- **Summary:** scenario table, weighted cash flows, key outputs and the
  screen formula.
- **Inputs:** blue cells. Edit them and the workbook recalculates.
- One sheet per scenario, with the annual projection, IRR, MOIC and value.
- **Historicals** (if given): CAGR, growth and margins.
- **Sensitivity:** green static grid. Rebuild to refresh.

Colour code: blue = input, black = formula, green = script value.
