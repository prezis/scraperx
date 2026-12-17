"""Fictional documents only. No network."""

import pytest

from scraperx.pump_board import HEADERS, parse_board

pytest.importorskip("scrapling")

ADDRESS = "1" * 31 + "2"


def board(nick="Example", wallet=ADDRESS):
    header = "".join(f"<th>{h}</th>" for h in HEADERS)
    identity = f'<div class="rk"><button data-watch="{wallet}" data-username="{nick}"></button><span>2</span></div>'
    cells = [
        identity,
        f'<div class="caller"><b>{nick}</b></div>',
        "42",
        "56",
        '<span class="hit">41%</span>',
        "52%",
        "2x",
        "1x",
        "1h",
        "1.2K",
        "-$2.1K",
        "\u2013",
    ]
    row = "".join(f"<td>{x}</td>" for x in cells)
    return (
        '<div id="win"><button class="on" data-w="monthly"></button></div>'
        f'<div id="board"><table><thead><tr>{header}</tr></thead><tbody><tr>{row}</tr></tbody></table></div>'
    )


def test_preserve_lossy_cells_and_ambiguous_horizon():
    data = parse_board(board())
    assert data["window"] == "monthly"
    (row,) = data["items"]
    assert row["calls"] == 56 and row["tailers"] is None
    assert row["display"] == {"calls": "56", "twoX": "41%", "tailers": "1.2K", "buyerPnlUnknownHorizon": "-$2.1K"}
    assert "tailPnl24h" not in row and "twoX" not in row


@pytest.mark.parametrize(
    "old,new",
    [
        ("monthly", "all"),
        ("Caller", "Other"),
        ("41%", "101%"),
        ("56", "unknown"),
        (ADDRESS, "short"),
        ('data-username="Example"', 'data-username="Example2"'),
        ("-$2.1K", "malformed"),
        ("<td>42</td>", ""),
    ],
)
def test_reject_schema_or_identity_drift(old, new):
    with pytest.raises(ValueError):
        parse_board(board().replace(old, new))


def test_duplicate_wallet():
    row = board().split("<tbody>")[1].split("</tbody>")[0]
    with pytest.raises(ValueError, match="ambiguous"):
        parse_board(board().replace("</tbody>", row.replace(">2</span>", ">3</span>") + "</tbody>"))


def test_unloaded_page_is_not_an_empty_ranking():
    with pytest.raises(ValueError):
        parse_board('<div id="view"></div>')


def test_offline_cli(tmp_path, capsys):
    import json

    from scraperx.pump_board import main

    file = tmp_path / "board.html"
    file.write_text(board())
    main(["--html", str(file)])
    data = json.loads(capsys.readouterr().out)
    assert data["items"][0]["wallet"] == ADDRESS
    assert "tailPnl24h" not in data["items"][0]
