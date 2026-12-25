"""`Cashbox` with a real data folder."""

import fcntl
import hashlib
import json
import os
import stat
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from holiday_cashbox.cashbox import Cashbox, Refused

PEOPLE = ["Person A", "Person B", "Person C", "Person D", "Person E", "Person F"]


def start(name="Example trip", people=PEOPLE):
    return {"do": "start", "name": name, "people": list(people)}


def test_a_new_cashbox_shows_the_started_holiday(tmp_path):
    folder = tmp_path / "data"
    Cashbox(folder).apply(start())

    [holiday] = Cashbox(folder).show()["holidays"]

    assert holiday["holiday"] == 1
    assert holiday["name"] == "Example trip"
    assert [balance["name"] for balance in holiday["balances"]] == PEOPLE
    assert [balance["cents"] for balance in holiday["balances"]] == [0] * 6
    assert [balance["amount"] for balance in holiday["balances"]] == ["0,00 €"] * 6
    assert [balance["text"] for balance in holiday["balances"]] == ["ausgeglichen"] * 6


def people_with(position, name):
    people = list(PEOPLE)
    people[position] = name
    return people


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(start(people=PEOPLE[:5]), id="five names"),
        pytest.param(start(people=[*PEOPLE, "Person G"]), id="seven names"),
        pytest.param(start(people=people_with(2, "")), id="empty name"),
        pytest.param(start(people=people_with(2, "   ")), id="blank name"),
        pytest.param(start(people=people_with(5, "Person A")), id="two equal names"),
        pytest.param(
            start(people=people_with(5, " person a ")), id="equal but for case"
        ),
        pytest.param(start(people=people_with(0, "x" * 41)), id="name too long"),
        pytest.param(start(people=people_with(0, "A\nB")), id="control character"),
        pytest.param(start(people=people_with(0, "A\ud800")), id="lone surrogate"),
        pytest.param(start(people=people_with(0, 7)), id="name not a string"),
        pytest.param({**start(), "people": "abcdef"}, id="people not a list"),
        pytest.param(start(name=" "), id="empty holiday name"),
        pytest.param(start(name="x" * 41), id="holiday name too long"),
        pytest.param({**start(), "extra": 1}, id="unknown key"),
        pytest.param({"do": "start", "people": PEOPLE}, id="missing key"),
        pytest.param({**start(), "do": "finish"}, id="unknown command"),
        pytest.param(["do", "name", "people"], id="not an object"),
    ],
)
def test_a_refused_start_writes_nothing(tmp_path, command):
    folder = tmp_path / "data"

    with pytest.raises(Refused) as refusal:
        Cashbox(folder).apply(command)

    assert refusal.value.message
    assert not folder.exists()


def test_names_are_kept_without_surrounding_spaces(tmp_path):
    Cashbox(tmp_path).apply(
        start(name="  Example trip ", people=people_with(0, " Person A "))
    )

    [holiday] = Cashbox(tmp_path).show()["holidays"]

    assert holiday["name"] == "Example trip"
    assert holiday["balances"][0]["name"] == "Person A"


FILE_NAME = "holiday-cashbox.json"


def test_the_data_file_has_format_1(tmp_path):
    Cashbox(tmp_path).apply(start(name="Sommer am Löwensee"))
    Cashbox(tmp_path).apply(start(name="Second trip"))

    document = json.loads((tmp_path / FILE_NAME).read_bytes().decode("utf-8"))

    data = {
        "next_id": 3,
        "holidays": [
            {"id": 1, "name": "Sommer am Löwensee", "people": PEOPLE, "entries": []},
            {"id": 2, "name": "Second trip", "people": PEOPLE, "entries": []},
        ],
    }
    canonical = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    assert document == {
        "format": "holiday-cashbox",
        "version": 1,
        "checksum": "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "data": data,
    }


def test_saving_replaces_the_file_and_leaves_nothing_beside_it(tmp_path):
    folder = tmp_path / "data"
    Cashbox(folder).apply(start())
    before = (folder / FILE_NAME).read_bytes()
    # A second name for the old file: writing into the file would change it too.
    os.link(folder / FILE_NAME, tmp_path / "old")

    Cashbox(folder).apply(start(name="Second trip"))

    assert (tmp_path / "old").read_bytes() == before
    assert [path.name for path in folder.iterdir()] == [FILE_NAME]


def test_a_save_that_cannot_be_written_is_refused(tmp_path):
    Cashbox(tmp_path).apply(start())
    before = (tmp_path / FILE_NAME).read_bytes()
    tmp_path.chmod(0o500)
    try:
        with pytest.raises(Refused) as refusal:
            Cashbox(tmp_path).apply(start(name="Second trip"))
    finally:
        tmp_path.chmod(0o700)

    assert refusal.value.message
    assert (tmp_path / FILE_NAME).read_bytes() == before


def test_a_failed_replacement_leaves_the_old_file_and_no_other(tmp_path, monkeypatch):
    Cashbox(tmp_path).apply(start())
    before = (tmp_path / FILE_NAME).read_bytes()

    def fail(*args, **kwargs):
        raise OSError("no space left")

    monkeypatch.setattr(os, "replace", fail)

    with pytest.raises(Refused):
        Cashbox(tmp_path).apply(start(name="Second trip"))

    assert (tmp_path / FILE_NAME).read_bytes() == before
    assert [path.name for path in tmp_path.iterdir()] == [FILE_NAME]


@pytest.fixture
def disk_calls(monkeypatch):
    """The syncs and the replacement a save makes, in their order."""
    calls = []
    replace, fsync, control = os.replace, os.fsync, fcntl.fcntl

    def kind(descriptor):
        status = os.fstat(descriptor)
        if stat.S_ISDIR(status.st_mode):
            return "folder"
        return f"file of {status.st_size} bytes"  # what the sync gets to see

    def record_replace(source, target):
        calls.append("replace")
        replace(source, target)

    def record_fsync(descriptor):
        calls.append(f"fsync {kind(descriptor)}")
        fsync(descriptor)

    def record_fcntl(descriptor, command, *args):
        if command == getattr(fcntl, "F_FULLFSYNC", None):
            calls.append(f"F_FULLFSYNC {kind(descriptor)}")
        return control(descriptor, command, *args)

    monkeypatch.setattr(os, "replace", record_replace)
    monkeypatch.setattr(os, "fsync", record_fsync)
    monkeypatch.setattr(fcntl, "fcntl", record_fcntl)
    return calls


def test_the_file_is_fully_synced_where_the_system_can(
    tmp_path, monkeypatch, disk_calls
):
    # On a system without F_FULLFSYNC a stand-in shows that it would be used.
    if not hasattr(fcntl, "F_FULLFSYNC"):
        monkeypatch.setattr(fcntl, "F_FULLFSYNC", fcntl.F_GETFD, raising=False)

    Cashbox(tmp_path).apply(start())

    size = (tmp_path / FILE_NAME).stat().st_size
    assert disk_calls == [
        f"F_FULLFSYNC file of {size} bytes",
        "replace",
        "fsync folder",
    ]


def test_the_file_is_synced_where_the_system_has_no_full_sync(
    tmp_path, monkeypatch, disk_calls
):
    monkeypatch.delattr(fcntl, "F_FULLFSYNC", raising=False)

    Cashbox(tmp_path).apply(start())

    size = (tmp_path / FILE_NAME).stat().st_size
    assert disk_calls == [f"fsync file of {size} bytes", "replace", "fsync folder"]


def test_a_folder_that_cannot_be_synced_does_not_refuse_a_saved_file(
    tmp_path, monkeypatch
):
    fsync = os.fsync

    def fail_on_folders(descriptor):
        if stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError("not supported")
        fsync(descriptor)

    monkeypatch.setattr(os, "fsync", fail_on_folders)

    state = Cashbox(tmp_path).apply(start())

    assert state["holidays"][0]["name"] == "Example trip"


def test_starts_at_the_same_time_are_all_kept(tmp_path):
    cashbox = Cashbox(tmp_path)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(
            pool.map(
                lambda number: cashbox.apply(start(name=f"Trip {number}")), range(16)
            )
        )

    assert sorted(
        holiday["holiday"] for holiday in Cashbox(tmp_path).show()["holidays"]
    ) == list(range(1, 17))


def expense(**changes):
    return {
        "do": "save",
        "holiday": 1,
        "entry": None,
        "kind": "expense",
        "amount": "100",
        "purpose": "Groceries",
        "payer": "Person A",
        "takers": list(PEOPLE),
        **changes,
    }


def started(folder):
    cashbox = Cashbox(folder)
    cashbox.apply(start())
    return cashbox


def test_an_expense_changes_the_balances(tmp_path):
    started(tmp_path).apply(expense())

    [holiday] = Cashbox(tmp_path).show()["holidays"]

    assert [b["cents"] for b in holiday["balances"]] == [8334, -1666] + [-1667] * 4
    assert [(b["amount"], b["text"]) for b in holiday["balances"][:2]] == [
        ("83,34 €", "bekommt zurück"),
        ("16,66 €", "muss noch zahlen"),
    ]


def test_who_is_even_is_said_to_be_so(tmp_path):
    state = started(tmp_path).apply(expense(takers=PEOPLE[:2]))

    assert [b["text"] for b in state["holidays"][0]["balances"]] == [
        "bekommt zurück",
        "muss noch zahlen",
        *["ausgeglichen"] * 4,
    ]


def test_an_expense_is_listed_with_the_day_it_was_recorded(tmp_path):
    before = date.today().isoformat()
    started(tmp_path).apply(
        expense(amount=" 12,5 ", purpose="  Bread ", takers=["Person C", "Person B"])
    )
    after = date.today().isoformat()

    [holiday] = Cashbox(tmp_path).show()["holidays"]
    [entry] = holiday["entries"]

    assert entry.pop("date") in (before, after)
    assert entry == {
        "entry": 2,
        "kind": "expense",
        "amount": "12,50",
        "purpose": "Bread",
        "payer": "Person A",
        "takers": ["Person B", "Person C"],
    }


def test_an_expense_is_stored_as_typed_facts_in_cents(tmp_path):
    started(tmp_path).apply(expense(amount="12.50"))

    document = json.loads((tmp_path / FILE_NAME).read_bytes())

    canonical = json.dumps(
        document["data"], sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert document["checksum"] == "sha256:" + checksum
    [stored] = document["data"]["holidays"][0]["entries"]
    assert date.fromisoformat(stored.pop("date"))
    assert stored == {
        "id": 2,
        "kind": "expense",
        "cents": 1250,
        "purpose": "Groceries",
        "payer": "Person A",
        "takers": PEOPLE,
    }
    assert document["data"]["next_id"] == 3


def test_earlier_entries_are_kept_by_later_commands(tmp_path):
    cashbox = started(tmp_path)
    cashbox.apply(expense())
    cashbox.apply(start(name="Second trip"))
    cashbox.apply(expense(holiday=3, purpose="Boat"))
    cashbox.apply(expense(purpose="Bread"))

    first, second = Cashbox(tmp_path).show()["holidays"]

    assert [entry["purpose"] for entry in first["entries"]] == ["Groceries", "Bread"]
    assert [entry["purpose"] for entry in second["entries"]] == ["Boat"]
    assert [entry["entry"] for entry in first["entries"]] == [2, 5]


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(expense(takers=[]), id="nobody takes part"),
        pytest.param(expense(amount="0"), id="amount zero"),
        pytest.param(expense(amount="0.500"), id="three decimals"),
        pytest.param(expense(amount="-5"), id="negative amount"),
        pytest.param(expense(amount=12), id="amount not a text"),
        pytest.param(expense(purpose="  "), id="no purpose"),
        pytest.param(expense(purpose=None), id="purpose not a text"),
        pytest.param(expense(payer=""), id="no payer"),
        pytest.param(expense(takers=["Person A", "Person A"]), id="taker twice"),
        pytest.param(expense(takers=["Person G"]), id="unknown taker"),
        pytest.param(expense(takers=[["Person A"]]), id="taker not a name"),
        pytest.param(expense(takers="Person A"), id="takers not a list"),
        pytest.param(expense(holiday=9), id="unknown holiday"),
        pytest.param(expense(holiday=True), id="holiday not a number"),
        pytest.param(expense(entry=2), id="change of an entry"),
        pytest.param(expense(kind="repayment"), id="repayment"),
        pytest.param(expense(extra=1), id="unknown key"),
    ],
)
def test_a_refused_expense_leaves_the_file_as_it_was(tmp_path, command):
    cashbox = started(tmp_path)
    before = (tmp_path / FILE_NAME).read_bytes()

    with pytest.raises(Refused) as refusal:
        cashbox.apply(command)

    assert refusal.value.message
    assert (tmp_path / FILE_NAME).read_bytes() == before
    assert [path.name for path in tmp_path.iterdir()] == [FILE_NAME]
