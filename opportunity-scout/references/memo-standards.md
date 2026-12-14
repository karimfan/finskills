# Memo Standards

The memo is a decision document for one reader: the investor. It must be
possible to disagree with it point by point. Write it that way.

## Rules

1. **Lead with the verdict.** The first lines are the recommendation, the
   conviction, the price at which it changes, and the one-sentence reason.
   The supporting analysis follows.
2. **Every number has a source.** Use an inline tag:
   - `[10-K FY2025, p.43]`, `[Q3-26 call]`, `[EDGAR XBRL]`;
   - `[CIM p.12]`, `[FDD Item 19]`, `[T12]`, `[seller]`, `[web: <site>, <date>]`;
   - `[model]` for computed numbers;
   - `[estimate]` for your own judgement.

   Numbers marked `[seller]` or `[estimate]` are weaker evidence. Say so
   where it matters.
3. **Separate fact, estimate and opinion.** "Revenue grew 14% [10-K]" is a
   fact. "Growth should fade to 8% [estimate]" is an estimate. "Management
   is strong" is an opinion and needs evidence.
4. **State the variant perception.** What do you believe that the price, the
   seller or the consensus doesn't? If nothing, then at best you're paying a
   fair price. Say so.
5. **Show the work once, not everywhere.** Put the tables in the workbook or
   an appendix. The body carries conclusions and the few numbers that matter.
6. **Name what would change your mind.** These are the thesis-breakers from
   risk-and-premortem.md.
7. **No false precision.** Value is a range. Report it rounded: $96, not
   $96.5361. Give IRR to the nearest percent.
8. **Write plainly.** Short sentences, define jargon once, no hype words
   ("massive", "game-changing", "no-brainer").

## Conviction scale

| Conviction | Meaning |
|---|---|
| High | Thesis rests on facts you verified, the variant view is clear, the downside is bounded and the return beats the hurdle with margin. |
| Medium | Thesis is plausible, but one or two key assumptions are unverified, or the return only just clears the hurdle. |
| Low | Several key unknowns, or the outcome depends mostly on things you can't assess. Treat a "Buy"/"Pursue" at low conviction as a small position, or as a request for more diligence. |

## Bias checklist (run before finalising)

- **Anchoring:** did the asking price or the current share price set your
  valuation? Re-derive value without looking at it.
- **Confirmation:** did you look as hard for evidence against as for evidence
  for? List the strongest bear argument in its strongest form.
- **Narrative:** is the story doing the work the numbers should? Can you
  state the thesis as three numbers?
- **Base-rate neglect:** how often do businesses like this hit the growth
  and margins you assumed?
- **Sunk cost / endowment:** if you already own it or have spent weeks on a
  deal, would you buy it fresh at this price today?
- **Seller's framing:** CIMs, FDDs, pitch decks and syndication decks are
  marketing. Rebuild their numbers from primary data.

## What the memo is not

It is not financial, tax or legal advice. Say so once, in one line, at the
end. Recommend a CPA or attorney for specific tax, entity, lease or contract
questions. Don't pad the memo with disclaimers.
