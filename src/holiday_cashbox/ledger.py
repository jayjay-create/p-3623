"""Holidays and the rules they keep."""

import unicodedata
from dataclasses import dataclass

from holiday_cashbox import messages

PEOPLE_PER_HOLIDAY = 6
NAME_LENGTH = 40
PURPOSE_LENGTH = 200
LARGEST_AMOUNT = 99_999_999  # cents


class Refused(Exception):
    """Nothing was saved. `message` is a German sentence for the user."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _is_text(text: object, length: int) -> bool:
    return (
        isinstance(text, str)
        and 0 < len(text) <= length
        # Cc: control characters, Cs: lone surrogates
        and not any(unicodedata.category(char) in ("Cc", "Cs") for char in text)
    )


@dataclass(frozen=True)
class Entry:
    id: int
    kind: str
    cents: int
    purpose: str
    payer: str
    takers: tuple[str, ...]  # in the order of the holiday's people
    date: str  # the day it was recorded, ISO

    def __post_init__(self) -> None:
        if not 0 < self.cents <= LARGEST_AMOUNT:
            raise Refused(messages.AMOUNT)
        if not _is_text(self.purpose, PURPOSE_LENGTH):
            raise Refused(messages.PURPOSE)


@dataclass(frozen=True)
class Holiday:
    id: int
    name: str
    people: tuple[str, ...]
    entries: tuple[Entry, ...] = ()

    def __post_init__(self) -> None:
        if not _is_text(self.name, NAME_LENGTH):
            raise Refused(messages.HOLIDAY_NAME)
        if len(self.people) != PEOPLE_PER_HOLIDAY:
            raise Refused(messages.SIX_PEOPLE)
        if not all(_is_text(person, NAME_LENGTH) for person in self.people):
            raise Refused(messages.PERSON_NAME)
        if len({person.casefold() for person in self.people}) != len(self.people):
            raise Refused(messages.EQUAL_NAMES)
        for entry in self.entries:
            if entry.payer not in self.people:
                raise Refused(messages.PAYER)
            # Equal to this only if each taker is a person, once, in their order.
            ordered = tuple(name for name in self.people if name in entry.takers)
            if not entry.takers or entry.takers != ordered:
                raise Refused(messages.TAKERS)


def shares(entry: Entry) -> dict[str, int]:
    """What each taker bears of an entry, in cents.

    Part of the data format, since changing it changes old balances: the cents
    left over go one each to the takers from position `id % takers` on.
    """
    share, left_over = divmod(entry.cents, len(entry.takers))
    first = entry.id % len(entry.takers)
    return {
        name: share + ((position - first) % len(entry.takers) < left_over)
        for position, name in enumerate(entry.takers)
    }


def balances(holiday: Holiday) -> list[int]:
    """What each person gets back (above 0) or still owes, in the order of `people`."""
    cents = dict.fromkeys(holiday.people, 0)
    for entry in holiday.entries:
        cents[entry.payer] += entry.cents
        for name, share in shares(entry).items():
            cents[name] -= share
    return list(cents.values())
