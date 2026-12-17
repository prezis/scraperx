import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from scraperx.pumpfun import (
    Client,
    SourceError,
    csv_cell,
    flag_conflicts,
    is_address,
    lookup,
    ranked_profiles,
    resolve,
)

W = "1" * 31 + "2"
V = "1" * 31 + "3"
P = {"username": "Example", "userId": "id", "wallet": W, "kind": "person"}


def run_query(*rows, query="Example", expected=None):
    c = Mock()
    c.search.side_effect = rows
    return resolve(c, query, expected)


Q = dict(P, username="Example1", wallet=V, userId="second")


class Discovery(unittest.TestCase):
    def test_similar_name_preserved_and_deduplicated(self):
        c = Mock()
        c.search.side_effect = {
            "Example": [Q, P, Q],
            "Example1": [Q],
            V: [Q],
            W: [P],
        }.__getitem__
        rows = lookup(c, "Example", expected=W)
        self.assertEqual(
            [
                (
                    r["username"],
                    r["wallet"],
                    r["user_id"],
                    r["expected_match"],
                    r["exact_match"],
                )
                for r in rows
            ],
            [("Example1", V, "second", None, False), ("Example", W, "id", True, True)],
        )

    def test_swapped_wallets(self):
        c = Mock()
        c.search.side_effect = {
            "Exam": [dict(P, wallet=V), dict(Q, wallet=W)],
            "Example": [P],
            "Example1": [Q],
        }.__getitem__
        rows = lookup(c, "Exam")
        self.assertEqual([r["status"] for r in rows], ["name_conflict"] * 2)
        self.assertEqual([r["wallet"] for r in rows], [None, None])
        self.assertEqual([r["candidate_wallet"] for r in rows], [V, W])

    def test_reverse_conflict_only_affects_wrong_row(self):
        c = Mock()
        c.search.side_effect = {
            "Example": [P, Q],
            "Example1": [Q],
            W: [P],
            V: [dict(Q, userId="id")],
        }.__getitem__
        good, bad = lookup(c, "Example")
        self.assertEqual(
            (good["wallet"], bad["wallet"], bad["candidate_wallet"], bad["status"]),
            (W, None, V, "reverse_conflict"),
        )

    def test_fragment_is_never_assigned_an_address(self):
        c = Mock()
        c.search.side_effect = {"Exam": [P], "Example": [P], W: [P]}.__getitem__
        row, missing = lookup(c, "Exam", expected=W)
        self.assertEqual(
            (row["username"], row["exact_match"], row["expected_match"]),
            ("Example", False, None),
        )
        self.assertEqual(missing["status"], "no_exact_match")

    def test_same_wallet_two_users(self):
        a = run_query([P], [P])
        b = run_query([dict(Q, wallet=W)], [dict(Q, wallet=W)], query="Example1")
        flag_conflicts([a, b])
        for row in [a, b]:
            self.assertEqual(
                (row["wallet"], row["status"], row["candidate_wallet"]),
                (None, "identity_conflict", W),
            )

    def test_timeout_does_not_drop_other_profiles(self):
        c = Mock()
        c.search.side_effect = [[Q, P], SourceError("network_error"), [P]]
        bad, good = lookup(c, "Example")
        self.assertEqual(bad["status"], "network_error")
        self.assertEqual(good["wallet"], W)

    def test_cache_scoped_to_client(self):
        c = Client()
        c.get = Mock(return_value=[P])
        c.search(W)
        c.search(W)
        self.assertEqual(c.get.call_count, 1)


class Tests(unittest.TestCase):
    def test_address(self):
        self.assertTrue(is_address(W))
        for x in [None, "1" * 33, "z" * 44, "0" * 44, "111", "1" * 31 + "I"]:
            self.assertFalse(is_address(x))

    def test_similar_first(self):
        r = run_query([dict(P, username="Example1"), P], [P], query="@example", expected=W)
        self.assertEqual((r["wallet"], r["expected_match"], r["rows_seen"]), (W, True, 2))

    def test_reverse(self):
        self.assertEqual(run_query([P], [P], query=W)["username"], "Example")

    def test_mismatch(self):
        r = run_query([P], [P], expected=V)
        self.assertEqual(r["status"], "mismatch")
        self.assertIs(r["expected_match"], False)

    def test_invalid_expected(self):
        self.assertEqual(run_query(expected="bad")["status"], "invalid_expected")

    def test_similar_and_x(self):
        r = run_query([dict(P, username="Example1", x="Example")])
        self.assertEqual(r["status"], "no_exact_match")
        self.assertIsNone(r["wallet"])

    def test_ambiguous(self):
        r = run_query([P, dict(P, wallet=V)])
        self.assertEqual(r["status"], "ambiguous")
        self.assertIsNone(r["wallet"])

    def test_different_id_or_name(self):
        for key in ("userId", "username"):
            r = run_query([P], [dict(P, **{key: "other"})])
            self.assertEqual(r["status"], "reverse_conflict")
            self.assertIsNone(r["wallet"])

    def test_no_guess(self):
        for p in (dict(P, kind="group"), dict(P, userId=None), dict(P, wallet="bad")):
            self.assertIsNone(run_query([p])["wallet"])

    def test_empty_reverse(self):
        self.assertEqual(run_query([P], [])["status"], "reverse_no_exact_match")

    def test_ranking_conflict(self):
        c = Mock()
        c.board.return_value = [dict(P, wallet=V)]
        c.search.return_value = [P]
        self.assertEqual(next(ranked_profiles(c, 1))["status"], "ranking_conflict")

    @patch("scraperx.pumpfun._open_public")
    def test_rate_limit(self, get):
        get.side_effect = HTTPError("url", 429, "slow", {}, None)
        c = Client()
        with self.assertRaisesRegex(SourceError, "http_429"):
            c.search("example")
        with self.assertRaisesRegex(SourceError, "requests_stopped"):
            c.search("other")
        self.assertEqual(get.call_count, 1)

    @patch("scraperx.pumpfun._open_public")
    def test_invalid_schema(self, get):
        get.return_value.__enter__.return_value.read.return_value = b'{"items":[{"foo":1}]}'
        self.assertEqual(resolve(Client(), "example")["status"], "schema_error")

    def test_public_board(self):
        c = Mock()
        c.board.return_value = [dict(P, rank=2, tailPnl24h=0, tailPnl4h=-100)]
        c.search.return_value = [P]
        r = next(ranked_profiles(c, 3, "monthly"))
        c.board.assert_called_once_with("monthly", 3)
        self.assertEqual((r["tailPnl24h"], r["tailPnl4h"], r["tailPnl1h"]), (0, -100, None))

    @patch("scraperx.pumpfun._open_public")
    def test_wrong_window(self, get):
        get.return_value.__enter__.return_value.read.return_value = b'{"window":"weekly","builtAt":1,"items":[]}'
        with self.assertRaisesRegex(SourceError, "invalid_board"):
            Client().board("daily")

    def test_csv(self):
        self.assertEqual(csv_cell("=fake"), "'=fake")


if __name__ == "__main__":
    unittest.main()
