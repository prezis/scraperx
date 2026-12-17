"""Keyless public pump.fun profile lookup via the unofficial King of the Pump index.

Use python -m scraperx.pumpfun NAME or --top 10 --window monthly.
A consistent result means this source agrees in both directions, not proof of
ownership. tailPnl fields describe buyers after the call, not the caller.
Only supply public query terms. The CLI writes results to stdout.
"""

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

SITE = "https://www.kingofthepump.fun"
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
FIELDS = (
    "query",
    "exact_match",
    "status",
    "username",
    "wallet",
    "user_id",
    "candidate_wallet",
    "expected_match",
    "rows_seen",
    "source",
    "checked_utc",
)


def is_address(value):
    """Check the base58 encoding of 32 bytes."""
    if not isinstance(value, str) or not 32 <= len(value) <= 44:
        return False
    number = 0
    for ch in value:
        if ch not in BASE58:
            return False
        number = 58 * number + BASE58.index(ch)
    return len(value) - len(value.lstrip("1")) + (number.bit_length() + 7) // 8 == 32


def clean(value):
    return isinstance(value, str) and value.isprintable() and value == value.strip() and bool(value)


def name_key(name):
    return name.lower() if name.isascii() else name


class SourceError(Exception):
    pass


class _DirectOnly(HTTPRedirectHandler):
    """Do not forward lookup terms to redirect targets."""

    def redirect_request(self, *args, **kwargs):
        return None


def _open_public(request, *, timeout):
    return build_opener(_DirectOnly()).open(request, timeout=timeout)


class Client:
    def __init__(self):
        self.next_request = 0.0
        self.blocked = False
        self.cache = {}

    def get(self, path, **params):
        if path not in ("top", "search"):
            raise SourceError("invalid_endpoint")
        if self.blocked:
            raise SourceError("requests_stopped")
        time.sleep(max(0.0, self.next_request - time.monotonic()))
        url = SITE + "/api/" + path + "?" + urlencode(params)
        self.next_request = time.monotonic() + 1
        try:
            with _open_public(
                Request(
                    url,
                    headers={
                        "Accept": "application/json",
                        "User-Agent": "pumpnick/1.1",
                    },
                ),
                timeout=20,
            ) as response:
                body = response.read(1_000_001)
        except HTTPError as exc:
            if exc.code in (401, 403, 429) or 300 <= exc.code < 400:
                self.blocked = True
            raise SourceError(f"http_{exc.code}") from exc
        except (OSError, HTTPException) as exc:
            raise SourceError("network_error") from exc
        try:
            if len(body) > 1_000_000:
                raise SourceError("bad_response")
            data = json.loads(body)
        except (ValueError, RecursionError) as exc:
            raise SourceError("bad_response") from exc
        if not isinstance(data, dict) or data.get("error"):
            raise SourceError("bad_response")
        items = data.get("items")
        if not isinstance(items, list) or any(
            not isinstance(row, dict)
            or "username" not in row
            or "wallet" not in row
            or any(row.get(k) is not None and not isinstance(row[k], str) for k in ("username", "wallet", "userId"))
            for row in items
        ):
            raise SourceError("schema_error")
        if path == "top":
            stamp = data.get("builtAt")
            if data.get("window") != params["window"] or type(stamp) is not int:
                raise SourceError("invalid_board")
            return [dict(row, builtAt=stamp, window=params["window"]) for row in items[: params["limit"]]]
        return items

    def board(self, window="weekly", limit=10):
        if window not in ("daily", "weekly", "monthly") or not 1 <= limit <= 100:
            raise ValueError("unsupported window or limit")
        return self.get("top", window=window, sort="score", limit=limit)

    def search(self, q):
        if q not in self.cache:
            self.cache[q] = self.get("search", q=q, window="weekly")
        return self.cache[q]


def identity(row):
    return row.get("username"), row.get("wallet"), row.get("userId")


def validate(row):
    nick, wallet, uid = identity(row)
    if row.get("kind") != "person":
        raise SourceError("unsupported_profile")
    if not clean(nick) or not clean(uid) or not is_address(wallet) or len(nick) > 128:
        raise SourceError("incomplete_profile")
    return nick, wallet, uid


def matches(row, query, by_address):
    if by_address:
        return row.get("wallet") == query
    nick = row.get("username")
    return clean(nick) and name_key(nick) == name_key(query)


def select(rows, query, by_address):
    candidates = {validate(row) for row in rows if matches(row, query, by_address)}
    if not candidates:
        raise SourceError("no_exact_match")
    if len(candidates) != 1:
        raise SourceError("ambiguous")
    return candidates.pop()


def check(client, person, reverse):
    nick, wallet, _ = person
    key = nick if reverse else wallet
    try:
        other = select(client.search(key), key, not reverse)
    except SourceError as exc:
        raise SourceError("reverse_" + str(exc)) from exc
    if other != person:
        raise SourceError("reverse_conflict")


def lookup(client, query, expected=None, *, exact_only=False, ranked=None):
    """Return each candidate with the exact name and reverse checks."""
    q = query.strip().removeprefix("@")
    base = dict.fromkeys(FIELDS)
    base.update(
        query=q,
        source=SITE,
        checked_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    reverse = is_address(q)
    try:
        if not clean(q) or not 2 <= len(q) <= 64 or any(c.isspace() or c in "/:?&=#" for c in q):
            raise SourceError("invalid_query")
        if expected is not None and not is_address(expected):
            raise SourceError("invalid_expected")
        rows = client.search(q)
        base["rows_seen"] = len(rows)
        if exact_only:
            select(rows, q, reverse)
            rows = [row for row in rows if matches(row, q, reverse)]
    except SourceError as exc:
        return [dict(base, status=str(exc))]

    results = []
    seen = set()
    for row in rows:
        exact = matches(row, q, reverse)
        result = dict(base, exact_match=exact)
        nick, wallet, uid = identity(row)
        result.update(
            username=nick if clean(nick) else None,
            user_id=uid if clean(uid) else None,
            candidate_wallet=wallet if clean(wallet) else None,
        )
        try:
            person = validate(row)
            if person in seen:
                continue
            seen.add(person)
            if ranked is not None and person != ranked:
                raise SourceError("ranking_conflict")
            # An X handle or substring can help discovery, never attribution.
            if not exact:
                if select(client.search(nick), nick, False) != person:
                    raise SourceError("name_conflict")
                check(client, person, False)
            else:
                if select(rows, q, reverse) != person:
                    raise SourceError("ambiguous")
                check(client, person, reverse)
            equal = expected == wallet if exact and expected is not None else None
            result.update(
                wallet=wallet,
                candidate_wallet=None,
                expected_match=equal,
                status="mismatch" if equal is False else "consistent",
            )
        except SourceError as exc:
            result["status"] = str(exc)
        results.append(result)
    if not results or (expected is not None and not any(r["exact_match"] for r in results)):
        results.append(dict(base, status="no_exact_match", exact_match=False))
    flag_conflicts(results)
    return results


def resolve(client, query, expected=None, ranked=None):
    """Only return an exact lookup."""
    return lookup(client, query, expected, exact_only=True, ranked=ranked)[0]


def flag_conflicts(results):
    """Withhold addresses where the response conflicts across queries."""
    index = {}
    for row in results:
        person = (
            row["username"],
            row["wallet"] or row["candidate_wallet"],
            row["user_id"],
        )
        nick, wallet, uid = person
        if not nick or not uid or not is_address(wallet) or row["status"] == "unsupported_profile":
            continue
        for key in (("wallet", wallet), ("user", uid), ("name", name_key(nick))):
            index.setdefault(key, {}).setdefault(person, []).append(row)
    for identities in index.values():
        if len(identities) > 1:
            for group in identities.values():
                for row in group:
                    if row["wallet"]:
                        row.update(
                            candidate_wallet=row["wallet"],
                            wallet=None,
                            status="identity_conflict",
                            expected_match=None,
                        )


METRICS = (
    "window",
    "builtAt",
    "rank",
    "score",
    "tier",
    "calls",
    "twoX",
    "med",
    "tailCalls",
    "tailers",
    "tailPnl1h",
    "tailPnl4h",
    "tailPnl24h",
)


def ranked_profiles(client, count, window="weekly"):
    rows = client.board(window, count)
    if not rows:
        raise SourceError("empty_ranking")
    for row in rows[:count]:
        person = identity(row)
        result = resolve(client, person[0] if clean(person[0]) else "", ranked=person)
        result.update({k: row.get(k) for k in METRICS})
        if not result["wallet"]:
            result.update(username=person[0], candidate_wallet=person[1], user_id=person[2])
        yield result


def csv_cell(x):
    if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + x
    return x


def main(argv=None):
    p = argparse.ArgumentParser(prog="scraperx pumpfun", description=__doc__)
    p.add_argument("--exact", action="store_true", help="only return exact matches")
    p.add_argument("queries", nargs="*", metavar="PUBLIC_NAME_OR_ADDRESS")
    p.add_argument(
        "--expect",
        metavar="ADDRESS",
        help="compare the exact result to this address",
    )
    p.add_argument(
        "--top",
        type=int,
        metavar="N",
        help="check the top 1-10 ranked profiles",
    )
    p.add_argument(
        "--csv",
        action="store_true",
        help="write CSV instead of JSON",
    )
    p.add_argument("--window", choices=("daily", "weekly", "monthly"), default="weekly")
    args = p.parse_args(argv)
    if args.top is not None:
        if not 1 <= args.top <= 10 or args.queries or args.expect is not None:
            p.error("use --top 1..10 without terms or --expect")
    elif not 1 <= len(args.queries) <= 10 or (args.expect is not None and len(args.queries) != 1):
        p.error("provide 1-10 terms, only one for --expect")
    client = Client()
    try:
        results = (
            list(ranked_profiles(client, args.top, args.window))
            if args.top
            else [row for q in args.queries for row in lookup(client, q, args.expect, exact_only=args.exact)]
        )
    except SourceError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.top or len(args.queries) > 1:
        flag_conflicts(results)
    if args.csv:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        fields = FIELDS + METRICS if args.top else FIELDS
        writer.writerow(fields)
        for row in results:
            writer.writerow([csv_cell(row[k]) for k in fields])
    else:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return int(any(r["status"] != "consistent" for r in results))


if __name__ == "__main__":
    sys.exit(main())
