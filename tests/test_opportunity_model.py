"""opportunity_model.py: scoring, knockouts, plan mechanics, screen rules,
validation errors, and workbook formula parity."""

import copy
import json

import pytest

from conftest import EXAMPLES, load_script

om = load_script("opportunity-scout", "opportunity_model")

ALL3 = {k: 3 for k in om.CRITERIA}
ALL4 = {k: 4 for k in om.CRITERIA}


def scout(cands, **top):
    return om.normalize({"candidates": cands, **top})


def simple_dd(**plan):
    p = {"new_customers": [10, 10], "churn": 0.5, "arpa": 1000, "arpa_growth": 0.0,
         "gross_margin": 1.0, "cac": 100, "fixed_costs": [0, 0]}
    p.update(plan)
    return {"years": 2,
            "segments": [{"name": "s", "businesses": 1000, "addressable_pct": 0.5, "arpa": 1000}],
            "plan": p}


def example():
    return json.loads((EXAMPLES / "opportunity-example.json").read_text())


# ---------------------------------------------------------------- scoring


def test_weighted_score_matches_hand_calculation():
    s = dict(ALL3, pain=5, founder_fit=1)
    d = scout([{"name": "a", "scores": s}])
    expected = (0.20 * 5 + 0.05 * 1 + 3 * (1 - 0.20 - 0.05))
    assert om.weighted_score(d, d["candidates"][0]) == pytest.approx(expected)


def test_weights_are_normalised():
    d = scout([{"name": "a", "scores": dict(ALL3, pain=5)}], weights={k: 1 for k in om.CRITERIA})
    assert om.weighted_score(d, d["candidates"][0]) == pytest.approx((5 + 3 * 7) / 8)


@pytest.mark.parametrize("gate", om.KNOCKOUTS)
def test_knockout_is_pass_even_with_high_score(gate):
    d = scout([{"name": "a", "scores": dict(ALL4, **{gate: 2})}])
    r = om.run(d, None)["ranking"][0]
    assert r["verdict"] == "Pass" and r["knockouts"] == [gate]


def test_below_shortlist_is_pass_and_shortlisted_without_deep_dive_is_validate():
    d = scout([{"name": "low", "scores": ALL3}, {"name": "hi", "scores": ALL4}])
    by = {r["name"]: r for r in om.run(d, None)["ranking"]}
    assert by["low"]["verdict"] == "Pass"
    assert by["hi"]["verdict"] == "Validate"
    assert "no deep dive" in by["hi"]["reasons"][0]


def test_ranking_orders_by_verdict_then_score():
    d = scout([{"name": "pass", "scores": ALL3}, {"name": "val", "scores": ALL4},
               {"name": "val5", "scores": {k: 5 for k in om.CRITERIA}}])
    names = [r["name"] for r in om.run(d, None)["ranking"]]
    assert names == ["val5", "val", "pass"]


def test_high_score_without_evidence_warns():
    d = scout([{"name": "a", "scores": dict(ALL3, pain=5), "evidence": {}}])
    w = om.run(d, None)["warnings"]
    assert any("pain scored 5 with no evidence" in x for x in w)
    d = scout([{"name": "a", "scores": dict(ALL3, pain=5), "evidence": {"pain": "forum"}}])
    assert not any("no evidence" in x for x in om.run(d, None)["warnings"])


# ---------------------------------------------------------------- plan mechanics


def test_plan_customers_revenue_and_cash_by_hand():
    d = scout([{"name": "a", "scores": ALL4, "deep_dive": simple_dd(build_cost=50)}])
    r = om.analyze_dd(d["candidates"][0]["deep_dive"])
    y1, y2 = r["rows"]
    # year 1: 0 -> 10 customers, avg 5; year 2: 10 - 5 churn + 10 = 15, avg 12.5
    assert y1["customers_end"] == 10 and y2["customers_end"] == 15
    assert y1["revenue"] == pytest.approx(5000) and y2["revenue"] == pytest.approx(12500)
    assert y1["ebitda"] == pytest.approx(5000 - 1000)
    assert y2["cumulative_cash"] == pytest.approx(-50 + 4000 + 11500)
    assert r["tam"] == 1_000_000 and r["sam"] == 500_000 and r["sam_customers"] == 500
    assert r["share_of_sam_customers"] == pytest.approx(15 / 500)
    assert r["arr_final"] == pytest.approx(15 * 1000)


def test_ltv_cac_payback_and_lifetime_cap():
    d = scout([{"name": "a", "scores": ALL4, "deep_dive": simple_dd(churn=0.05, gross_margin=0.8, cac=2000)}])
    r = om.analyze_dd(d["candidates"][0]["deep_dive"])
    assert r["customer_lifetime_years"] == 7  # 1/0.05 = 20, capped
    assert r["ltv"] == pytest.approx(800 * 7)
    assert r["ltv_cac"] == pytest.approx(800 * 7 / 2000)
    assert r["cac_payback_months"] == pytest.approx(2000 / (800 / 12))


def test_fintech_revenue_uses_its_own_margin_and_grows_with_price():
    dd = simple_dd(fintech_arpa=500, fintech_margin=0.2, arpa_growth=0.1)
    d = scout([{"name": "a", "scores": ALL4, "deep_dive": dd}])
    r = om.analyze_dd(d["candidates"][0]["deep_dive"])
    y2 = r["rows"][1]
    assert y2["software_revenue"] == pytest.approx(12.5 * 1100)
    assert y2["fintech_revenue"] == pytest.approx(12.5 * 550)
    assert y2["gross_profit"] == pytest.approx(12.5 * 1100 + 12.5 * 550 * 0.2)
    assert r["gross_profit_per_customer"] == pytest.approx(1000 + 500 * 0.2)


def test_peak_funding_counts_build_cost_and_breakeven_none_when_never_profitable():
    dd = simple_dd(fixed_costs=[1e6, 1e6], build_cost=200_000)
    d = scout([{"name": "a", "scores": ALL4, "deep_dive": dd}])
    r = om.analyze_dd(d["candidates"][0]["deep_dive"])
    assert r["breakeven_year"] is None
    assert r["peak_funding"] == pytest.approx(-r["rows"][-1]["cumulative_cash"])
    dd = simple_dd(build_cost=200_000)
    r = om.analyze_dd(scout([{"name": "a", "scores": ALL4, "deep_dive": dd}])["candidates"][0]["deep_dive"])
    assert r["peak_funding"] == pytest.approx(200_000) and r["breakeven_year"] == 1


def test_sensitivity_moves_the_right_way():
    c = om.normalize(example())["candidates"][0]
    s = om.sensitivity(c["deep_dive"])
    g = s["grid"]
    base = om.analyze_dd(c["deep_dive"])["peak_funding"]
    assert g[s["row_steps"].index(1.0)][s["col_steps"].index(1.0)] == pytest.approx(base)
    assert g[0][-1] >= g[0][0]  # higher CAC, more funding


# ---------------------------------------------------------------- screen


def _econ_candidate(**kw):
    dd = {"years": 5,
          "segments": [{"name": "s", "businesses": 20000, "addressable_pct": 0.5, "arpa": 6000}],
          "plan": {"new_customers": [50, 100, 150, 200, 250], "churn": 0.12, "arpa": 6000,
                   "cac": 3000, "fixed_costs": [100000, 150000, 200000, 250000, 300000]}}
    dd["plan"].update(kw.pop("plan", {}))
    return {"name": "x", "scores": ALL4, "deep_dive": dd, **kw}


def test_build_needs_bars_and_demand_evidence():
    d = scout([_econ_candidate(validation={"interviews": 12, "commitments": 3})])
    r = om.run(d, None)["ranking"][0]
    assert r["bar_failures"] == [] and r["verdict"] == "Build"
    d = scout([_econ_candidate(validation={"interviews": 12, "commitments": 1})])
    r = om.run(d, None)["ranking"][0]
    assert r["verdict"] == "Validate" and "demand is unproven" in r["reasons"][0]


def test_one_failed_bar_is_validate_two_is_pass():
    d = scout([_econ_candidate(validation={"interviews": 20, "commitments": 5})],
              founder={"capital_available": 1})
    r = om.run(d, None)["ranking"][0]
    assert r["verdict"] == "Validate" and any("peak funding" in x for x in r["bar_failures"])
    d = scout([_econ_candidate(plan={"cac": 60000}, validation={"interviews": 20, "commitments": 5})])
    r = om.run(d, None)["ranking"][0]
    assert r["verdict"] == "Pass" and len(r["bar_failures"]) >= 2


def test_venture_mode_has_higher_bars():
    boot = scout([_econ_candidate()])
    vent = scout([_econ_candidate()], founder={"mode": "venture"})
    assert vent["bars"]["min_sam"] > boot["bars"]["min_sam"]
    assert any("SAM" in x for x in om.run(vent, None)["ranking"][0]["bar_failures"])


def test_example_runs_and_flags_funding_gap():
    r = om.run(om.normalize(example()), None)
    top = r["ranking"][0]
    assert top["name"].startswith("Septic") and top["verdict"] == "Validate"
    assert any("peak funding" in x for x in top["bar_failures"])
    assert {x["verdict"] for x in r["ranking"][1:]} == {"Pass"}


# ---------------------------------------------------------------- validation errors


@pytest.mark.parametrize("mutate, msg", [
    (lambda d: d["candidates"][0]["scores"].pop("pain"), "missing scores"),
    (lambda d: d["candidates"][0]["scores"].update(pain=6), "<= 5"),
    (lambda d: d["candidates"][0]["scores"].update(vibes=3), "unknown criteria"),
    (lambda d: d.update(weights={"vibes": 1}), "unknown weight"),
    (lambda d: d.update(bars={"vibes": 1}), "unknown bar"),
    (lambda d: d["founder"].update(mode="lifestyle"), "founder.mode"),
    (lambda d: d["candidates"].append(copy.deepcopy(d["candidates"][0])), "duplicate"),
    (lambda d: d["candidates"][0]["deep_dive"]["plan"].update(new_customers=[1, 2]), "needs 5 values"),
    (lambda d: d["candidates"][0]["deep_dive"]["plan"].update(churn=0), "churn"),
    (lambda d: d["candidates"][0]["deep_dive"]["plan"].pop("cac"), "cac is required"),
    (lambda d: d["candidates"][0]["deep_dive"]["segments"][0].update(addressable_pct=1.5), "addressable_pct"),
    (lambda d: d.update(candidates=[]), "non-empty"),
])
def test_bad_input_is_rejected(mutate, msg):
    d = example()
    mutate(d)
    with pytest.raises(ValueError, match=msg):
        om.normalize(d)


def test_cli(tmp_path, capsys):
    assert om.main([str(EXAMPLES / "opportunity-example.json")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert "rows" not in out["ranking"][0]["deep_dive"]
    bad = tmp_path / "bad.json"
    bad.write_text('{"candidates": []}')
    assert om.main([str(bad)]) == 2


# ---------------------------------------------------------------- workbook parity


def test_workbook_formulas_match_python(tmp_path, recalc):
    d = om.normalize(example())
    d["candidates"][0]["deep_dive"]["plan"]["starting_customers"] = 25
    r = om.run(d, tmp_path / "scout.xlsx")
    wb = recalc(tmp_path / "scout.xlsx")
    summary = wb["Summary"]
    rows = {summary[f"A{i}"].value: i for i in range(6, 6 + len(r["ranking"]))}
    for res in r["ranking"]:
        i = rows[res["name"]]
        assert summary[f"B{i}"].value == pytest.approx(res["score"])
        assert summary[f"C{i}"].value == ("YES" if res["knockouts"] else "no")
        assert summary[f"D{i}"].value == res["verdict"]
        dd = res["deep_dive"]
        if dd:
            assert summary[f"E{i}"].value == pytest.approx(dd["sam"])
            assert summary[f"F{i}"].value == pytest.approx(dd["arr_final"])
            assert summary[f"G{i}"].value == pytest.approx(dd["ltv_cac"])
            assert summary[f"H{i}"].value == pytest.approx(dd["cac_payback_months"])
            assert summary[f"I{i}"].value == pytest.approx(dd["peak_funding"])
    ws = next(wb[n] for n in wb.sheetnames if n.startswith("DD "))
    outputs = {ws[f"A{i}"].value: ws[f"B{i}"].value for i in range(1, ws.max_row + 1) if ws[f"A{i}"].value}
    dd = r["ranking"][0]["deep_dive"]
    assert outputs["TAM"] == pytest.approx(dd["tam"])
    assert outputs["Break-even year (EBITDA >= 0)"] == dd["breakeven_year"]
    assert outputs["Revenue, year 5"] == pytest.approx(dd["revenue_final"])
    assert outputs["Customers, year 5"] == pytest.approx(dd["customers_final"])
    assert outputs["Share of addressable customers won"] == pytest.approx(dd["share_of_sam_customers"])
    assert outputs["Implied value (ARR x multiple)"] == pytest.approx(dd["implied_value"])
