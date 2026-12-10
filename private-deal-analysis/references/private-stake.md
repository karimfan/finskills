# Playbook: Private Stakes, Syndications and Fund LP Interests

Three situations with the same core math: a probability-weighted exit,
after dilution, fees and preferences, for capital you can't take back for
years.

- **Direct stake:** a friend's startup, an angel round, a minority interest
  in a local business.
- **Syndication:** a sponsor (GP) pools investors (LPs) to buy a property or
  business, then collects fees and a promote.
- **Fund LP:** a commitment to a venture, PE, real-estate or credit fund.

## 1. Direct startup / angel stake

**Base rates come first.** Most early-stage startups return little or
nothing to investors. A small minority of outcomes produce most of the
returns. A single check is a lottery ticket with an expected value, and the
model makes that explicit with scenarios. Typical seed scenario sets
include a high-probability failure (around 50–70%), an acqui-hire or
small-exit tier that often returns less than the check, and a small chance
of a large exit. Anchor the probabilities in base rates, not in the
founder's enthusiasm.

**Ownership math:**
- **Priced round:** ownership = check / post-money valuation.
- **SAFE or convertible note with a valuation cap:** ownership ≈ check / cap
  for a post-money SAFE. A discount applies when the next round's price is
  below the cap-implied price. Use the cap as `entry_post_money`.
- **Dilution to exit:** each later round typically dilutes existing holders
  roughly 15–25%. Two or three more rounds means about 35–55% total.
  Model it with `dilution_to_exit`.

**Terms that change the outcome:**
- **Liquidation preference:** in a modest sale, preferred holders get their
  money back first, so common (and often SAFE) holders can get little even
  when the headline price sounds good. The model doesn't apply preferences.
  In mid-sized exit scenarios, haircut `exit_value` for preferences ahead
  of you, and say so.
- **Pro-rata rights** (to keep your percentage), information rights,
  most-favoured-nation clauses on SAFEs.
- **Stock class:** common vs preferred. C-corp vs LLC, which affects taxes
  and the QSBS question for a CPA.

**Questions to ask:**
- What has to be true for the big exit? Market size, the team's unfair
  advantage, traction (revenue, retention, growth rate).
- Who else is investing? A lead investor with real diligence is a signal.
  "Friends and family only" at a high valuation is a warning.
- How much runway does this round buy, and what milestone does it reach?
- What does the cap table look like? Founders' ownership after this round?

**Relationship risk:** investing in a friend's company mixes money and
friendship. Recommend only investing an amount the investor can lose
entirely without resentment, and say so in the personal-fit section.

## 2. Syndications

Underwrite **two things**: the deal (use real-estate.md or small-business.md
on the sponsor's numbers, and rebuild them) and the **sponsor**.

**Sponsor diligence:**
- Full-cycle track record: deals bought *and sold*. Projected vs realised
  IRR on each. Any capital calls or losses.
- GP co-investment (skin in the game) as a % of equity.
- Who controls decisions, and the removal rights for the GP.
- Background checks; regulatory history for the sponsor and principals
  (SEC and FINRA BrokerCheck, state securities regulators, court records).

**Fees and the waterfall** (read the PPM and operating agreement):
- Acquisition fee (commonly 1–3% of price), asset-management fee (commonly
  1–2% of equity or revenue a year), refinance and disposition fees.
- **Preferred return** (commonly 6–8%) to LPs before the promote.
- **Promote / carried interest** (commonly 20–30% of profit above the pref),
  sometimes with GP catch-up.

Model the LP's net position with `fees.mgmt_fee_pct`, `fees.carry_pct` and
`fees.pref_pct`, and annual distributions with `annual_distribution_pct`.
The model's waterfall is simplified (fees and carry netted at exit). State
the gross-to-net gap in the memo.

## 3. Fund LP commitments

- Capital is called over 3–5 years and returned over about 10–12. Plan
  liquidity for calls.
- Judge the manager by net returns of prior funds vs benchmarks, using
  quartile rankings from the same vintage year, and by team continuity.
- Fees are usually around 2% management plus 20% carry for venture and
  buyout funds.
- The J-curve: early years show negative returns because of fees and
  marked-down investments.

## Modelling notes (deal_model.py)

- `deal_type: "stake"`, `check`, `entry_post_money` (or the SAFE cap),
  `dilution_to_exit`.
- `scenarios`: each has `probability`, `exit_value` (the company's total
  equity value at exit, after preferences ahead of you) and `years`.
  Include a total-loss scenario.
- `annual_distribution_pct` for syndications that pay cash flow.
- The output gives expected IRR and MOIC, the probability of losing money,
  and the **max entry valuation** that still clears the hurdle. Use that to
  negotiate a lower cap.

## Red flags

- Valuation set by the founder with no outside lead. Valuation far above
  traction.
- Projections with hockey sticks and no cohort data.
- A sponsor with no full-cycle exits, or one that "never lost money".
- Fees that make the GP whole regardless of performance.
- Pressure to commit quickly. Subscriptions without a PPM or operating
  agreement.
- Guaranteed or very high promised returns (a common fraud signal).

## Must-have diligence before wiring

- Read the term sheet, SAFE, PPM and operating agreement (attorney for
  larger checks).
- Cap table (direct stakes), or the fee and waterfall table (syndications).
- Sponsor background check and references from prior LPs.
- Confirm wiring instructions by phone with a known contact. Wire fraud is
  common in private deals.
