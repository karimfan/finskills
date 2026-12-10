"""equity_model: engine invariants and workbook/engine agreement."""

import copy
import json

import pytest

from conftest import EXAMPLES, load_script

em = load_script("equity-research", "equity_model")
fc = load_script("equity-research", "fincalc")


@pytest.fixture
def d():
    return em.normalize(json.loads((EXAMPLES / "equity-example.json").read_text()))


def test_scenario_value_is_price_when_irr_equals_hurdle(d):
    # Intrinsic value is the price that earns exactly the hurdle, so
    # discounting a scenario's inflows at its own IRR must give the price.
    for s in em.analyze(d)["scenarios"]:
        assert fc.npv(s["irr"], [0.0] + s["cashflows"][1:]) == pytest.approx(d["price"], rel=1e-6)


def test_weighted_value_sits_between_scenarios(d):
    r = em.analyze(d)
    vals = [s["intrinsic_value_per_share"] for s in r["scenarios"]]
    assert min(vals) < r["weighted_value_per_share"] < max(vals)


def test_paying_the_weighted_value_earns_the_hurdle(d):
    r = em.analyze(d)
    at_value = em.analyze(d, price=r["weighted_value_per_share"])
    assert at_value["expected_irr"] == pytest.approx(d["hurdle_rate"], abs=1e-6)


def test_higher_price_lowers_return(d):
    lo = em.analyze(d, price=d["price"] * 0.9)["expected_irr"]
    hi = em.analyze(d, price=d["price"] * 1.1)["expected_irr"]
    assert lo > hi


def test_screen_rules():
    assert em.screen(0.15, 0.10, 70, 80, 100) == "Buy"
    assert em.screen(0.15, 0.10, 90, 80, 100) == "Watch"  # good return, no margin of safety
    assert em.screen(0.08, 0.10, 120, 80, 100) == "Watch"  # within 3 points of hurdle
    assert em.screen(0.02, 0.10, 120, 80, 100) == "Pass"
    assert em.screen(None, 0.10, 120, 80, 100) == "Pass"


@pytest.mark.parametrize("mutate,msg", [
    (lambda x: x["scenarios"][0].update(probability=0.9), "sum to"),
    (lambda x: x.pop("price"), "missing required"),
    (lambda x: x["scenarios"][0].pop("exit_multiple"), "missing"),
    (lambda x: x.update(horizon_years=0), "horizon"),
])
def test_validation(d, mutate, msg):
    raw = json.loads((EXAMPLES / "equity-example.json").read_text())
    mutate(raw)
    with pytest.raises(ValueError, match=msg):
        em.normalize(raw)


def test_one_year_horizon_builds(d, tmp_path):
    d1 = copy.deepcopy(d)
    d1["horizon_years"] = 1
    r = em.run(d1, tmp_path / "one.xlsx")
    assert r["expected_irr"] is not None


def _by_label(ws, label):
    for row in ws.iter_rows(values_only=True):
        if row and row[0] == label:
            return row[1]
    raise KeyError(label)


def test_workbook_formulas_match_engine(d, tmp_path, recalc):
    r = em.run(d, tmp_path / "eq.xlsx")
    wb = recalc(tmp_path / "eq.xlsx")
    s = wb["Summary"]
    assert _by_label(s, "Probability-weighted value / share") == pytest.approx(r["weighted_value_per_share"], rel=1e-9)
    assert _by_label(s, "Expected IRR (weighted cash flows)") == pytest.approx(r["expected_irr"], abs=1e-7)
    assert _by_label(s, "12-month target price") == pytest.approx(r["target_12m"], rel=1e-9)
    assert _by_label(s, "Buy-below price (value less margin of safety)") == pytest.approx(r["buy_below_price"], rel=1e-9)
    assert _by_label(s, "Mechanical screen") == r["screen"]
    for sc in r["scenarios"]:
        ws = wb[sc["name"]]
        assert ws["B22"].value == pytest.approx(sc["irr"], abs=1e-7)
        assert ws["B24"].value == pytest.approx(sc["intrinsic_value_per_share"], rel=1e-9)


def test_negative_fcf_moic_and_reverse_dcf_match_workbook(d, tmp_path, recalc):
    # Pre-profit company: negative base FCF, so the reverse DCF is not meaningful
    # and early cash flows are negative (the MOIC must count them as outflows).
    d2 = copy.deepcopy(d)
    d2["base_fcf_margin"] = -0.15
    r = em.run(d2, tmp_path / "preprofit.xlsx")
    assert r["reverse_dcf_growth"] is None
    assert any("reverse DCF not meaningful" in w for w in r["warnings"])
    wb = recalc(tmp_path / "preprofit.xlsx")
    for sc in r["scenarios"]:
        assert wb[sc["name"]]["B23"].value == pytest.approx(sc["moic"], rel=1e-9)
        if sc["irr"] is not None:
            assert wb[sc["name"]]["B22"].value == pytest.approx(sc["irr"], abs=1e-6)


def test_after_tax_interest_reduces_owner_cash_and_matches_workbook(d, tmp_path, recalc):
    d2 = copy.deepcopy(d)
    d2["net_debt"] = 3000
    d2["annual_after_tax_interest"] = 120
    base = em.analyze(d)
    lev = em.run(d2, tmp_path / "levered.xlsx")
    assert lev["weighted_value_per_share"] < base["weighted_value_per_share"]
    s = recalc(tmp_path / "levered.xlsx")["Summary"]
    assert _by_label(s, "Probability-weighted value / share") == pytest.approx(lev["weighted_value_per_share"], rel=1e-9)
    assert _by_label(s, "Expected IRR (weighted cash flows)") == pytest.approx(lev["expected_irr"], abs=1e-7)
