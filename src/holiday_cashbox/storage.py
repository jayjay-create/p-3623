"""The data file."""

import contextlib
import dataclasses
import fcntl
import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from holiday_cashbox.ledger import Entry, Holiday

FILE_NAME = "holiday-cashbox.json"
FORMAT = "holiday-cashbox"
VERSION = 1


@dataclass(frozen=True)
class Book:
    next_id: int = 1
    holidays: tuple[Holiday, ...] = ()


def load(folder: Path) -> Book:
    try:
        text = (folder / FILE_NAME).read_text(encoding="utf-8")
    except FileNotFoundError:
        return Book()
    data = json.loads(text)["data"]
    holidays = tuple(
        Holiday(
            holiday["id"],
            holiday["name"],
            tuple(holiday["people"]),
            tuple(
                Entry(**{**entry, "takers": tuple(entry["takers"])})
                for entry in holiday["entries"]
            ),
        )
        for holiday in data["holidays"]
    )
    return Book(data["next_id"], holidays)


def save(folder: Path, book: Book) -> None:
    data = {
        "next_id": book.next_id,
        "holidays": [
            {
                "id": holiday.id,
                "name": holiday.name,
                "people": list(holiday.people),
                # The keys of a stored entry are the fields of `Entry`.
                "entries": [dataclasses.asdict(entry) for entry in holiday.entries],
            }
            for holiday in book.holidays
        ],
    }
    document = {
        "format": FORMAT,
        "version": VERSION,
        "checksum": _checksum(data),
        "data": data,
    }
    text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    _replace(folder, text.encode("utf-8"))


def _checksum(data: object) -> str:
    canonical = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _replace(folder: Path, content: bytes) -> None:
    """Put `content` in place of the data file, whole or not at all."""
    folder.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        dir=folder, prefix=".holiday-cashbox-", suffix=".tmp"
    )
    try:
        with open(descriptor, "wb") as file:
            file.write(content)
            file.flush()
            _sync(file.fileno())
        os.replace(temporary, folder / FILE_NAME)
    except BaseException:
        os.unlink(temporary)
        raise
    # The new file is in place: a failure from here on must not say "not saved".
    with contextlib.suppress(OSError):
        descriptor = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _sync(descriptor: int) -> None:
    # Only F_FULLFSYNC (macOS) makes the drive write its own cache.
    if hasattr(fcntl, "F_FULLFSYNC"):
        fcntl.fcntl(descriptor, fcntl.F_FULLFSYNC)
    else:
        os.fsync(descriptor)
