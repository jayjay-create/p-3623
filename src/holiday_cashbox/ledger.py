"""Holidays and the rules they keep."""

import unicodedata
from dataclasses import dataclass

from holiday_cashbox import messages

PEOPLE_PER_HOLIDAY = 6
NAME_LENGTH = 40


class Refused(Exception):
    """Nothing was saved. `message` is a German sentence for the user."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _is_name(text: object) -> bool:
    return (
        isinstance(text, str)
        and 0 < len(text) <= NAME_LENGTH
        # Cc: control characters, Cs: lone surrogates
        and not any(unicodedata.category(char) in ("Cc", "Cs") for char in text)
    )


@dataclass(frozen=True)
class Holiday:
    id: int
    name: str
    people: tuple[str, ...]

    def __post_init__(self) -> None:
        if not _is_name(self.name):
            raise Refused(messages.HOLIDAY_NAME)
        if len(self.people) != PEOPLE_PER_HOLIDAY:
            raise Refused(messages.SIX_PEOPLE)
        if not all(_is_name(person) for person in self.people):
            raise Refused(messages.PERSON_NAME)
        if len({person.casefold() for person in self.people}) != len(self.people):
            raise Refused(messages.EQUAL_NAMES)
