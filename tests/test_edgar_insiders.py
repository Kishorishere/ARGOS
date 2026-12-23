"""Insider open-market activity as known on a past date (BRAIN_V3_INVESTIGATION.md, change 4.7). Offline."""
import pytest

from argos.data import edgar

XML = """<ownershipDocument><periodOfReport>2026-05-01</periodOfReport>
<reportingOwner><reportingOwnerId><rptOwnerName>Doe Jane</rptOwnerName></reportingOwnerId>
<reportingOwnerRelationship><isDirector>1</isDirector></reportingOwnerRelationship></reportingOwner>
<nonDerivativeTable><nonDerivativeTransaction><securityTitle><value>Common Stock</value></securityTitle>
<transactionDate><value>2026-04-30</value></transactionDate>
<transactionCoding><transactionFormType>4</transactionFormType><transactionCode>P</transactionCode></transactionCoding>
<transactionAmounts><transactionShares><value>1000</value></transactionShares><transactionPricePerShare><value>50</value></transactionPricePerShare>
<transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
</nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>"""


def test_form4_parser_reads_the_transaction_code():
    (ev,) = edgar._parse_form4_xml(XML, "VVV", "0001", "2026-05-01", "u")
    assert ev.transaction_code == "P" and ev.direction == "A" and ev.transaction_shares == 1000


def _ev(owner, code, shares=100.0, price=10.0):
    return edgar.Form4Event("VVV", "2026-05-01", None, owner, None, False, True, False, "2026-04-30",
                            shares, price, "A" if code == "P" else "D", "Common Stock", "a", "u", code)


@pytest.fixture
def index(monkeypatch):
    seen = {}
    monkeypatch.setattr(edgar, "ticker_to_cik", lambda t: 7)
    monkeypatch.setattr(edgar, "_submissions", lambda cik: {"filings": {"recent": {
        "form": ["4", "4", "10-Q", "4"], "filingDate": ["2026-05-20", "2026-05-01", "2026-04-15", "2025-11-03"],
        "accessionNumber": ["a", "b", "c", "d"]}}})

    def fake(ticker, limit=10, max_fetch=20, filed_from=None, filed_to=None, stats=None):
        seen.update(filed_from=filed_from, filed_to=filed_to, max_fetch=max_fetch)
        if stats is not None:
            stats["failed"] = seen.get("fail", 0)
        return [_ev("Doe Jane", "P", 1000, 50.0), _ev("Doe Jane", "P", 500, 50.0), _ev("Roe Rick", "S"),
                _ev("Poe Pat", "S"), _ev("Roe Rick", "S"), _ev("Moe Max", "A"), _ev("Moe Max", "F")]
    monkeypatch.setattr(edgar, "recent_form4s", fake)
    return seen


def test_insider_activity_counts_open_market_trades_filed_before_the_date(index):
    a = edgar.insider_activity("VVV", "2026-06-01", days=90)
    assert index == {"filed_from": "2026-03-03", "filed_to": "2026-05-31", "max_fetch": 2}
    assert a["purchases"] == 2 and a["buyers"] == 1 and a["purchase_value_usd"] == pytest.approx(75_000.0)
    assert a["sales"] == 3 and a["sellers"] == 2 and a["form4_filings"] == 2 and a["window_days"] == 90


def test_no_insider_record_when_the_index_does_not_reach_back_that_far(index):
    assert edgar.insider_activity("VVV", "2025-12-01", days=90) is None     # window starts 2025-09-02, index starts 2025-11-03


def test_unreadable_filings_are_reported_not_counted_as_no_trade(index):
    from argos.learn.base_rates import insider_text
    index["fail"] = 1
    a = edgar.insider_activity("VVV", "2026-06-01", days=90)
    assert a["unreadable"] == 1
    assert "1 of 2 filings could not be read" in insider_text(a)
    index["fail"] = 0
    assert "could not be read" not in insider_text(edgar.insider_activity("VVV", "2026-06-01", days=90))


def test_recent_form4s_reads_each_filings_own_xml(monkeypatch):
    # found 2026-12-11: the reader always asked for primary_doc.xml; Amazon's filings are named
    # wk-form4_<n>.xml, so every fetch 404'd and the reader returned nothing, silently
    asked = []

    class R:
        text = XML

    def get(url, host="www.sec.gov"):
        asked.append(url)
        if not url.endswith("/wk-form4_178.xml"):
            raise RuntimeError("404")
        return R()
    monkeypatch.setattr(edgar, "ticker_to_cik", lambda t: 7)
    monkeypatch.setattr(edgar, "_submissions", lambda cik: {"filings": {"recent": {
        "form": ["4"], "filingDate": ["2026-05-20"], "accessionNumber": ["0001-26-000022"],
        "primaryDocument": ["xslF345X06/wk-form4_178.xml"]}}})
    monkeypatch.setattr(edgar, "_cache_read_text", lambda path, ttl: None)
    monkeypatch.setattr(edgar, "_cache_write_text", lambda path, text: None)
    monkeypatch.setattr(edgar, "_get", get)
    stats = {}
    ev = edgar.recent_form4s("VVV", limit=10, max_fetch=5, stats=stats)
    assert asked == ["https://www.sec.gov/Archives/edgar/data/7/000126000022/wk-form4_178.xml"]
    assert len(ev) == 1 and ev[0].transaction_code == "P" and stats == {"failed": 0}
