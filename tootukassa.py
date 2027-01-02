"""Eesti Töötukassa avaliku tööpakkumiste otsingu GraphQL-klient."""

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import replace
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from models import JobOffer, Salary

BASE_URL = "https://www.tootukassa.ee"
GRAPHQL_URL = f"{BASE_URL}/web/graphql"
PAGE_SIZE = 100
SALARY_BATCH_SIZE = 40
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
LIST_FIELDS = "id nimetus ametinimetusTapsustus alias asutusNimi brandNimi aadressid"


class ToootsinguViga(Exception):
    """Töötukassa päringut või vastust ei saanud lõpuni töödelda."""


def graphql(query: str, variables: dict) -> dict:
    """Saada päring Töötukassa avalikule liidesele ja kontrolli JSON-vastust."""
    request = Request(
        GRAPHQL_URL,
        data=json.dumps({"query": query, "variables": variables}).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "Programmeerimise-Grupitoo/1.0",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        if error.code == 429:
            raise ToootsinguViga(
                "Töötukassa piirab päringuid. Proovi hiljem uuesti."
            ) from error
        raise ToootsinguViga(f"Töötukassa vastas HTTP veaga {error.code}.") from error
    except (URLError, OSError) as error:
        raise ToootsinguViga(
            "Töötukassaga ei saanud ühendust. Kontrolli internetiühendust."
        ) from error

    if len(body) > MAX_RESPONSE_BYTES:
        raise ToootsinguViga("Töötukassa vastus ületas lubatud suuruse.")
    try:
        payload = json.loads(body, parse_float=Decimal)
    except (ValueError, RecursionError) as error:
        raise ToootsinguViga("Töötukassa tagastas vigase JSON-vastuse.") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise ToootsinguViga("Töötukassa ei tagastanud oodatud GraphQL-andmeid.")
    if payload.get("errors"):
        raise ToootsinguViga(
            "Töötukassa GraphQL-päring ebaõnnestus. Proovi hiljem uuesti."
        )
    return payload["data"]


def iter_rows(
    keyword: str, *, public_salary: bool = False, limit: int | None = None
) -> Iterator[dict]:
    """Loe pakkumisi lehekülgede kaupa ja välista korduvad kuulutused."""
    fields = "id" if public_salary else LIST_FIELDS
    query = f"""
    query jobOfferSearch($first: Int, $cursor: Cursor, $searchInput: InputToopakkumineAvalikOtsingDTO) {{
      jobOffersQuery(first: $first, after: $cursor, searchInput: $searchInput) {{
        edges {{ {fields} }}
        pageInfo {{ endCursor hasNextPage }}
      }}
    }}
    """
    filters = {"otsisona": keyword or None, "palkAvalik": int(public_salary)}
    cursor = None
    seen_cursors = set()
    seen_ids = set()

    while True:
        page_size = (
            PAGE_SIZE if limit is None else min(PAGE_SIZE, limit - len(seen_ids))
        )
        data = graphql(
            query, {"first": page_size, "cursor": cursor, "searchInput": filters}
        )
        page = data.get("jobOffersQuery")
        if not isinstance(page, dict):
            raise ToootsinguViga("Töötukassa vastusest puudub tööpakkumiste nimekiri.")
        rows, page_info = page.get("edges"), page.get("pageInfo")
        if not isinstance(rows, list) or not isinstance(page_info, dict):
            raise ToootsinguViga("Töötukassa nimekirja vorming on muutunud.")
        for row in rows:
            if (
                not isinstance(row, dict)
                or type(row.get("id")) is not int
                or row["id"] <= 0
            ):
                raise ToootsinguViga(
                    "Töötukassa vastuses on vigase tunnusega kuulutus."
                )
            if row["id"] in seen_ids:
                continue
            seen_ids.add(row["id"])
            yield row
            if len(seen_ids) == limit:
                return

        has_next_page = page_info.get("hasNextPage")
        if has_next_page is False:
            return
        # Järgmise lehe tunnus tuleb serverist. Korduv tunnus peatab vigase otsingu.
        cursor = page_info.get("endCursor")
        if (
            has_next_page is not True
            or not rows
            or not isinstance(cursor, str)
            or not cursor
        ):
            raise ToootsinguViga(
                "Töötukassa ei andnud järgmise lehe jaoks vajalikku tunnust."
            )
        if cursor in seen_cursors:
            raise ToootsinguViga("Töötukassa saatis sama lehenumbri mitu korda.")
        seen_cursors.add(cursor)


def clean_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(
        "".join(char if char.isprintable() else " " for char in value).split()
    )


def parse_offer(row: dict) -> JobOffer:
    """Koosta Töötukassa rea põhjal tööpakkumine ja selle originaallink."""
    title = clean_text(row.get("nimetus"))
    if not title:
        raise ToootsinguViga("Töötukassa vastusest puudub ametinimetus.")
    addresses = row.get("aadressid")
    locations = (
        tuple(filter(None, map(clean_text, addresses)))
        if isinstance(addresses, list)
        else ()
    )
    alias = row.get("alias")
    if not isinstance(alias, str) or not re.fullmatch(r"[a-zA-Z0-9-]+", alias):
        alias = str(row["id"])
    return JobOffer(
        id=row["id"],
        title=title,
        employer=clean_text(row.get("asutusNimi")) or clean_text(row.get("brandNimi")),
        locations=locations,
        url=f"{BASE_URL}/et/toopakkumised/{alias}",
        subtitle=clean_text(row.get("ametinimetusTapsustus")),
    )


def salary_amount(value: object) -> Decimal | None:
    if type(value) is int or isinstance(value, Decimal):
        number = Decimal(value)
        if number.is_finite() and number > 0:
            return number
    return None


def parse_salary(offer_details: dict | None) -> Salary | None:
    """Tagasta kuulutuse avalikud palgapiirid ja täpsustus, kui need on olemas."""
    if not isinstance(offer_details, dict):
        return None
    workplace = offer_details.get("tookohaAndmed")
    if not isinstance(workplace, dict) or workplace.get("onPalkAvalik") != 1:
        return None
    lower = salary_amount(workplace.get("tootasuAlates"))
    upper = salary_amount(workplace.get("tootasuKuni"))
    note = clean_text(workplace.get("tootasuTapsustus"))
    if lower is None and upper is None and not note:
        return None
    return Salary(lower, upper, note)


def fetch_salary_batch(ids: list[int]) -> dict[int, Salary | None]:
    """Küsi ühe päringuga mitme kuulutuse palgaandmed ja seo need ID-ga."""
    fields = "tookohaAndmed { onPalkAvalik tootasuAlates tootasuKuni tootasuTapsustus }"
    selections = [
        f"job_{offer_id}: publicJobOfferQuery(jobOfferId: {offer_id}) {{ {fields} }}"
        for offer_id in ids
    ]
    query = "query PublishedSalaries {\n" + "\n".join(selections) + "\n}"
    data = graphql(query, {})
    if any(f"job_{offer_id}" not in data for offer_id in ids):
        raise ToootsinguViga("Töötukassa vastusest puudub osa küsitud palgaandmeid.")
    return {offer_id: parse_salary(data[f"job_{offer_id}"]) for offer_id in ids}


def fetch_offers(
    keyword: str = "",
    *,
    limit: int | None = None,
    progress: Callable[[str], None] = print,
) -> list[JobOffer]:
    """Laadi otsingutulemused ja lisa neile avaldatud palgainfo."""
    offers = [parse_offer(row) for row in iter_rows(keyword, limit=limit)]
    if not offers:
        return []

    # Põhinimekirjas palgasummasid pole. Detailid küsime avaliku palgaga pakkumistele.
    offer_ids = {offer.id for offer in offers}
    salary_ids = []
    for row in iter_rows(keyword, public_salary=True):
        if row["id"] in offer_ids:
            salary_ids.append(row["id"])
            if len(salary_ids) == len(offer_ids):
                break

    salaries = {}
    for offset in range(0, len(salary_ids), SALARY_BATCH_SIZE):
        batch = salary_ids[offset : offset + SALARY_BATCH_SIZE]
        progress(f"Laen palgaandmeid ({offset + len(batch)}/{len(salary_ids)}) …")
        salaries.update(fetch_salary_batch(batch))
    return [replace(offer, salary=salaries.get(offer.id)) for offer in offers]


def split_keywords(text: str) -> list[str]:
    """Eralda fraasid komade juurest ja säilita esimene kirjapilt."""
    terms = {}
    for part in text.split(","):
        term = " ".join(part.split())
        if any(c.isalnum() for c in term):
            terms.setdefault(term.casefold(), term)
    return list(terms.values())


def search_many(keyword: str, *, limit: int | None = None,
                progress: Callable[[str], None] = print) -> list[JobOffer]:
    """Ühenda otsingud kuulutuse ID järgi ja rakenda ühist ülempiiri."""
    terms = split_keywords(keyword)
    if not terms:
        if keyword.strip():
            raise ToootsinguViga("Sisesta vähemalt üks märksõna.")
        return fetch_offers("", limit=limit, progress=progress)

    unique = {}
    for index, term in enumerate(terms, 1):
        progress(f"Otsin ({index}/{len(terms)})  {term} …")
        for offer in fetch_offers(term, limit=limit, progress=progress):
            unique.setdefault(offer.id, offer)
            if len(unique) == limit:
                return list(unique.values())
    return list(unique.values())
