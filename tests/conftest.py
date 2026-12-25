"""Runs the program the way a double-click does, shut off from the real home."""

import json
import os
import re
import select
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

START_FILE = Path(__file__).parent.parent / "holiday-cashbox.command"
ADDRESS = re.compile(r"http://127\.0\.0\.1:(\d+)/([^/\s]+)/")


class Program:
    def __init__(self, process, output):
        self.process = process
        self.output = output
        match = ADDRESS.search(output)
        self.url, self.port, self.secret = match[0], int(match[1]), match[2]

    def request(self, url, body=None, headers=None, method=None):
        """Status, content type and body of one request."""
        request = urllib.request.Request(url, body, headers or {}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.status, answer.headers["Content-Type"], answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers["Content-Type"], error.read()

    def state(self):
        status, _, body = self.request(self.url + "api")
        assert status == 200
        return json.loads(body)

    def send(self, command):
        status, _, body = self.request(
            self.url + "api",
            json.dumps(command).encode(),
            {"Content-Type": "application/json"},
        )
        return status, json.loads(body)

    def stop(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
            raise


def _read_address(process):
    output = b""
    deadline = time.monotonic() + 20
    while not ADDRESS.search(output.decode(errors="replace")):
        ready, _, _ = select.select(
            [process.stdout], [], [], max(0, deadline - time.monotonic())
        )
        chunk = os.read(process.stdout.fileno(), 4096) if ready else b""
        if not chunk:
            process.kill()
            raise AssertionError(
                f"no address printed; output: {output!r}, "
                f"errors: {process.communicate(timeout=10)[1]!r}"
            )
        output += chunk
    return output.decode()


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


@pytest.fixture
def browser_log(tmp_path):
    """The addresses the program asked a browser to open, one per line."""
    return tmp_path / "browser.log"


@pytest.fixture
def environment(tmp_path, home, browser_log):
    # A stand-in browser: no test ever opens a real one.
    browser = tmp_path / "browser"
    browser.write_text(f'#!/bin/sh\necho "$1" >> "{browser_log}"\n')
    browser.chmod(0o755)
    environment = dict(os.environ, HOME=str(home), BROWSER=str(browser))
    environment.pop("VIRTUAL_ENV", None)
    return environment


@pytest.fixture
def data(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def launch(environment, data):
    """Start the start file; without arguments as the tests usually need it."""
    programs = []

    def launch(*arguments, env=None):
        process = subprocess.Popen(
            [str(START_FILE), *(arguments or ("--data", str(data), "--no-browser"))],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env or environment,
        )
        try:
            program = Program(process, _read_address(process))
        except BaseException:
            process.kill()
            raise
        programs.append(program)
        return program

    yield launch

    for program in programs:
        program.stop()


@pytest.fixture(scope="session")
def uv():
    return shutil.which("uv")
