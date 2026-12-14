# finskills

Three agent skills for personal investment decisions: buying a stock,
buying into a private deal, and choosing a software business to build.
Each one works the way a professional would: a buy-side analyst, a
private-equity investor, and a founder who thinks like an investor.

The skills use the open Agent Skills format: a folder holding a `SKILL.md`
with `name` and `description` frontmatter, plus `references/` and
`scripts/`. They work in Claude Code, Claude.ai and other runtimes that
load `SKILL.md` folders.

| Skill | Question it answers | Verdict |
|---|---|---|
| [`equity-research`](#equity-research) | Should I buy this stock? | **Buy / Watch / Pass**, conviction, buy-below price |
| [`private-deal-analysis`](#private-deal-analysis) | Should I buy this franchise, business, property or private stake, and at what price? | **Pursue / Negotiate / Pass**, max price, terms |
| [`opportunity-scout`](#opportunity-scout) | Which under-served industry should I build software for? | **Build / Validate / Pass** per niche, validation plan |

Every run produces a Markdown **memo** that leads with the verdict, and a
formula-driven **Excel model**. Blue cells are inputs: change one and the
model recalculates. Each skill stops to ask you at three points (scope, key
assumptions, verdict), and keeps moving in between.

---

## equity-research

Research a listed company the way a buy-side analyst at a top-tier firm
would, and decide whether to invest.

**Ask it things like:** "Should I buy Costco?" · "What is Adobe worth?" ·
"Update my thesis on NVDA after earnings."

**What it covers:**
- **How the business creates value:** what it sells, to whom, how it makes
  money, unit economics and which segment matters.
- **Growth drivers:** volume, price, mix, new customers and products, M&A,
  checked against base rates.
- **Profitability and returns on capital:** margins, operating leverage,
  free-cash-flow conversion, stock-based compensation, ROIC.
- **Moat and management:** where the advantage comes from and whether it's
  widening; incentives, capital allocation, insider activity.
- **What the market expects:** a reverse DCF shows the growth the current
  price already assumes.
- **Valuation:** bear, base and bull scenarios over five years, a
  probability-weighted value, the expected annual return vs your hurdle, a
  12-month target and a buy-below price.
- **Risks:** pre-mortem, risk register, quality-of-earnings checks, and the
  events that would kill the thesis.

**Data:** reported financials pulled straight from SEC EDGAR
(`scripts/edgar.py`), plus filings, earnings call transcripts, web research
and any documents you provide.

**Output:** memo, plus a workbook with Summary, Inputs, a sheet per scenario,
Historicals and Sensitivity.

---

## private-deal-analysis

Evaluate a private investment with your own money, from a private-equity
perspective: is it valuable, what should I pay, what return do I get, when
do I break even, and what can go wrong.

**Ask it things like:** "Should I buy this franchise?" · "Does this 8-unit
rental pencil out? What should I offer?" · "A friend wants $50k for their
startup." · "Here's a CIM / FDD / rent roll. Analyse it."

**Deal types, each with its own playbook:**

| Type | Focus |
|---|---|
| Franchise (new unit or resale) | Reading the FDD, turning Item 19 into your realistic year 1, franchisee validation calls, churn in Item 20 |
| Existing small business | Normalising the seller's add-backs (SDE), reconciling to tax returns and bank deposits, owner labour |
| Real estate | Rebuilding NOI from the T12 and rent roll, property tax reassessed at your price, cap rates, debt coverage |
| Private stake / syndication / LP | Dilution, base-rate exit odds, fees, preferred return and carry |

**What it reports:**
- levered IRR, MOIC, cash-on-cash and cash payback;
- break-even revenue or occupancy, and the cushion against it;
- minimum debt coverage (DSCR) vs the lender's requirement;
- **two maximum prices:** one that meets the IRR hurdle and one that clears
  every bar;
- sensitivity to the key variable;
- proposed terms when the answer is Negotiate (seller note, earn-out,
  transition, credits);
- a **personal-fit** section: capital at risk vs net worth, liquidity, time,
  personal guarantee, and questions for a CPA or attorney.

**Output:** memo, plus a workbook with Summary, Inputs, Projection (or
Scenarios for stakes) and Sensitivity.

---

## opportunity-scout

Find an industry that software serves badly, and decide whether a focused
product could win there. The real competitors in a niche are rarely Oracle
or Workday. They're niche vendors, legacy desktop tools, generic tools bent
to fit, spreadsheets and outsourced services. The skill looks for niches
where nobody serves customers well.

**Ask it things like:** "Find under-served industries I could build
software for." · "Is there room for a better product than the legacy
vendor in court reporting?" · "Compare these three vertical SaaS ideas."

**How it works:**
1. **Intake:** bootstrapped or venture-scale, your industry experience and
   network, capital and time, industries to include or avoid.
2. **Longlist:** 15–30 niches from signals that software is bad there:
   spreadsheets and paper, old desktop tools with angry reviews, compliance
   done by hand, outsourced back offices.
3. **Scorecard:** each niche scored 1–5 on pain, willingness to pay, market
   size, incumbent weakness, reachability, expansion, why now and founder
   fit. Every score needs evidence. Pain, willingness to pay or
   reachability at 2 or below is an automatic Pass.
4. **Deep dive on the top 2–3:** the customer's painful workflow, an
   incumbent teardown, bottom-up market sizing (TAM/SAM), the wedge product
   and expansion (including payments), go-to-market, a five-year customer
   and cash plan, LTV/CAC, CAC payback, peak funding need and a pre-mortem.
5. **Validation plan:** interview questions, pre-sales or letters of intent,
   and cheap tests, each with a pass mark and a kill criterion.

Desk research alone can't earn a Build. It needs at least 10 customer
interviews and 3 real commitments; until then the best verdict is Validate.

**Output:** memo, plus a workbook with Summary, Scorecard, a DD sheet per
deep dive and Sensitivity.

---

## Default bars

All defaults are house screening defaults, not market standards, and can be
overridden per analysis.

| | Hurdle | Other bars |
|---|---|---|
| Stocks | 10% a year, 5-year horizon | 20% margin of safety |
| Franchise / small business | 20% IRR | cash payback ≤ 4 yrs, DSCR ≥ 1.5 |
| Real estate | 12% levered IRR | year-1 cash-on-cash ≥ 8%, DSCR ≥ 1.25 |
| Private stake / LP | 25% expected IRR | loss probability reported |
| Software niche, bootstrap | LTV/CAC ≥ 3×, CAC payback ≤ 12 mo | SAM ≥ $20M, year-5 ARR ≥ $1M, peak funding ≤ your capital |
| Software niche, venture | LTV/CAC ≥ 3×, CAC payback ≤ 18 mo | SAM ≥ $250M, year-5 ARR ≥ $10M |

## Install

Symlink (or copy) each skill folder into your runtime's skills directory.
For Claude Code:

```bash
ln -s "$PWD/equity-research" ~/.claude/skills/equity-research
ln -s "$PWD/private-deal-analysis" ~/.claude/skills/private-deal-analysis
ln -s "$PWD/opportunity-scout" ~/.claude/skills/opportunity-scout
pip install -r requirements.txt        # openpyxl, for the workbooks
export SEC_USER_AGENT="Your Name research you@example.com"   # SEC requires a contact
```

Every skill folder is self-contained, so each works on its own. Without
`openpyxl` the numbers still run but no workbook is written. Without
`SEC_USER_AGENT`, `equity-research` can't pull EDGAR data.

## Try the models directly

```bash
python equity-research/scripts/equity_model.py examples/equity-example.json --out out/exsw.xlsx
python equity-research/scripts/edgar.py financials MSFT --years 5
python private-deal-analysis/scripts/deal_model.py examples/real-estate-example.json --out out/8-unit.xlsx
python opportunity-scout/scripts/opportunity_model.py examples/opportunity-example.json --out out/scout.xlsx
```

Each prints its key outputs as JSON. All examples are fictional companies,
deals and illustrative niches.

## Repo layout

```
equity-research/           SKILL.md, references/, scripts/ (edgar, equity_model, fincalc, xlsx_style)
private-deal-analysis/     SKILL.md, references/, scripts/ (deal_model, fincalc, xlsx_style)
opportunity-scout/         SKILL.md, references/, scripts/ (opportunity_model, fincalc, xlsx_style)
shared/                    source of truth for files every skill ships (see below)
examples/                  fictional inputs for every model; also test fixtures
tests/                     pytest suite
tools/sync_shared.py       copies shared/ into each skill
```

### Shared files

These files are edited **only** in `shared/`:
- `fincalc.py` (IRR, NPV, loans, reverse DCF);
- `xlsx_style.py` (workbook colour code);
- `business-quality.md`;
- `risk-and-premortem.md`;
- `memo-standards.md`.

After editing one, run `python tools/sync_shared.py`. The tests fail if a
copy drifts.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

The suite checks:
- the financial identities and each model's mechanics;
- that every workbook formula matches the Python engine, after a
  LibreOffice recalculation (those tests skip if `soffice` isn't
  installed);
- EDGAR parsing, offline;
- the skill structure: frontmatter, referenced files, shared copies in
  sync, valid examples.

## Not advice

These skills support personal research and decisions. They are not
financial, tax or legal advice, and the memos say so.
