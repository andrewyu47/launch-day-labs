.PHONY: help setup doctor test check check-starters demo demo-replay verify-live verify-failures clean

# Every target is a thin wrapper around a `uv run python ...` command, so
# learners on Windows (no make) can type the command instead. README lists both.

UV ?= uv

help:
	@echo "make setup           install Python and the locked dependencies, Agent SDK included"
	@echo "make doctor          check this machine (lab 00), no key needed"
	@echo "make test            offline tests for labkit and the labs (no key, no network)"
	@echo "make check           make test, then every lab's solution in replay, from the recordings (no key, no network)"
	@echo "make check-starters  your starter.py files in replay, from the recordings (no key, no network)"
	@echo "make demo            the finished shop assistant with a presenter's script (live; needs ANTHROPIC_API_KEY)"
	@echo "make demo-replay     the same demo from its recordings (no key)"
	@echo "make verify-live     record every fixture again and verify every lab and the demo against the live API (needs ANTHROPIC_API_KEY)"
	@echo "make verify-failures trigger each failure in the 'If it fails' tables and save the exact message (maintainers)"

setup:
	$(UV) sync --all-extras

doctor:
	$(UV) run python -m labkit.doctor

test:
	$(UV) run --all-extras pytest -q

# The replay pass answers from the recordings in labs/*/fixtures/. A lab with no recording
# fails it. scripts/run_labs.py keeps --hand-written, which replays the hand-written test
# cassettes in tests/fixtures/labs for such a lab; only the repository's own tests use it.
check: test
	$(UV) run python scripts/run_labs.py --solution --mode replay

check-starters:
	$(UV) run python scripts/run_labs.py --mode replay

demo:
	$(UV) run python demo/demo.py

demo-replay:
	$(UV) run python demo/demo.py --replay

verify-live:
	@test -n "$$ANTHROPIC_API_KEY" || { echo "make verify-live needs ANTHROPIC_API_KEY in the environment."; exit 2; }
	$(UV) run python scripts/run_labs.py --solution --mode record
	LAB_REPLAY_STRICT=1 $(UV) run python scripts/run_labs.py --solution --mode replay
	$(UV) run python demo/demo.py --record --no-pause
	LAB_REPLAY_STRICT=1 $(UV) run python demo/demo.py --replay --no-pause

# Built with the labs (LAB_SPEC.md 2.5). Every row it triggers runs offline with no key.
# Rows that need the API are listed and never run.
verify-failures:
	$(UV) run python scripts/verify_failures.py

clean:
	rm -rf .lab-results*.jsonl .pytest_cache labs/03-memory/memories
