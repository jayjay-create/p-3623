.PHONY: check

check:
	@plan=$$(tr -d '\r' < docs/agents/checks.md | awk -F'|' 'NF >= 8 { if (!seen++) next; for (i = 2; i <= 8; i++) gsub(/^[ \t`]+|[ \t`]+$$/, "", $$i); if ($$2 ~ /^[-:]+$$/) next; if ($$8 !~ /^(filled$$|skipped \((state|user)\):)/) print "empty", $$2; else if ($$7 == "yes" && $$8 == "filled" && $$4 != "-" && $$4 != "") print "run", $$4; else print "off", $$2 }'); \
	if [ -z "$$plan" ]; then echo "check: docs/agents/checks.md holds no row of the check table"; exit 1; fi; \
	undecided=$$(printf '%s\n' "$$plan" | awk '$$1 == "empty" { printf "%s ", $$2 }'); \
	if [ -n "$$undecided" ]; then \
	  files=$$(git ls-files --cached --others --exclude-standard) || files=unreadable; \
	  if printf '%s\n' "$$files" | grep -v -E '\.md$$|^LICENSE[^/]*$$|^\.gitignore$$|^\.gitattributes$$|^\.editorconfig$$|^\.claude/|^\.github/workflows/checks\.yml$$|^(GNUm|[Mm])akefile$$' | grep -q .; then \
	    echo "check: this project holds code, and these check classes are not decided yet: $$undecided"; \
	    echo "check: run /devloop:setup-checks on this branch, which decides them"; \
	    exit 1; \
	  fi; \
	  echo "check: nothing to check yet, this project holds no code"; \
	  exit 0; \
	fi; \
	red=; \
	for target in $$(printf '%s\n' "$$plan" | awk '$$1 == "run" { print $$2 }'); do \
	  $(MAKE) "$$target" || red="$$red $$target"; \
	done; \
	if [ -n "$$red" ]; then echo "check: red:$$red"; exit 1; fi

.PHONY: test-one fmt-write fmt-file fmt lint-file lint types test-file test-unit \
	test-integration test-e2e scan-secrets scan-deps

need-file = @test -n "$(FILE)" || { echo "$@: give the file as FILE=<path>"; exit 1; }

test-one:
	@test -n "$(NAME)" || { echo "test-one: give the test as NAME=<name>"; exit 1; }
	uv run pytest -k "$(NAME)"

fmt-write:
	uv run ruff format

fmt-file:
	$(need-file)
	uv run ruff format --check "$(FILE)"

fmt:
	uv run ruff format --check

lint-file:
	$(need-file)
	uv run ruff check "$(FILE)"

lint:
	uv run ruff check

types:
	uv run mypy --strict src

test-file:
	$(need-file)
	uv run pytest "$(FILE)"

test-unit:
	uv run pytest tests/unit

test-integration:
	uv run pytest tests/integration

test-e2e:
	uv run pytest tests/e2e

scan-secrets:
	gitleaks git --no-banner --redact .

scan-deps:
	osv-scanner scan source --lockfile uv.lock

.PHONY: services-up

services-up:
	@echo "services-up: no service has to run"
