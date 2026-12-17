"""Synthetic fixtures for the public post reader. No network or recorded payloads."""

import pytest

from scraperx.pump_posts import public_rows
from scraperx.pumpfun import is_address

T = 1700000000000
M = "1" * 31 + "3"
ID = "00000000-0000-4000-8000-000000000001"


def post(**change):
    x = {
        "platform": "pump",
        "origin": "source",
        "network": "Solana",
        "metric": "pump-call",
        "calledAt": T - 5000,
        "token": M,
        "caller": "Example",
        "id": "pump:" + ID,
        "source": f"https://pump.fun/callouts/{M}/{ID}",
        "prose": "ignored",
    }
    return {**x, **change}


def parse(rows, stamp=T):
    return public_rows({"status": "current", "observedAt": stamp, "calls": rows}, T, is_address)


def test_unique_rows_without_untrusted_fields():
    assert parse([post(), post(), post(origin="mirror")]) == {
        ID: {"id": ID, "nick": "Example", "mint": M, "called_ms": T - 5000}
    }


@pytest.mark.parametrize(
    "change",
    [
        {"source": "https://example.invalid/"},
        {"caller": "@Example"},
        {"calledAt": True},
        {"calledAt": T + 100000},
        {"calledAt": T // 1000},
        {"id": ID},
        {"token": "Z" * 44},
        {"network": "other"},
        {"id": None},
        {"token": M + "1"},
        {"metric": "other"},
    ],
)
def test_drift(change):
    with pytest.raises(ValueError):
        parse([post(**change)])


def test_ambiguous_stale_empty():
    for rows, stamp in [
        ([post(), post(caller="example")], T),
        ([post()], T - 300001),
        ([], T),
        ([post()] * 101, T),
    ]:
        with pytest.raises(ValueError):
            parse(rows, stamp)
