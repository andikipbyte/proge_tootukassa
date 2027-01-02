"""Ekraanil ja CSV-failis kasutatav tööpakkumiste tabel."""

import csv
from pathlib import Path

from main import format_salary
from models import JobOffer

HEADERS = ["Ametinimetus", "Tööandja", "Asukoht", "Töötasu", "Link"]


def build_table(offers: list[JobOffer]) -> list[list[str]]:
    """Koosta kahemõõtmeline järjend, kus iga rida on üks kuulutus."""
    table = []
    for offer in offers:
        table.append([
            offer.title,
            offer.employer or "Märkimata",
            ", ".join(offer.locations) or "Märkimata",
            format_salary(offer.salary),
            offer.url,
        ])
    return table


def safe_cell(value: str) -> str:
    """Takista välisest allikast pärit teksti tõlgendamist valemina."""
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def save_csv(path: Path, table: list[list[str]]) -> None:
    """Kirjuta päis ja read Excelile sobiva kodeeringu ning eraldajaga."""
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output, delimiter=";")
        writer.writerow(HEADERS)
        for row in table:
            writer.writerow([safe_cell(cell) for cell in row])
