---
name: opportunity-scout
description: Find and evaluate under-served industries where a new vertical software product could win, as a founder-investor would. Generates a longlist of niches, scores them on pain, willingness to pay, market size, incumbent weakness, reachability, expansion, why now and founder fit, then deep-dives the best few with incumbent teardowns, bottom-up market sizing (TAM/SAM), wedge and monetization (including payments), go-to-market, unit economics (LTV/CAC, CAC payback), funding need and a validation plan. Gives a Build / Validate / Pass verdict per niche, and produces a memo (Markdown) and a formula-driven Excel model. Use when the user wants to find a software niche, asks which industries are under-served by software, wants to compete with legacy or big-vendor software in a vertical, or wants to test a vertical SaaS idea.
---

# Opportunity Scout

Find a niche where a focused software product can beat what customers use
today, and decide whether it is worth building. You act as a founder who
thinks like an investor. Most niches look under-served from the outside and
turn out to be small, cheap or already won. The job is to find the few that
aren't, with evidence, and to say plainly when none are.

The deliverable is a ranked shortlist with a verdict per niche:
**Build, Validate (with the specific test) or Pass**.

This skill does not value listed stocks (use `equity-research`) or price an
existing business you'd buy (use `private-deal-analysis`).

## When to use

- "Find me under-served industries for software." "Where is software still bad?"
- "Is there room for a better product than the legacy vendor in <industry>?"
- "I know <industry> well. Is there a software business in it?"
- "Compare these three vertical SaaS ideas."

## Prerequisites

- Web search and page fetching. Every score needs evidence from the web
  or from the user.
- Python 3.9+ and `openpyxl` (`pip install -r requirements.txt` from the
  repo root) for the workbook. The calculations run on the standard library.
- Anything the user knows: industry experience, contacts, customer
  conversations already held. First-hand knowledge outranks desk research.

## How to run

```
python scripts/opportunity_model.py out/<slug>/scout.json --out out/<slug>/<slug>-model.xlsx
```

The JSON schema is in `references/model-spec.md`. A worked example lives in
the repo's `examples/opportunity-example.json`. The script prints the
ranking, verdicts, unit economics and warnings as JSON. Add `--full` for
the yearly plan rows.

## Quick reference

| Stage | Read |
|---|---|
| Generate the longlist | `references/niche-signals.md` |
| Score candidates | `references/scoring-rubric.md` |
| Who you are really competing with | `references/incumbent-teardown.md` |
| Market sizing | `references/market-sizing.md` |
| Wedge, product and monetization | `references/wedge-and-monetization.md` |
| Go-to-market and unit economics | `references/go-to-market.md` |
| Validation plan | `references/validation.md` |
| Business quality, moat | `references/business-quality.md` |
| Risks | `references/risk-and-premortem.md` |
| Memo | `references/memo-template.md`, `references/memo-standards.md` |

Default bars are house defaults by ambition, and the user can override them:

| Mode | LTV/CAC | CAC payback | SAM | ARR in final plan year |
|---|---|---|---|---|
| `bootstrap` | ≥ 3× | ≤ 12 months | ≥ $20M | ≥ $1M |
| `venture` | ≥ 3× | ≤ 18 months | ≥ $250M | ≥ $10M |

Peak funding need must also fit `capital_available` when the user gives it.

## Procedure

Three **GATES** need the user's input. Between gates, keep moving.

### 0. Intake (GATE 1)

Ask in one message (skip what the user already said):

1. **Ambition:** a profitable bootstrapped business ($1–10M ARR) or a
   venture-scale company? This sets the mode and the bars.
2. **Founder edge:** industries the user has worked in, knows people in, or
   has a network in. Technical or not? Co-founders?
3. **Capital and time:** how much they can put in before revenue, and how
   long they can go without a salary.
4. **Constraints:** industries to include or avoid, geography, customer
   size (micro-business, SMB, mid-market), regulated sectors OK?
5. **Ideas already in mind,** to score alongside the generated ones.

### 1. Longlist (15–30 niches)

Generate candidates with the signals and generators in niche-signals.md.
Include the user's ideas. For each, write one line: who the customer is,
the painful workflow, and what they use today. Drop the obvious
non-starters quickly, with a reason.

### 2. Score and shortlist (GATE 2)

Score every remaining niche on the eight criteria in scoring-rubric.md.
- **Every score needs evidence.** That means a source (a forum thread, a
  review site, a census count, a regulation, a job post) or the user's own
  knowledge. A 4 or 5 without evidence gets a warning from the model.
- Use the knockouts: pain, willingness to pay or reachability at 2 or below
  is a Pass, however good the rest looks.
- Write `out/<slug>/scout.json` with the candidates and run the model.

Show the ranked scorecard. Recommend 2–3 niches to deep-dive and say why.
The user picks.

### 3. Deep-dive each shortlisted niche

For each:

1. **Workflow and pain map.** Walk through a day for the operator: what
   job, which steps, where the time, errors, fines or lost revenue are.
   Quote real complaints.
2. **Incumbent teardown** (incumbent-teardown.md). Name the actual
   alternatives: niche vendors, legacy desktop tools, horizontal suites,
   spreadsheets and paper, outsourced services. Note who owns them (vertical
   software acquirers buy many legacy niche vendors). Mine their reviews for
   the gaps.
3. **Market sizing** (market-sizing.md). Bottom-up: business counts by
   segment from a cited source × the addressable share × realistic revenue
   per customer. Cross-check with a top-down number.
4. **Wedge and monetization** (wedge-and-monetization.md). The first
   product that wins a customer on its own, then the expansion path:
   modules, payments, payroll, insurance, financing, data.
5. **Go-to-market** (go-to-market.md). Who buys, how you reach them, the
   sales motion, CAC, churn and the sales cycle, from benchmarks or
   comparable companies.
6. **Why now.** A regulation, a technology shift (AI that does part of the
   labour), a generational handover, an incumbent's end-of-life product.
   If there's no "why now", ask why nobody has done it.
7. **Model.** Add `deep_dive` to the candidate in the JSON: segments, the
   customer plan, prices, margins, CAC, churn, fixed costs and build cost.
   Run it. Read the unit economics, the peak funding need, the break-even
   year and the sensitivity grid.
8. **Pre-mortem and risks** (risk-and-premortem.md): "It's three years
   later and this failed. Why?"

### 4. Validation plan

Turn every unverified assumption into a test (validation.md):
- customer interviews, with the questions;
- design partners;
- a pre-sale or letter of intent;
- a smoke test.

Each test gets a pass mark and a kill criterion. Record any interviews and
commitments already done in the candidate's `validation` block.

### 5. Verdict and memo (GATE 3)

| Verdict | When |
|---|---|
| **Build** | Clears the scorecard and every economic bar, and demand is shown: at least 10 interviews and 3 commitments (pre-sales, LOIs, paid pilots). |
| **Validate** | Promising, but demand is unproven or one bar fails. Name the test or fix and what result turns it into Build or Pass. |
| **Pass** | A knockout, a weak score, two or more failed bars, or a market that's already well served. |

The model's screen is mechanical. Your verdict adds judgement: the
incumbents' strength, founder fit, timing. Say why when they differ.
Desk research alone almost never earns Build. Say so instead of
inflating confidence.

Write `out/<slug>/<slug>-scout-<YYYY-MM-DD>.md` from memo-template.md.
Present:
- the ranked shortlist with verdicts;
- for the top niche, the wedge, the economics and peak funding need;
- the validation plan for the next 30–60 days;
- the file paths.

Ask whether to go deeper on any niche.

## Pitfalls

- **"Big tech doesn't serve it" is not the test.** Oracle and Workday skip
  most niches. The real competitors are niche vendors, legacy tools owned
  by software acquirers, spreadsheets and outsourced services. "Nobody good
  serves it" is the test.
- **Mistaking a small market for an under-served one.** Often nobody built
  it because 3,000 customers at $1,000 a year is a $3M market.
- **Pain without budget.** Operators complain about many things they won't
  pay to fix. Look for money already being spent: on software, staff,
  consultants or fines.
- **Unreachable buyers.** Long procurement cycles, no trade associations,
  owners who don't read email. CAC can kill a niche with real pain.
- **Top-down sizing.** "1% of a $10B industry" says nothing. Count
  customers.
- **Optimistic churn.** Small businesses close. Annual churn under 10% is
  rare for micro-business customers.
- **Ignoring switching costs.** Data migration and retraining staff can
  make a better product lose to a worse incumbent.
- **Counting payments revenue gross.** Use net revenue after interchange
  and processing.
- **Confirmation bias after the deep dive starts.** Run the pre-mortem
  before falling for a niche.

## Verification

- [ ] Every score has evidence (source or the user's knowledge); no
      unaddressed "no evidence" warnings.
- [ ] Knockouts applied; Passes have a stated reason.
- [ ] Incumbents named, with who owns them and their review themes.
- [ ] Market sizing is bottom-up, with cited business counts, and
      cross-checked.
- [ ] CAC, churn and price come from benchmarks or comparable companies,
      each marked verified, estimated or assumed.
- [ ] Model ran. The workbook Summary matches the script's JSON.
- [ ] Peak funding need compared with the founder's capital.
- [ ] Pre-mortem done for every deep-dived niche.
- [ ] Validation plan has tests, pass marks and kill criteria.
- [ ] Verdict follows the rules, with any override explained.
