#!/usr/bin/env python3
"""Build a personal-investment deal model (.xlsx) from a JSON assumptions
file and print the key outputs as JSON.

    python scripts/deal_model.py deal.json --out out/deal-model.xlsx

deal_type:
  franchise    new unit or resale; royalty/ad-fund as variable costs, ramp via revenue list
  business     existing small business; SDE and EBITDA after a paid manager
  real_estate  rental / multifamily / commercial; NOI, cap rates, DSCR
  stake        minority stake, syndication or fund LP; probability-weighted exits

Outputs: levered IRR, MOIC, cash payback, cash-on-cash, DSCR, break-even
(revenue or occupancy), the maximum purchase price that still clears the
hurdle, a mechanical screen (Pursue / Negotiate / Pass) and a sensitivity
grid. Everything is pre-tax unless `tax_rate` is set; exit taxes
(capital gains, depreciation recapture) are never modelled. See
references/model-spec.md for every field.

The workbook is formula-driven (blue inputs, black formulas). Green cells
(max price, sensitivity) are computed by the script; rebuild to refresh.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fincalc as fc  # noqa: E402

TYPES = ("franchise", "business", "real_estate", "stake")

# Asset-specific default bars (all overridable in the JSON "hurdles" block).
DEFAULT_HURDLES = {
    "franchise": {"irr": 0.20, "max_payback_years": 4.0, "min_dscr": 1.5},
    "business": {"irr": 0.20, "max_payback_years": 4.0, "min_dscr": 1.5},
    "real_estate": {"irr": 0.12, "min_cash_on_cash": 0.08, "min_dscr": 1.25},
    # Loss probability is reported, not screened by default: most early-stage
    # stakes lose money by design. Set hurdles.max_loss_probability to screen it.
    "stake": {"irr": 0.25},
}


# ---------------------------------------------------------------- normalise


def load(path) -> dict:
    return normalize(json.loads(Path(path).read_text(encoding="utf-8")))


def _per_year(v, n: int, name: str) -> list[float]:
    if isinstance(v, (int, float)):
        return [float(v)] * n
    if isinstance(v, list) and len(v) >= n:
        return [float(x) for x in v[:n]]
    raise ValueError(f"{name} must be a number or a list of at least {n} values")


def normalize(data: dict) -> dict:
    d = copy.deepcopy(data)
    t = d.get("deal_type")
    if t not in TYPES:
        raise ValueError(f"deal_type must be one of {', '.join(TYPES)}")
    d.setdefault("name", t.replace("_", " ").title())
    d.setdefault("currency", "USD")
    d["hurdles"] = {**DEFAULT_HURDLES[t], **d.get("hurdles", {})}
    if t == "stake":
        return _normalize_stake(d)
    n = int(d.get("hold_years", 7))
    if n < 1:
        raise ValueError("hold_years must be >= 1")
    d["hold_years"] = n
    uses = d.get("uses") or {}
    if "purchase_price" not in uses:
        raise ValueError("uses.purchase_price is required (use 0 for a new franchise unit and list its costs)")
    d["uses"] = {k: float(v) for k, v in uses.items()}
    loans = []
    for i, ln in enumerate(d.get("loans", [])):
        ln = dict(ln)
        ln.setdefault("name", f"Loan {i + 1}")
        if "amount" not in ln and "ltv" not in ln:
            raise ValueError(f"{ln['name']}: give amount or ltv (fraction of purchase price)")
        ln.setdefault("interest_only_years", 0)
        for k in ("rate", "amort_years"):
            if k not in ln:
                raise ValueError(f"{ln['name']}: missing {k}")
        if not 0 <= float(ln["rate"]) < 1:
            raise ValueError(f"{ln['name']}: rate must be between 0 and 1 (0.07 = 7%)")
        if int(ln["amort_years"]) < 1 or int(ln["interest_only_years"]) < 0:
            raise ValueError(f"{ln['name']}: amort_years must be >= 1 and interest_only_years >= 0")
        if "ltv" in ln and not 0 < float(ln["ltv"]) <= 1:
            raise ValueError(f"{ln['name']}: ltv must be in (0, 1]")
        if "amount" in ln and float(ln["amount"]) < 0:
            raise ValueError(f"{ln['name']}: amount must be >= 0")
        loans.append(ln)
    d["loans"] = loans
    debt = sum(float(ln.get("amount", 0)) + float(ln.get("ltv", 0)) * d["uses"]["purchase_price"] for ln in loans)
    if debt > sum(d["uses"].values()):
        raise ValueError("loans exceed total uses: equity would be negative")
    d.setdefault("tax_rate", 0.0)
    d.setdefault("depreciation_per_year", 0.0)
    d.setdefault("selling_costs_pct", 0.06 if t == "real_estate" else 0.05)
    ops = d.get("operations") or {}
    years = n + 1 if t == "real_estate" else n
    if t == "real_estate":
        for k in ("gross_rent_year1",):
            if k not in ops:
                raise ValueError(f"operations.{k} is required")
        ops.setdefault("other_income_year1", 0.0)
        ops["rent_growth"] = _per_year(ops.get("rent_growth", 0.03), years, "rent_growth")
        ops.setdefault("vacancy_pct", 0.05)
        ops.setdefault("management_pct", 0.08)
        ops["opex"] = {k: float(v) for k, v in (ops.get("opex") or {}).items()}
        ops.setdefault("opex_growth", 0.03)
        ops.setdefault("capex_reserve", 0.0)
        if "exit_cap_rate" not in d:
            raise ValueError("exit_cap_rate is required for real_estate")
    else:
        if "revenue" in ops:
            rev = _per_year(ops["revenue"], n, "revenue")
            ops["revenue_year1"] = rev[0]
            ops["revenue_growth"] = [0.0] + [rev[i] / rev[i - 1] - 1 for i in range(1, n)]
        elif "revenue_year1" in ops:
            g = _per_year(ops.get("revenue_growth", 0.0), n, "revenue_growth")
            ops["revenue_growth"] = [0.0] + g[1:]
        else:
            raise ValueError("operations needs revenue (list) or revenue_year1")
        ops["variable_costs_pct"] = {k: float(v) for k, v in (ops.get("variable_costs_pct") or {}).items()}
        ops["fixed_costs"] = {k: float(v) for k, v in (ops.get("fixed_costs") or {}).items()}
        ops.setdefault("fixed_cost_growth", 0.03)
        ops.setdefault("capex_pct_revenue", 0.0)
        ops.setdefault("manager_salary", 0.0)
        d.setdefault("exit_basis", "ebitda")
        if "exit_multiple" not in d:
            raise ValueError("exit_multiple is required (0 = no sale, e.g. a franchise term that just ends)")
    d["operations"] = ops
    return d


def _normalize_stake(d: dict) -> dict:
    for k in ("check", "entry_post_money", "scenarios"):
        if k not in d:
            raise ValueError(f"{k} is required for a stake")
    d.setdefault("dilution_to_exit", 0.0)
    d.setdefault("annual_distribution_pct", 0.0)
    d["fees"] = {"mgmt_fee_pct": 0.0, "carry_pct": 0.0, "pref_pct": 0.0, **d.get("fees", {})}
    total = sum(s["probability"] for s in d["scenarios"])
    if abs(total - 1) > 1e-6:
        raise ValueError(f"scenario probabilities sum to {total:.4f}, not 1")
    for s in d["scenarios"]:
        s["years"] = int(s["years"])
        if s["years"] < 1:
            raise ValueError("scenario years must be >= 1")
    return d


# ---------------------------------------------------------------- loans


def loan_amount(ln: dict, price: float) -> float:
    return float(ln["amount"]) if "amount" in ln else float(ln["ltv"]) * price


def loan_schedule(ln: dict, amount: float, years: int) -> tuple[list[float], list[float], list[float]]:
    """(debt service, interest, ending balance) for years 1..years."""
    io, rate, amort = int(ln["interest_only_years"]), float(ln["rate"]), int(ln["amort_years"])
    ds, interest, bal = [], [], []
    prev = amount
    for t in range(1, years + 1):
        if t <= io:
            pay, end = amount * rate, amount
        elif t - io > amort:  # fully repaid in an earlier year
            pay, end = 0.0, 0.0
        else:
            pay = fc.annual_debt_service(rate, amort, amount)
            end = fc.loan_balance(rate, amort, amount, t - io)
        ds.append(pay)
        bal.append(end)
        interest.append(pay - (prev - end))
        prev = end
    return ds, interest, bal


# ---------------------------------------------------------------- engines


def analyze(d: dict, price_scale: float = 1.0, revenue_scale: float = 1.0, cap_shift: float = 0.0) -> dict:
    if d["deal_type"] == "stake":
        return analyze_stake(d, price_scale)
    n = d["hold_years"]
    ops = d["operations"]
    price0 = d["uses"]["purchase_price"]
    if price0 > 0:
        price = price0 * price_scale
        total_uses = sum(d["uses"].values()) - price0 + price
    else:  # new unit / development: the price you pay is the all-in cost
        price = 0.0
        total_uses = sum(d["uses"].values()) * price_scale
    amounts = [loan_amount(ln, price) for ln in d["loans"]]
    equity = total_uses - sum(amounts)
    years = n + 1 if d["deal_type"] == "real_estate" else n
    scheds = [loan_schedule(ln, a, years) for ln, a in zip(d["loans"], amounts)]
    ds = [sum(s[0][t] for s in scheds) for t in range(years)]
    interest = [sum(s[1][t] for s in scheds) for t in range(years)]
    bal_exit = sum(s[2][n - 1] for s in scheds)

    rows: dict[str, list[float]] = {}
    if d["deal_type"] == "real_estate":
        gpr, other, opex = [], [], []
        g0 = ops["gross_rent_year1"] * revenue_scale
        o0 = ops["other_income_year1"] * revenue_scale
        x0 = sum(ops["opex"].values())
        for t in range(years):
            if t == 0:
                gpr.append(g0)
                other.append(o0)
                opex.append(x0)
            else:
                gr = ops["rent_growth"][t]
                gpr.append(gpr[-1] * (1 + gr))
                other.append(other[-1] * (1 + gr))
                opex.append(opex[-1] * (1 + ops["opex_growth"]))
        vac = [g * ops["vacancy_pct"] for g in gpr]
        egi = [g - v + o for g, v, o in zip(gpr, vac, other)]
        mgmt = [e * ops["management_pct"] for e in egi]
        noi = [e - x - m for e, x, m in zip(egi, opex, mgmt)]
        capex = [ops["capex_reserve"]] * years
        operating = noi
        rows.update(gross_rent=gpr, vacancy=vac, other_income=other, egi=egi, opex=opex,
                    management=mgmt, noi=noi, capex=capex)
        cap = d["exit_cap_rate"] + cap_shift
        exit_value = noi[n] / cap
    else:
        rev = []
        for t in range(n):
            rev.append(ops["revenue_year1"] * revenue_scale if t == 0 else rev[-1] * (1 + ops["revenue_growth"][t]))
        var_pct = sum(ops["variable_costs_pct"].values())
        fixed0 = sum(ops["fixed_costs"].values())
        variable = [r * var_pct for r in rev]
        fixed = [fixed0 * (1 + ops["fixed_cost_growth"]) ** t for t in range(n)]
        ebitda = [r - v - f for r, v, f in zip(rev, variable, fixed)]
        sde = [e + ops["manager_salary"] for e in ebitda]
        capex = [r * ops["capex_pct_revenue"] for r in rev]
        operating = ebitda
        rows.update(revenue=rev, variable_costs=variable, fixed_costs=fixed, ebitda=ebitda, sde=sde, capex=capex)
        basis = sde if d["exit_basis"] == "sde" else ebitda
        exit_value = basis[n - 1] * d["exit_multiple"]
    tax = [max(0.0, operating[t] - interest[t] - d["depreciation_per_year"]) * d["tax_rate"] for t in range(n)]
    cf = [operating[t] - rows["capex"][t] - ds[t] - tax[t] for t in range(n)]
    net_exit = exit_value * (1 - d["selling_costs_pct"]) - bal_exit if exit_value > 0 else -bal_exit
    flows = [-equity] + cf[:-1] + [cf[-1] + net_exit]
    dscr = [operating[t] / ds[t] if ds[t] else None for t in range(n)]
    dscr_vals = [x for x in dscr if x is not None]
    out = {
        "deal_type": d["deal_type"],
        "purchase_price": price,
        "total_uses": total_uses,
        "loans": [{"name": ln["name"], "amount": a} for ln, a in zip(d["loans"], amounts)],
        "equity": equity,
        "rows": {**rows, "debt_service": ds[:n], "interest": interest[:n], "tax": tax, "cash_flow_to_equity": cf},
        "exit_value": exit_value,
        "loan_balance_at_exit": bal_exit,
        "net_exit_proceeds": net_exit,
        "cashflows": flows,
        "irr": fc.irr(flows),
        "moic": fc.moic(flows),
        "cash_payback_years": fc.payback_years([-equity] + cf),
        "cash_on_cash_year1": cf[0] / equity if equity > 0 else None,
        "cash_on_cash_avg": (sum(cf) / n) / equity if equity > 0 else None,
        "min_dscr": min(dscr_vals) if dscr_vals else None,
        "dscr_year1": dscr[0],
    }
    if d["deal_type"] == "real_estate":
        m = ops["management_pct"]
        gpr1, other1, opex1 = rows["gross_rent"][0], rows["other_income"][0], rows["opex"][0]
        out["going_in_cap_rate"] = rows["noi"][0] / price if price else None
        out["break_even_occupancy"] = (
            (opex1 + ds[0] + ops["capex_reserve"] - other1 * (1 - m)) / (gpr1 * (1 - m)) if gpr1 > 0 else None)
        out["price_per_noi"] = price / rows["noi"][0] if rows["noi"][0] else None
    else:
        var_pct = sum(ops["variable_costs_pct"].values()) + ops["capex_pct_revenue"]
        fixed1 = rows["fixed_costs"][0]
        out["break_even_revenue"] = (fixed1 + ds[0]) / (1 - var_pct) if var_pct < 1 else None
        rev1 = rows["revenue"][0]
        out["margin_of_safety_revenue"] = (
            1 - out["break_even_revenue"] / rev1 if out["break_even_revenue"] is not None and rev1 > 0 else None)
        out["price_to_ebitda"] = price / rows["ebitda"][0] if rows["ebitda"][0] > 0 and price else None
        out["price_to_sde"] = price / rows["sde"][0] if rows["sde"][0] > 0 and price else None
        out["total_investment_to_ebitda"] = total_uses / rows["ebitda"][0] if rows["ebitda"][0] > 0 else None
    out["screen"], out["screen_reasons"] = screen(d, out)
    return out


def analyze_stake(d: dict, price_scale: float = 1.0) -> dict:
    check = d["check"]
    post = d["entry_post_money"] * price_scale
    own_exit = check / post * (1 - d["dilution_to_exit"])
    fees = d["fees"]
    horizon = max(s["years"] for s in d["scenarios"])
    scen = []
    for s in d["scenarios"]:
        y = s["years"]
        gross = own_exit * s["exit_value"]
        fee_total = fees["mgmt_fee_pct"] * check * y
        dist_total = check * d["annual_distribution_pct"] * y
        # Simplified waterfall: profit and the pref test include distributions
        # (annualised gross multiple, not a dated IRR); fees netted at exit.
        profit = gross + dist_total - check - fee_total
        total_back = gross + dist_total
        gross_irr = (total_back / check) ** (1 / y) - 1 if total_back > 0 else -1.0
        carry = fees["carry_pct"] * profit if profit > 0 and gross_irr > fees["pref_pct"] else 0.0
        net = max(0.0, gross - fee_total - carry)
        dist = check * d["annual_distribution_pct"]
        flows = [-check] + [dist if t < y else (dist + net if t == y else 0.0) for t in range(1, horizon + 1)]
        scen.append({"name": s["name"], "probability": s["probability"], "years": y, "exit_value": s["exit_value"],
                     "gross_proceeds": gross, "fees": fee_total, "carry": carry, "net_proceeds": net,
                     "cashflows": flows, "irr": fc.irr(flows), "moic": fc.moic(flows)})
    probs = [s["probability"] for s in scen]
    wflows = [sum(s["cashflows"][t] * p for s, p in zip(scen, probs)) for t in range(horizon + 1)]
    out = {
        "deal_type": "stake",
        "check": check,
        "entry_post_money": post,
        "ownership_at_entry": check / post,
        "ownership_at_exit": own_exit,
        "scenarios": scen,
        "weighted_cashflows": wflows,
        "irr": fc.irr(wflows),
        "moic": fc.moic(wflows),
        "loss_probability": sum(s["probability"] for s in scen if (s["moic"] or 0) < 1),
        "cashflows": wflows,
    }
    out["screen"], out["screen_reasons"] = screen(d, out)
    return out


def screen(d: dict, r: dict) -> tuple[str, list[str]]:
    """Mechanical screen against the hurdles. The memo's verdict is a judgement on top."""
    h = d["hurdles"]
    fails, near = [], []
    irr = r.get("irr")
    if irr is None or irr < h["irr"]:
        (near if irr is not None and irr >= h["irr"] - 0.05 else fails).append(
            f"IRR {_pct(irr)} vs hurdle {_pct(h['irr'])}")
    if "max_payback_years" in h:
        pb = r.get("cash_payback_years")
        if pb is None or pb > h["max_payback_years"]:
            (near if pb is not None and pb <= h["max_payback_years"] + 1.5 else fails).append(
                f"cash payback {'never within hold' if pb is None else f'{pb:.1f} yrs'} vs max {h['max_payback_years']:g}")
    if "min_cash_on_cash" in h:
        coc = r.get("cash_on_cash_year1")
        if coc is None or coc < h["min_cash_on_cash"]:
            (near if coc is not None and coc >= h["min_cash_on_cash"] - 0.03 else fails).append(
                f"year-1 cash-on-cash {_pct(coc)} vs min {_pct(h['min_cash_on_cash'])}")
    if "min_dscr" in h and r.get("min_dscr") is not None and r["min_dscr"] < h["min_dscr"]:
        (near if r["min_dscr"] >= 1.0 else fails).append(f"min DSCR {r['min_dscr']:.2f} vs {h['min_dscr']:.2f}")
    if "max_loss_probability" in h and r.get("loss_probability", 0) > h["max_loss_probability"]:
        fails.append(f"loss probability {_pct(r['loss_probability'])} vs max {_pct(h['max_loss_probability'])}")
    if fails:
        return "Pass", fails + near
    if near:
        return "Negotiate", near
    return "Pursue", []


def _pct(x):
    return "n/a" if x is None else f"{x:.1%}"


def max_price_for_hurdle(d: dict, all_hurdles: bool = False) -> float | None:
    """Largest purchase price (or post-money for a stake) whose IRR still
    meets the hurdle, holding every other assumption fixed. With
    all_hurdles=True the price must also pass every other screen test
    (DSCR, cash-on-cash, payback): the price at which the screen says Pursue.
    Returns None when no price in a realistic range qualifies."""
    hurdle = d["hurdles"]["irr"]
    if d["deal_type"] == "stake":
        base = d["entry_post_money"]
    else:
        base = d["uses"]["purchase_price"] or sum(d["uses"].values())
    if not base:
        return None

    def ok(scale: float) -> bool:
        r = analyze(d, price_scale=scale)
        if r.get("equity", 1) <= 0:
            return False
        if all_hurdles:
            return r["screen"] == "Pursue"
        return r.get("irr") is not None and r["irr"] >= hurdle

    # Bracket outward from today's price. Searching up from ~0 fails when
    # fixed-amount loans exceed a tiny price (negative equity, no IRR).
    if ok(1.0):
        lo, hi = 1.0, 1.5
        while ok(hi):
            lo, hi = hi, hi * 1.5
            if hi > 50:
                return None  # clears the hurdle at any price: assumptions are suspect
    else:
        lo, hi = 0.9, 1.0
        while not ok(lo):
            hi, lo = lo, lo * 0.85
            if lo < 0.05:
                return None  # no realistic price clears the hurdle
    for _ in range(60):
        mid = (lo + hi) / 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return base * lo


def warnings(d: dict, r: dict) -> list[str]:
    out = []
    if fc.sign_changes(r["cashflows"]) > 1:
        out.append("equity cash flows change sign more than once: IRR may not be unique; weigh MOIC and NPV")
    if r.get("irr") is None:
        out.append("no IRR: the investment never returns its cost within the hold")
    for ln in d.get("loans", []):
        term = ln.get("term_years")
        if term is not None and term < d.get("hold_years", 0):
            out.append(f"{ln['name']}: matures in year {term}, before the {d['hold_years']}-year hold ends; "
                       "the balance must be refinanced (rate and proceeds risk); the model assumes it rolls on the same terms")
        if ln.get("interest_only_years", 0) >= d.get("hold_years", 1):
            out.append(f"{ln['name']}: interest-only for the whole hold; check DSCR once amortisation starts")
    if d["deal_type"] != "stake" and d["tax_rate"] == 0:
        out.append("pre-tax view: income and exit taxes (capital gains, depreciation recapture) not modelled")
    if d["deal_type"] == "stake" and (d["fees"]["carry_pct"] or d["fees"]["mgmt_fee_pct"]):
        out.append("simplified waterfall: no dated pref accrual, catch-up or tiers; check against the PPM")
    return out


PRICE_STEPS = (-0.2, -0.1, 0.0, 0.1, 0.2)
REV_STEPS = (-0.2, -0.1, 0.0, 0.05, 0.1)
CAP_STEPS = (-0.005, 0.0, 0.005, 0.01, 0.015)


def sensitivity(d: dict) -> dict:
    if d["deal_type"] == "stake":
        return {"rows": "entry post-money change", "cols": None,
                "row_steps": list(PRICE_STEPS),
                "grid": [[analyze(d, price_scale=1 + p)["irr"]] for p in PRICE_STEPS]}
    if d["deal_type"] == "real_estate":
        return {"rows": "purchase price change", "cols": "exit cap rate shift",
                "row_steps": list(PRICE_STEPS), "col_steps": list(CAP_STEPS),
                "grid": [[analyze(d, 1 + p, cap_shift=c)["irr"] for c in CAP_STEPS] for p in PRICE_STEPS]}
    return {"rows": "purchase price change", "cols": "revenue change (all years)",
            "row_steps": list(PRICE_STEPS), "col_steps": list(REV_STEPS),
            "grid": [[analyze(d, 1 + p, 1 + r)["irr"] for r in REV_STEPS] for p in PRICE_STEPS]}


# ---------------------------------------------------------------- workbook


def build_workbook(d: dict, r: dict, out: Path) -> Path:
    from openpyxl import Workbook

    wb = Workbook()
    if d["deal_type"] == "stake":
        _wb_stake(wb, d, r)
    else:
        _wb_operating(wb, d, r)
    _wb_sensitivity(wb, d, r)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def _wb_operating(wb, d: dict, r: dict) -> None:
    import xlsx_style as st

    t = d["deal_type"]
    re_ = t == "real_estate"
    n = d["hold_years"]
    years = n + 1 if re_ else n
    ops = d["operations"]
    summ = wb.active
    summ.title = "Summary"
    inp = wb.create_sheet("Inputs")
    proj = wb.create_sheet("Projection")
    st.widths(inp, 40, 16, 3)
    st.put(inp, "A1", f"{d['name']} - inputs ({d['currency']})", "label", bold=True)
    row = 3
    ref: dict[str, str] = {}

    def inp_row(key, label, value, fmt):
        nonlocal row
        st.put(inp, f"A{row}", label, "label")
        st.put(inp, f"B{row}", value, "input", fmt)
        ref[key] = f"Inputs!$B${row}"
        row += 1

    def section(title):
        nonlocal row
        row += 1
        st.put(inp, f"A{row}", title, "label", bold=True)
        row += 1

    section("Uses of cash")
    first_use = row
    for k, v in d["uses"].items():
        inp_row(f"use:{k}", k.replace("_", " ").capitalize(), v, "money")
    st.put(inp, f"A{row}", "Total uses", "label", bold=True)
    st.put(inp, f"B{row}", f"=SUM(B{first_use}:B{row - 1})", fmt="money", bold=True)
    ref["total_uses"] = f"Inputs!$B${row}"
    row += 1
    price = ref["use:purchase_price"]

    section("Financing")
    loan_refs = []
    for ln in d["loans"]:
        nm = ln["name"]
        if "amount" in ln:
            inp_row(f"{nm}:amount", f"{nm}: amount", ln["amount"], "money")
            amt = ref[f"{nm}:amount"]
        else:
            inp_row(f"{nm}:ltv", f"{nm}: loan-to-price", ln["ltv"], "pct")
            st.put(inp, f"A{row}", f"{nm}: amount", "label")
            st.put(inp, f"B{row}", f"={ref[f'{nm}:ltv']}*{price}", fmt="money")
            amt = f"Inputs!$B${row}"
            row += 1
        inp_row(f"{nm}:rate", f"{nm}: interest rate", ln["rate"], "pct")
        inp_row(f"{nm}:amort", f"{nm}: amortization (years)", ln["amort_years"], "int")
        inp_row(f"{nm}:io", f"{nm}: interest-only years", ln["interest_only_years"], "int")
        loan_refs.append((nm, amt, ref[f"{nm}:rate"], ref[f"{nm}:amort"], ref[f"{nm}:io"]))
    st.put(inp, f"A{row}", "Equity (your cash in)", "label", bold=True)
    loan_sum = "+".join(a for _, a, *_ in loan_refs) or "0"
    st.put(inp, f"B{row}", f"={ref['total_uses']}-({loan_sum})", fmt="money", bold=True)
    ref["equity"] = f"Inputs!$B${row}"
    row += 1

    section("Operations (year 1)")
    if re_:
        inp_row("gpr", "Gross potential rent", ops["gross_rent_year1"], "money")
        inp_row("other", "Other income", ops["other_income_year1"], "money")
        inp_row("vacancy", "Vacancy and credit loss (% of rent)", ops["vacancy_pct"], "pct")
        inp_row("mgmt", "Property management (% of EGI)", ops["management_pct"], "pct")
        first = row
        for k, v in ops["opex"].items():
            inp_row(f"opex:{k}", f"Opex: {k.replace('_', ' ')}", v, "money")
        st.put(inp, f"A{row}", "Total operating expenses", "label", bold=True)
        st.put(inp, f"B{row}", f"=SUM(B{first}:B{row - 1})" if row > first else 0, fmt="money", bold=True)
        ref["opex"] = f"Inputs!$B${row}"
        row += 1
        inp_row("opex_growth", "Opex growth per year", ops["opex_growth"], "pct")
        inp_row("capex", "Capex reserve per year", ops["capex_reserve"], "money")
    else:
        inp_row("rev1", "Revenue, year 1", ops["revenue_year1"], "money")
        first = row
        for k, v in ops["variable_costs_pct"].items():
            inp_row(f"var:{k}", f"Variable: {k.replace('_', ' ')} (% of revenue)", v, "pct")
        st.put(inp, f"A{row}", "Total variable costs (% of revenue)", "label", bold=True)
        st.put(inp, f"B{row}", f"=SUM(B{first}:B{row - 1})" if row > first else 0, fmt="pct", bold=True)
        ref["var"] = f"Inputs!$B${row}"
        row += 1
        first = row
        for k, v in ops["fixed_costs"].items():
            inp_row(f"fix:{k}", f"Fixed: {k.replace('_', ' ')}", v, "money")
        st.put(inp, f"A{row}", "Total fixed costs, year 1", "label", bold=True)
        st.put(inp, f"B{row}", f"=SUM(B{first}:B{row - 1})" if row > first else 0, fmt="money", bold=True)
        ref["fixed"] = f"Inputs!$B${row}"
        row += 1
        inp_row("fixed_growth", "Fixed cost growth per year", ops["fixed_cost_growth"], "pct")
        inp_row("capex_pct", "Capex (% of revenue)", ops["capex_pct_revenue"], "pct")
        inp_row("mgr", "Manager salary inside fixed costs (added back for SDE)", ops["manager_salary"], "money")

    section("Tax and exit")
    inp_row("tax", "Tax rate on operating profit (0 = pre-tax)", d["tax_rate"], "pct")
    inp_row("dep", "Depreciation per year (tax only)", d["depreciation_per_year"], "money")
    if re_:
        inp_row("exit_cap", "Exit cap rate (on forward NOI)", d["exit_cap_rate"], "pct")
    else:
        inp_row("exit_mult", f"Exit multiple (x {d['exit_basis'].upper()})", d["exit_multiple"], "x")
    inp_row("sell", "Selling costs (% of exit value)", d["selling_costs_pct"], "pct")
    st.put(inp, f"A{row}", f"Hold period (years) - structural, rebuild to change", "label")
    st.put(inp, f"B{row}", n, "static", "int")
    row += 1
    section("Hurdles")
    h = d["hurdles"]
    inp_row("h_irr", "Hurdle IRR", h["irr"], "pct")
    if "max_payback_years" in h:
        inp_row("h_pb", "Max cash payback (years)", h["max_payback_years"], "num")
    if "min_cash_on_cash" in h:
        inp_row("h_coc", "Min year-1 cash-on-cash", h["min_cash_on_cash"], "pct")
    if "min_dscr" in h:
        inp_row("h_dscr", "Min DSCR", h["min_dscr"], "num")
    st.legend(inp, row + 1)

    # ---- Projection
    st.widths(proj, 34, 13, years + 2)
    st.put(proj, "A1", f"{d['name']} - annual projection", "label", bold=True)
    st.header_row(proj, 3, ["Year"] + [f"Y{t}" for t in range(0, years + 1)])
    st.put(proj, "A4", "t", "label")
    for tt in range(0, years + 1):
        st.put(proj, f"{st.col(tt + 2)}4", tt, "static", "int")
    R: dict[str, int] = {}
    nxt = [5]

    def line(key, label, bold=False):
        R[key] = nxt[0]
        st.put(proj, f"A{nxt[0]}", label, "label", bold=bold)
        nxt[0] += 1

    if re_:
        line("growth", "Rent growth (input)")
        for k, lab in (("gpr", "Gross potential rent"), ("vac", "Less vacancy"), ("other", "Other income"),
                       ("egi", "Effective gross income"), ("opex", "Operating expenses"),
                       ("mgmt", "Management fee"), ("op", "Net operating income (NOI)"), ("capex", "Capex reserve")):
            line(k, lab, bold=k in ("egi", "op"))
    else:
        line("growth", "Revenue growth (input)")
        for k, lab in (("rev", "Revenue"), ("var", "Variable costs"), ("fixed", "Fixed costs"),
                       ("op", "EBITDA (after paid manager)"), ("sde", "SDE (EBITDA + manager salary)"),
                       ("capex", "Capex")):
            line(k, lab, bold=k == "op")
    loan_rows = []
    for nm, *_ in loan_refs:
        line(f"ds:{nm}", f"{nm}: debt service")
        line(f"bal:{nm}", f"{nm}: ending balance")
        line(f"int:{nm}", f"{nm}: interest")
        loan_rows.append(nm)
    line("ds", "Total debt service", bold=True)
    line("int", "Total interest")
    line("tax", "Income tax")
    line("cf", "Cash flow to equity", bold=True)
    line("dscr", "DSCR (operating / debt service)")
    nxt[0] += 1
    line("exitv", "Exit value")
    line("exitnet", "Net exit proceeds (after costs and loan payoff)")
    line("flows", "Equity cash flows (for IRR)", bold=True)
    line("cum", "Cumulative cash (excl. exit)")

    last_op = st.col(n + 2)
    for tt in range(0, years + 1):
        c = st.col(tt + 2)
        p = st.col(tt + 1)
        if tt == 0:
            for nm, amt, *_ in loan_refs:
                st.put(proj, f"{c}{R[f'bal:{nm}']}", f"={amt}", fmt="money")
            st.put(proj, f"{c}{R['flows']}", f"=-{ref['equity']}", fmt="money", bold=True)
            st.put(proj, f"{c}{R['cum']}", f"=-{ref['equity']}", fmt="money")
            continue
        growth = (ops["rent_growth"] if re_ else ops["revenue_growth"])[tt - 1]
        if tt == 1:
            st.put(proj, f"{c}{R['growth']}", "n/a", "label")
        else:
            st.put(proj, f"{c}{R['growth']}", growth, "input", "pct")
        if re_:
            if tt == 1:
                st.put(proj, f"{c}{R['gpr']}", f"={ref['gpr']}", fmt="money")
                st.put(proj, f"{c}{R['other']}", f"={ref['other']}", fmt="money")
                st.put(proj, f"{c}{R['opex']}", f"={ref['opex']}", fmt="money")
            else:
                st.put(proj, f"{c}{R['gpr']}", f"={p}{R['gpr']}*(1+{c}{R['growth']})", fmt="money")
                st.put(proj, f"{c}{R['other']}", f"={p}{R['other']}*(1+{c}{R['growth']})", fmt="money")
                st.put(proj, f"{c}{R['opex']}", f"={p}{R['opex']}*(1+{ref['opex_growth']})", fmt="money")
            st.put(proj, f"{c}{R['vac']}", f"={c}{R['gpr']}*{ref['vacancy']}", fmt="money")
            st.put(proj, f"{c}{R['egi']}", f"={c}{R['gpr']}-{c}{R['vac']}+{c}{R['other']}", fmt="money")
            st.put(proj, f"{c}{R['mgmt']}", f"={c}{R['egi']}*{ref['mgmt']}", fmt="money")
            st.put(proj, f"{c}{R['op']}", f"={c}{R['egi']}-{c}{R['opex']}-{c}{R['mgmt']}", fmt="money", bold=True)
            st.put(proj, f"{c}{R['capex']}", f"={ref['capex']}", fmt="money")
        else:
            if tt == 1:
                st.put(proj, f"{c}{R['rev']}", f"={ref['rev1']}", fmt="money")
            else:
                st.put(proj, f"{c}{R['rev']}", f"={p}{R['rev']}*(1+{c}{R['growth']})", fmt="money")
            st.put(proj, f"{c}{R['var']}", f"={c}{R['rev']}*{ref['var']}", fmt="money")
            st.put(proj, f"{c}{R['fixed']}", f"={ref['fixed']}*(1+{ref['fixed_growth']})^({c}4-1)", fmt="money")
            st.put(proj, f"{c}{R['op']}", f"={c}{R['rev']}-{c}{R['var']}-{c}{R['fixed']}", fmt="money", bold=True)
            st.put(proj, f"{c}{R['sde']}", f"={c}{R['op']}+{ref['mgr']}", fmt="money")
            st.put(proj, f"{c}{R['capex']}", f"={c}{R['rev']}*{ref['capex_pct']}", fmt="money")
        for nm, amt, rate, amort, io in loan_refs:
            pay = f"-PMT({rate}/12,{amort}*12,{amt})*12"
            st.put(proj, f"{c}{R[f'ds:{nm}']}",
                   f"=IF({c}$4<={io},{amt}*{rate},IF({c}$4-{io}>{amort},0,{pay}))", fmt="money")
            bal = f"-FV({rate}/12,({c}$4-{io})*12,PMT({rate}/12,{amort}*12,{amt}),{amt})"
            st.put(proj, f"{c}{R[f'bal:{nm}']}",
                   f"=IF({c}$4<={io},{amt},IF({c}$4-{io}>={amort},0,{bal}))", fmt="money")
            st.put(proj, f"{c}{R[f'int:{nm}']}",
                   f"={c}{R[f'ds:{nm}']}-({p}{R[f'bal:{nm}']}-{c}{R[f'bal:{nm}']})", fmt="money")
        ds_terms = "+".join(f"{c}{R[f'ds:{nm}']}" for nm in loan_rows) or "0"
        int_terms = "+".join(f"{c}{R[f'int:{nm}']}" for nm in loan_rows) or "0"
        st.put(proj, f"{c}{R['ds']}", f"={ds_terms}", fmt="money", bold=True)
        st.put(proj, f"{c}{R['int']}", f"={int_terms}", fmt="money")
        if tt > n:
            continue  # forward year: used only for the exit NOI
        st.put(proj, f"{c}{R['tax']}",
               f"=MAX(0,{c}{R['op']}-{c}{R['int']}-{ref['dep']})*{ref['tax']}", fmt="money")
        st.put(proj, f"{c}{R['cf']}",
               f"={c}{R['op']}-{c}{R['capex']}-{c}{R['ds']}-{c}{R['tax']}", fmt="money", bold=True)
        st.put(proj, f"{c}{R['dscr']}", f'=IF({c}{R["ds"]}>0,{c}{R["op"]}/{c}{R["ds"]},"n/a")', fmt="num")
        st.put(proj, f"{c}{R['cum']}", f"={p}{R['cum']}+{c}{R['cf']}", fmt="money")
        if tt == n:
            if re_:
                fwd = st.col(n + 3)
                st.put(proj, f"{c}{R['exitv']}", f"={fwd}{R['op']}/{ref['exit_cap']}", fmt="money")
            else:
                basis = "sde" if d["exit_basis"] == "sde" else "op"
                st.put(proj, f"{c}{R['exitv']}", f"={c}{R[basis]}*{ref['exit_mult']}", fmt="money")
            bal_terms = "+".join(f"{c}{R[f'bal:{nm}']}" for nm in loan_rows) or "0"
            st.put(proj, f"{c}{R['exitnet']}",
                   f"={c}{R['exitv']}*(1-{ref['sell']})*({c}{R['exitv']}>0)-({bal_terms})", fmt="money")
            st.put(proj, f"{c}{R['flows']}", f"={c}{R['cf']}+{c}{R['exitnet']}", fmt="money", bold=True)
        else:
            st.put(proj, f"{c}{R['flows']}", f"={c}{R['cf']}", fmt="money", bold=True)
    if re_:
        st.put(proj, f"{st.col(n + 3)}3", f"Y{n + 1} (exit NOI)", "label", bold=True)

    # ---- Summary
    P = "Projection!"
    fl = f"{P}B{R['flows']}:{last_op}{R['flows']}"
    st.widths(summ, 46, 16, 3)
    summ["A1"].value = f"{d['name']} - {t.replace('_', ' ')} deal summary"
    summ["A1"].font = st.TITLE
    lines = [
        ("Purchase price", f"={price}", "money"),
        ("Total uses (all-in cost)", f"={ref['total_uses']}", "money"),
        ("Debt", f"={ref['total_uses']}-{ref['equity']}", "money"),
        ("Equity (your cash in)", f"={ref['equity']}", "money"),
        ("Levered IRR", f"=IRR({fl})", "pct"),
        ("MOIC", f"=SUMIF({fl},\">0\")/-SUMIF({fl},\"<0\")", "x"),
        ("Cash payback (years, excl. exit)", None, "years"),
        ("Year-1 cash-on-cash", f"={P}C{R['cf']}/{ref['equity']}", "pct"),
        ("Average cash-on-cash", f"=AVERAGE({P}C{R['cf']}:{last_op}{R['cf']})/{ref['equity']}", "pct"),
        ("Year-1 DSCR", f"={P}C{R['dscr']}", "num"),
        ("Minimum DSCR", f"=MIN({P}C{R['dscr']}:{last_op}{R['dscr']})", "num"),
    ]
    if re_:
        lines += [
            ("Going-in cap rate (Y1 NOI / price)", f"={P}C{R['op']}/{price}", "pct"),
            ("Break-even occupancy (Y1)",
             f"=({ref['opex']}+{P}C{R['ds']}+{ref['capex']}-{ref['other']}*(1-{ref['mgmt']}))/({ref['gpr']}*(1-{ref['mgmt']}))",
             "pct"),
        ]
    else:
        lines += [
            ("Price / Y1 EBITDA", f"=IF(AND({price}>0,{P}C{R['op']}>0),{price}/{P}C{R['op']},\"n/a\")", "x"),
            ("Price / Y1 SDE", f"=IF(AND({price}>0,{P}C{R['sde']}>0),{price}/{P}C{R['sde']},\"n/a\")", "x"),
            ("All-in cost / Y1 EBITDA", f"=IF({P}C{R['op']}>0,{ref['total_uses']}/{P}C{R['op']},\"n/a\")", "x"),
            ("Break-even revenue (Y1)", f"=({ref['fixed']}+{P}C{R['ds']})/(1-{ref['var']}-{ref['capex_pct']})", "money"),
            ("Revenue cushion above break-even", None, "pct"),
        ]
    lines += [
        ("Max purchase price for hurdle IRR" if d["uses"]["purchase_price"] else "Max all-in investment for hurdle IRR",
         r.get("max_price_for_hurdle"), "money"),
        ("Max price clearing every hurdle (IRR, DSCR, payback, cash-on-cash)", r.get("max_price_all_hurdles"), "money"),
        ("Mechanical screen", r["screen"], None),
        ("Why", "; ".join(r["screen_reasons"]) or "clears every hurdle", None),
        ("Warnings", "; ".join(r.get("warnings", [])) or "none", None),
    ]
    at = {}
    for i, (label, formula, fmt) in enumerate(lines, start=3):
        at[label] = f"B{i}"
        st.put(summ, f"A{i}", label, "label", bold=label in ("Levered IRR", "Equity (your cash in)", "Mechanical screen"))
        if label.startswith("Cash payback"):
            cum = f"{P}C{R['cum']}:{last_op}{R['cum']}"
            # first year cumulative turns >= 0, interpolated; "never" if it does not within the hold
            formula = (f'=IFERROR(MATCH(TRUE,INDEX({cum}>=0,0),0)-1'
                       f'+(-INDEX({P}B{R["cum"]}:{last_op}{R["cum"]},MATCH(TRUE,INDEX({cum}>=0,0),0)))'
                       f'/INDEX({P}C{R["cf"]}:{last_op}{R["cf"]},MATCH(TRUE,INDEX({cum}>=0,0),0)),"never")')
        if label.startswith("Revenue cushion"):
            formula = f"=1-{at['Break-even revenue (Y1)']}/{P}C{R['rev']}"
        kind = "static" if label.startswith(("Max ", "Mechanical", "Why", "Warnings")) else "formula"
        st.put(summ, f"B{i}", formula, kind, fmt)
    end = 3 + len(lines) + 1
    st.put(summ, f"A{end}", "Pre-tax unless a tax rate is set. Exit taxes are not modelled. Not tax or legal advice.", "label")
    st.legend(summ, end + 1)


def _wb_stake(wb, d: dict, r: dict) -> None:
    import xlsx_style as st

    summ = wb.active
    summ.title = "Summary"
    inp = wb.create_sheet("Inputs")
    st.widths(inp, 40, 16, 3)
    st.put(inp, "A1", f"{d['name']} - inputs ({d['currency']})", "label", bold=True)
    items = [("check", "Your check", d["check"], "money"),
             ("post", "Entry post-money valuation", d["entry_post_money"], "money"),
             ("dil", "Dilution to exit (total)", d["dilution_to_exit"], "pct"),
             ("dist", "Annual distributions (% of check)", d["annual_distribution_pct"], "pct"),
             ("fee", "Management fee (% of check per year)", d["fees"]["mgmt_fee_pct"], "pct"),
             ("carry", "Carry (% of profit)", d["fees"]["carry_pct"], "pct"),
             ("pref", "Preferred return (carry hurdle)", d["fees"]["pref_pct"], "pct"),
             ("h_irr", "Hurdle IRR", d["hurdles"]["irr"], "pct")]
    ref = {}
    for i, (k, label, v, fmt) in enumerate(items, start=3):
        st.put(inp, f"A{i}", label, "label")
        st.put(inp, f"B{i}", v, "input", fmt)
        ref[k] = f"Inputs!$B${i}"
    st.put(inp, "A12", "Ownership at entry", "label")
    st.put(inp, "B12", f"={ref['check']}/{ref['post']}", fmt="pct")
    st.put(inp, "A13", "Ownership at exit", "label")
    st.put(inp, "B13", f"=B12*(1-{ref['dil']})", fmt="pct")
    st.legend(inp, 15)

    horizon = max(s["years"] for s in d["scenarios"])
    ws = wb.create_sheet("Scenarios")
    st.widths(ws, 24, 13, horizon + 12)
    hdr = ["Scenario", "Probability", "Exit value", "Years", "Gross proceeds", "Fees", "Carry", "Net proceeds",
           "IRR", "MOIC"] + [f"Y{t}" for t in range(0, horizon + 1)]
    st.header_row(ws, 3, hdr)
    y0 = 11  # column K = Y0
    for i, s in enumerate(d["scenarios"]):
        rr = 4 + i
        st.put(ws, f"A{rr}", s["name"], "label")
        st.put(ws, f"B{rr}", s["probability"], "input", "pct")
        st.put(ws, f"C{rr}", s["exit_value"], "input", "money")
        st.put(ws, f"D{rr}", s["years"], "input", "int")
        st.put(ws, f"E{rr}", f"=Inputs!$B$13*C{rr}", fmt="money")
        st.put(ws, f"F{rr}", f"={ref['fee']}*{ref['check']}*D{rr}", fmt="money")
        back = f"(E{rr}+{ref['check']}*{ref['dist']}*D{rr})"
        profit = f"({back}-{ref['check']}-F{rr})"
        gross_irr = f"IF({back}>0,({back}/{ref['check']})^(1/D{rr})-1,-1)"
        st.put(ws, f"G{rr}", f"=IF(AND({profit}>0,{gross_irr}>{ref['pref']}),{ref['carry']}*{profit},0)", fmt="money")
        st.put(ws, f"H{rr}", f"=MAX(0,E{rr}-F{rr}-G{rr})", fmt="money")
        a, b = st.col(y0), st.col(y0 + horizon)
        st.put(ws, f"I{rr}", f"=IRR({a}{rr}:{b}{rr},0.1)", fmt="pct")
        st.put(ws, f"J{rr}", f"=SUMIF({a}{rr}:{b}{rr},\">0\")/{ref['check']}", fmt="x")
        for tt in range(0, horizon + 1):
            c = st.col(y0 + tt)
            if tt == 0:
                st.put(ws, f"{c}{rr}", f"=-{ref['check']}", fmt="money")
            else:
                dist = f"{ref['check']}*{ref['dist']}"
                st.put(ws, f"{c}{rr}", f"=IF({tt}<$D{rr},{dist},IF({tt}=$D{rr},{dist}+$H{rr},0))", fmt="money")
    last = 4 + len(d["scenarios"]) - 1
    wr = last + 2
    st.put(ws, f"A{wr}", "Probability-weighted", "label", bold=True)
    for tt in range(0, horizon + 1):
        c = st.col(y0 + tt)
        st.put(ws, f"{c}{wr}", f"=SUMPRODUCT($B$4:$B${last},{c}4:{c}{last})", fmt="money", bold=True)

    st.widths(summ, 44, 16, 3)
    summ["A1"].value = f"{d['name']} - private stake summary"
    summ["A1"].font = st.TITLE
    a, b = st.col(y0), st.col(y0 + horizon)
    lines = [
        ("Check", f"={ref['check']}", "money"),
        ("Ownership at entry / exit", "=TEXT(Inputs!B12,\"0.00%\")&\" / \"&TEXT(Inputs!B13,\"0.00%\")", None),
        ("Expected IRR (weighted cash flows)", f"=IRR(Scenarios!{a}{wr}:{b}{wr},0.1)", "pct"),
        ("Expected MOIC", f"=SUMIF(Scenarios!{a}{wr}:{b}{wr},\">0\")/{ref['check']}", "x"),
        ("Probability of losing money", f"=SUMIF(Scenarios!J4:J{last},\"<1\",Scenarios!B4:B{last})", "pct"),
        ("Max entry valuation for hurdle IRR", r.get("max_price_for_hurdle"), "money"),
        ("Mechanical screen", r["screen"], None),
        ("Why", "; ".join(r["screen_reasons"]) or "clears every hurdle", None),
        ("Warnings", "; ".join(r.get("warnings", [])) or "none", None),
    ]
    for i, (label, formula, fmt) in enumerate(lines, start=3):
        st.put(summ, f"A{i}", label, "label", bold=label.startswith(("Expected IRR", "Mechanical")))
        kind = "static" if label.startswith(("Max entry", "Mechanical", "Why", "Warnings")) else "formula"
        st.put(summ, f"B{i}", formula, kind, fmt)
    end = 3 + len(lines) + 1
    st.put(summ, f"A{end}", "Simplified waterfall: fees and carry netted at exit. Liquidation preferences not modelled.", "label")
    st.legend(summ, end + 1)


def _wb_sensitivity(wb, d: dict, r: dict) -> None:
    import xlsx_style as st

    s = r["sensitivity"]
    ws = wb.create_sheet("Sensitivity")
    st.widths(ws, 28, 15, 7)
    st.put(ws, "A1", f"IRR sensitivity: {s['rows']} (rows)" + (f" vs {s['cols']} (columns)" if s["cols"] else ""),
           "label", bold=True)
    st.put(ws, "A2", "Computed by the script (green). Rebuild the workbook to refresh after changing inputs.", "label")
    if s["cols"]:
        fmt_col = (lambda c: f"{c * 10000:+.0f} bp") if d["deal_type"] == "real_estate" else (lambda c: f"{c:+.0%}")
        st.header_row(ws, 4, [s["rows"]] + [fmt_col(c) for c in s["col_steps"]])
    else:
        st.header_row(ws, 4, [s["rows"], "IRR"])
    for i, (step, row) in enumerate(zip(s["row_steps"], s["grid"])):
        rr = 5 + i
        st.put(ws, f"A{rr}", f"{step:+.0%}", "static")
        for j, v in enumerate(row):
            st.put(ws, f"{st.col(j + 2)}{rr}", v if v is not None else "loss", "static", "pct")


# ---------------------------------------------------------------- CLI


def run(d: dict, out: Path | None) -> dict:
    r = analyze(d)
    r["max_price_for_hurdle"] = max_price_for_hurdle(d)
    r["max_price_all_hurdles"] = max_price_for_hurdle(d, all_hurdles=True)
    r["warnings"] = warnings(d, r)
    r["sensitivity"] = sensitivity(d)
    r["hurdles"] = d["hurdles"]
    if out is not None:
        r["workbook"] = str(build_workbook(d, r, out))
    return r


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
    p.add_argument("deal", help="JSON deal file (see references/model-spec.md)")
    p.add_argument("--out", help="write the .xlsx here (omit for numbers only)")
    p.add_argument("--full", action="store_true", help="include the annual rows in the JSON output")
    a = p.parse_args(argv)
    try:
        d = load(a.deal)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    r = run(d, Path(a.out) if a.out else None)
    if not a.full:
        r.pop("rows", None)
        for s in r.get("scenarios", []):
            s.pop("cashflows", None)
    json.dump(_round(r), sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
