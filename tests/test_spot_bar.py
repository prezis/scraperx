"""Offline tests for a single, explicitly selected Binance Spot candle."""

import json
import sys
from email.utils import formatdate
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from scraperx import spot_bar

START = 1704067200  # 2024-01-01 00:00 UTC
AT = "2024-01-01T00:00:00Z"
PAIR = "BINANCE:BTCUSDT"
VALUES = ["10.0", "12.500", "9", "11.00000001", "25.5"]
ROW = [START * 1000, *VALUES, (START + 3600) * 1000 - 1, "250", 3, "1", "10", "0"]


@pytest.fixture
def api(monkeypatch):
    client = Mock()
    monkeypatch.setattr(spot_bar, "HTTPSConnection", client)
    monkeypatch.setattr(spot_bar.time, "time", lambda: START + 3700)
    response = client.return_value.getresponse.return_value
    response.status = 200
    response.getheader.return_value = formatdate(START + 3700, usegmt=True)
    response.read.return_value = json.dumps([ROW]).encode()
    return client, response


def test_default_is_previous_utc_hour(api, capsys):
    client, _ = api
    assert spot_bar.main([PAIR.lower()]) == 0
    out = capsys.readouterr().out
    assert all(part in out for part in (PAIR, AT, "closed", "11.00000001"))
    client.assert_called_once_with("data-api.binance.vision", timeout=10)
    client.return_value.close.assert_called_once()
    client.return_value.request.assert_called_once()
    method, path = client.return_value.request.call_args.args
    assert method == "GET"
    assert urlsplit(path).path == "/api/v3/klines"
    assert parse_qs(urlsplit(path).query) == {
        "symbol": ["BTCUSDT"],
        "interval": ["1h"],
        "limit": ["1"],
        "startTime": [str(ROW[0])],
        "endTime": [str(ROW[6])],
    }


def test_cli_match_local_only(api, monkeypatch, capsys):
    from scraperx.__main__ import main

    client, _ = api
    expected = ["10", "12.5", "9.00", "11.0000000100", "25.50"]
    monkeypatch.setenv("SCRAPERX_NO_SKILL_HINT", "1")
    monkeypatch.setattr(sys, "argv", ["scraperx", "spot-bar", PAIR, "--at", AT, "--expect", *expected, "--json"])
    with pytest.raises(SystemExit) as done:
        main()
    assert done.value.code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "match" and result["differences"] == {}
    assert result["symbol"] == PAIR and result["interval"] == "1h"
    assert result["open_time"] == AT and result["closed"]
    assert result["volume"] == "25.5"
    assert "11.0000000100" not in str(client.mock_calls)


def test_reports_exact_differences(api, capsys):
    assert spot_bar.main([PAIR, "--at", AT, "--expect", "10", "12.50", "9", "11", "26", "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "mismatch"
    assert result["differences"] == {"close": "0.00000001", "volume": "-0.5"}


def test_current_minute_is_provisional(api, capsys):
    _, response = api
    start = (START + 3660) * 1000
    response.read.return_value = json.dumps([[start, *VALUES, start + 59999, *ROW[7:]]]).encode()
    assert spot_bar.main([PAIR, "--interval", "1m", "--current", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["closed"] is False and result["open_time"] == "2024-01-01T01:01:00Z"


@pytest.mark.parametrize(
    "args",
    [
        ["COINBASE:BTCUSDT"],
        ["BTCUSDT"],
        [PAIR + ".P"],
        [PAIR + "&x=y"],
        ["BINANCE:ßBT"],
        [PAIR, "--at", "2024-01-01T00:00:00"],
        [PAIR, "--at", "2024-01-01T00:01:00Z"],
        [PAIR, "--at", "2024-01-01T01:00:00Z"],
        [PAIR, "--at", "2024-01-01T02:00:00Z"],
        [PAIR, "--interval", "1M"],
        [PAIR, "--current", "--at", AT],
        [PAIR, "--expect", *VALUES],
        [PAIR, "--current", "--expect", *VALUES],
        [PAIR, "--at", AT, "--expect", *VALUES[:4], "NaN"],
    ],
)
def test_reject_before_io(args, api):
    client, _ = api
    with pytest.raises(SystemExit) as done:
        spot_bar.main(args)
    assert done.value.code == 2
    client.assert_not_called()


@pytest.mark.parametrize(
    ("index", "bad"),
    [
        (0, ROW[0] - 3600000),
        (6, ROW[6] + 1),
        (1, True),
        (1, 10.0),
        (2, "9"),
        (3, "11"),
        (4, "Infinity"),
        (4, "0"),
        (4, "1e100000"),
        (5, "-1"),
    ],
)
def test_bad_or_wrong_candle_is_never_a_match(api, index, bad, capsys):
    _, response = api
    row = ROW.copy()
    row[index] = bad
    response.read.return_value = json.dumps([row]).encode()
    assert spot_bar.main([PAIR, "--at", AT, "--expect", *VALUES, "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "unavailable"


@pytest.mark.parametrize(
    "body", [b"[]", b"[null]", b"[[]]", b"{}", b"invalid", b" " * 9000, json.dumps([ROW, ROW]).encode()]
)
def test_reject_malformed_response(api, body):
    api[1].read.return_value = body
    assert spot_bar.main([PAIR]) == 2


@pytest.mark.parametrize("status", [301, 400, 429, 451, 503])
def test_no_retry_redirect_or_leaked_body(api, status, capsys):
    client, response = api
    response.status = status
    response.read.return_value = b"upstream-private-detail"
    assert spot_bar.main([PAIR, "--json"]) == 2
    out = capsys.readouterr()
    assert str(status) in out.out and "upstream-private-detail" not in str(out)
    client.return_value.request.assert_called_once()


def test_connection_failure_is_redacted(api, capsys):
    client, _ = api
    client.return_value.request.side_effect = TimeoutError("upstream-private-detail")
    assert spot_bar.main([PAIR]) == 2
    assert "upstream-private-detail" not in str(capsys.readouterr())
    client.return_value.close.assert_called_once()


@pytest.mark.parametrize("stamp", [None, "bad", formatdate(START + 3599), formatdate(START + 4100)])
def test_missing_or_stale_clock_fails_closed(api, stamp):
    api[1].getheader.return_value = stamp
    assert spot_bar.main([PAIR]) == 2


@pytest.mark.parametrize("mode", [[], ["--current"], ["--at", AT, "--expect", *VALUES]])
def test_exchange_clock_on_other_side_of_close_never_confirms(mode, api, monkeypatch, capsys):
    monkeypatch.setattr(spot_bar.time, "time", lambda: START + 3601)
    api[1].getheader.return_value = formatdate(START + 3599, usegmt=True)
    assert spot_bar.main([PAIR, *mode, "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "unavailable"


def test_zero_volume_is_valid(api, capsys):
    api[1].read.return_value = json.dumps([[ROW[0], "10", "10", "10", "10", "0", *ROW[6:]]]).encode()
    assert spot_bar.main([PAIR, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["volume"] == "0"


def test_mismatch_human_output(api, capsys):
    assert spot_bar.main([PAIR, "--at", AT, "--expect", *VALUES[:4], "25.25"]) == 1
    assert "mismatch volume=0.25" in capsys.readouterr().out
