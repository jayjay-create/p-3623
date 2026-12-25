"""The start file and the program it runs, over HTTP."""

import json
import shutil
import subprocess
import time
import urllib.request

import pytest

FILE_NAME = "holiday-cashbox.json"
PEOPLE = ["Person A", "Person B", "Person C", "Person D", "Person E", "Person F"]
START = {"do": "start", "name": "Example trip", "people": PEOPLE}


def test_the_start_file_prints_an_address_that_serves_the_page(launch, data):
    program = launch()

    status, content_type, body = program.request(program.url)

    assert status == 200
    assert content_type == "text/html; charset=utf-8"
    assert b"<title>Urlaubskasse</title>" in body
    assert "Zum Beenden dieses Fenster schließen." in program.output
    assert data.is_dir()


def test_no_answer_is_kept_by_the_browser(launch):
    program = launch()

    for url in (program.url, program.url + "api"):
        with urllib.request.urlopen(url, timeout=10) as answer:
            assert answer.headers["Cache-Control"] == "no-store"


def test_what_was_started_is_there_after_the_next_start(launch):
    first = launch()
    assert first.state() == {"holidays": []}
    status, state = first.send(START)
    assert status == 200
    assert state["holidays"][0]["name"] == "Example trip"
    first.stop()

    assert launch().state() == state


def test_without_a_data_folder_given_it_is_urlaubskasse_in_the_home(launch, home):
    program = launch("--no-browser")

    program.send(START)

    assert (home / "Urlaubskasse" / FILE_NAME).is_file()


def test_the_browser_is_opened_on_the_address(launch, data, browser_log):
    program = launch("--data", str(data))

    deadline = time.monotonic() + 10
    while not browser_log.exists() and time.monotonic() < deadline:
        time.sleep(0.05)

    assert browser_log.read_text() == program.url + "\n"


def test_no_browser_opens_none(launch, browser_log):
    program = launch()

    program.request(program.url)  # it is serving, so it is past opening a browser

    assert not browser_log.exists()


def test_it_listens_on_the_loopback_address_only(launch):
    program = launch()

    listening = subprocess.run(
        [
            "lsof",
            "-nP",
            "-a",
            "-p",
            str(program.process.pid),
            "-iTCP",
            "-sTCP:LISTEN",
            "-Fn",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    ).stdout

    assert [line for line in listening.splitlines() if line.startswith("n")] == [
        f"n127.0.0.1:{program.port}"
    ]


def test_every_run_has_its_own_secret(launch, tmp_path):
    first = launch()
    second = launch("--data", str(tmp_path / "other"), "--no-browser")

    assert first.secret != second.secret
    assert len(first.secret) >= 16


@pytest.mark.parametrize(
    "path", ["", "api", "{secret}", "{secret}/other", "wrong/", "wrong/api"]
)
def test_nothing_is_served_without_the_secret_path(launch, path):
    program = launch()
    root = f"http://127.0.0.1:{program.port}/"

    status, _, _ = program.request(root + path.format(secret=program.secret))

    assert status == 404


JSON = {"Content-Type": "application/json"}


@pytest.mark.parametrize(
    "path, headers, method, padding",
    [
        pytest.param("wrong/api", JSON, "POST", 0, id="wrong secret"),
        pytest.param("{secret}/", JSON, "POST", 0, id="wrong path"),
        pytest.param(
            "{secret}/api", {"Content-Type": "text/plain"}, "POST", 0, id="not JSON"
        ),
        pytest.param("{secret}/api", JSON, "POST", 64 * 1024, id="too large"),
        pytest.param("{secret}/api", JSON, "PUT", 0, id="other method"),
    ],
)
def test_other_requests_change_nothing(launch, data, path, headers, method, padding):
    program = launch()
    root = f"http://127.0.0.1:{program.port}/"
    body = json.dumps(START).encode() + b" " * padding

    status, _, _ = program.request(
        root + path.format(secret=program.secret), body, headers, method
    )

    assert status == 404
    assert not (data / FILE_NAME).exists()


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            json.dumps({**START, "people": PEOPLE[:5]}).encode(), id="refused"
        ),
        pytest.param(b"{", id="not JSON"),
        pytest.param(b"\xff", id="not UTF-8"),
        pytest.param(b"[" * 60000, id="too deep"),
    ],
)
def test_a_refused_command_answers_with_the_reason(launch, data, body):
    program = launch()

    status, _, answer = program.request(program.url + "api", body, JSON)

    assert status == 422
    assert json.loads(answer)["error"]
    assert not (data / FILE_NAME).exists()


def test_the_start_file_finds_uv_outside_the_search_path(
    launch, environment, home, tmp_path, data, uv
):
    # uv only where its installer puts it, and a `python` that must not be used.
    (home / ".local" / "bin").mkdir(parents=True)
    (home / ".local" / "bin" / "uv").symlink_to(uv)
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "python3.14").symlink_to(shutil.which("python3.14"))
    (tools / "python").write_text("#!/bin/sh\nexit 1\n")
    (tools / "python").chmod(0o755)

    program = launch(env=dict(environment, PATH=f"{tools}:/usr/bin:/bin"))

    assert program.request(program.url)[0] == 200
