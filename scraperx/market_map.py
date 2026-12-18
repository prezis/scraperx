"""Offline catalog of index names, provider tickers and related instruments.

A family describes exposure only. Two listings in the same family may have
different sessions, currencies, underlying contracts and prices.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from urllib.parse import quote

# Keep spellings, punctuation and contract selectors intact. Each listing is
# scoped to a provider. The non-TV namespaces below are local catalog labels.
_PLATFORMS = {"XTB": "xtb", "XM": "xm", "YAHOO": "yahoo", "OANDA_API": "oanda-api", "CME_ROOT": "cme"}
_SOURCES = {
    "XTB": "https://www.xtb.com/int/margin_table.pdf",
    "XM": "https://www.xm.com/equity-indices",
    "OANDA_API": "https://developer.oanda.com/rest-live-v20/account-ep/",
    "CME_ROOT": "https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html",
}

# Instrument kind -> exact provider identifiers, grouped by underlying.
_FAMILIES = {
    "S&P 500": {
        "index": "SP:SPX YAHOO:^GSPC",
        "cfd": "OANDA:SPX500USD OANDA_API:SPX500_USD PEPPERSTONE:US500 BLACKBULL:US500 "
        "BLACKBULL:US500.F VANTAGE:SP500 FOREXCOM:SPX500 CAPITALCOM:SPX500 XTB:US500 XM:US500Cash",
        "root": "CME_ROOT:ES CME_ROOT:MES",
        "futures": "CME_MINI:ES1! CME_MINI:MES1! YAHOO:ES=F",
        "etf": "AMEX:SPY AMEX:IVV AMEX:VOO",
    },
    "Nasdaq-100": {
        "index": "NASDAQ:NDX YAHOO:^NDX",
        "cfd": "OANDA:NAS100USD OANDA_API:NAS100_USD PEPPERSTONE:NAS100 CAPITALCOM:NAS100 XTB:US100 XM:US100Cash",
        "root": "CME_ROOT:NQ CME_ROOT:MNQ",
        "futures": "CME_MINI:NQ1! CME_MINI:MNQ1! YAHOO:NQ=F",
        "etf": "NASDAQ:QQQ",
    },
    "Nasdaq Composite": {"index": "NASDAQ:IXIC YAHOO:^IXIC"},
    "Dow Jones Industrial Average": {
        "index": "DJ:DJI YAHOO:^DJI",
        "cfd": "OANDA:US30USD OANDA_API:US30_USD PEPPERSTONE:US30 XTB:US30 XM:US30Cash",
        "root": "CME_ROOT:YM CME_ROOT:MYM",
        "futures": "CBOT_MINI:YM1! CBOT_MINI:MYM1! YAHOO:YM=F",
        "etf": "AMEX:DIA",
    },
    "Russell 2000": {
        "index": "FTSE:RUT CBOEFTSE:RUT YAHOO:^RUT",
        "cfd": "PEPPERSTONE:US2000 OANDA_API:US2000_USD XTB:US2000 XM:US2000Cash",
        "root": "CME_ROOT:RTY CME_ROOT:M2K",
        "futures": "CME_MINI:RTY1! CME_MINI:M2K1! YAHOO:RTY=F",
        "etf": "AMEX:IWM",
    },
    "Cboe Volatility Index": {"index": "CBOE:VIX YAHOO:^VIX"},
    "DAX": {"index": "XETR:DAX YAHOO:^GDAXI", "cfd": "PEPPERSTONE:GER40 XTB:DE40 XM:GER40Cash"},
    "FTSE 100": {
        "index": "FTSE:UKX YAHOO:^FTSE",
        "cfd": "PEPPERSTONE:UK100 XTB:UK100 XM:UK100Cash OANDA_API:UK100_GBP",
    },
    "CAC 40": {
        "index": "EURONEXT:PX1 YAHOO:^FCHI",
        "cfd": "PEPPERSTONE:FRA40 XTB:FRA40 XM:FRA40Cash OANDA_API:FR40_EUR",
    },
    "EURO STOXX 50": {"index": "TVC:SX5E YAHOO:^STOXX50E", "cfd": "XTB:EU50 XM:EU50Cash"},
    "Nikkei 225": {
        "index": "TVC:NI225 YAHOO:^N225",
        "cfd": "PEPPERSTONE:JPN225 XTB:JP225 XM:JP225Cash OANDA_API:JP225_USD",
    },
    "WIG20": {"index": "GPW:WIG20", "futures": "GPW:FW201!", "cfd": "XTB:W20 XM:POL20Cash"},
}

_NAMES = {
    "S&P 500": ("S&P500", "SP500", "SP 500", "Standard & Poor's 500"),
    "Nasdaq-100": ("NASDAQ 100", "NASDAQ100", "NASDAQ"),
    "Nasdaq Composite": ("NASDAQ",),
    "Dow Jones Industrial Average": ("Dow Jones", "Dow 30", "DJIA"),
    "Russell 2000": ("Russell2000",),
    "DAX": ("DAX40", "DAX 40"),
    "FTSE 100": ("FTSE100",),
    "CAC 40": ("CAC40",),
    "EURO STOXX 50": ("EUROSTOXX50", "EURO STOXX50"),
    "Nikkei 225": ("Nikkei225",),
    "WIG20": ("WIG 20",),
}


@dataclass(frozen=True)
class Listing:
    family: str
    kind: str
    provider: str
    ticker: str

    @property
    def code(self) -> str:
        return f"{self.provider}:{self.ticker}"

    @property
    def platform(self) -> str:
        return _PLATFORMS.get(self.provider, "tradingview")

    @property
    def source(self) -> str:
        if self.provider == "YAHOO":
            return f"https://finance.yahoo.com/quote/{quote(self.ticker, safe='')}/"
        if self.provider == "XTB" and self.ticker == "US500":
            return "https://www.xtb.com/en/indices/us500"
        if self.provider == "XM" and self.ticker in {"POL20Cash", "EU50Cash"}:
            return "https://www.xm.com/assets/pdf/new/docs/XMAU-Product-Disclosure-Statement.pdf#page=36"
        if self.provider in _SOURCES:
            return _SOURCES[self.provider]
        return f"https://www.tradingview.com/symbols/{self.provider}-{quote(self.ticker, safe='')}/"

    def describe(self) -> dict:
        return {
            "family": self.family,
            "kind": self.kind,
            "provider": self.provider,
            "platform": self.platform,
            "ticker": self.ticker,
            "id": self.code,
            "source": self.source,
            "tv_symbol": self.code if self.platform == "tradingview" else None,
        }


LISTINGS = tuple(
    Listing(family, kind, *code.split(":"))
    for family, products in _FAMILIES.items()
    for kind, identifiers in products.items()
    for code in identifiers.split()
)

# Only documented/observed desktop identities. Never strip an arbitrary suffix.
_DELAYED = {
    "SP_DLY:SPX": "SP:SPX",
    "CME_MINI_DL:ES1!": "CME_MINI:ES1!",
    "NASDAQ_DLY:NDX": "NASDAQ:NDX",
    "CBOE_DLY:VIX": "CBOE:VIX",
}
NON_TV_PROVIDERS = frozenset(_PLATFORMS)


def ticker_listings(key: str) -> list[Listing]:
    """Return only literal ticker matches, excluding related instruments."""
    code = _DELAYED.get(key, key)
    return [r for r in LISTINGS if code in (r.ticker.upper(), r.code.upper())]


def named_families(key: str) -> set[str]:
    """Recognize explicit family names and aliases, including ambiguous names."""
    return {
        name for name in _FAMILIES if key == name.upper() or key in {alias.upper() for alias in _NAMES.get(name, ())}
    }


def lookup(query: str, *, provider: str = "", platform: str = "", kind: str = "", related: bool = False) -> dict:
    """Match an identifier literally, or display listings for an underlying name."""
    key = query.strip().upper()
    names = named_families(key)
    exact = ticker_listings(key)
    expand = bool(names) or related
    families = names | {r.family for r in exact}
    matches = [
        r
        for r in (LISTINGS if expand else exact)
        if r.family in families
        and (not provider or r.provider == provider.upper())
        and (not platform or r.platform == platform.lower())
        and (not kind or r.kind == kind.lower())
    ]
    found = sorted({r.family for r in matches})
    if not matches:
        status = "not_found"
    elif len(found) > 1 or (len(matches) > 1 and not expand):
        status = "ambiguous"
    else:
        status = "family" if expand else "exact"
    records = [r.describe() for r in matches]
    if key in _DELAYED:
        for record in records:
            if record["id"] == _DELAYED[key]:
                record["tv_symbol"] = key
    return {
        "query": query,
        "status": status,
        "families": found,
        "feed": "delayed" if key in _DELAYED else "unspecified",
        "count": len(matches),
        "distinct_tickers": len({r.ticker.upper() for r in matches}),
        "matches": records,
    }


def compare(left: str, right: str) -> dict:
    """Compare catalog identities without implying that prices or sessions match."""
    a, b = lookup(left), lookup(right)
    if not a["count"] or not b["count"]:
        relation = "unknown"
    elif a["status"] != "exact" or b["status"] != "exact":
        relation = "ambiguous"
    elif a["matches"][0]["id"] == b["matches"][0]["id"]:
        relation = "same_identifier" if a["feed"] == b["feed"] else "delivery_variant"
    elif a["families"] == b["families"]:
        relation = "related"
    else:
        relation = "different"
    return {"relationship": relation, "left": a, "right": b}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scraperx market-map", description=__doc__, allow_abbrev=False)
    query = parser.add_mutually_exclusive_group(required=True)
    query.add_argument("query", nargs="?", help="Index name, ticker or PROVIDER:TICKER")
    query.add_argument("--list", action="store_true", help="Show catalog counts per underlying")
    parser.add_argument("--compare", help="Compare with another identifier, without fetching prices")
    parser.add_argument("--related", action="store_true", help="Expand a ticker to its family before filtering")
    parser.add_argument("--provider", "--broker", default="", help="Provider namespace, e.g. OANDA or XTB")
    parser.add_argument("--platform", default="", choices=sorted({r.platform for r in LISTINGS}))
    parser.add_argument("--kind", default="", choices=sorted({r.kind for r in LISTINGS}))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    filters = {"provider": args.provider, "platform": args.platform, "kind": args.kind}
    if args.compare is not None:
        if args.list or args.related or any(filters.values()):
            parser.error("--compare requires two identifiers without filters")
        comparison = compare(args.query, args.compare)
        relation = comparison["relationship"]
        if args.json:
            print(json.dumps(comparison))
        else:
            print(relation)
            for side in ("left", "right"):
                item = comparison[side]
                print(item["query"], item["status"], item["feed"], ", ".join(r["id"] for r in item["matches"]))
        return 2 if relation in {"unknown", "ambiguous"} else 0
    if args.list:
        if args.related:
            parser.error("--related needs a ticker")
        rows = []
        for family in _FAMILIES:
            info = lookup(family, **filters)
            if info["count"]:
                rows.append({"family": family, "count": info["count"], "distinct_tickers": info["distinct_tickers"]})
        if args.json:
            print(json.dumps(rows))
        else:
            print("Entries   Tickers  Family")
            for row in rows:
                print(f"{row['count']:8} {row['distinct_tickers']:8}  {row['family']}")
        return 0 if rows else 1

    result = lookup(args.query, related=args.related, **filters)
    if args.json:
        print(json.dumps(result))
    else:
        print(result["status"], f"entries={result['count']} distinct_tickers={result['distinct_tickers']}")
        if result["feed"] == "delayed":
            print(f"Delayed Desktop identifier {args.query}")
        for row in result["matches"]:
            print(f"{row['id']:25} {row['platform']:12} {row['kind']:9} {row['family']}")
    return 0 if result["count"] else 1
