"""Pump command contracts with synthetic data and no remote requests."""

import json
import sys
from unittest.mock import Mock

import pytest

from scraperx import __main__ as cli
from scraperx import pump_board, pump_posts, pumpfun

WALLET = "1" * 31 + "2"
PROFILE = {"username": "Example", "userId": "test", "wallet": WALLET, "kind": "person"}


def run(monkeypatch, *args):
    monkeypatch.setenv("SCRAPERX_NO_SKILL_HINT", "1")
    monkeypatch.setattr(sys, "argv", ["scraperx", *args])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    return exit_info.value.code or 0


@pytest.mark.parametrize("command", ["pumpfun", "pump-posts", "pump-board"])
def test_help_offline(command, monkeypatch, capsys):
    assert run(monkeypatch, command, "--help") == 0
    assert "scraperx " + command in capsys.readouterr().out


def test_local_comparison_does_not_send_expected(monkeypatch, capsys):
    search = Mock(return_value=[PROFILE])
    monkeypatch.setattr(pumpfun.Client, "search", search)
    assert run(monkeypatch, "pumpfun", "--exact", "Example", "--expect", "1" * 31 + "3") == 1
    assert [c.args[0] for c in search.call_args_list] == ["Example", WALLET]
    (row,) = json.loads(capsys.readouterr().out)
    assert row["status"] == "mismatch" and row["expected_match"] is False


def test_rank_output_is_allowlisted(monkeypatch, capsys):
    board = Mock(return_value=[dict(PROFILE, calls=4, twoX=50, extra="discard", tailPnl4h=0)])
    monkeypatch.setattr(pumpfun.Client, "board", board)
    monkeypatch.setattr(pumpfun.Client, "search", Mock(return_value=[PROFILE]))
    assert run(monkeypatch, "pumpfun", "--top", "1", "--window", "monthly") == 0
    board.assert_called_once_with("monthly", 1)
    (row,) = json.loads(capsys.readouterr().out)
    assert row["tailPnl4h"] == 0 and row["tailPnl24h"] is None and "extra" not in row


def test_post_errors_keep_transport_details_private(monkeypatch, capsys):
    monkeypatch.setattr(pump_posts, "fetch", Mock(side_effect=OSError("sensitive transport details")))
    assert run(monkeypatch, "pump-posts") == 2
    out = capsys.readouterr()
    assert "sensitive" not in out.err and not out.out


def test_redirects_are_refused():
    assert pumpfun._DirectOnly().redirect_request(None, None, 302, "", {}, "https://example.invalid/") is None


@pytest.mark.parametrize("suffix", ["/api/top", "/api/top?window=daily"])
def test_browser_blocks_redirects(suffix):
    route = Mock()
    route.request.url = pumpfun.SITE + suffix
    route.request.method = "GET"
    route.fetch.return_value.status = 302
    pump_board._route_request(route)
    route.fetch.assert_called_once_with(max_redirects=0)
    route.abort.assert_called_once()
    route.fulfill.assert_not_called()


@pytest.mark.parametrize("url", ["https://example.invalid/api/top", pumpfun.SITE + "/other"])
def test_browser_rejects_unrelated_requests_before_network(url):
    route = Mock()
    route.request.url = url
    route.request.method = "GET"
    pump_board._route_request(route)
    route.fetch.assert_not_called()
    route.abort.assert_called_once()
