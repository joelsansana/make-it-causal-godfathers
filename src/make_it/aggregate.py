"""Sum signed transactions into one row per ID and one column per category."""

import csv
import math
from collections.abc import Iterable, Iterator
from typing import TextIO

REQUIRED = ("ID", "CATEGORIA", "MONTANTE")
Transaction = tuple[str, str, float]
Totals = tuple[tuple[str, ...], dict[str, dict[str, float]]]


class InputError(ValueError):
    """An input problem whose message never includes field values."""


def read_transactions(stream: TextIO) -> Iterator[Transaction]:
    reader = csv.reader(stream, strict=True)
    try:
        header = next(reader, [])
        if len(set(header)) != len(header) or not set(REQUIRED).issubset(header):
            raise InputError("expected unique headers with ID, CATEGORIA and MONTANTE")
        id_index, cat_index, amount_index = (header.index(name) for name in REQUIRED)
        for row in reader:
            if len(row) != len(header):
                raise InputError("row width does not match the header")
            try:
                amount = float(row[amount_index])
            except ValueError:
                raise InputError("amount must be a finite number") from None
            yield row[id_index], row[cat_index], amount
    except csv.Error, UnicodeError:
        raise InputError("expected a well-formed UTF-8 CSV") from None


def aggregate(transactions: Iterable[Transaction]) -> Totals:
    groups: dict[str, dict[str, list[float]]] = {}
    categories: set[str] = set()
    for key, category, amount in transactions:
        if not key.strip() or not category.strip() or "\0" in key or "\0" in category:
            raise InputError("ID and category must be nonempty text without NULs")
        if category == "ID":
            raise InputError("category conflicts with the ID output header")
        if not math.isfinite(amount):
            raise InputError("amount must be a finite number")
        groups.setdefault(key, {}).setdefault(category, []).append(amount)
        categories.add(category)
    if not groups:
        raise InputError("expected at least one transaction")

    columns = tuple(sorted(categories))
    try:
        totals = {
            key: {column: math.fsum(groups[key].get(column, ())) for column in columns}
            for key in sorted(groups)
        }
    except OverflowError:
        raise InputError("category total exceeds the supported numeric range") from None
    return columns, totals


def write_totals(stream: TextIO, result: Totals) -> None:
    categories, totals = result
    writer = csv.writer(stream)
    writer.writerow(("ID", *categories))
    for key, row in totals.items():
        writer.writerow((key, *(row[category] for category in categories)))
