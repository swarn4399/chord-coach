# Chord Coach task runner.
#
# Every recipe line is a SINGLE command invocation: GNU Make on Windows runs recipes
# through cmd.exe while CI runs them through sh, so no `&&`, pipes or shell quoting is
# used anywhere. Composite targets (`check`) carry no recipe at all and order their work
# through prerequisites, which behaves identically on both platforms.

.PHONY: setup fmt lint types boundaries test web-lint web-types web-test check clean

# The gate every task must pass before it is done.
check: lint types boundaries test web-lint web-types web-test

setup:
	uv sync --locked
	npm --prefix web ci
	uv run pre-commit install

fmt:
	uv run ruff format .
	uv run ruff check --fix .

lint:
	uv run ruff format --check .
	uv run ruff check .

types:
	uv run mypy

# Enforces the layer rule in §5 of the architecture: core <- analysis/theory/models
# <- library <- server. A module importing "up" the hierarchy fails the build, not
# just a code review comment.
boundaries:
	uv run lint-imports

test:
	uv run pytest

web-lint:
	npm --prefix web run lint

web-types:
	npm --prefix web run typecheck

web-test:
	npm --prefix web run test

clean:
	uv run python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('.mypy_cache', '.ruff_cache', '.pytest_cache', 'web/dist')]"
