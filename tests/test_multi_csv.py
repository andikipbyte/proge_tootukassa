"""Mitme otsingu ja CSV kontroll ilma võrguühenduseta."""

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from export_csv import HEADERS, build_table, save_csv
from gui import search_jobs
from models import JobOffer
from tootukassa import search_many, split_keywords


class MultiSearchTests(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(split_keywords(" Koka  abi, ,Müüja,koka ABI,"), ["Koka abi", "Müüja"])

    @patch("tootukassa.fetch_offers")
    def test_merge_and_rank(self, fetch):
        first = JobOffer(1, "Vanemmüüja", "", (), "")
        second = JobOffer(2, "Koka abi", "", (), "")
        fetch.side_effect = [[first], [first, second]]
        results = search_jobs("müüja, koka abi, Müüja", lambda _: None)
        self.assertEqual(results, [second, first])
        self.assertEqual([c.args[0] for c in fetch.call_args_list], ["müüja", "koka abi"])

    @patch("tootukassa.fetch_offers")
    def test_limit(self, fetch):
        fetch.return_value = [JobOffer(1, "Kokk", "", (), "")]
        self.assertEqual(len(search_many("kokk, õpetaja", limit=1, progress=str)), 1)
        fetch.assert_called_once()

    def test_export(self):
        offer = JobOffer(7, "Õpetaja", 'OÜ "A;B"', ("Tartu", "Võru"), "https://example.org")
        table = build_table([offer])
        self.assertEqual(table[0][2], "Tartu, Võru")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tööd.csv"
            save_csv(path, table)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(list(csv.reader(stream, delimiter=";")), [HEADERS, *table])

    def test_formula(self):
        from export_csv import safe_cell
        self.assertEqual(safe_cell(" =1+1"), "' =1+1")
