<!-- devloop: 0.242.0 508737215 -->
# Environment

## Running it locally

Python 3.14 and `uv`. The program uses the standard library only; `uv sync`
installs the test tools into `.venv`.

Start it with `./holiday-cashbox.command`, or with
`./holiday-cashbox.command --data DIR --no-browser` to keep the real data folder
`~/Urlaubskasse` untouched (`DIR` as an absolute path). It listens on a free port
of `127.0.0.1` and prints the address.

Tests: `uv run pytest`. The tests in `tests/e2e` need the Chromium of the locked
Playwright version (`uv run playwright install chromium`), those in
`tests/integration` also `lsof`.

Checks: `make check` runs the blocking ones listed in `docs/agents/checks.md`,
`make scan-deps` the dependency scan.

## Installed outside the project

Nothing was installed by a run. A clone needs `uv`, `gitleaks` and `osv-scanner`
(on macOS: `brew install uv gitleaks osv-scanner`).

## After a change

`uv sync` after a new dependency. A change to the server code needs a restart of
the program; a change to the page alone needs a reload of the page.

## Cost

No run costs money so far.

## Language

language: German
language-recorded: 2026-12-25
