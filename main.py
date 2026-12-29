"""Tööotsingu abilise käivitamine käsurealt."""

import argparse
import sys
from decimal import Decimal

from models import JobOffer, Salary, summarize
from tootukassa import ToootsinguViga, fetch_offers


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("sisesta positiivne täisarv") from error
    if number < 1:
        raise argparse.ArgumentTypeError("sisesta positiivne täisarv")
    return number


def euros(value: Decimal) -> str:
    number = format(value, ",f")
    whole, _, fraction = number.partition(".")
    fraction = fraction.rstrip("0")
    amount = whole.replace(",", " ")
    if fraction:
        amount += f",{fraction}"
    return f"{amount} €"


def format_salary(salary: Salary | None) -> str:
    """Vormista palgasumma, vahemik või kuulutuses toodud üksik piir."""
    if salary is None:
        return "Avaldamata"
    lower, upper = salary.lower, salary.upper
    if lower is not None and upper is not None:
        if lower == upper:
            return euros(lower)
        return f"{euros(lower)} – {euros(upper)}"
    if lower is not None:
        return f"alates {euros(lower)}"
    if upper is not None:
        return f"kuni {euros(upper)}"
    return "Summat pole märgitud"


def print_results(offers: list[JobOffer]) -> None:
    """Kuva käsureal tööpakkumised ja avaldatud palgasummade kokkuvõte."""
    if not offers:
        print("Sobivaid tööpakkumisi ei leitud.")
    for index, offer in enumerate(offers, start=1):
        print(f"\n{index}. {offer.title}")
        if offer.subtitle:
            print(f"   {offer.subtitle}")
        print(f"   Tööandja: {offer.employer or 'Märkimata'}")
        print(f"   Asukoht: {', '.join(offer.locations) or 'Märkimata'}")
        print(f"   Töötasu: {format_salary(offer.salary)}")
        if offer.salary and offer.salary.note:
            print(f"   Töötasu täpsustus: {offer.salary.note}")
        print(f"   {offer.url}")

    stats = summarize(offers)
    print(f"\nKuvatud tööpakkumisi: {stats.total}")
    print(f"Arvulise palgaandmega pakkumisi: {stats.with_salary}")
    if stats.lowest is not None and stats.highest is not None:
        print(f"Madalaim avaldatud palgasumma: {euros(stats.lowest)}")
        print(f"Kõrgeim avaldatud palgasumma: {euros(stats.highest)}")


def main(argv: list[str] | None = None) -> int:
    """Käivita otsing käsurea argumendi või kasutaja sisestuse põhjal."""
    parser = argparse.ArgumentParser(
        description="Otsi Eesti Töötukassa avalikke tööpakkumisi ja võrdle avaldatud palku."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--all", action="store_true", help="Lae kõik avaliku otsingu pakkumised."
    )
    mode.add_argument(
        "--keyword", metavar="MÄRKSÕNA", help="Otsi ametinimetuse või märksõna järgi."
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
        metavar="ARV",
        help="Piira kuvatavate pakkumiste arvu.",
    )
    args = parser.parse_args(argv)

    if args.keyword is not None and not args.keyword.strip():
        parser.error("sisesta otsisõna või kasuta kõigi pakkumiste jaoks lippu --all")
    try:
        if args.all:
            keyword = ""
        elif args.keyword is not None:
            keyword = args.keyword.strip()
        else:
            keyword = input(
                "Sisesta märksõna või vajuta kõigi pakkumiste laadimiseks Enter: "
            ).strip()

        def status(message: str) -> None:
            print(message, file=sys.stderr, flush=True)

        status("Laen tööpakkumisi Töötukassast …")
        offers = fetch_offers(keyword, limit=args.limit, progress=status)
        print_results(offers)
    except EOFError:
        print("Viga: sisesta märksõna või kasuta lippu --all.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nOtsing katkestati.", file=sys.stderr)
        return 130
    except ToootsinguViga as error:
        print(f"Viga: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
