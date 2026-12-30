# Chord Coach task runner.
#
# Every recipe line is a SINGLE command invocation: GNU Make on Windows runs recipes
# through cmd.exe while CI runs them through sh, so no `&&`, pipes or shell quoting is
# used anywhere.

.PHONY: setup fmt lint types boundaries gen-types check-types-gen serve fetch-btc-assets fetch-chordino fetch-eval-annotations fetch-rwc fetch-rock-corpus eval eval-baseline eval-key eval-key-baseline train-key eval-mic eval-rwc eval-rock eval-corrections test web-lint web-types web-test check clean

# The gate every task must pass before it is done. Delegates to a Python script rather
# than listing the steps below as prerequisites: a composite target with prerequisites
# only (no recipe of its own) aborts on the first failure before any recipe line could
# run, so there's no way for it to record a result either way for the progress-log hook.
# scripts/record_check.py runs the same steps itself and always writes
# .cache/last_check.json, then exits non-zero if (and only if) a step actually failed.
check:
	uv run python scripts/record_check.py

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
# just a code review comment. lint-imports draws a progress spinner that crashes on a
# Windows cp1252 console, failing this step at random; UTF-8 output avoids that.
boundaries: export PYTHONIOENCODING := utf-8
boundaries:
	uv run lint-imports

# Run this after changing engine/core/types.py, then commit the regenerated file.
gen-types:
	uv run python scripts/gen_types.py

# Catches a contract change without a matching `make gen-types` run: regenerates into
# a temp file (never touches the committed one) and diffs against it.
check-types-gen:
	uv run python scripts/check_types_gen.py

# One-time (or re-run-safe) download of BTC's pretrained checkpoints + demo audio
# into vendor/btc/assets/ (gitignored - see vendor/btc/VENDORED.md for why).
fetch-btc-assets:
	uv run python scripts/fetch_btc_assets.py

# The API on http://localhost:8000 (POST /analyze; docs at /docs). See ADR-0032.
serve:
	uv run uvicorn engine.server.app:app --reload

# Sonic Annotator for ChordinoModel (Windows). Chordino's plugin DLL comes from the Vamp
# Plugin Pack installer - see ADR-0028.
fetch-chordino:
	uv run python scripts/fetch_chordino.py

# Accuracy eval on the 10-song Isophonics set (ADR-0027). Needs the BTC checkpoint, the
# annotations, and your own audio in eval/data/audio/ - see eval/songs.py.
# `make eval MODEL=chordino` scores Chordino against its own baseline file.
MODEL ?= btc

fetch-eval-annotations:
	uv run python -m eval.fetch

eval:
	uv run python -m eval.run --model $(MODEL)

eval-baseline:
	uv run python -m eval.run --model $(MODEL) --update-baseline

# Key detection (ADR-0057, ADR-0058): the learned chord-in-key table on ~200 annotated
# songs, then BTC's chords on the 10 songs above. Gates against eval/baseline-key.json,
# like `make eval`.
eval-key:
	uv run python -m eval.key

eval-key-baseline:
	uv run python -m eval.key --update-baseline

# Relearn engine/theory/chord_key_table.py from the Beatles annotations (ADR-0058),
# then commit it. `make eval-key` fails while it's stale.
train-key:
	uv run python -m eval.train_key

# File vs mic (ADR-0048): your recordings of eval songs, saved from the page as
# eval/data/mic/<song id>.wav, scored against the file versions. Reports, never gates.
eval-mic:
	uv run python -m eval.mic

# Chords on 100 pop songs BTC wasn't trained on (ADR-0064). `make fetch-rwc` downloads
# 4.1 GB once. Reports, never gates.
fetch-rwc:
	uv run python -m eval.fetch_rwc

eval-rwc:
	uv run python -m eval.rwc

# Keys and numerals against two experts' analyses of 186 rock songs (ADR-0064), from
# their chords, so no audio. Reports, never gates.
fetch-rock-corpus:
	uv run python -m eval.fetch_rock

eval-rock:
	uv run python -m eval.rock

# Your chord fixes in data/ (ADR-0055): where you disagreed with the model. Reports, never
# gates: a fix is your call, not a checked answer.
eval-corrections:
	uv run python -m eval.corrections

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
