"""`Cashbox` with a real data folder."""

import fcntl
import hashlib
import json
import os
import stat
from concurrent.futures import ThreadPoolExecutor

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
