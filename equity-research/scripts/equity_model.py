#!/usr/bin/env python3
"""Build a long-term-owner equity model (.xlsx) from a JSON assumptions file
and print the key outputs as JSON.

    python scripts/equity_model.py assumptions.json --out out/EXM-model.xlsx

Method (see references/valuation.md):
  * Each scenario projects revenue (growth fading linearly from a start rate
    to an end rate) and FCF margin (moving linearly from today's margin to a
    target) over the horizon.
  * All FCF is treated as returned to owners (dividends or fair-value
    buybacks are equivalent). Share count changes only through dilution.
  * At the horizon the business is sold at an EV/FCF multiple, less net debt.
  * Investor cash flows = -price today, FCF/share each year, exit value/share.
    IRR is the expected annual return; NPV of the inflows at the hurdle is
    intrinsic value per share (the most you can pay and still earn the hurdle).
  * Expected IRR = IRR of the probability-weighted cash flows.
  * 12-month target = weighted value grown one year at the hurdle, less the
    year-1 distribution.
  * Reverse DCF: the constant 10-year FCF growth today's price implies at the
    hurdle rate (computed by script, shown in green).

The workbook is formula-driven: edit the blue inputs and it recalculates.
The horizon (number of year columns) is structural; change it by rebuilding.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fincalc as fc  # noqa: E402

REQUIRED = ("company", "price", "shares_out", "net_debt", "base_revenue", "base_fcf_margin", "scenarios")
SCENARIO_REQUIRED = ("name", "probability", "revenue_growth_start", "revenue_growth_end", "fcf_margin_end", "exit_multiple")
DEFAULTS = {
    "hurdle_rate": 0.10,
    "horizon_years": 5,
    "margin_of_safety": 0.20,
    "terminal_growth": 0.03,
    "annual_after_tax_interest": 0.0,
    "currency": "USD",
    "units": "millions (per-share figures in currency units)",
}


# ---------------------------------------------------------------- validation


def load(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return normalize(data)


def normalize(data: dict) -> dict:
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        raise ValueError(f"missing required fields: {', '.join(missing)}")
    d = {**DEFAULTS, **data}
    if not d["scenarios"]:
        raise ValueError("at least one scenario is required")
    for s in d["scenarios"]:
        miss = [k for k in SCENARIO_REQUIRED if k not in s]
        if miss:
            raise ValueError(f"scenario {s.get('name', '?')!r} missing: {', '.join(miss)}")
        s.setdefault("annual_dilution", 0.0)
    total = sum(s["probability"] for s in d["scenarios"])
    if abs(total - 1) > 1e-6:
        raise ValueError(f"scenario probabilities sum to {total:.4f}, not 1")
    if int(d["horizon_years"]) < 1:
        raise ValueError("horizon_years must be >= 1")
    d["horizon_years"] = int(d["horizon_years"])
    if d["price"] <= 0 or d["shares_out"] <= 0:
        raise ValueError("price and shares_out must be positive")
    if d["base_revenue"] <= 0:
        raise ValueError("base_revenue must be positive")
    if d["hurdle_rate"] <= d["terminal_growth"]:
        raise ValueError("hurdle_rate must exceed terminal_growth")
    return d


# ---------------------------------------------------------------- python engine


def project(d: dict, s: dict, price: float | None = None, multiple_scale: float = 1.0) -> dict:
    n = d["horizon_years"]
    price = d["price"] if price is None else price
    growth = fc.linear_path(s["revenue_growth_start"], s["revenue_growth_end"], n)
    m0, m1 = d["base_fcf_margin"], s["fcf_margin_end"]
    rev, fcf, shares, fcfps = [], [], [], []
    r = d["base_revenue"]
    for t in range(1, n + 1):
        r = r * (1 + growth[t - 1])
        margin = m0 + (m1 - m0) * t / n
        sh = d["shares_out"] * (1 + s["annual_dilution"]) ** t
        rev.append(r)
        fcf.append(r * margin)
        shares.append(sh)
        # base FCF is unlevered (FCFF); owners receive it after after-tax interest
        fcfps.append((r * margin - d["annual_after_tax_interest"]) / sh)
    exit_equity = fcf[-1] * s["exit_multiple"] * multiple_scale - d["net_debt"]
    exit_ps = exit_equity / shares[-1]
    flows = [-price] + fcfps[:-1] + [fcfps[-1] + exit_ps]
    value = fc.npv(d["hurdle_rate"], [0.0] + flows[1:])
    return {
        "name": s["name"],
        "probability": s["probability"],
        "revenue": rev,
        "fcf": fcf,
        "fcf_per_share": fcfps,
        "exit_value_per_share": exit_ps,
        "cashflows": flows,
        "irr": fc.irr(flows),
        "moic": fc.moic(flows),
        "intrinsic_value_per_share": value,
        "upside": value / price - 1,
        "irr_multiple_roots_possible": fc.sign_changes(flows) > 1,
    }


def analyze(d: dict, price: float | None = None, multiple_scale: float = 1.0) -> dict:
    price = d["price"] if price is None else price
    scen = [project(d, s, price, multiple_scale) for s in d["scenarios"]]
    probs = [s["probability"] for s in scen]
    n = d["horizon_years"]
    wflows = [sum(s["cashflows"][t] * p for s, p in zip(scen, probs)) for t in range(n + 1)]
    wvalue = fc.weighted([s["intrinsic_value_per_share"] for s in scen], probs)
    exp_irr = fc.irr(wflows)
    hurdle = d["hurdle_rate"]
    buy_below = wvalue * (1 - d["margin_of_safety"])
    target = wvalue * (1 + hurdle) - wflows[1]
    worst = min(scen, key=lambda s: s["intrinsic_value_per_share"])
    signal = screen(exp_irr, hurdle, price, buy_below, wvalue)
    return {
        "price": price,
        "scenarios": scen,
        "weighted_cashflows": wflows,
        "weighted_value_per_share": wvalue,
        "expected_irr": exp_irr,
        "hurdle_rate": hurdle,
        "buy_below_price": buy_below,
        "target_12m": target,
        "upside_to_value": wvalue / price - 1,
        "worst_case": {"name": worst["name"], "value_per_share": worst["intrinsic_value_per_share"], "change": worst["upside"]},
        "screen": signal,
    }


def screen(exp_irr: float | None, hurdle: float, price: float, buy_below: float, value: float) -> str:
    """Mechanical screen only; the memo's verdict is a judgement on top of it."""
    if exp_irr is None:
        return "Pass"
    if exp_irr >= hurdle and price <= buy_below:
        return "Buy"
    if exp_irr >= hurdle - 0.03 or price <= value:
        return "Watch"
    return "Pass"


def reverse_dcf(d: dict) -> float | None:
    return fc.reverse_dcf_growth(
        d["price"], d["shares_out"], d["net_debt"],
        d["base_revenue"] * d["base_fcf_margin"],
        d["hurdle_rate"], d["terminal_growth"], 10,
    )


PRICE_STEPS = (-0.2, -0.1, 0.0, 0.1, 0.2)
MULT_STEPS = (-0.3, -0.15, 0.0, 0.15, 0.3)


def sensitivity(d: dict) -> list[list[float | None]]:
    """Expected IRR by entry price (rows) x exit-multiple change (cols)."""
    return [
        [analyze(d, d["price"] * (1 + dp), 1 + dm)["expected_irr"] for dm in MULT_STEPS]
        for dp in PRICE_STEPS
    ]


# ---------------------------------------------------------------- workbook


def _sheet_name(name: str, used: set[str]) -> str:
    base = re.sub(r"[\[\]\*\?/\\:]", "", name).strip()[:28] or "Scenario"
    out, i = base, 2
    while out.lower() in used:
        out = f"{base[:26]} {i}"
        i += 1
    used.add(out.lower())
    return out


def build_workbook(d: dict, result: dict, out: Path) -> Path:
    from openpyxl import Workbook

    import xlsx_style as st

    wb = Workbook()
    summ = wb.active
    summ.title = "Summary"
    inp = wb.create_sheet("Inputs")
    n = d["horizon_years"]

    # ---- Inputs
    st.widths(inp)
    st.put(inp, "A1", f"{d['company']} ({d.get('ticker', '')}) - inputs", "label", bold=True)
    st.put(inp, "A2", f"Currency {d['currency']}; amounts in {d['units']}. As of {d.get('as_of', 'n/a')}.", "label")
    rows = [
        ("price", "Share price", "money2"),
        ("shares_out", "Diluted shares outstanding", "num"),
        ("net_debt", "Net debt (negative = net cash)", "money"),
        ("base_revenue", "Base-year revenue", "money"),
        ("base_fcf_margin", "Base-year FCF margin", "pct"),
        ("hurdle_rate", "Hurdle rate (required annual return)", "pct"),
        ("margin_of_safety", "Margin of safety", "pct"),
        ("terminal_growth", "Terminal growth (reverse DCF only)", "pct"),
        ("annual_after_tax_interest", "After-tax interest per year (debt held constant)", "money"),
    ]
    ref = {}
    for i, (key, label, fmt) in enumerate(rows, start=4):
        st.put(inp, f"A{i}", label, "label")
        st.put(inp, f"B{i}", d[key], "input", fmt)
        ref[key] = f"Inputs!$B${i}"
    st.put(inp, f"A{len(rows) + 4}", "Horizon (years) - structural, rebuild to change", "label")
    st.put(inp, f"B{len(rows) + 4}", n, "static", "int")
    st.legend(inp, len(rows) + 6)

    # ---- Scenario sheets
    used = {"summary", "inputs", "historicals", "sensitivity"}
    sheets = []
    first, last = st.col(2), st.col(n + 2)
    for s in d["scenarios"]:
        name = _sheet_name(s["name"], used)
        ws = wb.create_sheet(name)
        q = f"'{name}'"
        st.widths(ws, 30, 13, n + 2)
        st.put(ws, "A1", f"Scenario: {s['name']}", "label", bold=True)
        params = [
            ("Probability", s["probability"], "pct"),
            ("Revenue growth, year 1", s["revenue_growth_start"], "pct"),
            (f"Revenue growth, year {n}", s["revenue_growth_end"], "pct"),
            (f"FCF margin, year {n}", s["fcf_margin_end"], "pct"),
            ("Exit multiple (EV / FCF)", s["exit_multiple"], "x"),
            ("Annual share dilution (SBC)", s["annual_dilution"], "pct"),
        ]
        for i, (label, val, fmt) in enumerate(params, start=3):
            st.put(ws, f"A{i}", label, "label")
            st.put(ws, f"B{i}", val, "input", fmt)
        st.header_row(ws, 10, ["Year"] + [f"Y{t}" for t in range(0, n + 1)])
        st.put(ws, "A11", "t", "label")
        labels = {12: "Revenue growth", 13: "Revenue", 14: "FCF margin", 15: "Free cash flow",
                  16: "Diluted shares", 17: "FCF per share", 18: "Exit equity value",
                  19: "Exit value per share", 20: "Investor cash flow (per share)"}
        for r, label in labels.items():
            st.put(ws, f"A{r}", label, "label", bold=(r == 20))
        for t in range(0, n + 1):
            c = st.col(t + 2)
            st.put(ws, f"{c}11", t, "static", "int")
            if t == 0:
                st.put(ws, f"{c}13", f"={ref['base_revenue']}", fmt="money")
                st.put(ws, f"{c}14", f"={ref['base_fcf_margin']}", fmt="pct")
                st.put(ws, f"{c}15", f"={c}13*{c}14", fmt="money")
                st.put(ws, f"{c}16", f"={ref['shares_out']}", fmt="num")
                st.put(ws, f"{c}20", f"=-{ref['price']}", fmt="money2")
                continue
            p = st.col(t + 1)
            if n == 1:
                st.put(ws, f"{c}12", "=$B$5", fmt="pct")
            else:
                st.put(ws, f"{c}12", f"=$B$4+($B$5-$B$4)*({c}11-1)/{n - 1}", fmt="pct")
            st.put(ws, f"{c}13", f"={p}13*(1+{c}12)", fmt="money")
            st.put(ws, f"{c}14", f"=$B$14+($B$6-$B$14)*{c}11/{n}", fmt="pct")
            st.put(ws, f"{c}15", f"={c}13*{c}14", fmt="money")
            st.put(ws, f"{c}16", f"=$B$16*(1+$B$8)^{c}11", fmt="num")
            st.put(ws, f"{c}17", f"=({c}15-{ref['annual_after_tax_interest']})/{c}16", fmt="money2")
            if t == n:
                st.put(ws, f"{c}18", f"={c}15*$B$7-{ref['net_debt']}", fmt="money")
                st.put(ws, f"{c}19", f"={c}18/{c}16", fmt="money2")
                st.put(ws, f"{c}20", f"={c}17+{c}19", fmt="money2", bold=True)
            else:
                st.put(ws, f"{c}20", f"={c}17", fmt="money2", bold=True)
        st.put(ws, "A22", "IRR (expected annual return)", "label", bold=True)
        st.put(ws, "B22", f"=IRR({first}20:{last}20)", fmt="pct", bold=True)
        st.put(ws, "A23", "MOIC", "label")
        st.put(ws, "B23", f'=SUMIF({first}20:{last}20,">0")/-SUMIF({first}20:{last}20,"<0")', fmt="x")
        st.put(ws, "A24", "Intrinsic value per share (at hurdle)", "label", bold=True)
        st.put(ws, "B24", f"=NPV({ref['hurdle_rate']},{st.col(3)}20:{last}20)", fmt="money2", bold=True)
        st.put(ws, "A25", "Upside / (downside) vs price", "label")
        st.put(ws, "B25", f"=B24/{ref['price']}-1", fmt="pct")
        sheets.append((s, q))

    # ---- Summary
    st.widths(summ, 36, 14, max(n + 2, 7))
    st.put(summ, "A1", f"{d['company']} ({d.get('ticker', '')}) - long-term owner view", "label", bold=True)
    summ["A1"].font = st.TITLE
    st.header_row(summ, 3, ["Scenario", "Probability", "Value / share", "IRR", "MOIC", "Upside"])
    r0 = 4
    for i, (s, q) in enumerate(sheets):
        r = r0 + i
        st.put(summ, f"A{r}", s["name"], "label")
        st.put(summ, f"B{r}", f"={q}!B3", fmt="pct")
        st.put(summ, f"C{r}", f"={q}!B24", fmt="money2")
        st.put(summ, f"D{r}", f"={q}!B22", fmt="pct")
        st.put(summ, f"E{r}", f"={q}!B23", fmt="x")
        st.put(summ, f"F{r}", f"={q}!B25", fmt="pct")
    rl = r0 + len(sheets) - 1
    wr = rl + 2
    st.put(summ, f"A{wr}", "Probability-weighted cash flow / share", "label", bold=True)
    for t in range(0, n + 1):
        c = st.col(t + 2)
        terms = "+".join(f"{q}!B3*{q}!{c}20" for _, q in sheets)
        st.put(summ, f"{c}{wr}", f"={terms}", fmt="money2")
    lines = [
        ("Share price", f"={ref['price']}", "money2"),
        ("Probability-weighted value / share", f"=SUMPRODUCT(B{r0}:B{rl},C{r0}:C{rl})", "money2"),
        ("Upside / (downside) to value", None, "pct"),
        ("Expected IRR (weighted cash flows)", f"=IRR(B{wr}:{st.col(n + 2)}{wr})", "pct"),
        ("Hurdle rate", f"={ref['hurdle_rate']}", "pct"),
        ("Buy-below price (value less margin of safety)", None, "money2"),
        ("12-month target price", None, "money2"),
        ("Reverse DCF: 10-yr FCF growth implied by price",
         result["reverse_dcf_growth"] if result["reverse_dcf_growth"] is not None
         else "n/m (base FCF <= 0: use revenue and target margin)", "pct"),
        ("Mechanical screen", None, None),
    ]
    base = wr + 2
    at = {label: f"B{base + i}" for i, (label, _, _) in enumerate(lines)}
    for i, (label, formula, fmt) in enumerate(lines):
        r = base + i
        st.put(summ, f"A{r}", label, "label", bold=label.startswith(("Expected", "Mechanical", "Probability")))
        if label.startswith("Upside"):
            formula = f"={at['Probability-weighted value / share']}/{at['Share price']}-1"
        elif label.startswith("Buy-below"):
            formula = f"={at['Probability-weighted value / share']}*(1-{ref['margin_of_safety']})"
        elif label.startswith("12-month"):
            formula = f"={at['Probability-weighted value / share']}*(1+{ref['hurdle_rate']})-C{wr}"
        elif label.startswith("Mechanical"):
            irr_c, h, p = at["Expected IRR (weighted cash flows)"], at["Hurdle rate"], at["Share price"]
            bb, v = at["Buy-below price (value less margin of safety)"], at["Probability-weighted value / share"]
            formula = f'=IF(AND({irr_c}>={h},{p}<={bb}),"Buy",IF(OR({irr_c}>={h}-0.03,{p}<={v}),"Watch","Pass"))'
        kind = "static" if label.startswith("Reverse") else "formula"
        st.put(summ, f"B{r}", formula, kind, fmt)
    note = base + len(lines) + 1
    st.put(summ, f"A{note}", "The screen is mechanical. The memo's verdict weighs it against business quality and risks.", "label")
    st.legend(summ, note + 1)

    # ---- Historicals
    hist = d.get("historicals")
    if hist and hist.get("years"):
        ws = wb.create_sheet("Historicals", 1)
        years = hist["years"]
        st.widths(ws, 30, 13, len(years) + 2)
        st.put(ws, "A1", "Reported history (source: see memo)", "label", bold=True)
        st.header_row(ws, 3, ["Metric"] + [str(y) for y in years] + ["CAGR"])
        r = 4
        rows_at = {}
        for key, vals in hist.items():
            numeric = isinstance(vals, list) and all(v is None or isinstance(v, (int, float)) for v in vals)
            if key == "years" or not numeric or len(vals) != len(years):
                continue  # edgar.py extras (periods, sources, notes) are not metric rows
            st.put(ws, f"A{r}", key.replace("_", " "), "label")
            for i, v in enumerate(vals):
                st.put(ws, f"{st.col(i + 2)}{r}", v, "input", "money")
            if len(vals) > 1:
                a, b = st.col(2), st.col(len(vals) + 1)
                st.put(ws, f"{st.col(len(years) + 2)}{r}",
                       f'=IFERROR(({b}{r}/{a}{r})^(1/{len(vals) - 1})-1,"n/a")', fmt="pct")
            rows_at[key] = r
            r += 1
        if "revenue" in rows_at:
            rr = rows_at["revenue"]
            st.put(ws, f"A{r}", "revenue growth", "label")
            for i in range(1, len(years)):
                c, p = st.col(i + 2), st.col(i + 1)
                st.put(ws, f"{c}{r}", f'=IFERROR({c}{rr}/{p}{rr}-1,"")', fmt="pct")
            r += 1
            for key in ("gross_profit", "operating_income", "net_income", "fcf"):
                if key in rows_at:
                    st.put(ws, f"A{r}", f"{key.replace('_', ' ')} margin", "label")
                    for i in range(len(years)):
                        c = st.col(i + 2)
                        st.put(ws, f"{c}{r}", f'=IFERROR({c}{rows_at[key]}/{c}{rr},"")', fmt="pct")
                    r += 1

    # ---- Sensitivity (static)
    ws = wb.create_sheet("Sensitivity")
    st.widths(ws, 26, 13, 7)
    st.put(ws, "A1", "Expected IRR: entry price (rows) vs exit multiple change (columns)", "label", bold=True)
    st.put(ws, "A2", "Computed by the script (green). Rebuild the workbook to refresh after changing inputs.", "label")
    st.header_row(ws, 4, ["Entry price"] + [f"{m:+.0%} multiple" for m in MULT_STEPS])
    for i, (dp, row) in enumerate(zip(PRICE_STEPS, result["sensitivity"])):
        r = 5 + i
        st.put(ws, f"A{r}", round(d["price"] * (1 + dp), 2), "static", "money2")
        for j, v in enumerate(row):
            st.put(ws, f"{st.col(j + 2)}{r}", v if v is not None else "n/a", "static", "pct")

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


# ---------------------------------------------------------------- CLI


def run(d: dict, out: Path | None) -> dict:
    result = analyze(d)
    result["reverse_dcf_growth"] = reverse_dcf(d)
    result["sensitivity"] = sensitivity(d)
    warnings = []
    if result["reverse_dcf_growth"] is None:
        warnings.append("reverse DCF not meaningful (base FCF <= 0 or no solution): use revenue and target-margin expectations")
    for s in result["scenarios"]:
        if s["irr_multiple_roots_possible"]:
            warnings.append(f"{s['name']}: cash flows change sign more than once, so IRR may not be unique; rely on value and MOIC")
        if s["irr"] is None:
            warnings.append(f"{s['name']}: no IRR (investor never recovers the price)")
    result["warnings"] = warnings
    if out is not None:
        result["workbook"] = str(build_workbook(d, result, out))
    return result


def _round(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, list):
        return [_round(v) for v in x]
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    return x


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("assumptions", help="JSON assumptions file (see references/model-spec.md)")
    p.add_argument("--out", help="write the .xlsx here (omit for numbers only)")
    a = p.parse_args(argv)
    try:
        d = load(a.assumptions)
    except (ValueError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    result = run(d, Path(a.out) if a.out else None)
    brief = {k: v for k, v in result.items() if k != "scenarios"}
    brief["scenarios"] = [
        {k: s[k] for k in ("name", "probability", "intrinsic_value_per_share", "irr", "moic", "upside")}
        for s in result["scenarios"]
    ]
    json.dump(_round(brief), sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
