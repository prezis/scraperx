"""Inspect a single Binance Spot candle by UTC open time, without an account."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from email.utils import parsedate_to_datetime
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

_INTERVALS = {
    **{f"{m}m": m * 60 for m in (1, 3, 5, 15, 30)},
    **{f"{h}h": h * 3600 for h in (1, 2, 4, 6, 8, 12)},
    "1d": 86400,
}
_FIELDS = ("open", "high", "low", "close", "volume")
_MAX_BYTES = 8192


class BarUnavailable(Exception):
    """The exchange did not supply a trustworthy observation."""


def _numbers(values: list[str]) -> list[Decimal]:
    if not all(isinstance(s, str) and re.fullmatch(r"[0-9]{1,20}(?:\.[0-9]{1,20})?", s) for s in values):
        raise ValueError("Expected non-negative decimal strings")
    return [Decimal(s) for s in values]


def _utc(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _query(params: dict) -> tuple[list, int]:
    conn = HTTPSConnection("data-api.binance.vision", timeout=10)
    try:
        conn.request("GET", "/api/v3/klines?" + urlencode(params))
        response = conn.getresponse()
        if response.status != 200:
            raise BarUnavailable(f"Binance Spot returned HTTP {response.status}")
        payload = response.read(_MAX_BYTES + 1)
        if len(payload) > _MAX_BYTES:
            raise BarUnavailable("Oversized response")
        stamp = parsedate_to_datetime(response.getheader("Date") or "")
        if stamp.tzinfo is None:
            raise BarUnavailable("Missing timezone in response time")
        observed = int(stamp.timestamp())
        if abs(observed - time.time()) > 15:
            raise BarUnavailable("Stale response or clock skew")
        rows = json.loads(payload)
    except (HTTPException, OSError, ValueError, OverflowError, RecursionError) as exc:
        raise BarUnavailable("Could not read Binance Spot data or response time") from exc
    finally:
        conn.close()
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], list) or len(rows[0]) != 12:
        raise BarUnavailable("Expected one complete candle for this UTC interval")
    return rows[0], observed


def spot_bar(
    symbol: str,
    interval: str = "1h",
    *,
    at: str | None = None,
    current: bool = False,
    expect: list[str] | None = None,
) -> dict:
    """Return one UTC candle. An optional five-value OHLCV reference stays local."""
    if not re.fullmatch(r"BINANCE:[A-Z0-9]{2,32}", symbol, re.ASCII | re.IGNORECASE):
        raise ValueError("Use a Binance Spot symbol such as BINANCE:BTCUSDT")
    if interval not in _INTERVALS:
        raise ValueError("Unsupported interval")
    if current and at is not None:
        raise ValueError("Choose either a historical candle or the current one")
    reference = None
    if expect is not None:
        if at is None or len(expect) != 5:
            raise ValueError("Comparison requires --at and five OHLCV values")
        reference = _numbers(expect)

    symbol = symbol.upper()
    step = _INTERVALS[interval]
    boundary = int(time.time()) // step * step
    start = boundary if current else boundary - step
    if at is not None:
        try:
            start = int(datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
        except (ValueError, OverflowError, OSError) as exc:
            raise ValueError("Use a UTC opening time in YYYY-MM-DDTHH:MM:SSZ format") from exc
        if start < 0 or start % step or start >= boundary or _utc(start) != at:
            raise ValueError("Use the exact UTC open of a completed candle since 1970")

    first_ms, last_ms = start * 1000, (start + step) * 1000 - 1
    row, observed = _query(
        {
            "symbol": symbol.split(":")[1],
            "interval": interval,
            "limit": 1,
            "startTime": first_ms,
            "endTime": last_ms,
        }
    )
    if at is None and observed // step * step != boundary:
        raise BarUnavailable("Interval changed during the request, retry")
    if observed < start or (observed < start + step) != current:
        raise BarUnavailable("Unexpected candle state at the exchange")
    if type(row[0]) is not int or type(row[6]) is not int or (row[0], row[6]) != (first_ms, last_ms):
        raise BarUnavailable("Unexpected candle timestamps")
    try:
        values = _numbers(row[1:6])
    except ValueError as exc:
        raise BarUnavailable("Invalid OHLCV data") from exc
    opening, high, low, close, _ = values
    if not (0 < low <= opening <= high and low <= close <= high):
        raise BarUnavailable("Inconsistent price range")

    result = {
        "source": "binance_spot",
        "symbol": symbol,
        "interval": interval,
        "open_time": _utc(start),
        "observed_at": _utc(observed),
        "closed": not current,
        "status": "ok",
        **dict(zip(_FIELDS, row[1:6], strict=True)),
    }
    if reference is not None:
        with localcontext() as ctx:
            ctx.prec = 42  # up to 20 digits on either side of the decimal point
            differences = {
                field: format(actual - expected, "f")
                for field, actual, expected in zip(_FIELDS, values, reference, strict=True)
                if actual != expected
            }
        result.update(status="mismatch" if differences else "match", differences=differences)
    return result


def main(argv: list[str] | None = None) -> int:
    """Read the last closed candle by default, or pin a comparison to an exact UTC open."""
    parser = argparse.ArgumentParser(prog="scraperx spot-bar", description=__doc__, allow_abbrev=False)
    parser.add_argument("symbol", help="Binance Spot pair, e.g. BINANCE:BTCUSDT")
    parser.add_argument("--interval", choices=_INTERVALS, default="1h", help="Default 1h")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--at", help="Closed candle opening time in UTC, YYYY-MM-DDTHH:MM:SSZ")
    mode.add_argument("--current", action="store_true", help="Show the provisional current candle")
    parser.add_argument("--expect", nargs=5, metavar=("O", "H", "L", "C", "V"), help="Local comparison, requires --at")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = spot_bar(args.symbol, args.interval, at=args.at, current=args.current, expect=args.expect)
    except ValueError as exc:
        parser.error(str(exc))
    except BarUnavailable as exc:
        if args.json:
            print(json.dumps({"status": "unavailable", "error": str(exc)}))
        else:
            print(str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result))
    else:
        state = "closed" if result["closed"] else "provisional"
        print(result["symbol"], result["interval"], result["open_time"], state, "observed", result["observed_at"])
        print(" ".join(f"{key}={result[key]}" for key in _FIELDS))
        if args.expect:
            print(result["status"], *(f"{key}={diff}" for key, diff in result["differences"].items()))
    return int(result["status"] == "mismatch")
