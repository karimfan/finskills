# opportunity_model.py: Input Specification

One JSON file per scout. Amounts are annual and in whole currency units.
Rates are decimals (0.15 = 15%). A worked example is in the repo's
`examples/opportunity-example.json`.

## Top level

| Field | Default | Meaning |
|---|---|---|
| `name` | | Display |
| `founder.mode` | `bootstrap` | `bootstrap` or `venture`; picks the default bars |
| `founder.capital_available` | none | Cash the founder can put in. If set, peak funding need must fit |
| `weights` | below | Override any criterion weight. They're normalised, so they needn't sum to 1 |
| `bars` | per mode | Override `min_ltv_cac`, `max_cac_payback_months`, `min_sam`, `min_arr_final` |
| `screen` | below | Override `shortlist_score` (3.5), `knockout_max` (2), `min_interviews` (10), `min_commitments` (3) |
| `candidates` | required | List of candidates, below |

Default weights: pain 20%, willingness_to_pay 15%, market_size 15%,
incumbent_weakness 15%, reachability 15%, expansion 10%, why_now 5%,
founder_fit 5%. Knockout criteria: pain, willingness_to_pay, reachability.

## Candidate

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Unique |
| `scores` | yes | All eight criteria, each 1–5 |
| `evidence` | no | `{criterion: "source or note"}`. Scores of 4+ without evidence raise a warning |
| `validation` | no | `{interviews, commitments}` done so far (default 0) |
| `deep_dive` | no | Sizing and plan, below. Without it the best verdict is Validate |

## Deep dive

| Field | Default | Meaning |
|---|---|---|
| `years` | 5 | Plan length (1–15) |
| `segments` | required | `[{name, businesses, addressable_pct (1.0), arpa, fintech_arpa (0)}]`: annual software and net fintech revenue per customer |
| `plan.new_customers` | required | List per year, or a number with `new_customer_growth` |
| `plan.churn` | required | Annual share of customers lost (0–1, above 0) |
| `plan.arpa` | required | Blended annual software revenue per customer, year 1 |
| `plan.arpa_growth` | 3% | Annual price growth (applies to fintech too) |
| `plan.fintech_arpa` | 0 | Net payments and other attached revenue per customer, year 1 |
| `plan.gross_margin` | 80% | Software gross margin |
| `plan.fintech_margin` | 50% | Margin on fintech net revenue |
| `plan.cac` | required | Sales and marketing cost per new customer |
| `plan.fixed_costs` | required | List per year, or a number with `fixed_cost_growth` (10%): team, tools, G&A |
| `plan.starting_customers` | 0 | Customers at launch |
| `plan.build_cost` | 0 | Spend before launch (year 0) |
| `plan.ltv_cap_years` | 7 | Cap on customer lifetime in LTV |
| `plan.arr_multiple` | none | If set, implied value = final ARR × multiple |

Yearly mechanics: churned = start × churn; end = start + new − churned;
revenue = average customers × (ARPA + fintech ARPA); gross profit by line
margin; sales and marketing = new × CAC; EBITDA = gross profit − S&M −
fixed costs; cumulative cash starts at −build cost. Pre-tax, no working
capital.

## Screen

1. Any knockout criterion ≤ `knockout_max` → **Pass**.
2. Weighted score < `shortlist_score` → **Pass**.
3. No deep dive → **Validate**.
4. Two or more bars fail (LTV/CAC, CAC payback, SAM, final ARR, peak
   funding vs capital) → **Pass**. One fails → **Validate**.
5. All bars pass but interviews or commitments are below the minimum →
   **Validate**.
6. Otherwise → **Build**.

## Output JSON (stdout)

- `ranking`: candidates sorted by verdict (Build, Validate, Pass) then
  score. Each has `score`, `knockouts`, `verdict`, `reasons`, `validation`,
  and for deep dives `deep_dive` (tam, sam, sam_customers, segments,
  gross_profit_per_customer, customer_lifetime_years, ltv, ltv_cac,
  cac_payback_months, peak_funding, breakeven_year, arr_final,
  revenue_final, customers_final, share_of_sam_customers, implied_value;
  `rows` with `--full`), `bar_failures` and `sensitivity` (peak funding by
  new-customer volume × CAC).
- `warnings`: unsupported high scores, optimistic churn, margin or CAC,
  aggressive market share, and the pre-tax note.
- `mode`, `bars`, `screen`, `weights`.

## Workbook

**Summary** (ranking, verdicts, key metrics linked to the other sheets),
**Scorecard** (blue scores and weights, formula weighted scores, knockouts,
shortlist flags, evidence), one **DD** sheet per deep dive (inputs, sizing
and plan as formulas, outputs) and **Sensitivity** (green, static).
Verdicts and sensitivity are script values; rebuild after changing inputs.
