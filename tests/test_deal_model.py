"""deal_model: financial identities per deal type and workbook/engine agreement."""

import copy
import json

import pytest

from conftest import EXAMPLES, load_script

dm = load_script("private-deal-analysis", "deal_model")
fc = load_script("private-deal-analysis", "fincalc")

EXAMPLE_FILES = ["franchise", "business", "real-estate", "stake"]


def deal(name):
    return dm.normalize(json.loads((EXAMPLES / f"{name}-example.json").read_text()))


@pytest.mark.parametrize("name", EXAMPLE_FILES)
def test_examples_run(name):
    r = dm.run(deal(name), None)
    assert r["screen"] in {"Pursue", "Negotiate", "Pass"}
    assert r["irr"] is None or -1 < r["irr"] < 10


def test_loan_schedule_identities():
    ln = {"rate": 0.06, "amort_years": 5, "interest_only_years": 2}
    ds, interest, bal = dm.loan_schedule(ln, 100_000, 8)
    assert ds[0] == pytest.approx(6_000) and bal[1] == pytest.approx(100_000)  # interest-only
    prev = 100_000
    for d_, i, b in zip(ds, interest, bal):
        assert d_ == pytest.approx(i + (prev - b))  # payment = interest + principal
        prev = b
    assert bal[6] == pytest.approx(0, abs=1e-6)  # fully repaid after IO + amortization
    assert ds[7] == 0 and bal[7] == 0  # no payments once repaid


def test_break_even_revenue_zeroes_year_one_cash_flow():
    d = deal("business")
    be = dm.analyze(d)["break_even_revenue"]
    d2 = copy.deepcopy(d)
    d2["operations"]["revenue_year1"] = be
    assert dm.analyze(d2)["rows"]["cash_flow_to_equity"][0] == pytest.approx(0, abs=1e-6)


def test_break_even_occupancy_zeroes_year_one_cash_flow():
    d = deal("real-estate")
    be = dm.analyze(d)["break_even_occupancy"]
    d2 = copy.deepcopy(d)
    d2["operations"]["vacancy_pct"] = 1 - be
    assert dm.analyze(d2)["rows"]["cash_flow_to_equity"][0] == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("name", EXAMPLE_FILES)
def test_max_price_earns_exactly_the_hurdle(name):
    d = deal(name)
    mp = dm.max_price_for_hurdle(d)
    assert mp is not None
    base = d["entry_post_money"] if name == "stake" else (d["uses"]["purchase_price"] or sum(d["uses"].values()))
    assert dm.analyze(d, price_scale=mp / base)["irr"] == pytest.approx(d["hurdles"]["irr"], abs=1e-4)


def test_real_estate_ltv_loan_scales_with_price():
    d = deal("real-estate")
    a = dm.analyze(d)
    b = dm.analyze(d, price_scale=1.1)
    assert b["loans"][0]["amount"] == pytest.approx(a["loans"][0]["amount"] * 1.1)


def test_stake_math():
    d = deal("stake")
    r = dm.analyze(d)
    own = d["check"] / d["entry_post_money"] * (1 - d["dilution_to_exit"])
    assert r["ownership_at_exit"] == pytest.approx(own)
    solid = next(s for s in r["scenarios"] if s["name"] == "Solid exit")
    assert solid["gross_proceeds"] == pytest.approx(own * 120_000_000)
    assert r["loss_probability"] == pytest.approx(0.75)


def test_stake_fees_and_carry_reduce_proceeds():
    d = deal("stake")
    d["fees"] = {"mgmt_fee_pct": 0.02, "carry_pct": 0.20, "pref_pct": 0.08}
    r = dm.analyze(d)
    solid = next(s for s in r["scenarios"] if s["name"] == "Solid exit")
    profit = solid["gross_proceeds"] - d["check"] - solid["fees"]
    assert solid["carry"] == pytest.approx(0.2 * profit)
    assert solid["net_proceeds"] == pytest.approx(solid["gross_proceeds"] - solid["fees"] - solid["carry"])


def test_screen_flags_thin_coverage():
    d = deal("real-estate")
    r = dm.analyze(d)
    assert r["screen"] == "Pass"
    assert any("cash-on-cash" in x for x in r["screen_reasons"])


@pytest.mark.parametrize("mutate,msg", [
    (lambda x: x.update(deal_type="crypto"), "deal_type"),
    (lambda x: x["uses"].pop("purchase_price"), "purchase_price"),
    (lambda x: x.pop("exit_cap_rate"), "exit_cap_rate"),
    (lambda x: x["loans"][0].pop("rate"), "rate"),
])
def test_validation(mutate, msg):
    raw = json.loads((EXAMPLES / "real-estate-example.json").read_text())
    mutate(raw)
    with pytest.raises(ValueError, match=msg):
        dm.normalize(raw)


def _by_label(ws, label):
    for row in ws.iter_rows(values_only=True):
        if row and row[0] == label:
            return row[1]
    raise KeyError(label)


@pytest.mark.parametrize("name", ["franchise", "business", "real-estate"])
def test_operating_workbook_matches_engine(name, tmp_path, recalc):
    d = deal(name)
    r = dm.run(d, tmp_path / f"{name}.xlsx")
    s = recalc(tmp_path / f"{name}.xlsx")["Summary"]
    assert _by_label(s, "Equity (your cash in)") == pytest.approx(r["equity"], rel=1e-9)
    assert _by_label(s, "Levered IRR") == pytest.approx(r["irr"], abs=1e-6)
    assert _by_label(s, "MOIC") == pytest.approx(r["moic"], rel=1e-9)
    assert _by_label(s, "Year-1 cash-on-cash") == pytest.approx(r["cash_on_cash_year1"], rel=1e-9)
    assert _by_label(s, "Minimum DSCR") == pytest.approx(r["min_dscr"], rel=1e-9)
    pb = _by_label(s, "Cash payback (years, excl. exit)")
    if r["cash_payback_years"] is None:
        assert pb == "never"
    else:
        assert pb == pytest.approx(r["cash_payback_years"], rel=1e-9)
    if name == "real-estate":
        assert _by_label(s, "Break-even occupancy (Y1)") == pytest.approx(r["break_even_occupancy"], rel=1e-9)
        assert _by_label(s, "Going-in cap rate (Y1 NOI / price)") == pytest.approx(r["going_in_cap_rate"], rel=1e-9)
    else:
        assert _by_label(s, "Break-even revenue (Y1)") == pytest.approx(r["break_even_revenue"], rel=1e-9)


def test_stake_workbook_matches_engine(tmp_path, recalc):
    d = deal("stake")
    r = dm.run(d, tmp_path / "stake.xlsx")
    s = recalc(tmp_path / "stake.xlsx")["Summary"]
    assert _by_label(s, "Expected IRR (weighted cash flows)") == pytest.approx(r["irr"], abs=1e-6)
    assert _by_label(s, "Expected MOIC") == pytest.approx(r["moic"], rel=1e-9)
    assert _by_label(s, "Probability of losing money") == pytest.approx(r["loss_probability"], rel=1e-9)


def test_loan_repaid_inside_hold_matches_workbook(tmp_path, recalc):
    # 3-year seller note in a 7-year hold: payments must stop after year 3.
    raw = json.loads((EXAMPLES / "business-example.json").read_text())
    raw["loans"][1].update(amort_years=3, interest_only_years=0)
    d = dm.normalize(raw)
    r = dm.run(d, tmp_path / "short-note.xlsx")
    assert r["rows"]["debt_service"][3] < r["rows"]["debt_service"][2]
    s = recalc(tmp_path / "short-note.xlsx")["Summary"]
    assert _by_label(s, "Levered IRR") == pytest.approx(r["irr"], abs=1e-6)
    assert _by_label(s, "Minimum DSCR") == pytest.approx(r["min_dscr"], rel=1e-9)


def test_interest_only_longer_than_hold():
    raw = json.loads((EXAMPLES / "real-estate-example.json").read_text())
    raw["loans"][0]["interest_only_years"] = 10
    r = dm.analyze(dm.normalize(raw))
    assert r["loan_balance_at_exit"] == pytest.approx(r["loans"][0]["amount"])


def test_zero_revenue_does_not_crash():
    raw = json.loads((EXAMPLES / "business-example.json").read_text())
    raw["operations"]["revenue_year1"] = 0
    r = dm.run(dm.normalize(raw), None)
    assert r["margin_of_safety_revenue"] is None and r["screen"] == "Pass"


@pytest.mark.parametrize("name", ["business", "real-estate"])
def test_max_price_all_hurdles_is_the_pursue_boundary(name):
    d = deal(name)
    mp = dm.max_price_for_hurdle(d, all_hurdles=True)
    assert mp is not None
    base = d["uses"]["purchase_price"]
    assert mp <= dm.max_price_for_hurdle(d) + 1e-6
    assert dm.analyze(d, price_scale=mp / base * 0.999)["screen"] == "Pursue"
    assert dm.analyze(d, price_scale=mp / base * 1.01)["screen"] != "Pursue"


def test_loan_validation_and_balloon_warning():
    raw = json.loads((EXAMPLES / "real-estate-example.json").read_text())
    bad = copy.deepcopy(raw)
    bad["loans"][0]["ltv"] = 1.4
    with pytest.raises(ValueError, match="ltv"):
        dm.normalize(bad)
    bad = copy.deepcopy(raw)
    bad["loans"] = [{"name": "Huge", "amount": 5_000_000, "rate": 0.07, "amort_years": 30}]
    with pytest.raises(ValueError, match="exceed"):
        dm.normalize(bad)
    raw["loans"][0]["term_years"] = 5
    r = dm.run(dm.normalize(raw), None)
    assert any("matures in year 5" in w for w in r["warnings"])


def test_stake_with_fees_and_distributions_matches_workbook(tmp_path, recalc):
    raw = json.loads((EXAMPLES / "stake-example.json").read_text())
    raw["fees"] = {"mgmt_fee_pct": 0.02, "carry_pct": 0.20, "pref_pct": 0.08}
    raw["annual_distribution_pct"] = 0.05
    d = dm.normalize(raw)
    r = dm.run(d, tmp_path / "lp.xlsx")
    ws = recalc(tmp_path / "lp.xlsx")
    for i, sc in enumerate(r["scenarios"]):
        assert ws["Scenarios"][f"G{4 + i}"].value == pytest.approx(sc["carry"], abs=1e-6)
        assert ws["Scenarios"][f"H{4 + i}"].value == pytest.approx(sc["net_proceeds"], abs=1e-6)
    assert _by_label(ws["Summary"], "Expected IRR (weighted cash flows)") == pytest.approx(r["irr"], abs=1e-6)
