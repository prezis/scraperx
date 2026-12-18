"""Public instrument specifications. No accounts, search URLs or price feeds."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from http.client import HTTPSConnection
from urllib.parse import urlsplit

SOURCES = {
    "FTMO": "https://ftmo.com/wp-json/ftmo/symbols",
    "TOPSTEP": "https://help.topstep.com/en/articles/8284206-when-and-what-products-can-i-trade",
    "THE5ERS": "https://the5ers.com/futures-faqs/trading-instruments/",
    "THE5ERS_CFD": "https://the5ers.com/asset-specifications/",
    "XTB": "https://www.xtb.com/int/indices",
    "XSTOCKS": "https://api.kraken.com/0/public/AssetPairs?aclass_base=tokenized_asset",
}
ISSUER = "https://api.xstocks.fi/api/v2/public/assets/"
MAX_BYTES = 2_000_000
SYMBOL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,30}")
_XSTOCK = re.compile(r"[A-Z0-9][A-Z0-9.]{0,13}x")
_ISIN = re.compile("[A-Z]{2}[A-Z0-9]{9}[0-9]")


def read_public(url: str) -> str:
    """Only contact fixed directories or an issuer path from a verified Kraken base."""
    if url not in SOURCES.values() and not (url.startswith(ISSUER) and _XSTOCK.fullmatch(url[len(ISSUER) :])):
        raise ValueError("Unsupported market source")
    target = urlsplit(url)
    conn = HTTPSConnection(target.hostname, timeout=8)
    try:
        path = target.path + ("?" + target.query if target.query else "")
        conn.request("GET", path, headers={"User-Agent": "ScraperX/1.0 public instrument lookup"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Directory unavailable")
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("Oversized market response")
        return body.decode("utf-8")
    finally:
        conn.close()


def _clean(value: str) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 140 and value.isprintable() and not set("<>") & set(value)


def _add(rows: dict, ticker: str, name: str, kind: str, family: str, **details) -> None:
    if not (isinstance(ticker, str) and SYMBOL.fullmatch(ticker) and _clean(name) and _clean(family)):
        raise ValueError("Invalid market specification")
    key = ticker.upper()
    record = dict(ticker=ticker, name=name, kind=kind, family=family, **details)
    if key in rows and rows[key] != record:
        raise ValueError("Conflicting listings")
    rows[key] = record


# Use a shared family only for an explicitly known underlying. Never derive
# product identity by stripping a suffix or using a substring of a name.
_INDICES = {
    "US500": "S&P 500",
    "US100": "Nasdaq-100",
    "US30": "Dow Jones Industrial Average",
    "US2000": "Russell 2000",
    "GER40": "DAX",
    "DE40": "DAX",
    "JP225": "Nikkei 225",
    "UK100": "FTSE 100",
    "FRA40": "CAC 40",
    "EU50": "EURO STOXX 50",
    "W20": "WIG20",
    "SPA35": "Spain 35",
    "SPN35": "Spain 35",
}
_ROOTS = {
    "ES": "S&P 500",
    "MES": "S&P 500",
    "NQ": "Nasdaq-100",
    "MNQ": "Nasdaq-100",
    "YM": "Dow Jones Industrial Average",
    "MYM": "Dow Jones Industrial Average",
    "RTY": "Russell 2000",
    "M2K": "Russell 2000",
    "NKD": "Nikkei 225",
}
_EQUITIES = {
    "SPY": "S&P 500",
    "VOO": "S&P 500",
    "IVV": "S&P 500",
    "QQQ": "Nasdaq-100",
    "IWM": "Russell 2000",
    "DIA": "Dow Jones Industrial Average",
    "NVDA": "NVIDIA",
}


def _ftmo(text: str) -> dict:
    rows = {}
    for item in json.loads(text)["data"]["symbols"]:
        if item.get("region") != "global":
            continue
        asset, code, name = item["assetClass"], item["code"], item["name"]
        if asset not in {"Forex", "Exotics", "Cash CFD", "Metals CFD", "Equities CFD", "Crypto CFD"}:
            continue
        if (
            type(item.get("id")) is not int
            or item["id"] <= 0
            or type(item.get("contractSize")) not in (int, float)
            or not item["contractSize"] > 0
            or code != item["displayCode"]
        ):
            continue
        family = name.removesuffix(", Spot CFD")
        if asset == "Cash CFD" and code.endswith(".cash"):
            expected = _INDICES.get(code[:-5])
            if expected and family.removesuffix(" Index").lower().replace("-", " ") not in {
                expected.lower().replace("-", " "),
                {"FRA40": "france 40", "GER40": "german 40", "JP225": "japan 225"}.get(code[:-5]),
            }:
                continue
            family = expected or family
        elif asset == "Equities CFD":
            if code == "NVDA" and "NVIDIA" not in name.upper():
                continue
            family = _EQUITIES.get(code, family)
        kind = "fx" if asset in {"Forex", "Exotics"} else "cfd"
        _add(rows, code, name, kind, family, category=asset, instrument_id=str(item["id"]))
    return rows


def _xtb(text: str) -> dict:
    # The directory embeds JS object literals. Match fields inside one bounded
    # object, never execute code or combine fields from different instruments.
    rows = {}
    for block in re.findall(r"\{([^{}]{1,1600})\}", text):
        props = re.findall(r"'(\w+)'\s*:\s*'([^'\n]{0,160})'", block)
        obj = dict(props)
        if obj.get("ipaxInstrumentType") != "cfd" or obj.get("type") != "indices" or len(props) != len(obj):
            continue
        ticker = obj.get("ticker", "")
        if (
            not re.fullmatch("[A-Z0-9]{2,15}", ticker)
            or obj.get("name") != ticker
            or obj.get("url") != "//www.xtb.com/int/indices/" + ticker.lower()
            or not obj.get("ipaxInstrumentId", "").isdigit()
            or not re.fullmatch(r"\d+_" + ticker + r"_\d+", obj.get("symbol", ""))
        ):
            continue
        family = _INDICES.get(ticker, "XTB " + ticker)
        _add(rows, ticker, family, "cfd", family, instrument_id=obj["ipaxInstrumentId"])
    return rows


class _Tables(HTMLParser):
    """Extract cells only from table rows, ignoring surrounding prose and scripts."""

    def __init__(self):
        super().__init__()
        self.tables = []
        self.table = self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = self.cell = None
        elif tag == "table" and self.table is not None:
            if self.table:
                self.tables.append(self.table)
            self.table = self.row = self.cell = None


def _futures(text: str, provider: str) -> dict:
    parser = _Tables()
    parser.feed(text)
    parser.close()
    rows = {}
    for header, *body in parser.tables:
        if provider == "TOPSTEP" and header and re.fullmatch(r"CME [A-Za-z /]+ Futures", header[0]):
            for row in body:
                for cell in row:
                    match = re.fullmatch(r"(.+?) \(([A-Z0-9]{1,6})\)\*?", cell)
                    if match:
                        name, code = match.groups()
                        _add(rows, code, name, "root", _ROOTS.get(code, name), category=header[0])
        if provider == "THE5ERS" and header[:4] in (
            ["Ticker", "Ticker BA (Continuous)", "Asset Name", "Exchange"],
            ["Ticker CME", "Ticker BA (Continuous)", "Asset Name", "Exchange"],
        ):
            for row in body:
                if len(row) != 7:
                    continue
                root, series, name, venue = row[:4]
                if (
                    not re.fullmatch("[A-Z0-9]{1,8}", root)
                    or series != root + "FUT"
                    or venue not in {"CME", "CBOT", "COMEX", "NYMEX"}
                ):
                    continue
                family = _ROOTS.get(root, name)
                _add(rows, root, name, "root", family, exchange=venue)
                _add(rows, series, name, "futures", family, exchange=venue, root=root)
    return rows


def _kraken(text: str) -> dict:
    data = json.loads(text)
    if data["error"] != []:
        raise ValueError("Kraken directory error")
    rows = {}
    for pair, product in data["result"].items():
        base = product.get("base", "")
        if (
            product.get("aclass_base") == "tokenized_asset"
            and _XSTOCK.fullmatch(base)
            and product.get("quote") == "ZUSD"
            and product.get("status") == "online"
            and pair == product.get("altname") == base + "USD"
            and product.get("wsname") == base + "/USD"
        ):
            _add(rows, base, pair, "xstock", base)
    return rows


def directory(provider: str) -> dict:
    """Load public specifications, returning only fields needed for identity."""
    text = read_public(SOURCES[provider])
    adapters = {"FTMO": _ftmo, "XTB": _xtb, "XSTOCKS": _kraken, "THE5ERS_CFD": _five_cfd}
    rows = adapters[provider](text) if provider in adapters else _futures(text, provider)
    if not rows:
        raise ValueError("No valid market rows")
    return rows


def _valid_isin(code: str) -> bool:
    if not isinstance(code, str) or not _ISIN.fullmatch(code):
        return False
    digits = "".join(str(int(char, 36)) for char in code)
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char) * (2 if index % 2 else 1)
        total += value // 10 + value % 10
    return total % 10 == 0


def confirm_xstock(candidate: dict) -> dict:
    """Cross-check the venue's exact symbol and issuer instrument identifiers."""
    symbol = candidate["ticker"]
    if not _XSTOCK.fullmatch(symbol):
        raise ValueError("Invalid xStock identifier")
    url = ISSUER + symbol
    data = json.loads(read_public(url))
    underlying = data["underlying"]
    base = data["underlyingSymbol"]
    isin, base_isin = data["isin"], data["underlyingIsin"]
    if (
        data["symbol"] != symbol
        or data["isTradingHalted"] is not False
        or base != symbol[:-1]
        or base != underlying["symbol"]
        or base_isin != underlying["isin"]
        or isin == base_isin
        or not _valid_isin(isin)
        or not _valid_isin(base_isin)
        or not SYMBOL.fullmatch(base)
        or not _clean(data["name"])
        or not data["name"].endswith(" xStock")
    ):
        raise ValueError("Inconsistent issuer metadata")
    networks = set()
    for entry in data["deployments"]:
        if not entry.get("address") or not _clean(entry["network"]):
            raise ValueError("Invalid token deployment")
        networks.add(entry["network"])
    if not networks:
        raise ValueError("No deployment")
    return dict(
        candidate,
        name=data["name"],
        family=_EQUITIES.get(base, "Underlying " + base),
        underlying=base,
        isin=isin,
        underlying_isin=base_isin,
        networks=sorted(networks),
        issuer_source=url,
    )


def _five_cfd(text: str) -> dict:
    """Read the structured specifications from the firm's public asset page."""
    rows = {}
    groups = {
        "NAS100": "Nasdaq-100",
        "SP500": "S&P 500",
        "DAX40": "DAX",
        "JPN225": "Nikkei 225",
        "US30": "Dow Jones Industrial Average",
        "UK100": "FTSE 100",
    }
    for raw in re.findall(r"<script[^>]*>self\.__next_f\.push\((.*?)\)</script>", text, re.S):
        frame = json.loads(raw)
        if len(frame) < 2 or not isinstance(frame[1], str):
            continue
        for found in re.finditer(r'\{"id":"category-\d+","label":"Indices","assets":', frame[1]):
            category, _ = json.JSONDecoder().raw_decode(frame[1], found.start())
            for asset in category["assets"]:
                code = asset["name"]
                fields = {p["label"]: p["value"] for p in asset["specifications"]}
                if fields.get("Contract Size") and asset["tradingHours"]:
                    family = groups.get(code, "The5ers " + code)
                    _add(rows, code, family, "cfd", family, category="Indices")
    return rows
