#!/usr/bin/env python3
"""SEC EDGAR helper: reported financials and filing links. Stdlib only.

SEC requires a descriptive User-Agent with a contact. Set it once:

    export SEC_USER_AGENT="Jane Doe research jane@example.com"

Commands (all print JSON):

    python scripts/edgar.py lookup NVDA
    python scripts/edgar.py financials NVDA --years 6 [--scale 1e6] [--quarterly]
    python scripts/edgar.py filings NVDA --form 10-K --limit 5
    python scripts/edgar.py concept NVDA us-gaap/ResearchAndDevelopmentExpense

`financials` returns {"years": [...], "revenue": [...], ...} ready to paste
into the model's "historicals", plus "periods" (period end dates) and
"sources" (the XBRL tag used for each metric) so every number is traceable.
Values come from 10-K/20-F/40-F annual facts; the latest filing wins when a
period was restated. XBRL tagging varies by company: check each metric's
source tag against the filing before relying on it.

Responses are cached for 12 hours in the system temp directory.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
CONCEPT_URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{tag}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A", "10-KT"}
QUARTERLY_FORMS = {"10-Q", "10-Q/A"}
CACHE_TTL = 12 * 3600

# Preference-ordered XBRL tags per metric. For each period the first tag
# that has a value wins, so a company that switched tags still gets a
# continuous series.
METRICS: dict[str, tuple[str, list[str], str]] = {
    # name: (kind, tags, unit)   kind = duration | instant
    "revenue": ("duration", [
        "us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax",
        "us-gaap/Revenues",
        "us-gaap/SalesRevenueNet",
        "us-gaap/RevenueFromContractWithCustomerIncludingAssessedTax",
        "ifrs-full/Revenue",
    ], "USD"),
    "gross_profit": ("duration", ["us-gaap/GrossProfit", "ifrs-full/GrossProfit"], "USD"),
    "operating_income": ("duration", ["us-gaap/OperatingIncomeLoss", "ifrs-full/ProfitLossFromOperatingActivities"], "USD"),
    "net_income": ("duration", ["us-gaap/NetIncomeLoss", "ifrs-full/ProfitLoss"], "USD"),
    "operating_cash_flow": ("duration", [
        "us-gaap/NetCashProvidedByUsedInOperatingActivities",
        "ifrs-full/CashFlowsFromUsedInOperatingActivities",
    ], "USD"),
    "capex": ("duration", [
        "us-gaap/PaymentsToAcquirePropertyPlantAndEquipment",
        "us-gaap/PaymentsToAcquireProductiveAssets",
        "ifrs-full/PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    ], "USD"),
    "stock_comp": ("duration", ["us-gaap/ShareBasedCompensation", "us-gaap/AllocatedShareBasedCompensationExpense"], "USD"),
    "d_and_a": ("duration", [
        "us-gaap/DepreciationDepletionAndAmortization",
        "us-gaap/DepreciationAndAmortization",
        "us-gaap/DepreciationAmortizationAndAccretionNet",
    ], "USD"),
    "buybacks": ("duration", ["us-gaap/PaymentsForRepurchaseOfCommonStock"], "USD"),
    "dividends": ("duration", ["us-gaap/PaymentsOfDividends", "us-gaap/PaymentsOfDividendsCommonStock"], "USD"),
    "diluted_shares": ("duration", ["us-gaap/WeightedAverageNumberOfDilutedSharesOutstanding"], "shares"),
    "cash": ("instant", [
        "us-gaap/CashAndCashEquivalentsAtCarryingValue",
        "us-gaap/CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "ifrs-full/CashAndCashEquivalents",
    ], "USD"),
    "short_term_investments": ("instant", ["us-gaap/ShortTermInvestments", "us-gaap/MarketableSecuritiesCurrent"], "USD"),
    "long_term_debt": ("instant", ["us-gaap/LongTermDebt", "us-gaap/LongTermDebtNoncurrent"], "USD"),
    "total_equity": ("instant", ["us-gaap/StockholdersEquity", "ifrs-full/Equity"], "USD"),
}


class EdgarError(RuntimeError):
    pass


# ---------------------------------------------------------------- http


def _user_agent() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not ua or "@" not in ua:
        raise EdgarError(
            'SEC requires a User-Agent with contact info. Set SEC_USER_AGENT, e.g. '
            'export SEC_USER_AGENT="Your Name research you@example.com"'
        )
    return ua


def _get(url: str) -> dict:
    cache = Path(tempfile.gettempdir()) / "edgar-cache" / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if cache.exists() and time.time() - cache.stat().st_mtime < CACHE_TTL:
        return json.loads(cache.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, headers={"User-Agent": _user_agent(), "Accept-Encoding": "gzip"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise EdgarError(f"not found: {url}") from e
            if e.code in (429, 503) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise EdgarError(f"HTTP {e.code} from {url}") from e
        except urllib.error.URLError as e:
            raise EdgarError(f"network error for {url}: {e.reason}") from e
    data = json.loads(raw)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data), encoding="utf-8")
    time.sleep(0.12)  # stay well under SEC's 10 requests/second
    return data


# ---------------------------------------------------------------- lookups


def lookup(ticker: str, tickers: dict | None = None) -> dict:
    tickers = tickers if tickers is not None else _get(TICKERS_URL)
    t = ticker.upper().replace(".", "-")
    for row in tickers.values():
        if row["ticker"].upper() == t:
            return {"ticker": row["ticker"], "cik": int(row["cik_str"]), "name": row["title"]}
    raise EdgarError(f"ticker {ticker!r} not found in SEC's ticker list (foreign or delisted? try the CIK)")


def _cik(ticker_or_cik: str) -> int:
    return int(ticker_or_cik) if ticker_or_cik.isdigit() else lookup(ticker_or_cik)["cik"]


def _days(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def series(facts: dict, tag: str, unit: str, kind: str, quarterly: bool = False) -> dict[str, float]:
    """Period-end date -> value for one tag, from annual (or quarterly) filings.
    The most recently filed value wins, so restatements replace originals."""
    taxonomy, name = tag.split("/", 1)
    node = facts.get("facts", {}).get(taxonomy, {}).get(name)
    if not node:
        return {}
    units = node.get("units", {})
    rows = units.get(unit) or (units.get("USD") if unit == "USD" else None) or []
    if not rows and unit == "USD":  # IFRS filers report in their own currency
        rows = next(iter(units.values()), [])
    forms = QUARTERLY_FORMS if quarterly else ANNUAL_FORMS
    best: dict[str, tuple[str, float]] = {}
    for r in rows:
        if r.get("form") not in forms:
            continue
        if kind == "duration":
            if "start" not in r:
                continue
            span = _days(r["start"], r["end"])
            if quarterly and not 80 <= span <= 100:
                continue
            if not quarterly and not 350 <= span <= 380:
                continue
        filed = r.get("filed", "")
        if r["end"] not in best or filed > best[r["end"]][0]:
            best[r["end"]] = (filed, float(r["val"]))
    return {end: v for end, (_, v) in best.items()}


def financials(facts: dict, years: int = 6, scale: float = 1e6, quarterly: bool = False) -> dict:
    merged: dict[str, dict[str, float]] = {}
    sources: dict[str, dict[str, str]] = {}
    for metric, (kind, tags, unit) in METRICS.items():
        merged[metric], sources[metric] = {}, {}
        for tag in tags:
            for end, v in series(facts, tag, unit, kind, quarterly).items():
                if end not in merged[metric]:
                    merged[metric][end] = v
                    sources[metric][end] = tag
    # Periods are anchored on revenue (or net income for banks/insurers).
    anchor = "revenue" if merged["revenue"] else "net_income"
    ends = sorted(merged[anchor])[-years:]
    if not ends:
        raise EdgarError("no annual XBRL facts found (company may not file XBRL, or files under a different taxonomy)")
    out: dict = {
        "company": facts.get("entityName"),
        "cik": facts.get("cik"),
        "scale": scale,
        "note": f"Money in units of {scale:g}; shares in units of {scale:g}. Period = fiscal period end.",
        "periods": ends,
        "years": [int(e[:4]) if not quarterly else e for e in ends],
    }
    for metric, (_, _, unit) in METRICS.items():
        vals = [merged[metric].get(e) for e in ends]
        if all(v is None for v in vals):
            continue
        out[metric] = [None if v is None else round(v / scale, 3) for v in vals]
    if "operating_cash_flow" in out and "capex" in out:
        out["fcf"] = [
            None if o is None or c is None else round(o - c, 3)
            for o, c in zip(out["operating_cash_flow"], out["capex"])
        ]
    out["sources"] = {
        m: sorted(set(sources[m][e] for e in ends if e in sources[m])) for m in METRICS if m in out
    }
    missing = [m for m in ("revenue", "operating_cash_flow", "capex", "diluted_shares") if m not in out]
    if missing:
        out["warnings"] = [f"no data for {m}: read it from the filing" for m in missing]
    return out


def filings(submissions: dict, form: str | None, limit: int) -> list[dict]:
    recent = submissions.get("filings", {}).get("recent", {})
    cik = int(submissions.get("cik", 0))
    out = []
    for i, f in enumerate(recent.get("form", [])):
        if form and f != form:
            continue
        acc = recent["accessionNumber"][i]
        doc = recent["primaryDocument"][i]
        out.append({
            "form": f,
            "filed": recent["filingDate"][i],
            "period": recent.get("reportDate", [""] * (i + 1))[i],
            "url": ARCHIVE_URL.format(cik=cik, acc=acc.replace("-", ""), doc=doc),
        })
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------- CLI


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lookup")
    s.add_argument("ticker")
    s = sub.add_parser("financials")
    s.add_argument("ticker")
    s.add_argument("--years", type=int, default=6)
    s.add_argument("--scale", type=float, default=1e6)
    s.add_argument("--quarterly", action="store_true")
    s = sub.add_parser("filings")
    s.add_argument("ticker")
    s.add_argument("--form", default=None, help="e.g. 10-K, 10-Q, 8-K, DEF 14A, 20-F")
    s.add_argument("--limit", type=int, default=10)
    s = sub.add_parser("concept")
    s.add_argument("ticker")
    s.add_argument("tag", help="taxonomy/Tag, e.g. us-gaap/ResearchAndDevelopmentExpense")
    a = p.parse_args(argv)
    try:
        if a.cmd == "lookup":
            out = lookup(a.ticker)
        elif a.cmd == "financials":
            out = financials(_get(FACTS_URL.format(cik=_cik(a.ticker))), a.years, a.scale, a.quarterly)
        elif a.cmd == "filings":
            out = filings(_get(SUBMISSIONS_URL.format(cik=_cik(a.ticker))), a.form, a.limit)
        else:
            taxonomy, tag = a.tag.split("/", 1)
            data = _get(CONCEPT_URL.format(cik=_cik(a.ticker), taxonomy=taxonomy, tag=tag))
            out = {"tag": a.tag, "label": data.get("label"), "units": {
                u: [r for r in rows if r.get("form") in ANNUAL_FORMS | QUARTERLY_FORMS][-12:]
                for u, rows in data.get("units", {}).items()
            }}
    except EdgarError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    json.dump(out, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
