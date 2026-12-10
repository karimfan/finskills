# Playbook: Buying an Existing Small Business

Examples: laundromat, car wash, HVAC or plumbing service, marketing agency,
dental lab, distribution route, e-commerce brand. You buy a stream of cash
flow plus its risks. The questions: **what does the business really earn
for an owner, how durable is that, and how much of it depends on the person
selling it?**

## SDE, EBITDA and what you actually earn

- **Seller's discretionary earnings (SDE)** = pre-tax profit + one owner's
  salary and perks + interest + depreciation and amortisation + genuinely
  one-time costs. It's what one full-time owner-operator takes home before
  debt service and capex.
- **EBITDA** = SDE − a market-rate salary for whoever runs the business. Use
  EBITDA if you won't work in it full time.
- Small businesses commonly trade at roughly 2–4× SDE. Larger, more
  systematised ones with managers in place command EBITDA multiples. Use
  multiples only as a sense check. The model's max price for your hurdle is
  the answer.

### Normalising add-backs (the seller will be generous)

| Add-back | Accept when | Push back when |
|---|---|---|
| Owner salary and payroll taxes | Documented on payroll | You'll need to hire for that role anyway. Then subtract a market salary instead. |
| Owner's personal expenses (car, phone, travel, family on payroll) | Clearly personal, with receipts | They're real operating costs, like a vehicle used for service calls |
| One-time costs (lawsuit, move, flood) | Truly non-recurring with evidence | "One-time" items every year |
| Depreciation | Always added back for SDE | But subtract **real maintenance capex** in the model |
| Interest | Always (it's the seller's financing) | |
| Below-market rent to a related landlord | Never accept | Underwrite market rent and the new lease terms |
| Unrecorded cash revenue | **Never** | You can't finance it, verify it, or legally rely on it |

## Verify, verify, verify

1. **Three years of business tax returns** plus the year to date.
   Underwrite the returns, not the P&L the seller prepared. Lenders do the
   same.
2. **Bank statements:** reconcile deposits to reported revenue for at least
   12 months.
3. **Revenue quality:** customer list with revenue per customer
   (concentration: top 1 above ~15%, or top 5 above ~40%, is a risk),
   recurring vs one-off revenue, contracts and their assignability, churn.
4. **Trend:** monthly revenue for 24–36 months. Seasonality? A spike just
   before the sale?
5. **Employees:** who are the key people, their tenure and pay vs market,
   and will they stay? Are there licences held by a person rather than the
   business (contractor licence, a broker's licence)?
6. **Assets:** equipment age and condition, with a list and an inspection.
   Deferred maintenance is a cost you'll pay in year 1.
7. **Lease:** remaining term, options, assignment consent, rent escalators,
   personal guarantee. A short lease is a short business.
8. **Legal:** liens, litigation, licences and permits, environmental issues
   (dry cleaners, car washes, auto shops).

## Deal structure levers

- **SBA 7(a) loans** are the common financing for US small-business
  acquisitions:
  - up to $5M;
  - usually around 10-year amortisation for a business without real estate;
  - variable rate tied to prime;
  - an equity injection, commonly around 10%;
  - a personal guarantee from 20%+ owners.

  Program rules change. Confirm the current terms with an SBA lender.
- **Seller note:** the seller finances 5–20% of the price. A note on
  **standby** (no payments for an initial period) eases early cash flow.
  Model it with `interest_only_years` (or a 0% rate during standby). A
  seller who refuses any note is telling you something.
- **Earn-out:** part of the price is paid only if the revenue the seller
  promised shows up.
- **Transition:** 3–12 months of seller support, with a consulting
  agreement and a non-compete.
- **Working capital peg:** inventory and receivables at closing must meet a
  normal level.

## Modelling notes (deal_model.py)

- `deal_type: "business"`.
- `uses`: purchase price, closing and diligence costs (legal, quality of
  earnings, SBA fees), deferred repairs, working capital.
- `loans`: senior (SBA), seller note.
- `fixed_costs` should include a **market-rate manager** even if the user
  plans to run it. Set `manager_salary` to that amount so SDE is reported
  too. Then say in the memo which view applies:
  - **passive:** the EBITDA-based return;
  - **operator:** the SDE-based return includes their wages, which isn't
    investment return.
- `exit_basis: "sde"` for owner-operated businesses, `"ebitda"` when a
  manager runs it. Default the exit multiple at or below the entry multiple.

## Red flags

- Tax returns show much less profit than the P&L ("we run cash").
- Revenue concentrated in one customer, one contract or one referral source.
- The seller is the business: relationships, licence, technical skill.
- Declining revenue explained away as temporary.
- A lease ending within the loan term, or a landlord who won't assign it.
- Equipment near end of life.
- A reason for selling that doesn't add up.

## Must-have diligence before signing

- Quality-of-earnings review: tax returns, bank deposits and P&L
  reconciled (an accountant for anything above ~$500k).
- Lease assignment or a new lease, plus landlord consent.
- Customer and employee interviews, at least for the key ones, after the
  LOI.
- Equipment inspection.
- Lender commitment.
- Purchase agreement reviewed by an attorney: asset vs stock purchase,
  reps and warranties, non-compete, escrow or holdback.
