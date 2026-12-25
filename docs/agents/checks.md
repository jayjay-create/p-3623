---
runner: make
all: check
---

<!-- devloop: 0.242.0 508737215 -->
# Checks

| Class | Per-file | Whole | Files | Duration | Blocking | Status |
|---|---|---|---|---|---|---|
| format | fmt-file | fmt | *.py | 1s | yes | filled |
| lint | lint-file | lint | *.py | 1s | yes | filled |
| types | - | types | src/*.py | 1s | yes | filled |
| unit | test-file | test-unit | tests/unit/*.py | 1s | yes | filled |
| integration | - | test-integration | - | 6s | yes | filled |
| end-to-end | - | test-e2e | - | 6s | yes | filled |
| secrets | - | scan-secrets | - | 1s | yes | filled |
| dependencies | - | scan-deps | - | 2s | no | filled |
| code-security | - | - | - | - | - | skipped (state): too little code of its own |

## Running a single test

make test-one NAME=<test name>

## What these checks do not cover

- code-security: off, there is too little code of its own; ruff covers no security rules here.
- secrets: scans the git history alone, not files that are not committed.
- dependencies: asks an online database, so it does not block and does not run in `make check`; on GitHub it runs as a job of its own.
- A real double-click on the start file in Finder.

## Services that must be running

make services-up
