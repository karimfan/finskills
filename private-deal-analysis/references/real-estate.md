# Playbook: Investing in Real Estate

Rental homes, small multifamily, mixed-use, small commercial (retail,
office, industrial). The questions: **what is the property's true net
operating income at your price, does the debt work with a margin for
error, and where does the return come from: cash flow, loan paydown or
appreciation?**

## Core metrics

| Metric | Formula | Rough benchmarks (vary by market and rate environment) |
|---|---|---|
| NOI | Effective gross income − operating expenses (before debt service and capex) | |
| Going-in cap rate | Year-1 NOI / purchase price | Compare with recent sales of similar properties nearby |
| Cash-on-cash | Year-1 cash flow after debt service and reserves / equity | Default bar ≥ 8% |
| DSCR | NOI / annual debt service | Lenders often require 1.20–1.25×; default bar 1.25× |
| Break-even occupancy | (opex + debt service + reserves − other income adjusted for management fee) / (gross rent × (1 − management %)) | Below ~85% is comfortable |
| Debt constant | Annual debt service / loan amount | **If the cap rate is below the debt constant, leverage hurts year-1 cash flow (negative leverage).** |
| Levered IRR | IRR of equity cash flows, including sale | Default bar ≥ 12% |
| Expense ratio | Opex / EGI | Multifamily commonly ~35–50%. A seller's 25% usually means missing costs. |

## Underwriting from the seller's numbers

1. **Rent roll:** unit by unit, the in-place rent, lease end date, deposit and
   any arrears. Compare in-place rents with market rents from current
   listings. Underwrite in-place rent for year 1. Below-market rents are
   upside, rolled in only as leases expire.
2. **T12 (trailing 12 months):** the actual operating statement. Rebuild
   expenses line by line:
   - **Property tax at your purchase price.** Many jurisdictions reassess on
     sale, and this is the most common underwriting mistake. Check the local
     assessor's rules and millage rate.
   - Insurance: get a quote. Premiums have risen sharply in many regions.
   - Repairs and maintenance, turnover costs, utilities paid by the owner,
     landscaping, snow, pest, legal and accounting.
   - **Management:** 6–10% of EGI even if you'll self-manage. Your time has a
     cost, and a future buyer will underwrite it.
   - **Capex reserve:** about $250–500 per unit per year for residential,
     more for older buildings. Put a known roof, HVAC or parking lot
     replacement into uses or the reserve.
3. **Vacancy and credit loss:** use the market's real rate, not the
   seller's current full occupancy (usually 5–8% for residential).
4. **Physical:** inspection, roof and HVAC age, sewer scope, electrical
   panels, plumbing material, foundation. Get repair bids.
5. **Market:** job and population growth, new supply pipeline, landlord-tenant
   law (rent control, eviction timelines), insurance and climate exposure.

## Where the return comes from

Split the IRR into four parts:
- **cash flow:** the operating years;
- **loan paydown:** the loan balance falls;
- **NOI growth:** rents rise;
- **cap-rate change at exit.**

A deal whose IRR depends mostly on a lower exit cap rate than the entry is
a bet on interest rates, not on the property. Default exit cap = going-in
cap + 0.25–0.50%, since buildings age.

## Debt

- Fixed vs variable. Check the variable payment at +2%. Note the balloon
  date and the refinance risk if the loan term is shorter than the
  amortisation.
- Interest-only periods improve early cash-on-cash and hide thin coverage.
  Check DSCR after IO ends.
- Recourse vs non-recourse, and personal guarantees.

## Modelling notes (deal_model.py)

- `deal_type: "real_estate"`.
- `uses`: price, closing costs (title, lender fees, transfer tax), initial
  repairs or value-add budget.
- `loans`: use `ltv` so the loan scales with price in the max-price search.
- `operations`:
  - `gross_rent_year1` = in-place annual rent at 100% occupancy;
  - `other_income_year1` (laundry, parking, fees);
  - `vacancy_pct`, `management_pct`;
  - `opex` items (including the **reassessed** property tax);
  - `opex_growth`, `rent_growth` (a list per year is allowed for value-add
    rent bumps);
  - `capex_reserve`.
- `exit_cap_rate` applies to the following year's (forward) NOI, which the
  model computes. `selling_costs_pct` defaults to 6%.
- Depreciation (27.5 years for residential and 39 for commercial buildings
  in the US, land excluded) matters for after-tax returns. Leave
  `tax_rate` at 0 and treat taxes as a CPA question in personal-fit unless
  the user wants an after-tax view.

## Red flags

- Expense ratio far below the market, or property tax at the seller's
  assessed value.
- Rents far above the market, about to roll.
- Deferred maintenance hidden behind fresh paint. Polybutylene pipes,
  galvanised plumbing, a roof near end of life.
- Insurance quote not yet obtained (some markets are now hard to insure).
- Negative leverage, plus DSCR at the lender minimum on day one.
- A value-add plan with no rent comparables to support the post-renovation
  rents.
- Local rules that block rent increases or slow evictions, if the plan
  depends on them.

## Must-have diligence before closing

- Estoppel letters or verified leases.
- 12–24 months of bank statements matching the T12.
- Property tax estimate at your price from the assessor's rules.
- Insurance quote.
- Professional inspection plus specialist inspections (roof, sewer,
  structural) and repair bids.
- Title and survey.
- Zoning compliance (unit count is legal).
- Lender commitment.
