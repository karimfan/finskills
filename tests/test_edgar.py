"""edgar: parsing of SEC XBRL companyfacts and submissions, offline."""

import pytest

from conftest import load_script

ed = load_script("equity-research", "edgar")


def fact(val, start, end, filed, form="10-K"):
    row = {"val": val, "end": end, "filed": filed, "form": form}
    if start:
        row["start"] = start
    return row


FACTS = {
    "cik": 1234,
    "entityName": "TEST CO",
    "facts": {
        "us-gaap": {
            # Company switched revenue tags in FY2023.
            "Revenues": {"units": {"USD": [
                fact(1_000e6, "2021-01-01", "2021-12-31", "2022-02-01"),
                fact(1_100e6, "2022-01-01", "2022-12-31", "2023-02-01"),
            ]}},
            "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [
                fact(1_250e6, "2023-01-01", "2023-12-31", "2024-02-01"),
                fact(1_090e6, "2022-01-01", "2022-12-31", "2024-02-01"),  # restated comparative
                fact(300e6, "2023-10-01", "2023-12-31", "2024-02-01"),  # a quarter inside a 10-K: ignored
                fact(320e6, "2024-01-01", "2024-03-31", "2024-05-01", form="10-Q"),
            ]}},
            "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
                fact(200e6, "2022-01-01", "2022-12-31", "2023-02-01"),
                fact(260e6, "2023-01-01", "2023-12-31", "2024-02-01"),
            ]}},
            "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [
                fact(50e6, "2022-01-01", "2022-12-31", "2023-02-01"),
                fact(60e6, "2023-01-01", "2023-12-31", "2024-02-01"),
            ]}},
            "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [
                fact(400e6, None, "2023-12-31", "2024-02-01"),
            ]}},
            "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [
                fact(100e6, "2023-01-01", "2023-12-31", "2024-02-01"),
            ]}},
        }
    },
}


def test_series_keeps_annual_periods_and_latest_filing():
    s = ed.series(FACTS, "us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax", "USD", "duration")
    assert s == {"2023-12-31": 1_250e6, "2022-12-31": 1_090e6}


def test_quarterly_series():
    s = ed.series(FACTS, "us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax", "USD", "duration",
                  quarterly=True)
    assert s == {"2024-03-31": 320e6}  # the Q4 row came from a 10-K, not a 10-Q


def test_financials_merges_tags_preferring_the_first():
    f = ed.financials(FACTS, years=5)
    assert f["periods"] == ["2021-12-31", "2022-12-31", "2023-12-31"]
    # 2022 comes from the preferred tag (restated 1,090), 2021 from the fallback.
    assert f["revenue"] == [1000.0, 1090.0, 1250.0]
    assert f["fcf"] == [None, 150.0, 200.0]
    assert f["cash"] == [None, None, 400.0]
    assert f["diluted_shares"] == [None, None, 100.0]
    assert set(f["sources"]["revenue"]) == {
        "us-gaap/Revenues", "us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax"}


def test_financials_without_facts_raises():
    with pytest.raises(ed.EdgarError):
        ed.financials({"facts": {}})


def test_lookup():
    tickers = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
               "1": {"cik_str": 1067983, "ticker": "BRK-B", "title": "BERKSHIRE HATHAWAY INC"}}
    assert ed.lookup("aapl", tickers)["cik"] == 320193
    assert ed.lookup("BRK.B", tickers)["cik"] == 1067983
    with pytest.raises(ed.EdgarError):
        ed.lookup("NOPE", tickers)


def test_filings_builds_archive_urls():
    subs = {"cik": "320193", "filings": {"recent": {
        "form": ["10-Q", "10-K", "8-K"],
        "accessionNumber": ["0000320193-24-000081", "0000320193-24-000123", "0000320193-24-000200"],
        "primaryDocument": ["q.htm", "aapl-20240928.htm", "e.htm"],
        "filingDate": ["2024-08-02", "2024-11-01", "2024-11-05"],
        "reportDate": ["2024-06-29", "2024-09-28", ""],
    }}}
    out = ed.filings(subs, "10-K", 5)
    assert out == [{"form": "10-K", "filed": "2024-11-01", "period": "2024-09-28",
                    "url": "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm"}]


def test_user_agent_required(monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    with pytest.raises(ed.EdgarError, match="SEC_USER_AGENT"):
        ed._user_agent()
    monkeypatch.setenv("SEC_USER_AGENT", "no contact")
    with pytest.raises(ed.EdgarError):
        ed._user_agent()
