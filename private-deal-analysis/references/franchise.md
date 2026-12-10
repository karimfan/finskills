# Playbook: Buying a Franchise

A franchise sells you a proven system, a brand and supply chain, in
exchange for an upfront fee and a permanent slice of revenue. The questions:
**does the system actually produce unit-level profits for franchisees like
you, after the franchisor's take, and at what all-in cost?**

New unit vs resale:
- **New unit:** you pay a build-out, and then wait through a ramp of
  typically 1–3 years before the unit matures. Model the ramp explicitly with
  a `revenue` list. The "price" is the all-in investment, and the model's
  max-price figure becomes the max all-in investment.
- **Resale:** you buy an operating unit's actual history. Value it like a
  small business (small-business.md), then add the franchise-specific checks
  below, including the transfer fee and any remodel the franchisor demands
  on transfer.

## The Franchise Disclosure Document (FDD)

In the US the franchisor must give you the FDD at least 14 calendar days
before you sign or pay (FTC Franchise Rule). Several states add their own
registration and disclosure requirements, so use a franchise attorney who
knows your state. Read these items closely:

| Item | What | What to look for |
|---|---|---|
| 3, 4 | Litigation, bankruptcy | Suits by franchisees (a pattern means trouble), regulator actions |
| 5, 6 | Initial and ongoing fees | Royalty %, ad fund %, technology fees, renewal and transfer fees, mandatory conference fees |
| 7 | Estimated initial investment | A range. Underwrite toward the **high end** plus a contingency (10–15%). Check what's excluded (real estate, financing costs, working capital beyond 3 months). |
| 8 | Required suppliers | Does the franchisor earn rebates or markups on what you must buy? That's a hidden royalty. |
| 11 | Franchisor assistance, training, site selection, opening timeline | Typical months from signing to opening. Every month of delay costs rent. |
| 12 | Territory | Protected? How big? Can the franchisor open company stores or sell online into it? |
| 17 | Renewal, termination, transfer | Term length. Remodel obligations at renewal. Your right to sell, and the franchisor's right of first refusal. Post-term non-compete. |
| **19** | Financial performance representations | The single most important item. See below. If there is no Item 19, the franchisor chose not to disclose unit economics. Treat that as a yellow flag. |
| **20** | Outlets: openings, closures, transfers, terminations, non-renewals over 3 years | Compute **churn**: (closures + terminations + non-renewals + transfers) / units at the start of the year. High transfers can mean franchisees are trying to get out. The franchisee contact list is here. |
| 21 | Franchisor financial statements | Is the franchisor itself profitable and solvent, and not dependent on selling new franchises? |
| 22 | Contracts | Franchise agreement, development agreement, personal guarantee |

## Turning Item 19 into your year-1 revenue

Item 19 usually reports average or median gross sales, sometimes with a
four-wall P&L, for a subset of units.

1. Note **which units** are included. Often only those open 2+ years,
   sometimes only the top tiers or only company-owned units. Use the
   **median**, not the average, and ask what the bottom quartile does.
2. Adjust for your market: demographics, rent levels, competition and wage
   rates vs the system average.
3. Apply a **ramp**. If mature units do $1.2M, a new unit might do 70–80% in
   year 1, 85–95% in year 2 and 100% in year 3. Validate this with
   franchisees.
4. Cost lines the FDD often leaves out: your rent, local wage rates,
   insurance, debt service, your own salary or a GM.

## Validation calls (essential)

Call at least 10 franchisees from Item 20: a mix of current owners,
recently opened ones and former owners. Ask:

- What were year-1 and year-2 revenue, and how long until you were cash-flow
  positive?
- What did the build-out really cost vs Item 7?
- What are your four-wall margin and your all-in margin after royalty, ad
  fund and the GM?
- What does the franchisor do well? Where does it fall short?
- What are the required supplier prices like vs the open market?
- Would you buy again? Are you buying more units?
- (For former owners) Why did you leave? What did you get on exit?

If fewer than half would buy again, treat it as close to a Pass signal.

## Modelling notes (deal_model.py)

- `deal_type: "franchise"`. Set `uses.purchase_price` to 0 for a new unit
  and list the franchise fee, build-out, equipment, opening inventory,
  training travel, pre-opening rent and a working-capital reserve as
  separate uses. For a resale, purchase_price is the price paid to the
  seller.
- `variable_costs_pct`: cost of goods, **royalty**, **ad fund**, card and
  delivery fees, technology fee if it's a % of sales.
- `fixed_costs`: labour, a GM if you won't operate it yourself, rent and
  CAM, utilities, insurance, local marketing minimums.
- `manager_salary`: the GM's cost inside fixed costs. The model adds it back
  to report SDE.
- `capex_pct_revenue`: maintenance, about 1–2%. Put a mandated remodel in
  the year it happens: model it as reduced revenue that year, or note it
  as a lump sum in the memo.
- Exit: resale values for franchise units are usually a multiple of SDE
  (commonly ~2–3.5×, depending on brand, size and lease term left). Use
  `exit_basis: "sde"`. If the franchise term ends within the hold and
  renewal is uncertain, set `exit_multiple: 0`.

## Red flags

- No Item 19, or one built on a cherry-picked subset of units.
- High transfer or closure rates in Item 20, or many units changing hands
  in the same market.
- Franchisor revenue that relies on initial franchise fees more than
  royalties (it's selling franchises, not running a system).
- Required suppliers with large rebates to the franchisor.
- No protected territory, or encroachment by new units nearby.
- Remodel obligations at renewal or transfer that equal a second build-out.
- Litigation brought by franchisees as a group.

## Must-have diligence before signing

- FDD read in full by a franchise attorney.
- Validation calls (at least 10), with notes.
- Lease letter of intent reviewed: term at least matching the franchise
  term, renewal options, and a personal guarantee cap if possible.
- Build-out bid from a local contractor, not just the Item 7 range.
- Lender term sheet.
- Your realistic labour model at local wages.
