"""Tööpakkumised, avaldatud palgavahemikud ja koondstatistika."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Salary:
    lower: Decimal | None
    upper: Decimal | None
    note: str = ""


@dataclass(frozen=True)
class JobOffer:
    id: int
    title: str
    employer: str
    locations: tuple[str, ...]
    url: str
    subtitle: str = ""
    salary: Salary | None = None


@dataclass(frozen=True)
class Statistics:
    total: int
    with_salary: int
    lowest: Decimal | None
    highest: Decimal | None


def summarize(offers: list[JobOffer]) -> Statistics:
    """Loenda pakkumised ja leia teadaolevatest palgapiiridest vähim ning suurim."""
    salaries = [offer.salary for offer in offers if offer.salary is not None]
    amounts = [
        amount
        for salary in salaries
        for amount in (salary.lower, salary.upper)
        if amount is not None
    ]
    return Statistics(
        total=len(offers),
        with_salary=sum(
            salary.lower is not None or salary.upper is not None for salary in salaries
        ),
        lowest=min(amounts, default=None),
        highest=max(amounts, default=None),
    )
