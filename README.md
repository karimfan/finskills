# finskills

Agent skills for investment decisions, in the open Agent Skills format: a
folder holding a `SKILL.md` with `name` and `description` frontmatter, plus
`references/` and `scripts/`. They work in Claude Code, Claude.ai and other
runtimes that load `SKILL.md` folders.

| Skill | For | Verdict |
|---|---|---|
| [`equity-research`](equity-research/SKILL.md) | Listed stocks: how the business creates value, growth drivers, returns on capital, moat, market expectations (reverse DCF), bull/base/bear valuation, 12-month target, risks | **Buy / Watch / Pass** + conviction + buy-below price |
| [`private-deal-analysis`](private-deal-analysis/SKILL.md) | Your own private deals: franchise, existing small business, real estate, private stake / syndication / LP. Private-equity lens: value, price to pay, IRR/MOIC, payback, break-even, debt coverage, risks, personal fit | **Pursue / Negotiate / Pass** + max price + terms |

Each run produces a Markdown **investment memo** and a formula-driven
**Excel model**. Blue cells are inputs; change one and the model recalculates.

## Install

Copy or symlink a skill folder into your runtime's skills directory. For
Claude Code:

```bash
ln -s "$PWD/equity-research" ~/.claude/skills/equity-research
ln -s "$PWD/private-deal-analysis" ~/.claude/skills/private-deal-analysis
pip install -r requirements.txt        # openpyxl, for the workbook
export SEC_USER_AGENT="Your Name research you@example.com"   # SEC requires a contact
```

Every skill folder is self-contained, so it works on its own.

## Layout

```
equity-research/           SKILL.md, references/, scripts/ (edgar, equity_model, fincalc, xlsx_style)
private-deal-analysis/     SKILL.md, references/, scripts/ (deal_model, fincalc, xlsx_style)
shared/                    source of truth for files both skills ship (see below)
examples/                  fictional inputs for every model; also test fixtures
tests/                     pytest suite
tools/sync_shared.py       copies shared/ into each skill
```

### Shared files

These files are edited **only** in `shared/`:
- `fincalc.py` (IRR, NPV, loans, reverse DCF);
- `xlsx_style.py`;
- `business-quality.md`;
- `risk-and-premortem.md`;
- `memo-standards.md`.

After editing one, run `python tools/sync_shared.py`. The tests fail if a
copy drifts.

## Try it

```bash
python equity-research/scripts/equity_model.py examples/equity-example.json --out out/exsw.xlsx
python private-deal-analysis/scripts/deal_model.py examples/real-estate-example.json --out out/8-unit.xlsx
python equity-research/scripts/edgar.py financials MSFT --years 5
```

All examples are fictional companies and deals.

## Defaults

All defaults can be overridden per analysis.

| | Hurdle | Other bars |
|---|---|---|
| Stocks | 10% a year, 5-year horizon | 20% margin of safety |
| Franchise / small business | 20% IRR | cash payback ≤ 4 yrs, DSCR ≥ 1.5 |
| Real estate | 12% levered IRR | year-1 cash-on-cash ≥ 8%, DSCR ≥ 1.25 |
| Private stake / LP | 25% expected IRR | loss probability reported |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

The suite checks:
- the financial identities;
- that every workbook formula matches the Python engine, after a
  LibreOffice recalculation (those tests skip if `soffice` isn't
  installed);
- EDGAR parsing, offline;
- the skill structure.

## Not advice

These skills support personal research and decisions. They are not
financial, tax or legal advice, and the memos say so.
