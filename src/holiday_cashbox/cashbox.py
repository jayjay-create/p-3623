"""The one seam of the program: everything read and changed goes through here."""

import dataclasses
import threading
from datetime import date
from pathlib import Path
from typing import TypedDict, cast

from holiday_cashbox import messages, storage
from holiday_cashbox.ledger import Entry, Holiday, Refused, balances
from holiday_cashbox.money import format_amount, parse_amount

__all__ = ["Cashbox", "Refused", "State"]


class Balance(TypedDict):
    name: str
    cents: int
    amount: str
    text: str


class EntryState(TypedDict):
    entry: int
    kind: str
    amount: str  # as it could be typed again: no euro sign
    purpose: str
    payer: str
    takers: list[str]
    date: str


class HolidayState(TypedDict):
    holiday: int
    name: str
    balances: list[Balance]
    entries: list[EntryState]  # in the order they were recorded


class State(TypedDict):
    holidays: list[HolidayState]  # oldest first; the last one is the current one


def _words(cents: int) -> str:
    if cents > 0:
        return messages.GETS_BACK
    return messages.OWES if cents else messages.SETTLED


def _describe_entry(entry: Entry) -> EntryState:
    return {
        "entry": entry.id,
        "kind": entry.kind,
        "amount": format_amount(entry.cents).removesuffix(" €"),
        "purpose": entry.purpose,
        "payer": entry.payer,
        "takers": list(entry.takers),
        "date": entry.date,
    }


def _describe(holiday: Holiday) -> HolidayState:
    return {
        "holiday": holiday.id,
        "name": holiday.name,
        "balances": [
            {
                "name": name,
                "cents": cents,
                "amount": format_amount(abs(cents)),
                "text": _words(cents),
            }
            for name, cents in zip(holiday.people, balances(holiday), strict=True)
        ],
        "entries": [_describe_entry(entry) for entry in holiday.entries],
    }


def _stripped(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def _new_holiday(holiday_id: int, command: object) -> Holiday:
    """The holiday a `start` command asks for; the command is unchecked JSON."""
    if (
        not isinstance(command, dict)
        or set(command) != {"do", "name", "people"}
        or command["do"] != "start"
    ):
        raise Refused(messages.UNKNOWN_COMMAND)
    people = command["people"]
    if not isinstance(people, list):
        raise Refused(messages.SIX_PEOPLE)
    # `Holiday` itself checks that these are texts.
    return Holiday(
        holiday_id,
        cast("str", _stripped(command["name"])),
        cast("tuple[str, ...]", tuple(map(_stripped, people))),
    )


def _new_expense(entry_id: int, people: tuple[str, ...], command: object) -> Entry:
    """The expense a `save` command asks for; the command is unchecked JSON."""
    keys = {"do", "holiday", "entry", "kind", "amount", "purpose", "payer", "takers"}
    if (
        not isinstance(command, dict)
        or set(command) != keys
        or command["entry"] is not None
        or command["kind"] != "expense"
    ):
        raise Refused(messages.UNKNOWN_COMMAND)
    takers = command["takers"]
    if not isinstance(takers, list):
        raise Refused(messages.TAKERS)
    # In the order of the people, whatever order they were ticked in.
    ordered = sorted(
        takers,
        key=lambda name: people.index(name) if name in people else len(people),
    )
    # `Holiday` checks who these are, `Entry` checks the purpose.
    return Entry(
        entry_id,
        "expense",
        parse_amount(command["amount"]),
        cast("str", _stripped(command["purpose"])),
        cast("str", command["payer"]),
        tuple(ordered),
        date.today().isoformat(),
    )


def _with_holiday(book: storage.Book, command: object) -> storage.Book:
    holiday = _new_holiday(book.next_id, command)
    return storage.Book(book.next_id + 1, (*book.holidays, holiday))


def _with_expense(book: storage.Book, command: dict[str, object]) -> storage.Book:
    wanted = command.get("holiday")
    holidays = list(book.holidays)
    for position, holiday in enumerate(holidays):
        # `type`, since `true` would pass for 1.
        if type(wanted) is int and holiday.id == wanted:
            entry = _new_expense(book.next_id, holiday.people, command)
            holidays[position] = dataclasses.replace(
                holiday, entries=(*holiday.entries, entry)
            )
            return storage.Book(book.next_id + 1, tuple(holidays))
    raise Refused(messages.UNKNOWN_COMMAND)


def _state(book: storage.Book) -> State:
    return {"holidays": [_describe(holiday) for holiday in book.holidays]}


class Cashbox:
    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        # The server answers in several threads.
        self._lock = threading.Lock()

    def show(self) -> State:
        with self._lock:
            book = storage.load(self._data_dir)
        return _state(book)

    def apply(self, command: object) -> State:
        with self._lock:
            book = storage.load(self._data_dir)
            if isinstance(command, dict) and command.get("do") == "save":
                changed = _with_expense(book, command)
            else:
                changed = _with_holiday(book, command)
            try:
                storage.save(self._data_dir, changed)
            except OSError as error:
                raise Refused(messages.NOT_SAVED) from error
            return _state(changed)
