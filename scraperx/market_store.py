"""Demand-driven, local market catalog. No background jobs or account access."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path

from scraperx import market_sources as sources

TTL = 24 * 3600
_FAILURES = (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError)
PLATFORMS = {
    "XSTOCKS": "xstocks",
    "XTB": "xtb",
    "FTMO": "ftmo",
    "THE5ERS": "the5ers",
    "THE5ERS_CFD": "the5ers",
    "TOPSTEP": "topstep",
}


def _path() -> Path:
    return Path.home() / ".scraperx" / "market-catalog.sqlite3"


def _init(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS directories(
            provider TEXT PRIMARY KEY, checked INTEGER NOT NULL, entries TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS confirmed(
            provider TEXT NOT NULL, ticker TEXT NOT NULL, checked INTEGER NOT NULL, record TEXT NOT NULL,
            PRIMARY KEY (provider, ticker)
        );
    """)


def _active(db: sqlite3.Connection, now: int) -> list[dict]:
    rows = db.execute(
        "SELECT provider, ticker, checked, record FROM confirmed WHERE checked > 0 AND checked > ? AND checked <= ? ORDER BY provider, ticker",
        (now - TTL, now),
    )
    active = []
    for provider, ticker, stamp, data in rows:
        item = json.loads(data)
        if provider not in sources.SOURCES or item["ticker"].upper() != ticker:
            raise ValueError("Invalid catalog entry")
        active.append(
            dict(
                item,
                provider=provider,
                platform=PLATFORMS[provider],
                id=provider + ":" + item["ticker"],
                source=sources.SOURCES[provider],
                tv_symbol=None,
                verified_at=datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
            )
        )
    return active


def _identity(item: dict) -> tuple:
    return tuple(
        item.get(key)
        for key in (
            "ticker",
            "name",
            "family",
            "kind",
            "instrument_id",
            "category",
            "exchange",
            "isin",
            "underlying",
            "underlying_isin",
            "root",
        )
    )


def _check(db: sqlite3.Connection, provider: str, key: str, now: int, refresh: bool) -> str:
    previous = db.execute(
        "SELECT checked,record FROM confirmed WHERE provider=? AND ticker=?", (provider, key)
    ).fetchone()
    if not refresh and previous and previous[0] > 0 and 0 <= now - previous[0] < TTL:
        return "cached"
    snapshot = db.execute("SELECT checked,entries FROM directories WHERE provider=?", (provider,)).fetchone()
    if not refresh and snapshot and 0 <= now - snapshot[0] < TTL:
        checked, payload = snapshot
        directory = json.loads(payload)
    else:
        directory = sources.directory(provider)
        checked = now
        with db:
            db.execute("BEGIN IMMEDIATE")
            latest = db.execute("SELECT checked,entries FROM directories WHERE provider=?", (provider,)).fetchone()
            if latest != snapshot:
                return "unavailable"
            payload = json.dumps(directory)
            db.execute("INSERT OR REPLACE INTO directories VALUES(?,?,?)", (provider, checked, payload))
            # A new directory also invalidates removed or redefined symbols.
            for ticker, old in db.execute(
                "SELECT ticker,record FROM confirmed WHERE provider=?", (provider,)
            ).fetchall():
                if ticker not in directory or (
                    provider != "XSTOCKS" and _identity(json.loads(old)) != _identity(directory[ticker])
                ):
                    db.execute("UPDATE confirmed SET checked=0 WHERE provider=? AND ticker=?", (provider, ticker))
    if key not in directory:
        return "absent"
    record = directory[key]
    if provider == "XSTOCKS":
        record = sources.confirm_xstock(record)
    if record["ticker"].upper() != key:
        raise ValueError("Mismatched symbol")
    with db:
        # Re-read under a write lock to avoid overwriting a concurrent identity change.
        db.execute("BEGIN IMMEDIATE")
        latest = db.execute("SELECT checked,entries FROM directories WHERE provider=?", (provider,)).fetchone()
        if latest != (checked, payload):
            return "unavailable"
        current = db.execute("SELECT record FROM confirmed WHERE provider=? AND ticker=?", (provider, key)).fetchone()
        if current and _identity(json.loads(current[0])) != _identity(record):
            db.execute("UPDATE confirmed SET checked=0 WHERE provider=? AND ticker=?", (provider, key))
            return "conflict"
        db.execute("INSERT OR REPLACE INTO confirmed VALUES(?,?,?,?)", (provider, key, checked, json.dumps(record)))
    return "verified"


def candidates(ticker: str, provider: str, platform: str) -> list[str]:
    """Choose adapters locally. Never derive a hostname or an HTTP path from input."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,23}", ticker):
        return []
    result = []
    for name in sources.SOURCES:
        if (provider and name != provider.upper()) or (platform and platform.lower() != PLATFORMS[name]):
            continue
        if name == "THE5ERS_CFD" and not re.fullmatch(r"[A-Za-z]+[0-9]+", ticker):
            continue
        if name == "XSTOCKS" and not ticker.upper().endswith("X"):
            continue
        if name == "XTB" and not re.fullmatch(r"[A-Za-z]+[0-9]+", ticker):
            continue
        if name in {"TOPSTEP", "THE5ERS"} and not ticker.isalnum():
            continue
        result.append(name)
    return result


def catalog(
    ticker: str = "", providers: tuple[str, ...] = (), *, offline: bool = False, refresh: bool = False
) -> tuple[list[dict], dict]:
    """Return fresh learned listings and per-provider outcomes. No user queries are logged."""
    path = _path()
    now = int(time.time())
    checks = {}
    if offline or os.environ.get("SCRAPERX_MARKET_OFFLINE") == "1":
        providers = ()
    try:
        if not providers and not path.exists():
            return [], {}
        if providers:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not path.exists():
                path.touch(mode=0o600, exist_ok=True)
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid catalog path")
        mode = "rw" if providers else "ro"
        with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=3)) as db:
            if providers:
                _init(db)
            for provider in providers:
                try:
                    checks[provider] = _check(db, provider, ticker, now, refresh)
                except _FAILURES:
                    checks[provider] = "unavailable"
                    with db:
                        # A failed forced refresh must not resurrect a previous snapshot.
                        db.execute("DELETE FROM directories WHERE provider=?", (provider,))
                        db.execute("UPDATE confirmed SET checked=0 WHERE provider=? AND ticker=?", (provider, ticker))
            return _active(db, now), checks
    except (sqlite3.Error, *_FAILURES):
        return [], {"catalog": "unavailable"}
