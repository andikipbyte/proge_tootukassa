"""Kontrollib CV faile ja avaliku otsingu päringuid sünteetiliste andmetega."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from cv_match import CvViga, read_cv, recommend_offer
from gui import cv_suggestion, is_offer_url, search_jobs
from tootukassa import parse_offer


def write_docx(path: Path) -> None:
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/></Relationships>',
        )
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>Näidiskandidaat</w:t></w:r></w:p>"
            "<w:p><w:r><w:t>Keevi</w:t></w:r><w:r><w:t>taja</w:t></w:r></w:p>"
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>TIG-keevitamine</w:t></w:r>"
            "</w:p></w:tc></w:tr></w:tbl></w:body></w:document>",
        )


def write_pdf(path: Path, *, with_text: bool = True) -> None:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    if with_text:
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 14 Tf 50 750 Td (Keevitaja. Keevitamine TIG.) Tj ET")
        page[NameObject("/Contents")] = stream
    writer.write(path)


def row(offer_id: int, title: str) -> dict:
    return {"id": offer_id, "nimetus": title, "alias": f"toopakkumine-{offer_id}"}


def page(rows: list[dict], cursor: str | None = None) -> dict:
    return {
        "jobOffersQuery": {
            "edges": rows,
            "pageInfo": {"hasNextPage": cursor is not None, "endCursor": cursor},
        },
    }


class CvSearchTests(unittest.TestCase):
    def test_reads_word_runs_and_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "naidis.docx"
            write_docx(path)
            self.assertEqual(
                read_cv(path), "Näidiskandidaat\nKeevitaja\nTIG-keevitamine"
            )

    def test_reads_text_pdf_and_reports_empty_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "naidis.pdf"
            write_pdf(path)
            self.assertIn("Keevitaja", read_cv(path))
            write_pdf(path, with_text=False)
            with self.assertRaisesRegex(CvViga, "loetavat teksti"):
                read_cv(path)

    def test_rejects_bad_word_file_before_network_request(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "loetamatu.docx"
            path.write_bytes(b"Invalid DOCX")
            with patch("tootukassa.graphql") as graphql:
                with self.assertRaises(CvViga):
                    cv_suggestion(path, lambda message: None)
            graphql.assert_not_called()

    def test_exact_cv_role_wins_and_job_skill_alone_can_match(self):
        offers = [
            parse_offer(row(1, "Müüja")),
            parse_offer(row(2, "Lukksepp-keevitaja")),
            parse_offer(row(3, "Keevitaja")),
        ]
        match = recommend_offer("Keevitajana töötamine ja TIG-keevitamine", offers)
        self.assertEqual(match.offer.id, 3)
        self.assertIn("Keevitaja", match.reason)
        skill_match = recommend_offer("Oskused: MIG/MAG", offers)
        self.assertEqual(skill_match.offer.id, 2)
        self.assertIn("mig mag", skill_match.reason)
        self.assertIsNone(recommend_offer("Kokku on kogemust kümme aastat", offers))

    def test_cv_suggestion_only_sends_public_queries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "naidis.docx"
            write_docx(path)
            responses = [
                page([row(4, "Müüja")], "more"),
                page([row(5, "Lukksepp-keevitaja")]),
                {
                    "job_5": {
                        "tookohaAndmed": {"onPalkAvalik": 1, "tootasuAlates": 1600}
                    }
                },
            ]
            with patch("tootukassa.graphql", side_effect=responses) as graphql:
                match = cv_suggestion(path, lambda message: None)
            self.assertEqual(match.offer.id, 5)
            self.assertEqual(match.offer.salary.lower, 1600)
            for call in graphql.call_args_list[:2]:
                self.assertIsNone(call.args[1]["searchInput"]["otsisona"])
            payload = str(graphql.call_args_list)
            self.assertNotIn("Näidiskandidaat", payload)
            self.assertNotIn("naidis.docx", payload)
            self.assertNotIn("TIG-keevitamine", payload)

    def test_manual_search_preserves_all_pages_and_ranks_title_matches(self):
        near = row(10, "Lukksepp-keevitaja")
        responses = [
            page([row(9, "Metallitöötleja"), near], "more"),
            page([near, row(11, "Keevitaja")]),
            page([]),
        ]
        with patch("tootukassa.graphql", side_effect=responses) as graphql:
            offers = search_jobs("keevitaja", lambda message: None)
        self.assertEqual([offer.id for offer in offers], [11, 10, 9])
        self.assertEqual(graphql.call_args_list[1].args[1]["cursor"], "more")
        self.assertEqual(
            graphql.call_args_list[1].args[1]["searchInput"]["otsisona"], "keevitaja"
        )

    def test_application_links_are_restricted_to_tootukassa_listings(self):
        valid = "https://www.tootukassa.ee/et/toopakkumised/keevitaja-123"
        self.assertTrue(is_offer_url(valid))
        for invalid in (
            "http://www.tootukassa.ee/et/toopakkumised/keevitaja-123",
            "https://www.tootukassa.ee.example.org/et/toopakkumised/keevitaja-123",
            "https://www.tootukassa.ee/et/toopakkumised/../login",
        ):
            self.assertFalse(is_offer_url(invalid))


if __name__ == "__main__":
    unittest.main()
