"""Starts the program: a server for this computer only, and the page in the browser."""

import argparse
import json
import secrets
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from holiday_cashbox import messages
from holiday_cashbox.cashbox import Cashbox, Refused, State

HOST = "127.0.0.1"
BODY_LIMIT = 64 * 1024
PAGE = Path(__file__).with_name("page.html")


class Handler(BaseHTTPRequestHandler):
    """`GET /T/`, `GET /T/api`, `POST /T/api`; every other request gets 404."""

    cashbox: Cashbox
    root: str  # "/T/", where T is the secret of this run

    def do_GET(self) -> None:
        if self.path == self.root:
            self._answer(200, "text/html", PAGE.read_bytes())
        elif self.path == self.root + "api":
            self._answer_with_state(self.cashbox.show)
        else:
            self._not_found()

    def do_POST(self) -> None:
        body = self._read_body()
        if (
            self.path != self.root + "api"
            or self.headers.get_content_type() != "application/json"
            or body is None
        ):
            self._not_found()
            return
        self._answer_with_state(lambda: self.cashbox.apply(_decode(body)))

    def do_PUT(self) -> None:
        self._read_body()
        self._not_found()

    do_DELETE = do_HEAD = do_OPTIONS = do_PATCH = do_PUT

    def _read_body(self) -> bytes | None:
        """The body, or None where it is too large or its length is unreadable."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if 0 <= length <= BODY_LIMIT:
            return self.rfile.read(length)
        # Read it away all the same, or the answer is lost with the connection.
        while length > 0 and (chunk := self.rfile.read(min(length, BODY_LIMIT))):
            length -= len(chunk)
        return None

    def _answer_with_state(self, state: Callable[[], State]) -> None:
        answer: object
        try:
            status, answer = 200, state()
        except Refused as refusal:
            status, answer = 422, {"error": refusal.message}
        self._answer(status, "application/json", json.dumps(answer).encode())

    def _not_found(self) -> None:
        self._answer(404, "text/plain", b"")

    def _answer(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Nothing: the window shows only the address, not the secret again and again."""


def _decode(body: bytes) -> object:
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise Refused(messages.UNKNOWN_COMMAND) from error


def main() -> None:
    parser = argparse.ArgumentParser(prog="holiday_cashbox")
    parser.add_argument("--data", type=Path, default=Path.home() / "Urlaubskasse")
    parser.add_argument("--no-browser", action="store_true")
    options = parser.parse_args()

    options.data.mkdir(parents=True, exist_ok=True)
    Handler.cashbox = Cashbox(options.data)
    Handler.root = f"/{secrets.token_urlsafe(16)}/"
    with ThreadingHTTPServer((HOST, 0), Handler) as server:
        url = f"http://{HOST}:{server.server_port}{Handler.root}"
        # Flushed, so that whoever started the program through a pipe can read it.
        print(messages.RUNNING.format(url=url), flush=True)
        if not options.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


main()
