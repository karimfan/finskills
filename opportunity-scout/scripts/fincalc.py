#!/usr/bin/env python3
"""Reproducible investment math. Standard library only.

Used two ways:
  * imported by equity_model.py / deal_model.py (same directory), and
  * as a CLI for quick one-off numbers, printing JSON:

    python fincalc.py irr -100 10 10 110
    python fincalc.py npv 0.10 -100 10 10 110
    python fincalc.py moic -100 10 10 110
    python fincalc.py payback -100 30 40 50
    python fincalc.py cagr 100 161.05 5
    python fincalc.py pmt 0.07 10 500000
    python fincalc.py balance 0.07 25 1000000 5
    python fincalc.py reverse-dcf --price 50 --shares 100 --net-debt 0 --fcf 250 \
        --rate 0.10 --terminal-growth 0.03 --years 10

Conventions: rates are decimals (0.10 = 10%). Cash flows are annual, the
first element is time 0 (usually negative: the money you put in).
This file is the source of truth in shared/scripts/; tools/sync_shared.py
copies it into each skill. Edit the shared copy, then re-sync.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Sequence

# ---------------------------------------------------------------- core math


def npv(rate: float, cashflows: Sequence[float]) -> float:
    """Net present value; cashflows[0] is at t=0 (not discounted)."""
    if rate <= -1:
        raise ValueError("rate must be greater than -100%")
    return sum(cf / (1 + rate) ** t for t, cf in enumerate(cashflows))


def irr(cashflows: Sequence[float], lo: float = -0.9999, hi: float = 10.0) -> float | None:
    """Internal rate of return by bracketed bisection.

    Returns None when there is no sign change (e.g. you never get your
    money back, or never put any in) or no root inside [lo, hi].
    Bisection is slower than Newton but never diverges, which matters
    more here than speed.
    """
    cfs = list(cashflows)
    if not any(c < 0 for c in cfs) or not any(c > 0 for c in cfs):
        return None
    f_lo, f_hi = npv(lo, cfs), npv(hi, cfs)
    if f_lo == 0:
        return lo
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        f_mid = npv(mid, cfs)
        if abs(f_mid) < 1e-10 or (hi - lo) < 1e-12:
            return mid
        if f_lo * f_mid < 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def sign_changes(cashflows: Sequence[float]) -> int:
    """Number of sign changes, ignoring zeros. More than one means the IRR
    may have several roots: report MOIC and NPV alongside it."""
    signs = [c > 0 for c in cashflows if c != 0]
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def moic(cashflows: Sequence[float]) -> float | None:
    """Multiple on invested capital: total inflows / total outflows."""
    out = -sum(c for c in cashflows if c < 0)
    inflow = sum(c for c in cashflows if c > 0)
    return None if out == 0 else inflow / out


def payback_years(cashflows: Sequence[float]) -> float | None:
    """Years until cumulative cash flow turns non-negative (fractional,
    assuming cash arrives evenly within a year). None if never."""
    cum = 0.0
    for t, cf in enumerate(cashflows):
        prev = cum
        cum += cf
        if t > 0 and prev < 0 <= cum:
            return (t - 1) + (-prev / cf if cf else 0.0)
    return 0.0 if cashflows and cashflows[0] >= 0 else None


def discounted_payback_years(rate: float, cashflows: Sequence[float]) -> float | None:
    return payback_years([cf / (1 + rate) ** t for t, cf in enumerate(cashflows)])


def cagr(start: float, end: float, years: float) -> float | None:
    if start <= 0 or end <= 0 or years <= 0:
        return None
    return (end / start) ** (1 / years) - 1


def pmt(rate: float, years: int, principal: float, periods_per_year: int = 1) -> float:
    """Level payment per period on an amortizing loan (positive number)."""
    n = years * periods_per_year
    if n <= 0 or principal == 0:
        return 0.0
    r = rate / periods_per_year
    if r == 0:
        return principal / n
    return principal * r / (1 - (1 + r) ** -n)


def annual_debt_service(rate: float, amort_years: int, principal: float) -> float:
    """Annual P&I, computed from monthly payments (how real loans amortize)."""
    return 12 * pmt(rate, amort_years, principal, periods_per_year=12)


def loan_balance(rate: float, amort_years: int, principal: float, after_years: float) -> float:
    """Remaining principal after `after_years` of monthly payments."""
    if principal == 0:
        return 0.0
    n_paid = int(round(after_years * 12))
    n_total = amort_years * 12
    if n_paid >= n_total:
        return 0.0
    r = rate / 12
    if r == 0:
        return principal * (1 - n_paid / n_total)
    p = pmt(rate, amort_years, principal, 12)
    return principal * (1 + r) ** n_paid - p * ((1 + r) ** n_paid - 1) / r


def dcf_equity_value(
    fcfs: Sequence[float],
    rate: float,
    terminal_growth: float,
    net_debt: float = 0.0,
) -> float:
    """Gordon-growth DCF: PV of explicit FCFs (years 1..N) plus terminal
    value at year N, minus net debt."""
    if rate <= terminal_growth:
        raise ValueError("discount rate must exceed terminal growth")
    pv = sum(f / (1 + rate) ** (t + 1) for t, f in enumerate(fcfs))
    tv = fcfs[-1] * (1 + terminal_growth) / (rate - terminal_growth)
    pv += tv / (1 + rate) ** len(fcfs)
    return pv - net_debt


def reverse_dcf_growth(
    price: float,
    shares: float,
    net_debt: float,
    base_fcf: float,
    rate: float,
    terminal_growth: float,
    years: int = 10,
) -> float | None:
    """Constant FCF growth over `years` that the current price implies,
    at discount `rate` and `terminal_growth` afterwards. This is the
    market's expectation you must beat to earn `rate`.

    Returns None when not meaningful: base FCF <= 0 (pre-profit or
    loss-making companies; use a revenue and target-margin view instead),
    or no growth rate in [-50%, 100%] reproduces the price."""
    if years < 1 or rate <= terminal_growth or price <= 0 or shares <= 0:
        raise ValueError("need years >= 1, rate > terminal growth, positive price and shares")
    if base_fcf <= 0:
        return None
    target = price * shares

    def value(g: float) -> float:
        fcfs = [base_fcf * (1 + g) ** t for t in range(1, years + 1)]
        return dcf_equity_value(fcfs, rate, terminal_growth, net_debt)

    lo, hi = -0.5, 1.0
    if (value(lo) - target) * (value(hi) - target) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if (value(lo) - target) * (value(mid) - target) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def linear_path(start: float, end: float, n: int) -> list[float]:
    """n values stepping linearly from start (year 1) to end (year n)."""
    if n == 1:
        return [end]
    return [start + (end - start) * i / (n - 1) for i in range(n)]


def weighted(values: Sequence[float], probs: Sequence[float]) -> float:
    total = sum(probs)
    if abs(total - 1) > 1e-6:
        raise ValueError(f"probabilities sum to {total}, not 1")
    return sum(v * p for v, p in zip(values, probs))


# ---------------------------------------------------------------- CLI


def _floats(xs: Sequence[str]) -> list[float]:
    return [float(x) for x in xs]


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("irr", "moic", "payback"):
        s = sub.add_parser(name)
        s.add_argument("cashflows", nargs="+")
    s = sub.add_parser("npv")
    s.add_argument("rate", type=float)
    s.add_argument("cashflows", nargs="+")
    s = sub.add_parser("cagr")
    s.add_argument("start", type=float)
    s.add_argument("end", type=float)
    s.add_argument("years", type=float)
    s = sub.add_parser("pmt", help="annual debt service (monthly amortization)")
    s.add_argument("rate", type=float)
    s.add_argument("years", type=int)
    s.add_argument("principal", type=float)
    s = sub.add_parser("balance")
    s.add_argument("rate", type=float)
    s.add_argument("amort_years", type=int)
    s.add_argument("principal", type=float)
    s.add_argument("after_years", type=float)
    s = sub.add_parser("reverse-dcf")
    for a in ("price", "shares", "net-debt", "fcf", "rate", "terminal-growth"):
        s.add_argument(f"--{a}", type=float, required=True)
    s.add_argument("--years", type=int, default=10)

    a = p.parse_args(argv)
    if a.cmd == "irr":
        out = {"irr": irr(_floats(a.cashflows))}
    elif a.cmd == "moic":
        out = {"moic": moic(_floats(a.cashflows))}
    elif a.cmd == "payback":
        out = {"payback_years": payback_years(_floats(a.cashflows))}
    elif a.cmd == "npv":
        out = {"npv": npv(a.rate, _floats(a.cashflows))}
    elif a.cmd == "cagr":
        out = {"cagr": cagr(a.start, a.end, a.years)}
    elif a.cmd == "pmt":
        out = {"annual_debt_service": annual_debt_service(a.rate, a.years, a.principal)}
    elif a.cmd == "balance":
        out = {"balance": loan_balance(a.rate, a.amort_years, a.principal, a.after_years)}
    else:
        out = {
            "implied_fcf_growth": reverse_dcf_growth(
                a.price, a.shares, a.net_debt, a.fcf, a.rate, a.terminal_growth, a.years
            )
        }
    json.dump(out, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
