"""Tööotsingu ja palgastatistika testid sünteetiliste GraphQL-vastustega."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from unittest.mock import patch
from urllib.error import HTTPError

import main
import tootukassa
from models import summarize


def row(offer_id, title):
    return {
        "id": offer_id,
        "nimetus": title,
        "asutusNimi": "Näidisettevõte",
        "aadressid": ["Harju maakond, Tallinn"],
        "alias": f"naidis-{offer_id}",
    }


def page(offers, next_cursor=None):
    return {
        "jobOffersQuery": {
            "edges": offers,
            "pageInfo": {
                "endCursor": next_cursor,
                "hasNextPage": next_cursor is not None,
            },
        }
    }


def salary_details(lower=None, upper=None, *, public=1):
    return {
        "tookohaAndmed": {
            "tootasuAlates": lower,
            "tootasuKuni": upper,
            "onPalkAvalik": public,
        }
    }


class JobSearchTests(unittest.TestCase):
    def test_keyword_search_with_pagination_salary_and_duplicate(self):
        first = row(101, "Andmeanalüütik")
        second = row(102, "Andmekvaliteedi analüütik")
        third = row(103, "Ärianalüütik")
        responses = [
            page([first, second], "next-page"),
            page([second, third]),
            page([{"id": 101}, {"id": 102}]),
            {
                "job_101": salary_details(Decimal("1250.50"), 2500),
                "job_102": salary_details(1600),
            },
        ]
        output, errors = io.StringIO(), io.StringIO()
        with patch("tootukassa.graphql", side_effect=responses) as graphql:
            with redirect_stdout(output), redirect_stderr(errors):
                exit_code = main.main(["--keyword", "analüütik"])

        self.assertEqual(exit_code, 0)
        self.assertEqual(
            graphql.call_args_list[0].args[1]["searchInput"]["otsisona"], "analüütik"
        )
        self.assertEqual(graphql.call_args_list[1].args[1]["cursor"], "next-page")
        self.assertEqual(
            graphql.call_args_list[2].args[1]["searchInput"]["palkAvalik"], 1
        )
        self.assertNotIn("job_103", graphql.call_args_list[3].args[0])
        for expected in (
            "Andmeanalüütik",
            "Tööandja: Näidisettevõte",
            "Asukoht: Harju maakond, Tallinn",
            "Töötasu: alates 1 600 €",
            "Töötasu: Avaldamata",
            "https://www.tootukassa.ee/et/toopakkumised/naidis-101",
            "Kuvatud tööpakkumisi: 3",
            "Arvulise palgaandmega pakkumisi: 2",
            "Madalaim avaldatud palgasumma: 1 250,5 €",
            "Kõrgeim avaldatud palgasumma: 2 500 €",
        ):
            self.assertIn(expected, output.getvalue())

    def test_all_with_limit_and_no_public_salary(self):
        responses = [
            page([row(101, "Müüja")], "next-page"),
            page([{"id": 101}]),
            {"job_101": salary_details(1000, 2000, public=0)},
        ]
        with patch("tootukassa.graphql", side_effect=responses) as graphql:
            offers = tootukassa.fetch_offers(limit=1, progress=lambda message: None)

        first_request = graphql.call_args_list[0].args[1]
        self.assertIsNone(first_request["searchInput"]["otsisona"])
        self.assertEqual(first_request["first"], 1)
        self.assertEqual(len(offers), 1)
        self.assertIsNone(offers[0].salary)
        self.assertIsNone(summarize(offers).highest)

    def test_empty_search_skips_salary_requests(self):
        with patch("tootukassa.graphql", return_value=page([])) as graphql:
            self.assertEqual(tootukassa.fetch_offers("olematu amet"), [])
        graphql.assert_called_once()

    def test_repeating_cursor_is_reported(self):
        responses = [
            page([row(101, "Müüja")], "same"),
            page([row(102, "Kokk")], "same"),
        ]
        with patch("tootukassa.graphql", side_effect=responses):
            with self.assertRaises(tootukassa.ToootsinguViga):
                list(tootukassa.iter_rows(""))

    def test_graphql_decodes_decimal_and_sends_unicode_keyword(self):
        payload = b'{"data": {"amount": 10.25}}'
        with patch("tootukassa.urlopen", return_value=io.BytesIO(payload)) as urlopen:
            result = tootukassa.graphql(
                "query Example { amount }", {"keyword": "müüja"}
            )
        self.assertEqual(result["amount"], Decimal("10.25"))
        self.assertEqual(
            json.loads(urlopen.call_args.args[0].data)["variables"],
            {"keyword": "müüja"},
        )

    def test_graphql_errors_and_non_json_are_reported(self):
        for payload in (
            b"<html>Error</html>",
            b'{"data": {}, "errors": [{"message": "error"}]}',
        ):
            with self.subTest(payload=payload):
                with patch("tootukassa.urlopen", return_value=io.BytesIO(payload)):
                    with self.assertRaises(tootukassa.ToootsinguViga):
                        tootukassa.graphql("query Example { amount }", {})

    def test_http_rate_limit_gives_friendly_cli_error(self):
        failure = HTTPError(tootukassa.GRAPHQL_URL, 429, "", {}, None)
        errors = io.StringIO()
        with patch("tootukassa.urlopen", side_effect=failure), redirect_stderr(errors):
            self.assertEqual(main.main(["--all"]), 1)
        self.assertIn("Töötukassa piirab päringuid", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
