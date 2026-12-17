"""Read a sample of public Pump posts from The Board.

Run python -m scraperx.pump_posts for one keyless read. The timestamp is
the indexer's publication timestamp. Nicknames are case sensitive and
mutable. There is no stable author ID in this feed. Never infer ownership.
"""

import argparse
import json
import re
import time
from http.client import HTTPException
from urllib.request import Request
from uuid import UUID

from scraperx.pumpfun import _open_public, is_address

URL = "https://theboard.fyi/api/live-calls"
DAY = 86400000


def fetch():
    req = Request(URL, headers={"Accept": "application/json", "User-Agent": "pump-reader/1.0"})
    with _open_public(req, timeout=12) as res:
        raw = res.read(2_000_001)
        if res.url != URL or len(raw) > 2_000_000:
            raise ValueError("unexpected response")
    return json.loads(raw)


def public_rows(doc, now, is_address):
    """Validate one snapshot, with a caller-supplied Solana address validator."""
    if not isinstance(doc, dict):
        raise ValueError("expected an object")
    observed = doc.get("observedAt")
    items = doc.get("calls")
    if (
        doc.get("status") != "current"
        or type(observed) is not int
        or not -30000 <= now - observed <= 300000
        or not isinstance(items, list)
        or not 0 < len(items) <= 100
    ):
        raise ValueError("invalid or stale public feed")
    rows = {}
    for x in items:
        if not isinstance(x, dict):
            raise ValueError("invalid item")
        if (x.get("platform"), x.get("origin"), x.get("network"), x.get("metric")) != (
            "pump",
            "source",
            "Solana",
            "pump-call",
        ):
            continue
        t, m, n = x.get("calledAt"), x.get("token"), x.get("caller")
        if type(t) is not int or t > min(observed, now) + 1000 or t < 1_600_000_000_000:
            raise ValueError("invalid publication time")
        if t < now - 7 * DAY or not isinstance(n, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,30}", n):
            continue
        if not isinstance(m, str) or not 32 <= len(m) <= 44 or not is_address(m):
            raise ValueError("invalid token")
        if not isinstance(x.get("id"), str) or len(x["id"]) != 41:
            raise ValueError("missing call id")
        cid = str(UUID(x["id"].removeprefix("pump:")))
        if x["id"] != "pump:" + cid or x.get("source") != f"https://pump.fun/callouts/{m}/{cid}":
            raise ValueError("source mismatch")
        item = {"id": cid, "nick": n, "mint": m, "called_ms": t}
        if rows.setdefault(cid, item) != item:
            raise ValueError("conflicting call")
    if not rows:
        raise ValueError("no usable public rows")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(prog="scraperx pump-posts", description=__doc__)
    parser.parse_args(argv)
    try:
        data = fetch()
        rows = public_rows(data, int(time.time() * 1000), is_address)
    except (OSError, HTTPException, ValueError, RecursionError):
        parser.error("public callouts unavailable, stale or inconsistent")
    print(json.dumps({"observed_ms": data["observedAt"], "calls": list(rows.values())}, allow_nan=False))


if __name__ == "__main__":
    main()
