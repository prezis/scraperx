"""Extract visible evidence from an authorized, rendered King of the Pump board.

Use --html for offline parsing or --render for a public read. Displayed buyer PnL can be
a 4h fallback even in the 24h column. Never assign it to an exact horizon.
"""

import argparse
import json
import re
from pathlib import Path

from scraperx.pumpfun import clean, is_address

HEADERS = (
    "#",
    "Caller",
    "Score",
    "Calls",
    "Hit 2x+",
    "1.5x+",
    "Avg",
    "Median",
    "Time to peak",
    "Tailers",
    "Tailer PnL 24h",
    "Paid",
)
WINDOWS = ("daily", "weekly", "monthly")
MAX_BYTES = 4_000_000


def _one(parent, query):
    found = parent.css(query)
    if len(found) != 1:
        raise ValueError(f"missing or ambiguous element {query}")
    return found[0]


def _count(value):
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9][KM]|[KM])?", value):
        raise ValueError("unexpected count format")
    # Never turn a rounded abbreviation into an exact integer.
    return int(value) if value.isdecimal() else None


def parse_board(html):
    """Read the rendered table. Numbers that lost precision stay display-only."""
    from scrapling import Selector

    if len(html.encode("utf-8")) > MAX_BYTES:
        raise ValueError("oversized snapshot")
    page = Selector(html)
    window = _one(page, "#win button.on").attrib.get("data-w")
    table = _one(page, "#board table")
    if window not in WINDOWS or tuple(h.text.strip() for h in table.css("thead th")) != HEADERS:
        raise ValueError("unexpected board schema")
    rows = table.css("tbody tr")
    if not 1 <= len(rows) <= 100:
        raise ValueError("missing or oversized board")
    items = []
    seen_wallets = set()
    seen_ranks = set()
    for row in rows:
        cells = row.css("td")
        if len(cells) != len(HEADERS):
            raise ValueError("unexpected row shape")
        watch = _one(cells[0], "button[data-watch]").attrib
        wallet = watch["data-watch"]
        nick = _one(cells[1], ".caller b").text
        if not (is_address(wallet) and clean(nick) and len(nick) <= 128 and nick == watch.get("data-username")):
            raise ValueError("uncertain identity")
        rank = _count(_one(cells[0], ".rk > span").text)
        if not rank or wallet in seen_wallets or rank in seen_ranks:
            raise ValueError("ambiguous rank or wallet")
        seen_wallets.add(wallet)
        seen_ranks.add(rank)
        calls = cells[3].text.strip()
        hit = _one(cells[4], ".hit").text.strip()
        buyers = cells[9].text.strip()
        pnl = cells[10].text.strip()
        if not re.fullmatch(r"(?:100|[1-9]?[0-9])%", hit):
            raise ValueError("invalid rate")
        if not re.fullmatch(r"(?:[+-]?\$[0-9]{1,9}(?:\.[0-9]{1,2})?[KMB]?|\u2013)", pnl):
            raise ValueError("invalid displayed amount")
        items.append(
            {
                "wallet": wallet,
                "username": nick,
                "rank": rank,
                "calls": _count(calls),
                "tailers": _count(buyers),
                "display": {"calls": calls, "twoX": hit, "tailers": buyers, "buyerPnlUnknownHorizon": pnl},
            }
        )
    return {"window": window, "source": "kingofthepump-rendered", "items": items}


def _route_request(route):
    """Only read public board resources. Refuse redirects before the browser follows them."""
    from urllib.parse import urlsplit

    from scraperx.pumpfun import SITE

    req = route.request
    url = urlsplit(req.url)
    allowed = {"/", "/app.js", "/api/status", "/api/top", "/styles.css"}
    if req.method != "GET" or url.scheme != "https" or url.netloc != urlsplit(SITE).netloc or url.path not in allowed:
        route.abort()
        return
    response = route.fetch(max_redirects=0)
    if 300 <= response.status < 400:
        route.abort()
    else:
        route.fulfill(response=response)


def render_public(window):
    """Read one public board in a fresh browser. Never replay cookies or retry access refusals."""
    from playwright.sync_api import sync_playwright

    from scraperx.pumpfun import SITE

    if window not in WINDOWS:
        raise ValueError("unsupported period")

    with sync_playwright() as session:
        browser = session.chromium.launch()
        try:
            context = browser.new_context(reduced_motion="reduce", service_workers="block")
            context.route("**/*", _route_request)
            page = context.new_page()
            page.set_default_timeout(16000)
            response = page.goto(SITE, wait_until="domcontentloaded")
            if not response or not response.ok:
                raise ValueError("public board unavailable")
            page.wait_for_selector("#board tbody tr")
            current = page.locator("#win button.on").get_attribute("data-w")
            if current != window:
                # The old table stays visible during the fetch. Never label it with the new period.
                target = f"/api/top?window={window}&"
                with page.expect_response(lambda r: r.url.startswith(SITE + target)) as pending:
                    page.locator(f'#win button[data-w="{window}"]').click()
                if not pending.value.ok:
                    raise ValueError("period unavailable")
                page.wait_for_selector("#board:not(.fading) tbody tr")
            result = parse_board(page.content())
            if result["window"] != window:
                raise ValueError("unexpected active window")
            return result
        finally:
            browser.close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="scraperx pump-board", description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--html", type=Path, help="local rendered snapshot, no network")
    source.add_argument("--render", choices=WINDOWS, help="load the public leaderboard in a fresh browser")
    args = parser.parse_args(argv)
    try:
        if args.html:
            with args.html.open("rb") as stream:
                content = stream.read(MAX_BYTES + 1)
            output = parse_board(content.decode("utf-8"))
        else:
            from playwright.sync_api import Error

            try:
                output = render_public(args.render)
            except Error:
                parser.error("unable to render the public board")
        print(json.dumps(output, allow_nan=False))
    except (OSError, ValueError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
