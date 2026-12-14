#!/usr/bin/env python3
"""Score vertical-software opportunities and model the deep dives.

    python scripts/opportunity_model.py scout.json --out out/scout-model.xlsx

Two layers:
  scorecard   every candidate niche scored 1-5 on eight criteria, weighted,
              with knockouts on pain, willingness to pay and reachability
  deep dive   for the shortlisted few: bottom-up market sizing (TAM/SAM),
              a yearly customer and cash plan, unit economics (LTV/CAC,
              CAC payback), peak funding need and break-even year

The screen gives each candidate Build / Validate / Pass. Build needs a deep
dive that clears every bar AND real demand evidence (interviews and
commitments); otherwise the best a candidate gets is Validate. See
references/model-spec.md for every field.

The workbook is formula-driven (blue inputs, black formulas). Green cells
(verdicts, sensitivity) are computed by the script; rebuild to refresh.
Everything is pre-tax and ignores working capital.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

CRITERIA = (
    "pain",
    "willingness_to_pay",
    "market_size",
    "incumbent_weakness",
    "reachability",
    "expansion",
    "why_now",
    "founder_fit",
)
LABELS = {
    "pain": "Pain (severity x frequency)",
    "willingness_to_pay": "Willingness to pay",
    "market_size": "Market size",
    "incumbent_weakness": "Incumbent weakness",
    "reachability": "Reachability (go-to-market)",
    "expansion": "Expansion (modules, payments)",
    "why_now": "Why now",
    "founder_fit": "Founder fit",
}
DEFAULT_WEIGHTS = {
    "pain": 0.20,
    "willingness_to_pay": 0.15,
    "market_size": 0.15,
    "incumbent_weakness": 0.15,
    "reachability": 0.15,
    "expansion": 0.10,
    "why_now": 0.05,
    "founder_fit": 0.05,
}
KNOCKOUTS = ("pain", "willingness_to_pay", "reachability")

# House defaults per ambition. Overridable in the JSON "bars" block.
DEFAULT_BARS = {
    "bootstrap": {"min_ltv_cac": 3.0, "max_cac_payback_months": 12.0, "min_sam": 20e6, "min_arr_final": 1e6},
    "venture": {"min_ltv_cac": 3.0, "max_cac_payback_months": 18.0, "min_sam": 250e6, "min_arr_final": 10e6},
}
DEFAULT_SCREEN = {"shortlist_score": 3.5, "knockout_max": 2, "min_interviews": 10, "min_commitments": 3}

SENS_VOLUME = (0.5, 0.75, 1.0, 1.25)
SENS_CAC = (0.75, 1.0, 1.25, 1.5)


# ---------------------------------------------------------------- input


def load(path) -> dict:
    return normalize(json.loads(Path(path).read_text(encoding="utf-8")))


def _num(v, name: str, lo: float | None = None, hi: float | None = None, lo_open: bool = False) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{name} must be a number")
    v = float(v)
    if lo is not None and (v <= lo if lo_open else v < lo):
        raise ValueError(f"{name} must be {'>' if lo_open else '>='} {lo}")
    if hi is not None and v > hi:
        raise ValueError(f"{name} must be <= {hi}")
    return v


def _per_year(v, n: int, name: str, growth: float = 0.0) -> list[float]:
    if isinstance(v, list):
        if len(v) != n:
            raise ValueError(f"{name} needs {n} values (one per year), got {len(v)}")
        return [_num(x, name, 0) for x in v]
    base = _num(v, name, 0)
    return [base * (1 + growth) ** t for t in range(n)]


def normalize(data: dict) -> dict:
    d = copy.deepcopy(data)
    founder = d.setdefault("founder", {})
    mode = founder.setdefault("mode", "bootstrap")
    if mode not in DEFAULT_BARS:
        raise ValueError(f"founder.mode must be one of {sorted(DEFAULT_BARS)}")
    cap = founder.get("capital_available")
    founder["capital_available"] = None if cap is None else _num(cap, "founder.capital_available", 0)

    weights = dict(DEFAULT_WEIGHTS)
    for k, v in (d.get("weights") or {}).items():
        if k not in CRITERIA:
            raise ValueError(f"unknown weight {k!r}; criteria are {', '.join(CRITERIA)}")
        weights[k] = _num(v, f"weights.{k}", 0)
    if sum(weights.values()) <= 0:
        raise ValueError("weights must sum to more than 0")
    d["weights"] = weights

    bars = dict(DEFAULT_BARS[mode])
    for k, v in (d.get("bars") or {}).items():
        if k not in bars:
            raise ValueError(f"unknown bar {k!r}; bars are {', '.join(bars)}")
        bars[k] = _num(v, f"bars.{k}", 0)
    d["bars"] = bars

    sc = dict(DEFAULT_SCREEN)
    for k, v in (d.get("screen") or {}).items():
        if k not in sc:
            raise ValueError(f"unknown screen setting {k!r}")
        sc[k] = _num(v, f"screen.{k}", 0)
    d["screen"] = sc

    cands = d.get("candidates")
    if not isinstance(cands, list) or not cands:
        raise ValueError("candidates must be a non-empty list")
    seen = set()
    for i, c in enumerate(cands):
        name = c.get("name")
        if not name or not isinstance(name, str):
            raise ValueError(f"candidates[{i}] needs a name")
        if name in seen:
            raise ValueError(f"duplicate candidate name {name!r}")
        seen.add(name)
        scores = c.get("scores") or {}
        missing = [k for k in CRITERIA if k not in scores]
        if missing:
            raise ValueError(f"{name}: missing scores for {', '.join(missing)}")
        extra = [k for k in scores if k not in CRITERIA]
        if extra:
            raise ValueError(f"{name}: unknown criteria {', '.join(extra)}")
        c["scores"] = {k: _num(scores[k], f"{name}.scores.{k}", 1, 5) for k in CRITERIA}
        c["evidence"] = {k: str(v) for k, v in (c.get("evidence") or {}).items()}
        val = c.get("validation") or {}
        c["validation"] = {
            "interviews": int(_num(val.get("interviews", 0), f"{name}.validation.interviews", 0)),
            "commitments": int(_num(val.get("commitments", 0), f"{name}.validation.commitments", 0)),
        }
        if c.get("deep_dive") is not None:
            c["deep_dive"] = _normalize_dd(c["deep_dive"], name)
    return d


def _normalize_dd(dd: dict, name: str) -> dict:
    dd = dict(dd)
    n = int(_num(dd.get("years", 5), f"{name}.years", 1, 15))
    dd["years"] = n
    segs = dd.get("segments")
    if not isinstance(segs, list) or not segs:
        raise ValueError(f"{name}: deep_dive.segments must be a non-empty list")
    out = []
    for j, s in enumerate(segs):
        lab = f"{name}.segments[{j}]"
        out.append({
            "name": str(s.get("name", f"Segment {j + 1}")),
            "businesses": _num(s.get("businesses"), f"{lab}.businesses", 0, lo_open=True),
            "addressable_pct": _num(s.get("addressable_pct", 1.0), f"{lab}.addressable_pct", 0, 1, lo_open=True),
            "arpa": _num(s.get("arpa"), f"{lab}.arpa", 0, lo_open=True),
            "fintech_arpa": _num(s.get("fintech_arpa", 0), f"{lab}.fintech_arpa", 0),
        })
    dd["segments"] = out

    p = dict(dd.get("plan") or {})
    lab = f"{name}.plan"
    for req in ("new_customers", "churn", "arpa", "cac", "fixed_costs"):
        if req not in p:
            raise ValueError(f"{lab}.{req} is required")
    p["new_customers"] = _per_year(p["new_customers"], n, f"{lab}.new_customers",
                                   _num(p.get("new_customer_growth", 0), f"{lab}.new_customer_growth", -1))
    p["fixed_costs"] = _per_year(p["fixed_costs"], n, f"{lab}.fixed_costs",
                                 _num(p.get("fixed_cost_growth", 0.10), f"{lab}.fixed_cost_growth", -1))
    p["churn"] = _num(p["churn"], f"{lab}.churn", 0, 1, lo_open=True)
    p["arpa"] = _num(p["arpa"], f"{lab}.arpa", 0, lo_open=True)
    p["arpa_growth"] = _num(p.get("arpa_growth", 0.03), f"{lab}.arpa_growth", -1)
    p["fintech_arpa"] = _num(p.get("fintech_arpa", 0), f"{lab}.fintech_arpa", 0)
    p["gross_margin"] = _num(p.get("gross_margin", 0.80), f"{lab}.gross_margin", 0, 1)
    p["fintech_margin"] = _num(p.get("fintech_margin", 0.50), f"{lab}.fintech_margin", 0, 1)
    p["cac"] = _num(p["cac"], f"{lab}.cac", 0, lo_open=True)
    p["starting_customers"] = _num(p.get("starting_customers", 0), f"{lab}.starting_customers", 0)
    p["build_cost"] = _num(p.get("build_cost", 0), f"{lab}.build_cost", 0)
    p["ltv_cap_years"] = _num(p.get("ltv_cap_years", 7), f"{lab}.ltv_cap_years", 0, lo_open=True)
    m = p.get("arr_multiple")
    p["arr_multiple"] = None if m is None else _num(m, f"{lab}.arr_multiple", 0)
    dd["plan"] = p
    return dd


# ---------------------------------------------------------------- engine


def weighted_score(d: dict, c: dict) -> float:
    w = d["weights"]
    return sum(w[k] * c["scores"][k] for k in CRITERIA) / sum(w.values())


def knockouts(d: dict, c: dict) -> list[str]:
    lim = d["screen"]["knockout_max"]
    return [k for k in KNOCKOUTS if c["scores"][k] <= lim]


def sizing(dd: dict) -> dict:
    tam = sam = sam_customers = 0.0
    segs = []
    for s in dd["segments"]:
        per = s["arpa"] + s["fintech_arpa"]
        t = s["businesses"] * per
        sa = s["businesses"] * s["addressable_pct"] * per
        segs.append({"name": s["name"], "tam": t, "sam": sa})
        tam += t
        sam += sa
        sam_customers += s["businesses"] * s["addressable_pct"]
    return {"tam": tam, "sam": sam, "sam_customers": sam_customers, "segments": segs}


def analyze_dd(dd: dict, volume_scale: float = 1.0, cac_scale: float = 1.0) -> dict:
    p = dd["plan"]
    n = dd["years"]
    cac = p["cac"] * cac_scale
    rows = []
    end = p["starting_customers"]
    cum = -p["build_cost"]
    cum_path = [cum]
    for t in range(1, n + 1):
        begin = end
        new = p["new_customers"][t - 1] * volume_scale
        churned = begin * p["churn"]
        end = begin + new - churned
        avg = (begin + end) / 2
        g = (1 + p["arpa_growth"]) ** (t - 1)
        arpa_t, fin_t = p["arpa"] * g, p["fintech_arpa"] * g
        sw_rev, fin_rev = avg * arpa_t, avg * fin_t
        gp = sw_rev * p["gross_margin"] + fin_rev * p["fintech_margin"]
        sm = new * cac
        fixed = p["fixed_costs"][t - 1]
        ebitda = gp - sm - fixed
        cum += ebitda
        cum_path.append(cum)
        rows.append({
            "year": t, "customers_begin": begin, "new": new, "churned": churned, "customers_end": end,
            "revenue": sw_rev + fin_rev, "software_revenue": sw_rev, "fintech_revenue": fin_rev,
            "gross_profit": gp, "sales_marketing": sm, "fixed_costs": fixed, "ebitda": ebitda,
            "cumulative_cash": cum, "arr_end": end * (arpa_t + fin_t),
        })
    gp_per_customer = p["arpa"] * p["gross_margin"] + p["fintech_arpa"] * p["fintech_margin"]
    lifetime = min(1 / p["churn"], p["ltv_cap_years"])
    ltv = gp_per_customer * lifetime
    size = sizing(dd)
    last = rows[-1]
    breakeven = next((r["year"] for r in rows if r["ebitda"] >= 0), None)
    return {
        **{k: size[k] for k in ("tam", "sam", "sam_customers")},
        "segments": size["segments"],
        "gross_profit_per_customer": gp_per_customer,
        "customer_lifetime_years": lifetime,
        "ltv": ltv,
        "ltv_cac": ltv / cac,
        "cac_payback_months": cac / (gp_per_customer / 12) if gp_per_customer > 0 else None,
        "peak_funding": max(0.0, -min(cum_path)),
        "breakeven_year": breakeven,
        "arr_final": last["arr_end"],
        "revenue_final": last["revenue"],
        "customers_final": last["customers_end"],
        "share_of_sam_customers": last["customers_end"] / size["sam_customers"],
        "implied_value": last["arr_end"] * p["arr_multiple"] if p["arr_multiple"] else None,
        "rows": rows,
    }


def bar_failures(d: dict, r: dict) -> list[str]:
    b = d["bars"]
    out = []
    if r["ltv_cac"] < b["min_ltv_cac"]:
        out.append(f"LTV/CAC {r['ltv_cac']:.1f}x below {b['min_ltv_cac']:.1f}x")
    if r["cac_payback_months"] is None or r["cac_payback_months"] > b["max_cac_payback_months"]:
        pb = "never" if r["cac_payback_months"] is None else f"{r['cac_payback_months']:.0f} months"
        out.append(f"CAC payback {pb} above {b['max_cac_payback_months']:.0f} months")
    if r["sam"] < b["min_sam"]:
        out.append(f"SAM ${r['sam'] / 1e6:.1f}M below ${b['min_sam'] / 1e6:.0f}M")
    if r["arr_final"] < b["min_arr_final"]:
        out.append(f"final-year ARR ${r['arr_final'] / 1e6:.2f}M below ${b['min_arr_final'] / 1e6:.1f}M")
    cap = d["founder"]["capital_available"]
    if cap is not None and r["peak_funding"] > cap:
        out.append(f"peak funding need ${r['peak_funding'] / 1e3:,.0f}k exceeds capital available ${cap / 1e3:,.0f}k")
    return out


def screen(d: dict, c: dict, score: float, dd_result: dict | None) -> tuple[str, list[str]]:
    sc = d["screen"]
    ko = knockouts(d, c)
    if ko:
        return "Pass", [f"knockout: {LABELS[k].lower()} scored {c['scores'][k]:g} (<= {sc['knockout_max']:g})" for k in ko]
    if score < sc["shortlist_score"]:
        return "Pass", [f"weighted score {score:.2f} below the shortlist bar {sc['shortlist_score']:.2f}"]
    if dd_result is None:
        return "Validate", ["shortlisted on the scorecard; no deep dive yet"]
    fails = bar_failures(d, dd_result)
    if len(fails) >= 2:
        return "Pass", fails
    if fails:
        return "Validate", fails + ["one bar fails: fix it (price, motion, funding) before building"]
    v = c["validation"]
    if v["interviews"] < sc["min_interviews"] or v["commitments"] < sc["min_commitments"]:
        return "Validate", [
            f"economics clear every bar, but demand is unproven: {v['interviews']} interviews "
            f"(need {sc['min_interviews']:g}) and {v['commitments']} commitments (need {sc['min_commitments']:g})"
        ]
    return "Build", ["clears the scorecard, every economic bar and the demand evidence bar"]


def sensitivity(dd: dict) -> dict:
    grid = [[analyze_dd(dd, vol, cac)["peak_funding"] for cac in SENS_CAC] for vol in SENS_VOLUME]
    return {"metric": "peak_funding", "rows": "new-customer volume", "cols": "CAC",
            "row_steps": list(SENS_VOLUME), "col_steps": list(SENS_CAC), "grid": grid}


def warnings(d: dict, c: dict, r: dict | None) -> list[str]:
    out = []
    for k in CRITERIA:
        if c["scores"][k] >= 4 and not c["evidence"].get(k):
            out.append(f"{c['name']}: {k} scored {c['scores'][k]:g} with no evidence recorded")
    if r is None:
        return out
    p = c["deep_dive"]["plan"]
    if p["churn"] < 0.10 and p["arpa"] < 10000:
        out.append(f"{c['name']}: annual churn {p['churn']:.0%} is optimistic for small-business customers")
    if p["gross_margin"] > 0.85:
        out.append(f"{c['name']}: software gross margin {p['gross_margin']:.0%} is above what most vertical SaaS reaches")
    if p["cac"] < 0.25 * p["arpa"]:
        out.append(f"{c['name']}: CAC below a quarter of annual ARPA is rare without a proven self-serve motion")
    if r["share_of_sam_customers"] > 0.10:
        out.append(f"{c['name']}: plan wins {r['share_of_sam_customers']:.0%} of addressable customers in "
                   f"{c['deep_dive']['years']} years; that is aggressive")
    out.append(f"{c['name']}: pre-tax, no working capital; fintech revenue is net of processing costs")
    return out


# ---------------------------------------------------------------- workbook


def _sheet_name(name: str, used: set) -> str:
    base = "DD " + re.sub(r"[\[\]:*?/\\']", "", name)
    base = base[:31].rstrip()
    s, i = base, 2
    while s in used:
        suffix = f" {i}"
        s = base[: 31 - len(suffix)].rstrip() + suffix
        i += 1
    used.add(s)
    return s


def build_workbook(d: dict, results: list[dict], out: Path) -> Path:
    from openpyxl import Workbook
    import xlsx_style as st

    out.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    sc_ws = wb.create_sheet("Scorecard")
    score_cells = _wb_scorecard(sc_ws, d)
    used = {"Summary", "Scorecard", "Sensitivity"}
    dd_cells = {}
    for res in results:
        if res["deep_dive"] is not None:
            ws = wb.create_sheet(_sheet_name(res["name"], used))
            dd_cells[res["name"]] = (ws.title, _wb_deep_dive(ws, d, res["candidate"]))
    _wb_summary(summary, d, results, score_cells, dd_cells)
    if dd_cells:
        _wb_sensitivity(wb.create_sheet("Sensitivity"), results)
    wb.save(out)
    return out


def _wb_scorecard(ws, d: dict) -> dict:
    import xlsx_style as st

    cands = d["candidates"]
    st.widths(ws, 32, 16, len(cands) + 1)
    st.put(ws, "A1", "Scorecard: each criterion scored 1 (poor) to 5 (excellent)", "label", bold=True)
    st.header_row(ws, 3, ["Criterion", "Weight"] + [c["name"] for c in cands])
    first, last = 4, 3 + len(CRITERIA)
    row_of = {}
    for i, k in enumerate(CRITERIA):
        r = first + i
        row_of[k] = r
        st.put(ws, f"A{r}", LABELS[k], "label")
        st.put(ws, f"B{r}", d["weights"][k], "input", "pct")
        for j, c in enumerate(cands):
            st.put(ws, f"{st.col(3 + j)}{r}", c["scores"][k], "input", "num")
    r_score, r_ko, r_short = last + 1, last + 2, last + 3
    r_kmax, r_smin = last + 5, last + 6
    st.put(ws, f"A{r_score}", "Weighted score", "label", bold=True)
    st.put(ws, f"A{r_ko}", "Knockout (pain, WTP or reach too low)", "label")
    st.put(ws, f"A{r_short}", "Shortlisted", "label")
    st.put(ws, f"A{r_kmax}", "Knockout if a gate criterion scores <=", "label")
    st.put(ws, f"B{r_kmax}", d["screen"]["knockout_max"], "input", "num")
    st.put(ws, f"A{r_smin}", "Shortlist if weighted score >=", "label")
    st.put(ws, f"B{r_smin}", d["screen"]["shortlist_score"], "input", "num")
    cells = {}
    for j, c in enumerate(cands):
        L = st.col(3 + j)
        st.put(ws, f"{L}{r_score}",
               f"=SUMPRODUCT($B${first}:$B${last},{L}{first}:{L}{last})/SUM($B${first}:$B${last})",
               "formula", "num", bold=True)
        gates = ",".join(f"{L}{row_of[k]}<=$B${r_kmax}" for k in KNOCKOUTS)
        st.put(ws, f"{L}{r_ko}", f'=IF(OR({gates}),"YES","no")', "formula")
        st.put(ws, f"{L}{r_short}", f'=IF(AND({L}{r_score}>=$B${r_smin},{L}{r_ko}="no"),"yes","no")', "formula")
        cells[c["name"]] = {"score": f"Scorecard!{L}{r_score}", "knockout": f"Scorecard!{L}{r_ko}"}
    ev = r_smin + 2
    st.put(ws, f"A{ev}", "Evidence behind each score", "label", bold=True)
    st.header_row(ws, ev + 1, ["Criterion", ""] + [c["name"] for c in cands])
    for i, k in enumerate(CRITERIA):
        r = ev + 2 + i
        st.put(ws, f"A{r}", LABELS[k], "label")
        for j, c in enumerate(cands):
            st.put(ws, f"{st.col(3 + j)}{r}", c["evidence"].get(k, ""), "label")
    return cells


def _wb_deep_dive(ws, d: dict, c: dict) -> dict:
    import xlsx_style as st

    dd = c["deep_dive"]
    p, n = dd["plan"], dd["years"]
    st.widths(ws, 34, 14, n + 7)
    st.put(ws, "A1", f"Deep dive: {c['name']}", "label", bold=True)
    st.legend(ws, 2)

    st.put(ws, "A4", "Plan inputs", "label", bold=True)
    inputs = [
        ("churn", "Customer churn (annual)", p["churn"], "pct"),
        ("arpa", "Software revenue per customer (annual, yr 1)", p["arpa"], "money"),
        ("arpa_growth", "Price growth per year", p["arpa_growth"], "pct"),
        ("fintech_arpa", "Payments/fintech net revenue per customer (yr 1)", p["fintech_arpa"], "money"),
        ("gross_margin", "Software gross margin", p["gross_margin"], "pct"),
        ("fintech_margin", "Fintech margin", p["fintech_margin"], "pct"),
        ("cac", "CAC per new customer", p["cac"], "money"),
        ("starting_customers", "Customers at launch", p["starting_customers"], "money"),
        ("build_cost", "Build cost before launch (year 0)", p["build_cost"], "money"),
        ("ltv_cap_years", "Customer lifetime cap (years)", p["ltv_cap_years"], "num"),
        ("arr_multiple", "ARR multiple for implied value (0 = off)", p["arr_multiple"] or 0, "x"),
    ]
    I = {}
    for i, (k, label, v, fmt) in enumerate(inputs):
        r = 5 + i
        st.put(ws, f"A{r}", label, "label")
        st.put(ws, f"B{r}", v, "input", fmt)
        I[k] = f"$B${r}"

    # Sizing
    r0 = 5 + len(inputs) + 1
    st.put(ws, f"A{r0}", "Market sizing (bottom-up)", "label", bold=True)
    st.header_row(ws, r0 + 1, ["Segment", "Businesses", "Addressable %", "Software ARPA", "Fintech ARPA",
                               "TAM", "SAM", "SAM customers"])
    s_first = r0 + 2
    for j, s in enumerate(dd["segments"]):
        r = s_first + j
        st.put(ws, f"A{r}", s["name"], "label")
        st.put(ws, f"B{r}", s["businesses"], "input", "money")
        st.put(ws, f"C{r}", s["addressable_pct"], "input", "pct")
        st.put(ws, f"D{r}", s["arpa"], "input", "money")
        st.put(ws, f"E{r}", s["fintech_arpa"], "input", "money")
        st.put(ws, f"F{r}", f"=B{r}*(D{r}+E{r})", "formula", "money")
        st.put(ws, f"G{r}", f"=B{r}*C{r}*(D{r}+E{r})", "formula", "money")
        st.put(ws, f"H{r}", f"=B{r}*C{r}", "formula", "money")
    s_last = s_first + len(dd["segments"]) - 1
    tot = s_last + 1
    st.put(ws, f"A{tot}", "Total", "label", bold=True)
    for L in "FGH":
        st.put(ws, f"{L}{tot}", f"=SUM({L}{s_first}:{L}{s_last})", "formula", "money", bold=True)
    TAM, SAM, SAMC = f"$F${tot}", f"$G${tot}", f"$H${tot}"

    # Plan
    h = tot + 2
    st.put(ws, f"A{h}", "Customer and cash plan", "label", bold=True)
    hdr = h + 1
    st.header_row(ws, hdr, ["Year"] + list(range(0, n + 1)))
    keys = ["new", "fixed", "begin", "churned", "end", "avg", "arpa_t", "fin_t", "sw_rev", "fin_rev",
            "revenue", "gp", "sm", "ebitda", "cum", "arr", "be"]
    labels = {
        "new": "New customers", "fixed": "Fixed costs (team, tools, G&A)", "begin": "Customers, start",
        "churned": "Churned", "end": "Customers, end", "avg": "Average customers",
        "arpa_t": "Software revenue per customer", "fin_t": "Fintech revenue per customer",
        "sw_rev": "Software revenue", "fin_rev": "Fintech revenue", "revenue": "Revenue",
        "gp": "Gross profit", "sm": "Sales & marketing (new x CAC)", "ebitda": "EBITDA (operating cash)",
        "cum": "Cumulative cash", "arr": "ARR at year end", "be": "helper: year if EBITDA >= 0",
    }
    R = {k: hdr + 1 + i for i, k in enumerate(keys)}
    for k in keys:
        st.put(ws, f"A{R[k]}", labels[k], "label", bold=k in ("revenue", "ebitda", "cum"))
    st.put(ws, f"B{R['cum']}", f"=-{I['build_cost']}", "formula", "money", bold=True)
    for t in range(1, n + 1):
        L, P = st.col(2 + t), st.col(1 + t)
        yr = f"{L}${hdr}"

        def f(k, formula, fmt="money", bold=False):
            st.put(ws, f"{L}{R[k]}", formula, "formula", fmt, bold)

        st.put(ws, f"{L}{R['new']}", p["new_customers"][t - 1], "input", "money")
        st.put(ws, f"{L}{R['fixed']}", p["fixed_costs"][t - 1], "input", "money")
        f("begin", f"={I['starting_customers']}" if t == 1 else f"={P}{R['end']}")
        f("churned", f"={L}{R['begin']}*{I['churn']}")
        f("end", f"={L}{R['begin']}+{L}{R['new']}-{L}{R['churned']}")
        f("avg", f"=({L}{R['begin']}+{L}{R['end']})/2")
        f("arpa_t", f"={I['arpa']}*(1+{I['arpa_growth']})^({yr}-1)")
        f("fin_t", f"={I['fintech_arpa']}*(1+{I['arpa_growth']})^({yr}-1)")
        f("sw_rev", f"={L}{R['avg']}*{L}{R['arpa_t']}")
        f("fin_rev", f"={L}{R['avg']}*{L}{R['fin_t']}")
        f("revenue", f"={L}{R['sw_rev']}+{L}{R['fin_rev']}", bold=True)
        f("gp", f"={L}{R['sw_rev']}*{I['gross_margin']}+{L}{R['fin_rev']}*{I['fintech_margin']}")
        f("sm", f"={L}{R['new']}*{I['cac']}")
        f("ebitda", f"={L}{R['gp']}-{L}{R['sm']}-{L}{R['fixed']}", bold=True)
        f("cum", f"={P}{R['cum']}+{L}{R['ebitda']}", bold=True)
        f("arr", f"={L}{R['end']}*({L}{R['arpa_t']}+{L}{R['fin_t']})")
        f("be", f"=IF({L}{R['ebitda']}>=0,{yr},999)", "int")
    LAST = st.col(2 + n)
    row_rng = lambda k, a="C": f"{a}{R[k]}:{LAST}{R[k]}"  # noqa: E731

    # Metrics
    m0 = R["be"] + 2
    st.put(ws, f"A{m0}", "Outputs", "label", bold=True)
    metrics = [
        ("tam", "TAM", f"={TAM}", "money"),
        ("sam", "SAM", f"={SAM}", "money"),
        ("gp_cust", "Gross profit per customer (yr 1)",
         f"={I['arpa']}*{I['gross_margin']}+{I['fintech_arpa']}*{I['fintech_margin']}", "money"),
        ("life", "Customer lifetime (years, capped)", f"=MIN(1/{I['churn']},{I['ltv_cap_years']})", "num"),
        ("ltv", "LTV (gross profit)", None, "money"),
        ("ltv_cac", "LTV / CAC", None, "x"),
        ("payback", "CAC payback (months)", None, "num"),
        ("peak", "Peak funding need", f"=MAX(0,-MIN({row_rng('cum', 'B')}))", "money"),
        ("be", "Break-even year (EBITDA >= 0)", None, "int"),
        ("arr", f"ARR, year {n}", f"={LAST}{R['arr']}", "money"),
        ("rev", f"Revenue, year {n}", f"={LAST}{R['revenue']}", "money"),
        ("cust", f"Customers, year {n}", f"={LAST}{R['end']}", "money"),
        ("share", "Share of addressable customers won", f"={LAST}{R['end']}/{SAMC}", "pct"),
        ("value", "Implied value (ARR x multiple)", None, "money"),
    ]
    M = {}
    for i, (k, *_rest) in enumerate(metrics):
        M[k] = f"B{m0 + 1 + i}"
    formulas = {
        "ltv": f"={M['gp_cust']}*{M['life']}",
        "ltv_cac": f"={M['ltv']}/{I['cac']}",
        "payback": f"=IF({M['gp_cust']}>0,{I['cac']}/({M['gp_cust']}/12),\"never\")",
        "be": f"=IF(MIN({row_rng('be')})=999,\"not in plan\",MIN({row_rng('be')}))",
        "value": f"=IF({I['arr_multiple']}>0,{M['arr']}*{I['arr_multiple']},\"n/a\")",
    }
    for i, (k, label, formula, fmt) in enumerate(metrics):
        r = m0 + 1 + i
        st.put(ws, f"A{r}", label, "label")
        st.put(ws, f"B{r}", formula or formulas[k], "formula", fmt, bold=k in ("ltv_cac", "peak", "arr"))
    return {k: f"'{ws.title}'!{v}" for k, v in M.items()} | {"rows": R, "hdr": hdr}


def _wb_summary(ws, d: dict, results: list[dict], score_cells: dict, dd_cells: dict) -> None:
    import xlsx_style as st

    st.widths(ws, 36, 15, 10)
    ws.column_dimensions["J"].width = 80
    st.put(ws, "A1", d.get("name") or "Opportunity scout", "label", bold=True)
    mode = d["founder"]["mode"]
    st.put(ws, "A2", f"Mode: {mode}. Verdicts and reasons are script values (green); rebuild after changing inputs.",
           "label")
    st.legend(ws, 3)
    st.header_row(ws, 5, ["Candidate", "Score", "Knockout", "Verdict", "SAM", "ARR final yr", "LTV/CAC",
                          "CAC payback (mo)", "Peak funding", "Why"])
    for i, res in enumerate(results):
        r = 6 + i
        st.put(ws, f"A{r}", res["name"], "label", bold=True)
        st.put(ws, f"B{r}", f"={score_cells[res['name']]['score']}", "formula", "num")
        st.put(ws, f"C{r}", f"={score_cells[res['name']]['knockout']}", "formula")
        st.put(ws, f"D{r}", res["verdict"], "static", bold=True)
        if res["name"] in dd_cells:
            m = dd_cells[res["name"]][1]
            for L, k, fmt in (("E", "sam", "money"), ("F", "arr", "money"), ("G", "ltv_cac", "x"),
                              ("H", "payback", "num"), ("I", "peak", "money")):
                st.put(ws, f"{L}{r}", f"={m[k]}", "formula", fmt)
        else:
            st.put(ws, f"E{r}", "no deep dive", "label")
        st.put(ws, f"J{r}", "; ".join(res["reasons"]), "static")
    b = d["bars"]
    r = 8 + len(results)
    st.put(ws, f"A{r}", "Bars (house defaults for this mode, overridable)", "label", bold=True)
    bars = [("Min LTV/CAC", b["min_ltv_cac"], "x"), ("Max CAC payback (months)", b["max_cac_payback_months"], "num"),
            ("Min SAM", b["min_sam"], "money"), ("Min ARR in final year", b["min_arr_final"], "money"),
            ("Capital available", d["founder"]["capital_available"] or "not set", "money")]
    for i, (label, v, fmt) in enumerate(bars):
        st.put(ws, f"A{r + 1 + i}", label, "label")
        st.put(ws, f"B{r + 1 + i}", v, "static", fmt)


def _wb_sensitivity(ws, results: list[dict]) -> None:
    import xlsx_style as st

    st.widths(ws, 30, 15, 6)
    st.put(ws, "A1", "Peak funding need: new-customer volume (rows) vs CAC (columns)", "label", bold=True)
    st.put(ws, "A2", "Computed by the script (green). Rebuild to refresh after changing inputs.", "label")
    r = 4
    for res in results:
        s = res.get("sensitivity")
        if not s:
            continue
        st.put(ws, f"A{r}", res["name"], "label", bold=True)
        st.header_row(ws, r + 1, ["Volume \\ CAC"] + [f"{c:.0%}" for c in s["col_steps"]])
        for i, (step, row) in enumerate(zip(s["row_steps"], s["grid"])):
            rr = r + 2 + i
            st.put(ws, f"A{rr}", f"{step:.0%} of plan", "static")
            for j, v in enumerate(row):
                st.put(ws, f"{st.col(j + 2)}{rr}", v, "static", "money")
        r += len(s["row_steps"]) + 4


# ---------------------------------------------------------------- CLI

ORDER = {"Build": 0, "Validate": 1, "Pass": 2}


def run(d: dict, out: Path | None) -> dict:
    results = []
    all_warnings = []
    for c in d["candidates"]:
        score = weighted_score(d, c)
        dd = analyze_dd(c["deep_dive"]) if c.get("deep_dive") else None
        verdict, reasons = screen(d, c, score, dd)
        res = {"name": c["name"], "score": score, "knockouts": knockouts(d, c), "verdict": verdict,
               "reasons": reasons, "validation": c["validation"], "deep_dive": dd, "candidate": c}
        if dd is not None:
            res["bar_failures"] = bar_failures(d, dd)
            res["sensitivity"] = sensitivity(c["deep_dive"])
        all_warnings += warnings(d, c, dd)
        results.append(res)
    results.sort(key=lambda x: (ORDER[x["verdict"]], -x["score"]))
    report = {"mode": d["founder"]["mode"], "bars": d["bars"], "screen": d["screen"], "weights": d["weights"],
              "ranking": results, "warnings": all_warnings}
    if out is not None:
        report["workbook"] = str(build_workbook(d, results, out))
    for res in results:
        res.pop("candidate")
    return report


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
    p.add_argument("scout", help="JSON file (see references/model-spec.md)")
    p.add_argument("--out", help="write the .xlsx here (omit for numbers only)")
    p.add_argument("--full", action="store_true", help="include the yearly plan rows in the JSON output")
    a = p.parse_args(argv)
    try:
        d = load(a.scout)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    r = run(d, Path(a.out) if a.out else None)
    if not a.full:
        for res in r["ranking"]:
            if res["deep_dive"]:
                res["deep_dive"].pop("rows", None)
    json.dump(_round(r), sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
