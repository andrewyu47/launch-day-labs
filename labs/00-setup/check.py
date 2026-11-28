"""Lab 00: check your setup.

    uv run python labs/00-setup/check.py           # the same checks as: uv run python -m labkit.doctor
    uv run python labs/00-setup/check.py --live    # also one Models API call (needs a key, produces no tokens)
    uv run python labs/00-setup/check.py --replay  # check for replay only: no key is needed or loaded

It passes when the doctor prints no FAIL line. A `warn` line is advice, not a failure.
scripts/run_labs.py passes --solution to every check.py; this one has no solution and ignores it.
The lab sheet is README.md in this folder.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from labkit import doctor, mode, model

TITLE = "The doctor reports no FAIL line"


def record(passed: bool, reason: str, live: bool) -> None:
    """Add one result row for scripts/run_labs.py, in the shape labkit's checkpoints write."""
    results_file = os.environ.get("LAB_RESULTS_FILE")
    if not results_file:
        return
    row = {"lab": "00", "checkpoint": 1, "title": TITLE, "passed": passed, "reason": reason,
           "offline": not live, "target": "labkit.doctor", "mode": mode(), "model": model()}
    with open(results_file, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Lab 00: check this machine before lab 01.")
    parser.add_argument("--live", action="store_true", help="also make one Models API call (needs a key)")
    parser.add_argument("--replay", action="store_true", help="check for replay only: no key is needed or loaded")
    args, _ = parser.parse_known_args(argv)

    doctor.main((["--live"] if args.live else []) + (["--replay"] if args.replay else []))
    fails = [(name, detail) for status, name, detail in doctor.RESULTS if status == "FAIL"]
    record(not fails, "; ".join(f"{name}: {detail}" for name, detail in fails), args.live)

    print()
    if fails:
        print(f"CHECKPOINT FAILED  [00.1] {TITLE}")
        print(f"    {len(fails)} FAIL line(s) above. Each one says what to do. Fix them, then run this again.")
        if any(name == "replay lab 01" and "no recording" in detail for name, detail in fails):
            # Not a fault of this machine: the repository ships lab 01's recording, and this checkout lacks it.
            print("    The replay lab 01 line is not about your machine: lab 01's recording is missing from this")
            print("    checkout. Get labs/01-first-call/fixtures/lab01.json back from the repository. With a key,")
            print("    the labs run live.")
        return 1
    print(f"CHECKPOINT PASSED  [00.1] {TITLE}")
    print("    Paste the line above that starts with `labkit doctor` where your facilitator asked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
