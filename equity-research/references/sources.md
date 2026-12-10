# Sources: Where Each Answer Lives

Primary sources beat secondary ones. Company filings beat company slides,
and slides beat news. Cite as you go.

## SEC filings (US filers)

Use `python scripts/edgar.py filings TICKER --form <FORM>` to get links.

| Form | What to read | Why |
|---|---|---|
| **10-K** | Item 1 Business; Item 1A Risk Factors (skim, then note what changed vs last year); Item 7 MD&A; Item 8 statements **and notes** | The authoritative description of the business, segments and accounting |
| 10-K notes | Revenue recognition and disaggregation; segment note; stock compensation; leases; debt (maturities, rates, covenants); commitments and contingencies; acquisitions; income taxes | Where the real economics and liabilities are |
| **10-Q** | MD&A, segment tables, share count, debt changes | Quarterly trend |
| **8-K** | Item 2.02 (earnings release, exhibit 99.1), 1.01 (material agreements), 5.02 (executive changes) | Events and the press release numbers |
| **DEF 14A** (proxy) | Compensation discussion: metrics, targets, payouts; insider ownership; related-party transactions | Incentives and alignment |
| **Form 4** | Insider buys and sells | Open-market buys by several insiders are a signal. Routine sales aren't. |
| **13D / 13G / 13F** | Activists and large holders | Who else owns it and why |
| **S-1 / 424B** | For recent IPOs: the most detailed history and KPI definitions | Often the best document ever written about the company |
| 20-F / 40-F / 6-K | Foreign filers' annual and current reports | Same role as 10-K / 8-K |

**XBRL numbers** (`edgar.py financials`) are fast and structured. Verify the
`sources` tag of each metric against the statement once. Companies switch
tags, and some put revenue under unusual tags.

## Company materials

- **Earnings call transcripts.** Read the Q&A more closely than the prepared
  remarks. Note what analysts keep asking about and what management avoids.
  Search the web for "<company> Q<n> <year> earnings call transcript". Cite
  the site and date.
- **Investor day presentations:** long-term targets. Check them later
  against delivery.
- **Shareholder letters**, which are often more candid than the filings.

## Outside view

- **Competitors' filings:** the cheapest way to check the industry story.
  Compare growth, margins and KPIs side by side.
- **Industry data:** trade associations, government statistics (BLS, Census,
  EIA, FRED for macro series), and regulators.
- **Customer and employee signals:** reviews, app rankings, job postings
  (hiring or freezing), developer communities. Weak evidence individually,
  useful as a pattern.
- **Consensus estimates and price:** public finance sites show consensus
  revenue/EPS and the share price. Note the site and date. Consensus defines
  "what's priced in" for stage 4.
- **Short-seller reports:** read the bear's best case, then check each claim
  against filings.

## Quality bar

- A number from a news article or blog is a lead. Confirm it in a filing
  before relying on it.
- Write numbers in one unit throughout (millions, say) and state it.
- Fiscal years: label them by the period end date, not the calendar year,
  when the fiscal year doesn't end in December.
