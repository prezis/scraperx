"""Instrument identity tests, with no quote or search requests."""

import json
import sys

import pytest

from scraperx import market_map as mm
from scraperx.tv_symbol_resolver import auto_detect_asset_class, resolve_symbol


def ids(result):
    return {r["id"] for r in result["matches"]}


def test_sp500_family_is_not_an_execution_symbol():
    result = mm.lookup("S&P 500")
    assert result["status"] == "family"
    assert result["families"] == ["S&P 500"]
    assert {
        "SP:SPX",
        "YAHOO:^GSPC",
        "AMEX:SPY",
        "CME_MINI:ES1!",
        "CME_MINI:MES1!",
        "XTB:US500",
        "XM:US500Cash",
        "PEPPERSTONE:US500",
        "OANDA:SPX500USD",
    } <= ids(result)
    assert ids(result) == ids(mm.lookup("sp500"))
    assert len(ids(result)) == result["count"] > result["distinct_tickers"]
    assert mm.lookup("S&P500", kind="etf")["count"] >= 2


def test_exact_ticker_is_scoped_before_family_expansion():
    result = mm.lookup("us500")
    assert result["status"] == "ambiguous"
    assert {"XTB:US500", "PEPPERSTONE:US500"} <= ids(result)
    assert "SP:SPX" not in ids(result)
    assert ids(mm.lookup("XTB:US500")) == {"XTB:US500"}
    assert mm.lookup("XTB:US500")["matches"][0]["tv_symbol"] is None
    assert mm.lookup("XTB:US500", provider="pepperstone")["count"] == 0
    assert mm.lookup("XTB:US500", platform="tradingview")["count"] == 0
    assert ids(mm.lookup("us500", provider="pepperstone")) == {"PEPPERSTONE:US500"}
    assert ids(mm.lookup("XTB:US500", related=True, kind="index", platform="tradingview")) == {"SP:SPX"}
    assert mm.lookup("UNKNOWN:US500", related=True)["count"] == 0


@pytest.mark.parametrize(
    "query, family",
    [
        ("^GSPC", "S&P 500"),
        ("OANDA:SPX500USD", "S&P 500"),
        ("ES=F", "S&P 500"),
        ("US100Cash", "Nasdaq-100"),
        ("NASDAQ:IXIC", "Nasdaq Composite"),
        ("^NDX", "Nasdaq-100"),
        ("YM1!", "Dow Jones Industrial Average"),
        ("US2000", "Russell 2000"),
        ("XTB:DE40", "DAX"),
        ("^FTSE", "FTSE 100"),
        ("FRA40Cash", "CAC 40"),
        ("EU50", "EURO STOXX 50"),
        ("^N225", "Nikkei 225"),
        ("GPW:WIG20", "WIG20"),
        ("CBOE:VIX", "Cboe Volatility Index"),
    ],
)
def test_underlyings(query, family):
    assert mm.lookup(query)["families"] == [family]


def test_nasdaq_alone_is_ambiguous():
    result = mm.lookup("nasdaq")
    assert set(result["families"]) == {"Nasdaq-100", "Nasdaq Composite"}
    assert result["status"] == "ambiguous"
    assert "NASDAQ:IXIC" not in ids(mm.lookup("NASDAQ 100"))


@pytest.mark.parametrize(
    "query",
    ["US500.pro", "SPX.X", "UNKNOWN:SPX", "SPX500USDT", "ES2!", "S P X", "SP:SPX:SPX", "SP:SPX\nX", "SPY.P", ""],
)
def test_unsupported_variants_do_not_collapse_to_another_product(query):
    assert mm.lookup(query)["status"] == "not_found"


def test_catalog_integrity():
    assert len({r.code.upper() for r in mm.LISTINGS}) == len(mm.LISTINGS)
    for r in mm.LISTINGS:
        result = mm.lookup(r.code)
        assert ids(result) == {r.code}
        assert result["status"] == "exact"
        item = result["matches"][0]
        assert item["source"].startswith("https://")
        assert item["tv_symbol"] == (r.code if r.platform == "tradingview" else None)
        assert r.code in ids(mm.lookup(r.family, related=True))


@pytest.mark.parametrize("requested,listed", [("SP_DLY:SPX", "SP:SPX"), ("CME_MINI_DL:ES1!", "CME_MINI:ES1!")])
def test_delayed_identity_is_preserved(requested, listed):
    result = mm.lookup(requested)
    assert result["feed"] == "delayed"
    assert result["query"] == requested
    assert ids(result) == {listed}
    assert mm.lookup("UNKNOWN_DL:SPX")["status"] == "not_found"


@pytest.mark.parametrize(
    "symbol,asset,provider",
    [
        ("SPX", "index", "SP"),
        ("NDX", "index", "NASDAQ"),
        ("DJI", "index", "DJ"),
        ("DAX", "index", "XETR"),
        ("ES1!", "futures", "CME_MINI"),
        ("NQ1!", "futures", "CME_MINI"),
        ("MES1!", "futures", "CME_MINI"),
        ("YM1!", "futures", "CBOT_MINI"),
        ("SPX500USD", "cfd", "OANDA"),
        ("US30USD", "cfd", "OANDA"),
        ("NAS100USD", "cfd", "OANDA"),
        ("SPY", "equity", "AMEX"),
    ],
)
def test_resolver_confines_known_symbols_to_their_listing(symbol, asset, provider):
    assert auto_detect_asset_class(symbol) == asset
    assert auto_detect_asset_class(f"{provider}:{symbol}") == asset
    res = resolve_symbol(symbol, no_cache=True, _probe_fn=lambda *_: ("resolved", ""))
    assert res.ok and res.tried == (provider,) and res.tv_symbol == f"{provider}:{symbol}"


@pytest.mark.parametrize(
    "symbol", ["US500", "SP500", "NASDAQ", "XTB:US500", "YAHOO:^GSPC", "^GSPC", "US500Cash", "ES=F"]
)
def test_resolver_does_not_probe_ambiguous_or_foreign_inputs(symbol):
    res = resolve_symbol(symbol, strict=True, no_cache=True, _probe_fn=lambda *_: pytest.fail("unexpected network"))
    assert not res.ok and not res.tried and "market-map" in res.error_msg


def test_explicit_venue_selection_and_cache_separation(tmp_path):
    db = str(tmp_path / "symbols.db")
    seen = []

    def probe(t, e):
        seen.append((t, e))
        return ("resolved", "")

    for name in ("PEPPERSTONE:US500", "BLACKBULL:US500", "SP_DLY:SPX", "SP:SPX"):
        res = resolve_symbol(name, db_path=db, _probe_fn=probe)
        assert res.tv_symbol == name and not res.was_cached
    assert resolve_symbol("US500", candidates=["PEPPERSTONE"], db_path=db, _probe_fn=probe).was_cached
    assert len(seen) == 4
    clash = resolve_symbol("US500", candidates=["PEPPERSTONE", "BLACKBULL"], no_cache=True, _probe_fn=probe)
    assert not clash.ok and not clash.tried


def test_market_cli(monkeypatch, capsys):
    from scraperx.__main__ import main

    monkeypatch.setenv("SCRAPERX_NO_SKILL_HINT", "1")
    monkeypatch.setattr(sys, "argv", ["scraperx", "market-map", "US500", "--json"])
    with pytest.raises(SystemExit) as done:
        main()
    assert done.value.code == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ambiguous"
    assert mm.main(["--list", "--json"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert sum(row["count"] for row in summary) == len(mm.LISTINGS)
    assert mm.main(["^GSPC", "--related", "--kind", "index"]) == 0
    assert "SP:SPX" in capsys.readouterr().out
    assert mm.main(["WAT:US500"]) == 1


@pytest.mark.parametrize(
    "left,right,status",
    [
        ("SP:SPX", "spx", "same_identifier"),
        ("SP_DLY:SPX", "SP:SPX", "delivery_variant"),
        ("XTB:US500", "PEPPERSTONE:US500", "related"),
        ("SP:SPX", "AMEX:SPY", "related"),
        ("ES1!", "MES1!", "related"),
        ("NASDAQ:IXIC", "NASDAQ:NDX", "different"),
        ("US500", "XTB:US500", "ambiguous"),
        ("SP500", "VANTAGE:SP500", "ambiguous"),
        ("SP:SPX", "FAKE:SPX", "unknown"),
    ],
)
def test_compare(left, right, status):
    assert mm.compare(left, right)["relationship"] == status
    assert mm.compare(right, left)["relationship"] == status


def test_compare_cli(capsys):
    assert mm.main(["PEPPERSTONE:US500", "--compare", "XTB:US500", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["relationship"] == "related"
    assert mm.main(["US500", "--compare", "XTB:US500"]) == 2
    assert mm.main(["US500", "--broker", "XTB"]) == 0
    assert "XTB:US500" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        mm.main(["--list", "--compare", "SPX"])


def test_forced_asset_class_cannot_silently_choose_other_product():
    result = resolve_symbol(
        "SPX500USD", asset_class="crypto", no_cache=True, _probe_fn=lambda *_: pytest.fail("wrong class")
    )
    assert result.status == "unsupported"
    assert not result.tried


def test_namespace_filter_is_not_a_tv_provider():
    result = resolve_symbol("TEST", candidates=["XTB"], no_cache=True, _probe_fn=lambda *_: pytest.fail("non-TV"))
    assert result.status == "unsupported"


def test_unknown_continuous_contract_can_be_classified_without_guessing_its_month():
    assert auto_detect_asset_class("ES2!") == "futures"
    assert auto_detect_asset_class("6E1!") == "futures"
    assert not ids(mm.lookup("ES2!"))
    assert ids(mm.lookup("ES")) == {"CME_ROOT:ES"}


def test_delayed_feed_in_cli_and_metadata(capsys):
    for name in ("NASDAQ_DLY:NDX", "CBOE_DLY:VIX"):
        result = mm.lookup(name)
        assert result["feed"] == "delayed"
        assert result["matches"][0]["tv_symbol"] == name
        assert mm.main([name]) == 0
        assert name in capsys.readouterr().out


def test_same_code_at_two_cfd_providers_is_ambiguous():
    assert ids(mm.lookup("SPX500")) == {"CAPITALCOM:SPX500", "FOREXCOM:SPX500"}
    result = resolve_symbol("SPX500", no_cache=True, _probe_fn=lambda *_: pytest.fail("unexpected network"))
    assert result.status == "ambiguous"
    assert not result.tried
