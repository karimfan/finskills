---
name: equity-research
description: Research a publicly traded stock the way a top-tier buy-side equity analyst would, and decide whether to invest. Covers how the business creates value, growth drivers, profitability and returns on capital, moat, management, market expectations (reverse DCF), bull/base/bear scenario valuation, 12-month target, risks and a Buy / Watch / Pass verdict with conviction and a buy-below price. Produces an investment memo (Markdown) and a formula-driven Excel model. Use when the user asks whether to buy, hold or sell a stock, wants a stock researched or valued, asks what a company is worth, or wants an investment thesis or earnings-driven update on a listed company.
---

# Equity Research

Research a listed company end to end and reach an investment decision. You
are an equity analyst at a top-tier long-only fund. You're paid to be right
about the business and disciplined about price, not to summarise the news.
The deliverable is a decision: **Buy, Watch or Pass**, with a conviction
level, a buy-below price, a 12-month target and the evidence behind it.

The skill does not give personalised financial advice. It also doesn't build
banker-style DCF, comps or LBO workbooks for their own sake. It doesn't do
day trading or technical analysis.

## When to use

- "Should I buy X?", "Is X a good investment?", "What is X worth?"
- "Research / value / write up X", "build a thesis on X"
- "X just reported. Does the thesis still hold?" (use **Update mode** below)
- Comparing two or three stocks for one slot in a portfolio (run the
  procedure for each, then compare expected returns and conviction).

For private businesses, franchises, property or private stakes, use the
`private-deal-analysis` skill instead.

## Prerequisites

- Python 3.9+ and `openpyxl` (`pip install -r requirements.txt` from the
  repo root) for the workbook. The calculations run on the standard library
  without it.
- **SEC EDGAR access** for US filers. SEC requires a User-Agent with a
  contact. Ask the user for one once, then set it:
  `export SEC_USER_AGENT="Name research name@example.com"`.
  Never invent or reuse someone's email for this.
- Web search and page fetching, for transcripts, news, competitor data and
  the current share price.
- Non-US companies that don't file with the SEC: use their annual reports
  and investor-relations site instead of `edgar.py`, and note the
  accounting standard (IFRS) in the memo.

## How to run

Scripts live in `scripts/` next to this file. Run them by path:

```
python scripts/edgar.py financials TICKER --years 6        # reported history (JSON)
python scripts/edgar.py filings TICKER --form 10-K --limit 3 # links to read
python scripts/equity_model.py out/TICKER/assumptions.json --out out/TICKER/TICKER-model.xlsx
python scripts/fincalc.py reverse-dcf --price P --shares S --net-debt D --fcf F --rate 0.10 --terminal-growth 0.03
```

The model takes a JSON assumptions file (schema: `references/model-spec.md`,
example: `examples/equity-example.json` in the repo). It prints the key
outputs as JSON and writes the workbook.

## Quick reference

| Stage | Read | Produces |
|---|---|---|
| 0 Scope | (this file) | confirmed ticker, horizon, hurdle, depth |
| 1 Business | `references/business-quality.md` §1–2, 6 | "how it creates value", unit economics |
| 2 Numbers | `references/sources.md` | history table, quality-of-earnings check |
| 3 Moat, growth, management | `references/business-quality.md` §3–5, 7–8 | drivers, ROIC, moat, management |
| 4 Expectations | `references/valuation.md` §1 | reverse DCF, consensus, variant view |
| 5 Scenarios & value | `references/valuation.md` §2–5, `references/model-spec.md` | assumptions JSON, workbook, value range |
| 6 Risks | `references/risk-and-premortem.md` | pre-mortem, register, thesis-breakers |
| 7 Verdict & memo | `references/memo-template.md`, `references/memo-standards.md` | memo + workbook |

Defaults (the user can override any): **hurdle 10% a year**, horizon 5
years, margin of safety 20%, terminal growth 3% (reverse DCF only), three
scenarios (bear, base, bull).

## Procedure

Ask the user at the three gates marked **GATE**. Otherwise keep moving.
When data is missing, say what's missing and what you assumed instead. Don't
silently guess.

### 0. Scope (GATE 1)

Confirm in one short message:

- the ticker or company;
- whether they own it already;
- the depth: **full** (all stages) or **quick take** (stages 1, 4 and 7 only,
  with a rough three-scenario value). A quick take is labelled as such in
  its title, and its verdict can't exceed medium conviction;
- any hurdle or horizon different from the defaults.

If the user already said all this, skip the question and state the scope
you're using.

### 1. Understand the business

Read the latest 10-K Item 1 (Business) and Item 7 (MD&A), the latest
earnings call, and the investor presentation. Write the **money-machine
paragraph** and the **unit economics** (business-quality.md §1–2). Identify
the segments and which one drives value.

### 2. Get the numbers right

Run `edgar.py financials`. Build a 5–10 year history table:
- revenue and growth;
- gross, operating and FCF margins;
- FCF (operating cash flow minus capex), and FCF after stock compensation;
- diluted shares;
- net debt, and ROIC where possible.

Check each metric's `sources` tag against the filing. XBRL tagging varies.
Run the quality-of-earnings checks (risk-and-premortem.md §3). Get the
current price, diluted share count and net debt (cash and investments minus
debt, including leases if material) **as of the same date**.

### 3. Growth, moat, profitability and management

Work through business-quality.md §3–8:
- decompose growth into its drivers;
- compute ROIC and incremental ROIC;
- name the moat and say whether it's widening or narrowing;
- estimate the mature-state margin;
- judge management on incentives and capital allocation (read the proxy).

Use the web for:
- competitors' numbers;
- industry data;
- customer and employee signals.

Cite every source.

### 4. What is the market pricing in?

Run the reverse DCF (valuation.md §1). Find consensus expectations (revenue
and EPS growth, margin) from public sources and cite them. Write the
**variant perception**: where you differ from the price-implied view, and
why. If you don't differ, the stock is fairly priced at best. Say so.

### 5. Scenarios and valuation (GATE 2)

Write `out/<TICKER>/assumptions.json` with bear, base and bull scenarios.
Each scenario gets revenue growth start and end, an end FCF margin, an exit
EV/FCF multiple, dilution, a probability, and a one-line `thesis` grounded
in stages 1–4 (valuation.md §2 shows how to set each input).

Before running, show the user the scenario table (growth, margin, multiple,
probability, one-line story). Ask whether they want to change anything.
Then run `equity_model.py` and cross-check with multiples (valuation.md §4).

### 6. Risks

Do the pre-mortem first, then the risk register, then the thesis-breakers,
then size the bear-case loss (risk-and-premortem.md). Put the top three
risks in the memo summary.

### 7. Verdict and memo (GATE 3)

Apply the verdict rules (valuation.md §5). If a key input can't be
sourced (revenue model unclear, accounts unreliable, too little history),
the verdict is **Insufficient data**, with the list of what's missing. Don't
force a Buy/Watch/Pass. Read the model's `warnings` first. The `screen` is a
mechanical starting point. Your verdict may differ, and must say why when it
does. Write `out/<TICKER>/<TICKER>-memo-<YYYY-MM-DD>.md` from
`references/memo-template.md`, and follow memo-standards.md. Present to the
user:

- the verdict and conviction;
- the buy-below price and the 12-month target;
- the expected return vs the hurdle;
- the top three risks;
- the paths to the memo and workbook.

Ask whether they want any section deepened.

### Update mode (after earnings or news)

Load the previous memo and assumptions. Read the new results and call.
Check each thesis-breaker and each key assumption against what was
reported. Change only the inputs the evidence moved, re-run the model, and
write a short dated update: what changed, the old and new value, and
whether the verdict changed. Avoid narrative drift: a good quarter is not a
reason to raise the multiple.

## Pitfalls

- **Share count and net debt mismatched to the price date.** Use diluted
  shares and the latest balance sheet. Include leases and pension deficits
  if material. Value per share is very sensitive to both.
- **Ignoring stock-based compensation.** Model it as dilution
  (`annual_dilution`), or subtract it from FCF. Never both, never neither.
- **Treating the exit multiple as a free parameter.** It must be consistent
  with the growth and returns left at year 5. A business growing 3% with
  average ROIC doesn't deserve 30× FCF.
- **Extrapolating peak margins or peak-cycle growth.** Cyclicals get
  mid-cycle margins.
- **Probabilities that make the bull case do all the work.** If the stock
  is only attractive when the bull case gets 40%+, conviction is low.
- **Banks, insurers, REITs and pre-profit companies** don't fit an FCF
  model directly. See valuation.md §3.
- **XBRL gaps:** missing metrics or odd tags. Read the statement in the
  filing and enter the number by hand, cited.
- **Stale prices:** fetch the price on the day you finish. Write the
  `as_of` date in the assumptions.

## Verification

Before presenting:

- [ ] Every number in the memo has a source tag.
- [ ] Price, shares and net debt share one as-of date.
- [ ] Probabilities sum to 1. The model ran without errors. The workbook
      opens, and the summary IRR matches the script's JSON output.
- [ ] Reverse-DCF implied growth is stated and compared with history and the
      base case.
- [ ] The bear case is a real bear (a plausible bad outcome), not base minus
      a little.
- [ ] The verdict follows valuation.md §5. Any override of the mechanical
      screen is explained.
- [ ] Thesis-breakers are specific and observable.
- [ ] Model `warnings` addressed in the memo (or none).
- [ ] Assumption-confidence table filled in: each key input marked
      verified, estimated or seller/company-claimed.
- [ ] The bias checklist (memo-standards.md) is done.
