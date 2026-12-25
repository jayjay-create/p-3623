"""The one seam of the program: everything read and changed goes through here."""

import threading
from pathlib import Path
from typing import TypedDict, cast

from holiday_cashbox import messages, storage
from holiday_cashbox.ledger import Holiday, Refused
from holiday_cashbox.money import format_amount

__all__ = ["Cashbox", "Refused", "State"]


class Balance(TypedDict):
    name: str
    cents: int
    amount: str
    text: str


class HolidayState(TypedDict):
    holiday: int
    name: str
    balances: list[Balance]


class State(TypedDict):
    holidays: list[HolidayState]  # oldest first; the last one is the current one


def _describe(holiday: Holiday) -> HolidayState:
    return {
        "holiday": holiday.id,
        "name": holiday.name,
        "balances": [
            {
                "name": name,
                "cents": 0,
                "amount": format_amount(0),
                "text": messages.SETTLED,
            }
            for name in holiday.people
        ],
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
            holiday = _new_holiday(book.next_id, command)
            changed = storage.Book(book.next_id + 1, (*book.holidays, holiday))
            try:
                storage.save(self._data_dir, changed)
            except OSError as error:
                raise Refused(messages.NOT_SAVED) from error
            return _state(changed)
