"""tv_symbol_resolver — TradingView symbol/exchange resolution with negative caching.

Uses the offline index catalog before the generic exchange sweep.
Checks one daily bar per candidate. A qualified input such as CBOE:VIX9D
selects that exchange exclusively. No credentials are requested.

Public API:

    from scraperx import resolve_symbol, SymbolResolution

    res = resolve_symbol("VIX9D")
    if res.ok:
        # use res.exchange — e.g. "CBOE"
        symbol_string = f"{res.exchange}:{res.symbol}"

CLI:
    scraperx tv-resolve VIX9D
    scraperx tv-resolve ZN --asset-class futures
    scraperx tv-resolve VIX9D --json
    scraperx tv-resolve VIX9D --candidates CBOE,TVC,INDEX --strict

Cache strategy (per (ticker,exchange) pair, in ~/.scraperx/social.db):
    status=resolved        → 7 day TTL  (symbol exists, has data)
    status=empty_no_data   → 6 hour TTL (provider returned an empty frame)
    status=not_found       → 24 hour TTL (explicit negative only)
    status=unavailable     → never cached (missing dependency or inconclusive probe)

Asset class → exchange priority (probe order):
    futures   CME, CBOT, COMEX, NYMEX, ICE
    vol       CBOE, TVC, INDEX
    fx        FX_IDC, OANDA, FOREXCOM
    equity    NASDAQ, NYSE, AMEX
    index     TVC, INDEX, CBOE, CRYPTOCAP
    crypto    BINANCE, COINBASE, KRAKEN, BYBIT, CRYPTOCAP
    cfd       OANDA, PEPPERSTONE, FOREXCOM, BLACKBULL, VANTAGE, CAPITALCOM

Auto-detection from ticker patterns: VIX*/SKEW/VVIX → vol, EURUSD/USDJPY → fx,
BTCUSDT/ETHUSDT → crypto, ZN/ZB/CL/GC → futures (CME-family heuristics), else
use the fallback exchange list.

Optional dependency: install the tv-resolve extra from the project checkout.
The tradingview-datafeed distribution provides the tvDatafeed import.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import re
import sqlite3
import sys
import threading
import time
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import asdict, dataclass
from typing import Literal

from scraperx.market_map import NON_TV_PROVIDERS, lookup, named_families, ticker_listings
from scraperx.market_sources import SOURCES

__all__ = [
    "EXCHANGE_PRIORITY",
    "AssetClass",
    "ResolverError",
    "SymbolResolution",
    "TvDatafeedNotInstalled",
    "auto_detect_asset_class",
    "main_tv_resolve",
    "resolve_symbol",
]


# ---------------------------------------------------------------------------
# Types & errors
# ---------------------------------------------------------------------------


AssetClass = Literal["futures", "vol", "fx", "equity", "index", "crypto", "cfd", "auto"]
ResolveStatus = Literal["resolved", "empty_no_data", "not_found", "cache_hit", "unavailable", "ambiguous", "unsupported"]


class ResolverError(Exception):
    """Base class for all resolver errors."""


class TvDatafeedNotInstalled(ResolverError):
    """tvDatafeed is an optional dep — calls without it degrade gracefully."""


# Per asset-class, the exchanges to try in order. First hit wins.
# Ordering follows liquidity / symbol-most-likely-to-be-canonical.
EXCHANGE_PRIORITY: dict[str, tuple[str, ...]] = {
    "futures": ("CME", "CBOT", "COMEX", "NYMEX", "ICE"),
    "vol":     ("CBOE", "TVC", "INDEX"),
    "fx":      ("FX_IDC", "OANDA", "FOREXCOM"),
    "equity":  ("NASDAQ", "NYSE", "AMEX"),
    "index":   ("TVC", "INDEX", "CBOE", "CRYPTOCAP"),
    "cfd":     ("OANDA", "PEPPERSTONE", "FOREXCOM", "BLACKBULL", "VANTAGE", "CAPITALCOM"),
    "crypto":  ("BINANCE", "COINBASE", "KRAKEN", "BYBIT", "CRYPTOCAP"),
}

# Last-resort sweep when asset_class cannot be inferred — broad coverage,
# quality bar lower (slower probes, more likely to false-positive).
_FALLBACK_SWEEP: tuple[str, ...] = (
    "INDEX", "TVC", "NASDAQ", "NYSE", "CBOE", "CME", "BINANCE", "FX_IDC",
)

# TTLs (seconds)
TTL_RESOLVED = 7 * 24 * 3600   # 7 days — exchange membership is stable
TTL_EMPTY = 6 * 3600           # 6 hours — exchange knows it but no data; recheck later
TTL_NOT_FOUND = 24 * 3600      # 24 hours — exchange doesn't recognise; rare to flip

_TTLS = {"resolved": TTL_RESOLVED, "empty_no_data": TTL_EMPTY, "not_found": TTL_NOT_FOUND}


@dataclass(frozen=True)
class SymbolResolution:
    """Result of a resolve_symbol() call.

    ``ok=True`` iff status == "resolved" or status == "cache_hit" with status
    metadata indicating the underlying probe succeeded.
    """

    ticker: str
    symbol: str          # canonical (TV-side) symbol; usually equals ticker
    exchange: str        # winning exchange prefix; "" if unresolved
    status: ResolveStatus
    tried: tuple[str, ...]  # exchanges tried in order, for debug
    elapsed_ms: int = 0
    was_cached: bool = False
    error_msg: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.exchange) and self.status in ("resolved", "cache_hit")

    @property
    def tv_symbol(self) -> str:
        """Format as ``EXCHANGE:SYMBOL`` (the canonical tvDatafeed string)."""
        return f"{self.exchange}:{self.symbol}" if self.exchange else self.symbol


# ---------------------------------------------------------------------------
# Auto-detection heuristics
# ---------------------------------------------------------------------------


# Vol indices: VIX, VVIX, VIX9D, VIX1D, VIX3M, SKEW, GVZ, OVX, MOVE
_VOL_RE = re.compile(r"^(VIX|VVIX|VIX[0-9]+[A-Z]?|SKEW|GVZ|OVX|MOVE|VOLM?)$", re.IGNORECASE)
# FX pairs: 6+ chars, alpha only, common pair shapes
_FX_RE = re.compile(r"^(EUR|USD|GBP|JPY|CHF|AUD|NZD|CAD|CNH|MXN|ZAR|TRY)[A-Z]{3}$", re.IGNORECASE)
# Crypto perp/spot pairs
_CRYPTO_RE = re.compile(r"^[A-Z0-9]{2,8}(USDT|USDC|USD|BTC|ETH|EUR)$", re.IGNORECASE)
# CME-family futures front-month tickers (plain and continuous)
_FUTURES_RE = re.compile(r"^(ZN|ZB|ZF|ZT|ZQ|CL|GC|SI|NG|HG|ES|NQ|YM|RTY|MES|MNQ|MYM|M2K|HE|LE|ZC|ZS|ZW|ZL|ZM|6E|6J|6B|6A|6C|DX)(?:[1-9]!?|![0-9]?)?$", re.IGNORECASE)
# Common index tickers
_INDEX_RE = re.compile(r"^(SPX|NDX|DJI|RUT|VIX|TOTAL[0-9]?|BTC\.D)$", re.IGNORECASE)


def auto_detect_asset_class(ticker: str) -> AssetClass:
    """Best-effort guess of asset class from ticker patterns. Returns 'auto'
    when no heuristic matches. The resolver separately checks ambiguous names.
    """
    t = (ticker or "").strip().upper()
    if not t:
        return "auto"
    listings = ticker_listings(t)
    t = t.rpartition(":")[2]
    if _VOL_RE.match(t):
        return "vol"
    kinds = {r.kind for r in listings}
    if len(kinds) == 1:
        kind = kinds.pop()
        if kind in {"market_cap", "dominance", "crypto_index"}:
            return "index"
        return {"root": "futures", "etf": "equity", "stock": "equity"}.get(kind, kind)
    if _INDEX_RE.match(t):
        return "index"
    if _FX_RE.match(t):
        return "fx"
    if _CRYPTO_RE.match(t):
        return "crypto"
    if _FUTURES_RE.match(t):
        return "futures"
    return "auto"


# ---------------------------------------------------------------------------
# Cache layer (mirrors fetch.py's singleton pattern)
# ---------------------------------------------------------------------------


DEFAULT_DB_PATH = os.path.expanduser("~/.scraperx/social.db")

_FETCH_SCHEMA = """
CREATE TABLE IF NOT EXISTS tv_symbol_cache (
    cache_key TEXT PRIMARY KEY,
    ticker TEXT NOT NULL,
    exchange TEXT NOT NULL,
    status TEXT NOT NULL,
    last_checked REAL NOT NULL,
    ttl_seconds INTEGER NOT NULL DEFAULT 86400,
    error_msg TEXT
);
CREATE INDEX IF NOT EXISTS idx_tv_symbol_ticker ON tv_symbol_cache(ticker);
CREATE INDEX IF NOT EXISTS idx_tv_symbol_status ON tv_symbol_cache(status);
"""

_DB_CONN_CACHE: dict[str, sqlite3.Connection] = {}
_DB_CONN_LOCK = threading.Lock()


def _open_db(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or DEFAULT_DB_PATH
    if path != ":memory:":
        path = os.path.abspath(path)
    cached = _DB_CONN_CACHE.get(path)
    if cached is not None:
        return cached
    with _DB_CONN_LOCK:
        cached = _DB_CONN_CACHE.get(path)
        if cached is not None:
            return cached
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        conn = sqlite3.connect(path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            from scraperx._sqlite_pragmas import apply_pragmas
            apply_pragmas(conn)
        except ImportError:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript(_FETCH_SCHEMA)
        _DB_CONN_CACHE[path] = conn
        return conn


def _cache_key(ticker: str, exchange: str) -> str:
    # Older entries could represent a timeout or an incorrectly qualified ticker.
    return f"v2:{ticker.upper()}:{exchange.upper()}"


def _cache_get(ticker: str, exchange: str, db_path: str | None = None) -> dict | None:
    conn = _open_db(db_path)
    row = conn.execute(
        """SELECT ticker, exchange, status, last_checked, ttl_seconds, error_msg
           FROM tv_symbol_cache WHERE cache_key = ?""",
        (_cache_key(ticker, exchange),),
    ).fetchone()
    if row is None or row["status"] not in _TTLS:
        return None
    if (time.time() - row["last_checked"]) > row["ttl_seconds"]:
        return None
    return dict(row)


def _cache_put(
    ticker: str,
    exchange: str,
    status: ResolveStatus,
    *,
    ttl: int,
    error_msg: str = "",
    db_path: str | None = None,
) -> None:
    conn = _open_db(db_path)
    with _DB_CONN_LOCK:
        conn.execute(
            """INSERT OR REPLACE INTO tv_symbol_cache
               (cache_key, ticker, exchange, status, last_checked, ttl_seconds, error_msg)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                _cache_key(ticker, exchange),
                ticker.upper(),
                exchange.upper(),
                status,
                time.time(),
                ttl,
                error_msg,
            ),
        )
        conn.commit()


# ---------------------------------------------------------------------------
# Probe: tvDatafeed
# ---------------------------------------------------------------------------


def _probe_one(ticker: str, exchange: str, *, n_bars: int = 1) -> tuple[ResolveStatus, str]:
    """Check one pair without treating provider or transport failures as negatives."""
    try:
        from tvDatafeed import Interval, TvDatafeed
    except ImportError as exc:
        raise TvDatafeedNotInstalled(
            'Install the optional provider from a ScraperX checkout: pip install ".[tv-resolve]"'
        ) from exc

    tv = None
    try:
        tv = TvDatafeed()
        frame = tv.get_hist(
            symbol=ticker.upper(), exchange=exchange.upper(),
            interval=Interval.in_daily, n_bars=n_bars,
        )
        # This client also returns None after a socket timeout or a parse failure.
        if frame is None:
            return "unavailable", "No conclusive response from the data provider"
        if frame.empty:
            return "empty_no_data", "No historical bars returned"
        last = frame.iloc[-1]
        if str(last["symbol"]).upper() != f"{exchange}:{ticker}".upper():
            return "unavailable", "Unexpected symbol in the provider response"
        if not math.isfinite(float(last["close"])):
            return "unavailable", "Missing daily close"
        return "resolved", ""
    except Exception as exc:
        # Provider errors may include connection details. Do not persist or echo them.
        raise ResolverError(f"Data provider unavailable ({type(exc).__name__})") from exc
    finally:
        ws = getattr(tv, "ws", None)
        if ws is not None:
            with suppress(Exception):  # Preserve the original probe outcome.
                ws.close()


# ---------------------------------------------------------------------------
# Public resolve_symbol
# ---------------------------------------------------------------------------


def _build_candidates(
    asset_class: str,
    custom_candidates: Iterable[str] | None,
) -> tuple[str, ...]:
    """Pick the exchange list to try, in order. Custom override wins."""
    if custom_candidates is not None:
        seen: list[str] = []
        for c in custom_candidates:
            c = c.strip().upper()
            if c and c not in seen:
                seen.append(c)
        return tuple(seen)
    if asset_class in EXCHANGE_PRIORITY:
        return EXCHANGE_PRIORITY[asset_class]
    return _FALLBACK_SWEEP


def resolve_symbol(
    ticker: str,
    *,
    asset_class: AssetClass | str = "auto",
    candidates: Iterable[str] | None = None,
    no_cache: bool = False,
    strict: bool = False,
    db_path: str | None = None,
    _probe_fn=None,  # injection point for tests; None → look up _probe_one at call time
) -> SymbolResolution:
    """Resolve a TradingView ticker to its exchange via probe cascade + cache.

    Args:
        ticker: Bare or exchange-qualified symbol, e.g. "VIX9D" or "CBOE:VIX9D".
        asset_class: One of the keys in EXCHANGE_PRIORITY, or "auto" to detect.
            When detection fails, a fallback sweep across the most common
            exchanges runs.
        candidates: Optional explicit override of the exchange order to try.
            Wins over asset_class. Useful to limit the probe surface in tests.
        no_cache: Skip cache reads AND writes.
        strict: When True, only try the FIRST exchange. No fallback.
        db_path: Override cache DB path (mostly for tests).
        _probe_fn: Network probe injection point (for tests).

    Returns:
        SymbolResolution. Check ``.ok`` for a match. An unavailable result is
        inconclusive and should be retried after checking provider availability.

    Notes:
        - Ambiguous broker names and unsupported catalog entries return before any probe.
        - Negative results (empty_no_data, not_found) ARE cached with shorter
          TTLs so a re-run doesn't re-probe known-dead pairs.
        - Resolution is per-(ticker,exchange) — the same ticker can be
          resolved on a NEW exchange even if a previous one was cached as
          empty_no_data.
    """
    original = (ticker or "").strip()
    ticker = original.upper()
    if not ticker:
        return SymbolResolution(
            ticker="", symbol="", exchange="", status="not_found",
            tried=(), error_msg="empty ticker",
        )

    if _probe_fn is None:
        _probe_fn = _probe_one

    # The provider ignores its exchange argument for a prefixed ticker. Split
    # once so the requested pair, the returned label and the cache key agree.
    prefix, separator, symbol = ticker.rpartition(":")
    if (not symbol or (separator and not prefix) or ":" in prefix
            or any(ch.isspace() or not ch.isprintable() for ch in ticker)):
        return SymbolResolution(ticker, ticker, "", "not_found", (), error_msg="invalid symbol")
    ticker = symbol
    detected = auto_detect_asset_class(ticker)
    if asset_class == "auto":
        asset_class = detected
    cands = _build_candidates(asset_class, candidates)
    if prefix:
        if candidates is not None and prefix not in cands:
            return SymbolResolution(ticker, symbol, "", "not_found", (),
                                    error_msg="exchange prefix conflicts with candidates")
        cands = (prefix,)
    if any(":" in ex or any(ch.isspace() or not ch.isprintable() for ch in ex) for ex in cands):
        return SymbolResolution(ticker, symbol, "", "not_found", (), error_msg="invalid exchange")
    if prefix in SOURCES and not no_cache:
        # Learn an explicitly scoped public listing without probing TV for it.
        lookup(f"{prefix}:{ticker}")
    if not prefix and ticker == "SPYX" and candidates is None:
        if not no_cache:
            lookup(ticker)
        return SymbolResolution(ticker, symbol, "", "ambiguous", (),
                                error_msg="Specify AMEX:SPYX or use market-map XSTOCKS:SPYx.")
    if any(ex in NON_TV_PROVIDERS for ex in cands):
        return SymbolResolution(ticker, symbol, "", "unsupported", (),
                                error_msg="Non-TradingView provider. Use market-map --related.")
    if not prefix:
        listings = ticker_listings(ticker)
        families = named_families(ticker)
        if not listings and not families and candidates is None:
            # Restrict automatic network discovery to distinctive product spellings.
            # Keep ordinary equities on the existing TradingView path.
            hinted = (original.endswith("x") and original[:-1].isupper()) or ticker.endswith((".CASH", "FUT"))
            if hinted and not no_cache:
                external = lookup(original)
                if external["status"] in {"unavailable", "partial"}:
                    return SymbolResolution(ticker, symbol, "", "unavailable", (),
                                            error_msg="External listing unverified. Check market-map.")
                if external["count"]:
                    return SymbolResolution(ticker, symbol, "", "unsupported", (),
                                            error_msg="External listing. Use market-map or specify a TradingView exchange.")
                return SymbolResolution(ticker, symbol, "", "not_found", (),
                                        error_msg="Unknown product. Specify a TradingView exchange or check market-map.")
            if hinted or (not no_cache and any(
                row["kind"] == "xstock" for row in lookup(ticker, offline=True)["matches"]
            )):
                return SymbolResolution(ticker, symbol, "", "unsupported", (),
                                        error_msg="Specify a TradingView exchange or use market-map.")
        if listings or families:
            # --strict limits probes, but must never choose between brokers.
            compatible = asset_class == detected or (detected == "vol" and asset_class == "index")
            if listings and candidates is None and not compatible:
                return SymbolResolution(ticker, symbol, "", "unsupported", (),
                                        error_msg="Asset class conflicts with the catalog. Check market-map.")
            if candidates is not None:
                listings = [r for r in listings if r.provider in cands]
            alias = families and ticker not in {n.upper() for n in families}
            if len(listings) > 1 or (alias and candidates is None):
                return SymbolResolution(ticker, symbol, "", "ambiguous", (),
                                        error_msg="Choose a provider and product with market-map.")
            if not listings or listings[0].platform != "tradingview":
                return SymbolResolution(ticker, symbol, "", "unsupported", (),
                                        error_msg="No exact TradingView listing selected. Use market-map --related.")
            cands = (listings[0].provider,)
    if strict:
        cands = cands[:1]

    if not cands:
        return SymbolResolution(
            ticker=ticker, symbol=ticker, exchange="", status="not_found",
            tried=(), error_msg="no candidate exchanges configured",
        )

    tried: list[str] = []
    t0 = time.monotonic()
    errors: dict[str, str] = {}
    probed = False
    for ex in cands:
        tried.append(ex)
        row = None if no_cache else _cache_get(ticker, ex, db_path=db_path)
        if row is not None:
            status, err = row["status"], row["error_msg"]
        else:
            probed = True
            try:
                status, err = _probe_fn(ticker, ex)
            except ResolverError as exc:
                errors["unavailable"] = str(exc)
                break
            ttl = _TTLS.get(status)
            if not no_cache and ttl is not None:
                _cache_put(ticker, ex, status, ttl=ttl, error_msg=err, db_path=db_path)

        if status == "resolved":
            return SymbolResolution(
                ticker=ticker, symbol=ticker, exchange=ex, tried=tuple(tried),
                status="cache_hit" if row is not None else "resolved",
                elapsed_ms=int((time.monotonic() - t0) * 1000), was_cached=row is not None,
            )
        if status not in ("unavailable", "empty_no_data", "not_found"):
            status, err = "unavailable", "Unexpected provider status"
        errors[status] = err or status

    # A later negative cannot establish absence on a venue we could not check.
    final: ResolveStatus = "not_found"
    if "unavailable" in errors:
        final = "unavailable"
    elif "empty_no_data" in errors:
        final = "empty_no_data"
    return SymbolResolution(
        ticker=ticker, symbol=ticker, exchange="", status=final, tried=tuple(tried),
        elapsed_ms=int((time.monotonic() - t0) * 1000), was_cached=not probed,
        error_msg=errors[final],
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _format_human(res: SymbolResolution) -> str:
    if res.ok:
        return (
            f"✓ {res.tv_symbol} (status={res.status}, "
            f"tried={','.join(res.tried)}, {res.elapsed_ms}ms)"
        )
    return (
        f"✗ {res.ticker} unresolved ({res.status}) — tried={','.join(res.tried) or '(none)'}, "
        f"last_error={res.error_msg or 'n/a'}"
    )


def main_tv_resolve(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scraperx tv-resolve",
        description="Resolve a TradingView ticker to its exchange via probe cascade + cache.",
    )
    parser.add_argument("_cmd", nargs="?", default=None, help=argparse.SUPPRESS)
    parser.add_argument("ticker", help="Ticker to resolve, e.g. VIX9D, NASDAQ:AAPL, EURUSD")
    parser.add_argument(
        "--asset-class", default="auto",
        choices=("auto", "futures", "vol", "fx", "equity", "index", "crypto", "cfd"),
        help="Force a specific asset class (skip auto-detect).",
    )
    parser.add_argument(
        "--candidates", default=None,
        help="Comma-separated exchange override (e.g. CBOE,TVC,INDEX). Wins over --asset-class.",
    )
    parser.add_argument("--strict", action="store_true", help="Try ONLY the first candidate.")
    parser.add_argument("--no-cache", action="store_true", help="Skip cache reads/writes.")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of human format.")
    parser.add_argument("--verbose", "-v", action="count", default=0)
    args = parser.parse_args(argv)

    log_level = logging.WARNING
    if args.verbose >= 2:
        log_level = logging.DEBUG
    elif args.verbose == 1:
        log_level = logging.INFO
    logging.basicConfig(level=log_level, format="%(asctime)s [%(levelname)s] %(message)s")

    candidates = None
    if args.candidates:
        candidates = [c.strip() for c in args.candidates.split(",") if c.strip()]

    res = resolve_symbol(
        args.ticker,
        asset_class=args.asset_class,
        candidates=candidates,
        no_cache=args.no_cache,
        strict=args.strict,
    )

    if args.json:
        print(json.dumps(asdict(res), indent=2, sort_keys=True))
    else:
        print(_format_human(res))

    if res.status in ("unavailable", "ambiguous", "unsupported"):
        return 2
    return 0 if res.ok else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main_tv_resolve())
