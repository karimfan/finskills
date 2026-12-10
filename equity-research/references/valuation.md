# Valuation: Expectations, Scenarios and the Verdict

Value a stock as an owner: what cash will it return to you over the
holding period, and what will someone pay you for it at the end? Compare
that with the price. Then ask what the price already assumes.

## 1. What the price implies (reverse DCF)

Run:

```
python scripts/fincalc.py reverse-dcf --price P --shares S --net-debt D \
  --fcf BASE_FCF --rate 0.10 --terminal-growth 0.03 --years 10
```

The answer is the constant 10-year FCF growth that today's price requires
for you to earn 10% a year. Compare it with:

- the company's own 5- and 10-year FCF and revenue growth;
- the base-case growth you're about to assume;
- the base rate for companies of this size (bigger means slower).

If the implied growth is above anything the company has done, the price
already assumes the bull case. If it's well below history and the business
is intact, the market is pessimistic. That's where opportunities live,
provided you can say why the market is wrong (the variant perception).

Use normalised FCF for the base: mid-cycle for cyclicals, and after stock
compensation if you won't model dilution. The model also computes this and
shows it on the Summary sheet.

**Negative or near-zero FCF** (pre-profit companies, troughs): the reverse
DCF isn't meaningful, and the model says so. Instead, back out what the
price implies as revenue × margin. At today's EV, what year-5 revenue and
mature FCF margin, at a reasonable exit multiple, earn the hurdle? Compare
that revenue with the current run rate and growth.

## 2. Building the scenarios

Three scenarios, each a coherent story rather than base ± 10%:

| Input | How to set it |
|---|---|
| `revenue_growth_start` | Next year's growth: anchor on guidance and consensus, adjusted for your view |
| `revenue_growth_end` | Year-5 growth: fades toward industry growth; use base rates |
| `fcf_margin_end` | Year-5 FCF margin: anchor on the mature-state margin from business-quality.md §6; bear can be below today |
| `exit_multiple` | EV / FCF in year 5, consistent with growth and ROIC *after* year 5 (table below) |
| `annual_dilution` | Recent net share-count change from stock compensation (positive). Leave at 0 if buybacks only offset SBC and you treat FCF as returned. |
| `probability` | Your honest odds; base usually 40–60%. Must sum to 1. |

**Exit multiple sanity table** (EV / FCF, rough guide for a 10% hurdle):

| Growth after year 5 | Returns on capital | Reasonable EV/FCF |
|---|---|---|
| ~2–3% (mature) | average | 12–16× |
| ~4–6% | high | 16–22× |
| ~7–10% | very high, durable moat | 22–30× |
| Shrinking | any | 6–10× |

A multiple above 30× in year 5 needs a strong argument that growth stays
high well beyond the horizon.

**Model mechanics** (so you can explain the output):
- Revenue growth fades linearly from start to end. The FCF margin moves
  linearly from today to the end value.
- FCF is **unlevered** (before interest). Each year, owners receive FCF
  minus after-tax interest (`annual_after_tax_interest`), all returned:
  dividends and buybacks at fair value are equivalent. Net debt stays
  constant, so there are no debt paydowns or new borrowing; model a
  deleveraging story as lower interest in the bull case.
- At year 5 the business is sold at the exit multiple, less net debt.
- Each scenario's IRR is the annual return from buying at today's price.
  Its **intrinsic value** is the price that would earn exactly the hurdle.
- **Expected IRR** = IRR of the probability-weighted cash flows.
  **Probability-weighted value** = the most you can pay and still expect
  the hurdle.
- **12-month target** = weighted value × (1 + hurdle) − year-1 cash
  returned. It's where value should be in a year if the thesis plays out
  and nothing changes.

## 3. Businesses that need a different lens

| Type | Use instead |
|---|---|
| Banks | Price / tangible book vs sustainable ROTE; P/E on normalised credit losses. Set `base_fcf_margin` to net income / revenue as a proxy only if you must use the model; prefer a separate ROTE-based value. |
| Insurers | Combined ratio through the cycle, float growth, P/B vs ROE |
| REITs | Price / AFFO, NAV from cap rates, debt maturity ladder |
| Pre-profit growth | Set today's FCF margin to the actual (negative) one and a positive year-5 margin. The model handles negative early FCF. Conviction rests on unit economics (business-quality.md §2). |
| Cyclicals (semis, autos, materials, energy) | Mid-cycle margins and multiples; never peak earnings × peak multiple |
| Conglomerates | Sum of the parts. Value each segment separately and subtract a holding-company discount for overhead. |
| Net-net / asset plays | Liquidation value; cash burn timeline |

## 4. Cross-checks

- **Multiples vs history and peers:**
  - EV/EBIT, P/FCF (after stock compensation) and EV/sales for growers,
    today vs the 5-year range and vs 3–5 true peers;
  - explain any premium or discount with growth or ROIC differences.
- **Implied multiples from your value:** at your weighted value, what are the
  P/E and EV/EBIT on next year's numbers? Absurd implied multiples mean
  absurd assumptions.
- **Sensitivity grid** (workbook "Sensitivity" sheet): expected IRR across
  entry price × exit multiple. If a 15% lower exit multiple wipes out the
  excess return, the thesis is a multiple bet, not a business bet. Say so.

## 5. Verdict rules

| Verdict | When |
|---|---|
| **Buy** | Expected IRR ≥ hurdle **and** price ≤ buy-below (weighted value × (1 − margin of safety)) **and** the bear case doesn't threaten a permanent loss the investor can't tolerate **and** conviction is medium or high |
| **Watch** | The business passes the quality bar but the price doesn't (or vice versa), or the expected IRR is within ~3 points of the hurdle. Give the price at which it becomes a Buy. |
| **Pass** | Expected IRR well below the hurdle, the business fails the quality bar, or the risks can't be assessed. Say what would have to change. |

The mechanical `screen` in the model applies only the price tests. You add
the quality and risk judgement. When your verdict differs from the screen,
say so in one sentence and why.

Also report:
- **Buy-below price:** the entry price for a Buy.
- **12-month target**, plus the **catalysts** that could close the gap in
  that time (product launches, margin inflection, buyback, index inclusion,
  resolution of an overhang). If there's no catalyst, say the return depends
  on patience.
- **Position-size hint:** high conviction with a bounded downside means a
  full position. Medium or a wide bear case means half. Low means a starter
  or none. The investor sets the actual size.
