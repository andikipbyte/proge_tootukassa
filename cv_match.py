"""Loeb CV-d ja sobitab selle teksti avalike tööpakkumistega kohapeal."""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from models import JobOffer

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_XML_BYTES = 2 * 1024 * 1024
MAX_PDF_PAGES = 25
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
GENERIC_TITLES = {
    "assistent",
    "juht",
    "operaator",
    "spetsialist",
    "teenindaja",
    "töötaja",
}

# Ühes rühmas olevad ametinimetused ja oskused on samas valdkonnas.
ROLE_TERMS = (
    (("keevitaja", "welder"), ("keevitamine", "tig", "mig mag", "welding")),
    (("elektrik", "electrician"), ("elektripaigaldus", "elektritööd")),
    (
        ("raamatupidaja", "accountant"),
        ("raamatupidamine", "palgaarvestus", "accounting"),
    ),
    (
        ("tarkvaraarendaja", "programmeerija", "software developer"),
        ("programmeerimine", "python"),
    ),
    (
        ("klienditeenindaja", "müüja", "sales assistant"),
        ("kassasüsteem", "kassapidamine"),
    ),
    (
        ("laotöötaja", "laohoidja", "warehouse worker"),
        ("laohaldus", "kauba komplekteerimine"),
    ),
    (("kokk", "cook", "chef"), ("toiduvalmistamine", "menüü koostamine")),
    (("õmbleja", "seamstress"), ("õmblemine", "õmblusmasin")),
    (("puusepp", "tisler", "carpenter"), ("puidutöö", "puidutöötlemine")),
    (("puhastusteenindaja", "cleaner"), ("koristamine", "puhastustööd")),
)


class CvViga(Exception):
    """CV lugemine ei õnnestunud."""


@dataclass(frozen=True)
class Recommendation:
    offer: JobOffer
    reason: str


def read_docx(path: Path) -> str:
    """Loe DOCX-paketi põhitekst, säilitades lõikude ja tabelilahtrite teksti."""
    with ZipFile(path) as document:
        part = document.getinfo("word/document.xml")
        if part.file_size > MAX_DOCUMENT_XML_BYTES:
            raise CvViga("Wordi dokumendis on liiga palju teksti.")
        xml = document.read(part)
    if b"<!DOCTYPE" in xml.upper() or b"\x00" in xml:
        raise CvViga("Wordi dokumendi tekstiosa vormingut ei toetata.")
    root = ElementTree.fromstring(xml)
    return "\n".join(
        "".join(node.text or "" for node in paragraph.iter(f"{WORD_NS}t"))
        for paragraph in root.iter(f"{WORD_NS}p")
    )


def read_pdf(path: Path) -> str:
    """Eralda tekst PDF-i lehekülgedelt ja kontrolli faili lugemispiiranguid."""
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError as error:
        raise CvViga(
            "PDF-i lugemiseks on vaja pypdf teeki. Vaata README paigaldusjuhendit."
        ) from error

    try:
        with path.open("rb") as source:
            document = PdfReader(source)
            if document.is_encrypted:
                raise CvViga("PDF on parooliga kaitstud. Vali kaitseta CV.")
            if len(document.pages) > MAX_PDF_PAGES:
                raise CvViga(f"PDF võib olla kuni {MAX_PDF_PAGES} lehekülge pikk.")
            return "\n".join(page.extract_text() or "" for page in document.pages)
    except (PyPdfError, ValueError, RecursionError) as error:
        raise CvViga("PDF-i sisu ei õnnestunud lugeda. Vali teine CV.") from error


def read_cv(path: Path) -> str:
    """Kontrolli CV vormingut ja suurust ning tagasta loetav tekst."""
    extension = path.suffix.casefold()
    if extension not in {".pdf", ".docx"}:
        raise CvViga("Vali PDF või Wordi .docx fail.")
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise CvViga("CV fail võib olla kuni 10 MB.")
        text = read_pdf(path) if extension == ".pdf" else read_docx(path)
    except (
        OSError,
        BadZipFile,
        KeyError,
        ElementTree.ParseError,
        RuntimeError,
    ) as error:
        raise CvViga("CV faili ei õnnestunud lugeda. Vali teine fail.") from error
    if not any(char.isalpha() for char in text):
        raise CvViga(
            "CV-st ei leitud loetavat teksti. Vali tekstiga PDF või Wordi fail."
        )
    return text


def normalize(text: str) -> str:
    """Ühtlusta tähekuju ja kirjavahemärgid, et võrrelda sõnu ja fraase."""
    return " ".join(
        re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())
    )


def terms_in(haystack: str, terms: Iterable[str]) -> tuple[str, ...]:
    return tuple(term for term in terms if f" {term} " in haystack)


def role_in(cv: str, role: str) -> bool:
    return bool(terms_in(cv, (role, f"{role}na")))


def recommend_offer(text: str, offers: Iterable[JobOffer]) -> Recommendation | None:
    """Leia põhjendatav vaste CV teksti ja avalike ametinimetuste põhjal."""
    cv = f" {normalize(text)} "
    evidence = []
    for roles, skills in ROLE_TERMS:
        roles_found = tuple(role for role in roles if role_in(cv, role))
        skills_found = terms_in(cv, skills)
        if roles_found or skills_found:
            evidence.append((roles, roles_found, skills_found))

    # Täpne ametivaste kaalub üles seotud ameti või üksiku oskuse vaste.
    # Viigi korral jääb alles Töötukassa järjekorras varasem pakkumine.
    best: Recommendation | None = None
    best_score = (0, 0)
    for offer in offers:
        title = normalize(offer.title)
        if len(title) < 4 or title in GENERIC_TITLES:
            continue
        score = (0, 0)
        reason = ""
        if role_in(cv, title):
            score = (3, len(title.split()))
            reason = f"CV-s esineb amet „{offer.title}“."
        for roles, roles_found, skills_found in evidence:
            if not terms_in(f" {title} ", roles):
                continue
            if roles_found and score < (2, len(skills_found)):
                score = (2, len(skills_found))
                reason = f"CV-s esineb seotud amet „{roles_found[0]}“."
            elif skills_found and score < (1, len(skills_found)):
                score = (1, len(skills_found))
                reason = f"CV-s esineb oskus „{skills_found[0]}“."
        if score > best_score:
            best_score = score
            best = Recommendation(offer, reason)
    return best
