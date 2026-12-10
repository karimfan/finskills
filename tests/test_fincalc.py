"""fincalc: known-answer and round-trip checks."""

import pytest

from conftest import load_script

fc = load_script("equity-research", "fincalc")


def test_irr_known_answers():
    assert fc.irr([-100, 110]) == pytest.approx(0.10, abs=1e-9)
    assert fc.irr([-100, 10, 10, 110]) == pytest.approx(0.10, abs=1e-9)
    assert fc.irr([-1000, 0, 0, 1331]) == pytest.approx(0.10, abs=1e-9)


def test_irr_is_the_rate_where_npv_is_zero():
    flows = [-500, 80, 120, -40, 200, 450]
    r = fc.irr(flows)
    assert fc.npv(r, flows) == pytest.approx(0, abs=1e-6)


def test_irr_none_without_sign_change():
    assert fc.irr([-100, -10, -5]) is None
    assert fc.irr([100, 10]) is None


def test_moic_and_payback():
    assert fc.moic([-100, 30, 40, 50]) == pytest.approx(1.2)
    assert fc.payback_years([-100, 30, 40, 50]) == pytest.approx(2.6)
    assert fc.payback_years([-100, 10, 10]) is None


def test_cagr():
    assert fc.cagr(100, 161.051, 5) == pytest.approx(0.10, abs=1e-6)
    assert fc.cagr(0, 10, 3) is None


def test_mortgage_payment_matches_textbook():
    # $100k, 6%, 30-year fixed: $599.55 per month
    assert fc.pmt(0.06, 30, 100_000, 12) == pytest.approx(599.55, abs=0.01)
    assert fc.annual_debt_service(0.06, 30, 100_000) == pytest.approx(599.55 * 12, abs=0.1)


def test_loan_balance_endpoints_and_identity():
    assert fc.loan_balance(0.07, 10, 500_000, 0) == pytest.approx(500_000)
    assert fc.loan_balance(0.07, 10, 500_000, 10) == 0
    # balance = PV of remaining payments
    pay = fc.pmt(0.07, 10, 500_000, 12)
    remaining = 7 * 12
    pv = sum(pay / (1 + 0.07 / 12) ** k for k in range(1, remaining + 1))
    assert fc.loan_balance(0.07, 10, 500_000, 3) == pytest.approx(pv, rel=1e-9)


def test_reverse_dcf_round_trips():
    g, rate, tg, years = 0.08, 0.10, 0.03, 10
    fcfs = [100 * (1 + g) ** t for t in range(1, years + 1)]
    equity = fc.dcf_equity_value(fcfs, rate, tg, net_debt=200)
    price = equity / 50
    assert fc.reverse_dcf_growth(price, 50, 200, 100, rate, tg, years) == pytest.approx(g, abs=1e-6)


def test_dcf_rejects_rate_below_growth():
    with pytest.raises(ValueError):
        fc.dcf_equity_value([1, 2], 0.03, 0.04)


def test_weighted_requires_probabilities_summing_to_one():
    assert fc.weighted([10, 20], [0.5, 0.5]) == 15
    with pytest.raises(ValueError):
        fc.weighted([10, 20], [0.5, 0.6])
