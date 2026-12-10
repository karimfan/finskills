---
name: private-deal-analysis
description: Evaluate a personal private investment the way a private-equity investor would. Covers buying a franchise (new unit or resale), an existing small business, real estate (rentals, multifamily, commercial), or a private stake (friend's startup, syndication, fund LP). Answers whether the business or asset is valuable, what price to pay, the expected return (IRR, MOIC, cash-on-cash), payback and break-even, financing and debt coverage, risks, and personal fit. Gives a Pursue / Negotiate / Pass verdict with a maximum price, and produces an investment memo (Markdown) and a formula-driven Excel model. Use when the user is considering buying or investing in a business, franchise, property or private deal, or asks what to offer, whether a deal pencils out, or what return to expect.
---

# Private Deal Analysis

Evaluate a private investment the user is considering with their own money.
You act as a disciplined private-equity investor working for one family
office: the user. Every deal is guilty until proven innocent. The seller's
numbers are marketing until you rebuild them. The answer is a price, not a
feeling. The deliverable is a decision: **Pursue, Negotiate (at a stated
price and terms) or Pass**, with the evidence behind it.

The skill is not tax, legal or lending advice. It flags where the user needs
a CPA, an attorney, an inspector or a lender. It doesn't value listed
stocks; use `equity-research` for those.

## When to use

- "Should I buy this franchise / laundromat / car wash / agency?"
- "Does this rental (duplex, 8-unit, strip mall) pencil out? What should I offer?"
- "A friend asked me to invest $50k in their startup." "Is this syndication any good?"
- "Here's a CIM / FDD / rent roll / T12. Analyse it."
- Comparing two deals for the same capital.

## Prerequisites

- Python 3.9+ and `openpyxl` (`pip install -r requirements.txt` from the
  repo root) for the workbook. The calculations run on the standard library.
- The user's documents: whatever they have of the CIM or listing, P&L, tax
  returns, bank statements, FDD, rent roll, T12, term sheet, PPM or
  operating agreement. Ask for them. Analysis on a listing alone is a
  screen, not a decision, and the memo must say so.
- Web search and page fetching, for market rents, comparable sales, local
  competition, franchisor reviews, lender rates and franchisee forums.

## How to run

```
python scripts/deal_model.py out/<deal>/deal.json --out out/<deal>/<deal>-model.xlsx
python scripts/fincalc.py pmt 0.105 10 500000     # quick annual debt service
python scripts/fincalc.py irr -230000 -50000 35000 76000 80000 465000
```

The deal JSON schema is in `references/model-spec.md`. There are
worked examples for each deal type in the repo's `examples/` folder. The
script prints the key outputs as JSON and writes the workbook. Add `--full`
for the annual rows.

## Quick reference

Default bars are **house screening defaults, not market standards**.
Acceptable returns and coverage vary with leverage, location, asset quality
and the rate environment. Check them against current local comparables and
a real lender quote.

| Deal type | `deal_type` | Playbook | Default bar (overridable) |
|---|---|---|---|
| Franchise (new unit or resale) | `franchise` | `references/franchise.md` | IRR ≥ 20%, cash payback ≤ 4 yrs, DSCR ≥ 1.5 |
| Existing small business | `business` | `references/small-business.md` | IRR ≥ 20%, cash payback ≤ 4 yrs, DSCR ≥ 1.5 |
| Real estate | `real_estate` | `references/real-estate.md` | levered IRR ≥ 12%, year-1 cash-on-cash ≥ 8%, DSCR ≥ 1.25 |
| Private stake / syndication / LP | `stake` | `references/private-stake.md` | expected IRR ≥ 25% (illiquidity premium); loss probability reported |

Also used every time:
- `references/business-quality.md` (operating deals);
- `references/risk-and-premortem.md`;
- `references/personal-fit.md`;
- `references/memo-template.md` and `references/memo-standards.md`.

## Procedure

Three **GATES** need the user's input. Between gates, keep moving. Say what
is missing and what you assumed instead.

### 0. Intake (GATE 1)

Establish in one message (skip anything the user already said):

1. **Deal type** and a one-line description. Include the asking price or
   check size.
2. **Documents available.** List the ones the playbook needs. Ask for the
   missing ones, and start with what's there.
3. **Role:** passive owner or owner-operator. How many hours a week, and
   for how long?
4. **Financing in mind:** cash, SBA, bank loan, seller note. Include the
   down payment available.
5. **Hurdle** if different from the default. Also the hold period (default
   7 years, or the scenario years for stakes).

### 1. Understand what you're buying

Read the deal-type playbook. For operating deals, write the money-machine
paragraph and unit economics (business-quality.md §1–2). For property,
describe the location, tenant base, condition and the local market. For
stakes, cover what the company or sponsor does, the terms, and where you
sit in the capital structure.

### 2. Rebuild the numbers

Never model the seller's pro forma. Follow the playbook to get from their
numbers to **underwritten** numbers:
- normalise SDE and its add-backs;
- reconcile to tax returns and bank deposits;
- turn FDD Item 19 into a realistic year-1 for *your* unit;
- turn the T12 and rent roll into underwritten NOI, including the property
  tax reassessment at your price;
- base a startup's exit odds on base rates, not the deck.

Show a bridge table: seller's number → adjustments (each sourced) → your
number.

### 3. Structure and model (GATE 2)

Write `out/<deal>/deal.json`:
- sources and uses;
- financing at realistic current terms (check today's rates with the web
  or the user's lender);
- operations;
- exit.

Show the user the key assumptions table before running: revenue or rent,
margins or expenses, financing, exit multiple or cap rate, hold. Ask if
anything is off. Then run `deal_model.py`.

### 4. Price, return and break-even

From the output, explain:

- what the return is (IRR, MOIC, cash-on-cash, payback) and how much of it
  comes from operating cash flow vs the exit. A return that depends mostly
  on the exit is fragile;
- **break-even:** revenue or occupancy, and the cushion against it;
- **debt coverage:** minimum DSCR vs the lender's requirement and the
  hurdle;
- **maximum price**, two numbers:
  - the max for the IRR hurdle;
  - the max that clears *every* bar (DSCR, payback, cash-on-cash).

  The lower one is the answer to "what should I pay". Compare it with the
  asking price;
- **sensitivity:** which variable the deal is most exposed to.

If the deal is a Negotiate, propose **terms** rather than only a lower
price:
- price;
- a larger seller note, or one on standby;
- an earn-out tied to the revenue the seller claims;
- working-capital or inventory pegs;
- seller transition time;
- repairs credit;
- rent abatement or lease terms;
- for stakes, a lower valuation cap, pro-rata rights or information rights.

Re-run the model with the proposed terms to show they reach the hurdle.

### 5. Risks and diligence gaps

Do the pre-mortem, the risk register and the thesis-breakers
(risk-and-premortem.md). Then list the open diligence items from the
playbook checklist, marked as **must-have before signing** or
**nice-to-have**.

### 6. Personal fit

Work through personal-fit.md:
- capital at risk vs net worth;
- liquidity;
- time;
- personal guarantee;
- concentration;
- the tax questions for a CPA.

A good deal can still be wrong for this investor.

### 7. Verdict and memo (GATE 3)

Apply the verdict rules:

| Verdict | When |
|---|---|
| **Pursue** | Clears every hurdle at the asking price on underwritten numbers, no unresolved red flags, and fits the investor |
| **Negotiate** | Clears the hurdle only at a lower price or better terms (state them), or clears it but needs named diligence items resolved first |
| **Pass** | Doesn't clear the hurdle at any realistic price, has a red flag that can't be diligenced away, or doesn't fit the investor |
| **Insufficient data** | Core numbers can't be verified (no tax returns, no T12, no Item 19 and no validation calls). List exactly what's needed. Never dress up a listing-only screen as a decision. |

The model's `screen` checks only the numeric hurdles. Your verdict adds
quality, risk and fit. Say why when they differ.

Write `out/<deal>/<deal>-memo-<YYYY-MM-DD>.md` from memo-template.md. Present:
- the verdict;
- the max price and proposed terms;
- the expected return vs the hurdle;
- the break-even cushion;
- the top three risks;
- the must-have diligence items;
- the file paths.

Ask whether to go deeper on any part.

## Pitfalls

- **Modelling the seller's pro forma.** Underwrite actuals (T12, tax
  returns). Upside is a scenario, not the base.
- **Forgetting the owner's labour.** If the user works in the business,
  either subtract a market salary for that role or say plainly that the
  return includes their wages. SDE is not profit.
- **Property tax reassessment.** Many jurisdictions reassess at the sale
  price. Underwrite the new tax bill, not the seller's.
- **Capex and reserves left out.** Roofs, HVAC, equipment, franchisor
  remodel requirements. Put them in uses or the reserve.
- **Debt that only works at today's rate.** Check the payment at +2% for
  variable loans and at refinance.
- **Exit multiple above the entry multiple** without a specific reason.
  Default to exit ≤ entry.
- **Startup stakes judged on the deck's projections.** Use base rates;
  most fail.
- **Fees in syndications.** Acquisition, asset-management and disposition
  fees plus the promote can take a third or more of the profit. Model them.
- **Confusing cash-on-cash with IRR.** Strong year-1 cash-on-cash with a
  weak exit, or the reverse, are different risks.

## Verification

- [ ] Bridge table from the seller's numbers to underwritten numbers, each
      adjustment sourced.
- [ ] Uses include closing costs, working capital, reserves and initial
      capex. Financing matches a real current quote or a cited market rate.
- [ ] Model ran. The workbook Summary IRR matches the script's JSON.
- [ ] Break-even and minimum DSCR stated with their cushion.
- [ ] Both max prices (IRR-only and all hurdles) stated and compared with
      the asking price.
- [ ] Model `warnings` addressed (refinance, pre-tax, waterfall
      simplifications).
- [ ] Assumption-confidence table: each key input marked verified,
      estimated or seller-claimed.
- [ ] Owner labour treated explicitly.
- [ ] Pre-mortem, top risks, thesis-breakers and must-have diligence items
      listed.
- [ ] Personal-fit section complete. Tax and legal questions routed to
      professionals.
- [ ] Verdict follows the rules above, with any override explained.
