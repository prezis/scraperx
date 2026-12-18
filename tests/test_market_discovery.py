"""Market adapters use synthetic provider responses. Never contact a real broker."""

import json
import sqlite3
from contextlib import closing

import pytest

from scraperx import market_map as mm
from scraperx import market_sources as src
from scraperx import market_store as store
from scraperx.tv_symbol_resolver import resolve_symbol


def _ftmo(code="US500.cash", **changes):
    return {
        "id": 1,
        "assetClass": "Cash CFD",
        "name": "S&P 500 Index, Spot CFD",
        "code": code,
        "displayCode": code,
        "contractSize": 1,
        "region": "global",
        **changes,
    }


def _specs(*rows):
    return json.dumps({"data": {"symbols": list(rows)}})


def _pair(base="SPYx", **changes):
    pair = base + "USD"
    return json.dumps(
        {
            "error": [],
            "result": {
                pair: {
                    "base": base,
                    "aclass_base": "tokenized_asset",
                    "quote": "ZUSD",
                    "wsname": base + "/USD",
                    "altname": pair,
                    "status": "online",
                    **changes,
                }
            },
        }
    )


def _issuer(base="SPY", **changes):
    return json.dumps(
        {
            "name": base + " xStock",
            "symbol": base + "x",
            "isTradingHalted": False,
            "underlyingSymbol": base,
            "isin": "CH1436219716",
            "underlyingIsin": "US78462F1030",
            "underlying": {"symbol": base, "isin": "US78462F1030"},
            "deployments": [{"network": "Solana", "address": "unused-test-value"}],
            **changes,
        }
    )


@pytest.fixture
def public(monkeypatch):
    monkeypatch.delenv("SCRAPERX_MARKET_OFFLINE", raising=False)
    replies = {src.SOURCES["FTMO"]: _specs(_ftmo()), src.SOURCES["XSTOCKS"]: _pair(), src.ISSUER + "SPYx": _issuer()}
    calls = []

    def read(url):
        calls.append(url)
        assert url in replies
        if replies[url] is None:
            raise OSError("sensitive upstream error")
        return replies[url]

    monkeypatch.setattr(src, "read_public", read)
    return replies, calls


def test_no_unnecessary_requests(public, monkeypatch):
    _, calls = public
    assert mm.lookup("XTB:US500")["status"] == "exact"
    assert mm.lookup("TOPSTEP:MES", offline=True)["status"] == "not_found"
    for key in ["https://example.org", "x:FTMO:US500.cash", "FTMO:../../etc", "\u017fPX", "FAKE:US500"]:
        assert mm.lookup(key)["status"] == "not_found"
    monkeypatch.setenv("SCRAPERX_MARKET_OFFLINE", "1")
    assert mm.lookup("FTMO:US500.cash", refresh=True)["count"] == 0
    assert not calls and not store._path().exists()


def test_exact_confirmation_and_cache_expiry(public, monkeypatch, capsys):
    _, calls = public
    now = 1700000000
    monkeypatch.setattr(store.time, "time", lambda: now)
    result = mm.lookup("US500.cash", provider="ftmo")
    assert result["checks"] == {"FTMO": "verified"}
    (row,) = result["matches"]
    assert (row["id"], row["family"], row["tv_symbol"]) == ("FTMO:US500.cash", "S&P 500", None)
    assert row["source"] == src.SOURCES["FTMO"] and row["verified_at"].endswith("+00:00")
    assert store._path().stat().st_mode & 0o077 == 0
    assert mm.lookup("FTMO:US500.CASH")["checks"] == {"FTMO": "cached"}
    assert mm.lookup("FTMO:EXAMPLE")["checks"] == {"FTMO": "absent"}
    assert mm.compare("SP:SPX", "FTMO:US500.cash", offline=True)["relationship"] == "related"
    assert mm.main(["--list", "--platform", "ftmo", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["count"] == 1
    assert len(calls) == 1
    now += store.TTL
    assert not mm.lookup("FTMO:US500.cash", offline=True)["matches"]
    assert mm.lookup("FTMO:US500.cash")["checks"] == {"FTMO": "verified"}
    assert len(calls) == 2


def test_failed_refresh_blocks_old_snapshot(public, capsys):
    replies, calls = public
    key = "FTMO:US500.cash"
    assert mm.lookup(key)["count"] == 1
    replies[src.SOURCES["FTMO"]] = None
    assert mm.main([key, "--refresh", "--json"]) == 2
    output = capsys.readouterr().out
    assert "sensitive" not in output and json.loads(output)["status"] == "unavailable"
    assert mm.lookup(key, offline=True)["count"] == 0
    assert mm.lookup(key)["status"] == "unavailable" and len(calls) == 3
    replies[src.SOURCES["FTMO"]] = _specs(_ftmo())
    assert mm.lookup(key)["status"] == "exact"


def test_redefined_and_removed_products(public):
    replies, _ = public
    key = "FTMO:US500.cash"
    assert mm.lookup(key)["count"] == 1
    replies[src.SOURCES["FTMO"]] = _specs(_ftmo(id=2))
    assert mm.lookup(key, refresh=True)["checks"] == {"FTMO": "conflict"}
    assert not mm.lookup(key)["matches"]
    replies[src.SOURCES["FTMO"]] = _specs(_ftmo("EXAMPLE"))
    assert mm.lookup(key, refresh=True)["checks"] == {"FTMO": "absent"}
    assert not mm.lookup(key, offline=True)["matches"]


@pytest.mark.parametrize(
    "bad",
    [
        _specs(_ftmo(name="Some stock")),
        _specs(_ftmo(contractSize=0)),
        _specs(_ftmo(region="other")),
        _specs(_ftmo(displayCode="US50")),
        _specs(_ftmo(), _ftmo(id=5)),
        "not JSON",
        "{}",
    ],
)
def test_unconfirmed_specs_are_never_added(public, bad):
    public[0][src.SOURCES["FTMO"]] = bad
    assert mm.lookup("FTMO:US500.cash")["status"] == "unavailable"
    assert not mm.lookup("FTMO:US500.cash", offline=True)["count"]


def test_two_sources_and_etf_collision(public):
    _, calls = public
    result = mm.lookup("SPYx")
    assert result["status"] == "ambiguous"
    assert {r["id"] for r in result["matches"]} == {"AMEX:SPYX", "XSTOCKS:SPYx"}
    assert mm.lookup("SPYX", kind="xstock")["status"] == "exact"
    assert mm.lookup("SPYX", kind="etf")["matches"][0]["id"] == "AMEX:SPYX"
    (row,) = mm.lookup("XSTOCKS:spyx")["matches"]
    assert row["underlying"] == "SPY" and row["networks"] == ["Solana"]
    assert row["issuer_source"] == src.ISSUER + "SPYx" and row["kind"] == "xstock"
    assert mm.compare("XSTOCKS:SPYx", "AMEX:SPY")["relationship"] == "related"
    assert mm.compare("XSTOCKS:SPYx", "AMEX:SPYX")["relationship"] == "different"
    assert calls == [src.SOURCES["XSTOCKS"], src.ISSUER + "SPYx"]
    with closing(sqlite3.connect(store._path())) as db:
        assert "unused-test-value" not in " ".join(db.iterdump())


@pytest.mark.parametrize(
    "bad",
    [
        {"isTradingHalted": True},
        {"symbol": "SPYX"},
        {"underlyingSymbol": "SPX"},
        {"underlyingSymbol": "NVDA", "underlying": {"symbol": "NVDA", "isin": "US78462F1030"}},
        {"isin": "CH1436219717"},
        {"isin": "US78462F1030"},
        {"underlyingIsin": "US67066G1040"},
        {"deployments": []},
    ],
)
def test_xstock_rejects_issuer_mismatch(public, bad):
    public[0][src.ISSUER + "SPYx"] = _issuer(**bad)
    assert mm.lookup("XSTOCKS:SPYx")["status"] == "unavailable"
    assert mm.lookup("SPYX", offline=True)["status"] == "ambiguous"
    assert not mm.lookup("XSTOCKS:SPYx", offline=True)["matches"]


@pytest.mark.parametrize("bad", [{"status": "offline"}, {"aclass_base": "stock"}, {"altname": "OTHER"}])
def test_wrong_venue_record_skips_issuer(public, bad):
    replies, calls = public
    replies[src.SOURCES["XSTOCKS"]] = _pair(**bad)
    assert not mm.lookup("XSTOCKS:SPYx")["matches"]
    assert calls == [src.SOURCES["XSTOCKS"]]


def _table(*rows):
    return "<table>" + "".join("<tr><td>" + "</td><td>".join(row) + "</td></tr>" for row in rows) + "</table>"


def test_prop_firm_separation(public):
    replies, _ = public
    replies[src.SOURCES["TOPSTEP"]] = _table(["CME Equity Futures"], ["Micro E-mini S&P 500 (MES)"])
    replies[src.SOURCES["THE5ERS"]] = _table(
        ["Ticker CME", "Ticker BA (Continuous)", "Asset Name", "Exchange"],
        ["ES", "ESFUT", "E-mini S&P 500", "CME", "a", "b", "c"],
        ["MES", "ESFUT", "Wrong row", "CME", "a", "b", "c"],
    )
    group = {
        "id": "category-1",
        "label": "Indices",
        "assets": [
            {"name": "SP500", "specifications": [{"label": "Contract Size", "value": "1"}], "tradingHours": "example"}
        ],
    }
    data = json.dumps([1, json.dumps(group, separators=(",", ":"))])
    replies[src.SOURCES["THE5ERS_CFD"]] = "<script>self.__next_f.push(" + data + ")</script>"
    assert mm.lookup("TOPSTEP:MES")["matches"][0]["kind"] == "root"
    assert mm.lookup("THE5ERS:ESFUT")["matches"][0]["root"] == "ES"
    assert not mm.lookup("THE5ERS:MES")["matches"]
    assert mm.lookup("THE5ERS_CFD:SP500")["matches"][0]["kind"] == "cfd"
    assert mm.compare("TOPSTEP:MES", "THE5ERS:ESFUT")["relationship"] == "related"


def test_xtb_requires_one_coherent_record(public):
    replies, _ = public
    product = {
        "ipaxInstrumentType": "cfd",
        "type": "indices",
        "ticker": "SPA35",
        "name": "SPA35",
        "url": "//www.xtb.com/int/indices/spa35",
        "symbol": "1_SPA35_2",
        "ipaxInstrumentId": "3",
    }
    replies[src.SOURCES["XTB"]] = str(product)
    assert mm.lookup("XTB:SPA35")["matches"][0]["family"] == "Spain 35"
    replies[src.SOURCES["XTB"]] = str(dict(product, url="//example.org"))
    assert not mm.lookup("XTB:SPA35", refresh=True)["count"]


def test_tv_resolver_does_not_probe_a_token_or_broker(public):
    def probe(*args):
        pytest.fail("external listing sent to TV")

    replies, _ = public
    replies[src.SOURCES["XSTOCKS"]] = _pair("DEMOx")
    replies[src.ISSUER + "DEMOx"] = _issuer("DEMO")
    assert resolve_symbol("DEMOx", _probe_fn=probe).status == "unsupported"
    assert mm.lookup("XSTOCKS:DEMOx", offline=True)["count"] == 1
    assert resolve_symbol("FTMO:US500.cash", _probe_fn=probe).status == "unsupported"
    assert mm.lookup("FTMO:US500.cash", offline=True)["count"] == 1
    assert resolve_symbol("SPYX", no_cache=True, _probe_fn=probe).status == "ambiguous"


@pytest.mark.parametrize("url", ["http://example.org", src.ISSUER + "../test", src.ISSUER + "TESTx?query"])
def test_reject_non_directory_urls(url):
    with pytest.raises(ValueError):
        src.read_public(url)


@pytest.mark.parametrize("status", [302, 403, 200])
def test_reject_redirects_and_oversized_bodies(monkeypatch, status):
    class Connection:
        def __init__(self, *args, **kwargs):
            self.status = status

        def request(self, *args, **kwargs):
            pass

        def getresponse(self):
            return self

        def read(self, size):
            assert status == 200 and size == src.MAX_BYTES + 1
            return b"x" * size

        def close(self):
            pass

    monkeypatch.setattr(src, "HTTPSConnection", Connection)
    with pytest.raises(ValueError):
        src.read_public(src.SOURCES["FTMO"])


def test_canonical_token_never_falls_through_to_a_stock_on_error(public):
    replies, calls = public
    replies[src.SOURCES["XSTOCKS"]] = None
    result = resolve_symbol("NVDAx", _probe_fn=lambda *_: pytest.fail("wrong venue"))
    assert result.status == "unavailable" and calls == [src.SOURCES["XSTOCKS"]]
    assert (
        resolve_symbol("NVDAx", no_cache=True, _probe_fn=lambda *_: pytest.fail("wrong venue")).status == "unsupported"
    )


def test_unknown_bare_symbol_with_failing_directory_is_partial(public):
    replies, _ = public
    replies[src.SOURCES["FTMO"]] = _specs(_ftmo("DEMO"))
    replies[src.SOURCES["THE5ERS"]] = None
    replies[src.SOURCES["TOPSTEP"]] = _table(["CME Equity Futures"], ["Micro E-mini S&P 500 (MES)"])
    output = mm.lookup("DEMO")
    assert output["status"] == "partial"
    assert output["checks"] == {"FTMO": "verified", "TOPSTEP": "absent", "THE5ERS": "unavailable"}
    assert mm.lookup("FTMO:DEMO")["status"] == "exact"


def test_other_crypto_market_metrics_stay_distinct(public):
    for query, kind in [
        ("CD20", "crypto_index"),
        ("NCI", "crypto_index"),
        ("TOTAL2", "market_cap"),
        ("BTC.D", "dominance"),
    ]:
        assert mm.lookup(query)["matches"][0]["kind"] == kind
    assert not public[1]
