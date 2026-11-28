"""The checkpoint helper every check.py uses.

    checks = Checks(lab="02")
    module = checks.load()                         # starter.py, or solution.py with --solution
    predicted = checks.prediction(module)          # stops until PREDICTION is set in starter.py

    with checks.checkpoint(1, "run_tool sends errors back", offline=True) as run:
        if run:
            expect(module.run_tool("lookup_order", {"order_id": "PK-9999"})["is_error"], "...")

    with checks.checkpoint(2, "Prediction check", needs=(1,)) as run:
        if run:
            result = module.first_call(client)
            expect(result["stop_reason"] == "tool_use", "...")
            checks.reveal(predicted, "b", "the first response stopped at tool_use and CALLS was still empty")

    raise SystemExit(checks.finish())

A context manager cannot skip its own body, so `checkpoint()` yields a flag:
the body runs only `if run:`. A checkpoint is skipped only when a checkpoint
listed in `needs` did not pass; every other checkpoint runs, so offline checks
still prove the code is fine when the key or the network is the problem.

Each checkpoint prints one status line, and the reason on its own indented line:

    CHECKPOINT PASSED  [02.1] run_tool sends errors back
    CHECKPOINT PASSED  [02.3] The answer uses what your code returned (wording differs: ...)
    NOT YET            [02.2] Prediction check
        TODO 2a is still open in starter.py: make one call with tools=TOOLS
    CHECKPOINT FAILED  [02.4] Every tool_use got its tool_result
        the user message after call 1 holds 1 tool_result, but call 1 asked for 2 tools
    CHECKPOINT SKIPPED [02.5] ...
        needs checkpoint 2 to pass first

When LAB_RESULTS_FILE is set, each result is also appended to that file as one
JSON line. The nightly workflow reads it to write the GitHub issue.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import traceback
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType

from . import config
from .errors import leaf_exception
from .replay import _sdk_versions, replay_warnings

PREDICTION_OPTIONS = ("a", "b", "c")


class CheckFailed(Exception):
    pass


def _replies() -> str:
    """Where this run's replies come from, for the results file: live, recorded, or hand-written.

    LAB_FIXTURE_DIR is set only by the repository's own tests and by
    `scripts/run_labs.py --hand-written`, and it points at tests/fixtures/labs, whose
    cassettes were written by hand and never recorded.
    """
    if config.mode() != "replay":
        return "live"
    return "hand-written" if os.environ.get("LAB_FIXTURE_DIR", "").strip() else "recorded"


def expect(condition: object, reason: str) -> None:
    """Fail the current checkpoint with `reason` unless `condition` is true."""
    if not condition:
        raise CheckFailed(reason)


class Checks:
    def __init__(self, lab: str, lab_dir: str | Path | None = None):
        self.lab = lab
        self.lab_dir = Path(lab_dir) if lab_dir else Path(sys.argv[0]).resolve().parent
        parser = argparse.ArgumentParser(description=f"Run the checkpoints for lab {lab}.")
        parser.add_argument("--solution", action="store_true", help="check solution.py instead of starter.py")
        parser.add_argument("--target", help="path of a file to check (overrides --solution)")
        parser.add_argument("--only", type=int, action="append", metavar="N", help="run only checkpoint N (repeatable)")
        parser.add_argument("--replay", action="store_true", help="answer API calls from the recording (same as LAB_REPLAY=1)")
        args, _ = parser.parse_known_args()
        if args.target:
            self.target = Path(args.target).resolve()
        else:
            self.target = self.lab_dir / ("solution.py" if args.solution else "starter.py")
        self.is_solution = self.target.name == "solution.py"
        self.only: set[int] = set(args.only or [])
        self.results: list[dict] = []
        self._passed: set[int] = set()
        self._notes: list[str] = []
        print(f"Lab {lab}: checking {self.target.name} in {config.mode()} mode (model {config.model()})")

    # Loading and predictions

    def load(self) -> ModuleType:
        """Import the target file as a module without running its __main__ block."""
        spec = importlib.util.spec_from_file_location(f"lab{self.lab}_{self.target.stem}", self.target)
        if spec is None or spec.loader is None:
            raise SystemExit(f"Cannot import {self.target}")
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(self.target.parent))
        spec.loader.exec_module(module)
        return module

    def prediction(self, module: ModuleType, options: tuple[str, ...] = PREDICTION_OPTIONS) -> str | None:
        """Return the learner's PREDICTION, or stop with an instruction when it is not set.

        solution.py carries no prediction, so the gate applies to starter files only.
        """
        value = str(getattr(module, "PREDICTION", "") or "").strip().lower()
        if self.is_solution:
            return value or None
        if value not in options:
            listed = ", ".join(options[:-1]) + f" or {options[-1]}"
            print(f"Write your prediction in {self.target.name} first: set PREDICTION to {listed}, then run this again.")
            raise SystemExit(2)
        return value

    def reveal(self, predicted: str | None, actual: str, evidence: str) -> None:
        """Print the prediction result. Call it at the end of the prediction checkpoint, after it passed."""
        if predicted:
            print(f"    You predicted {predicted}. What happened: {actual}.")
        else:
            print(f"    What happened: {actual}.")
        print(f"    Evidence: {evidence}")

    # Checkpoints

    def wording(self, condition: object, note: str) -> None:
        """A soft check on the model's wording. A miss is reported as a note, never a failure."""
        if not condition:
            self._notes.append(note)

    @contextmanager
    def checkpoint(self, number: int, title: str, *, needs: tuple[int, ...] = (), offline: bool = False):
        label = f"[{self.lab}.{number}] {title}"
        self._offline = offline  # recorded in results so the nightly report can say which checks need no key
        if self.only and number not in self.only:
            yield False
            return
        missing = [n for n in needs if n not in self._passed and (not self.only or n in self.only)]
        if missing:
            reason = "needs checkpoint " + ", ".join(str(n) for n in missing) + " to pass first"
            self._record(number, title, False, f"skipped: {reason}")
            print(f"CHECKPOINT SKIPPED {label}\n    {reason}")
            try:
                yield False
            except Exception:  # noqa: BLE001  (the body should not run; if it did, ignore what it raised)
                pass
            return
        self._notes = []
        try:
            yield True
        except BaseException as raised:  # noqa: BLE001  (a checkpoint reports every error as a failure)
            if isinstance(raised, (KeyboardInterrupt, SystemExit)):
                raise
            exc = leaf_exception(raised)
            if isinstance(exc, CheckFailed):
                self._fail(number, title, label, "CHECKPOINT FAILED ", str(exc))
            elif isinstance(exc, NotImplementedError):
                detail = str(exc) or "a TODO is still open"
                # A TODO outside the target file (lab 06's SKILL.md, for example) can name its
                # own file: raise an error whose `where` attribute holds the file's name.
                where = getattr(exc, "where", None) or self.target.name
                self._fail(number, title, label, "NOT YET           ", f"{detail} (in {where}; did you save the file?)")
            else:
                detail = "".join(traceback.format_exception_only(type(exc), exc)).strip()
                self._fail(number, title, label, "CHECKPOINT FAILED ", detail)
                if os.environ.get("LAB_TRACEBACK"):
                    traceback.print_exception(exc)
        else:
            self._passed.add(number)
            note = f" (wording differs: {'; '.join(self._notes)})" if self._notes else ""
            self._record(number, title, True, note.strip())
            print(f"CHECKPOINT PASSED  {label}{note}")
        finally:
            self._notes = []

    def _fail(self, number: int, title: str, label: str, status: str, reason: str) -> None:
        self._record(number, title, False, reason)
        print(f"{status} {label}\n    {reason}")

    def _record(self, number: int, title: str, passed: bool, reason: str) -> None:
        result = {
            "lab": self.lab,
            "checkpoint": number,
            "title": title,
            "passed": passed,
            "reason": reason,
            "offline": getattr(self, "_offline", False),
            "target": self.target.name,
            "mode": config.mode(),
            "replies": _replies(),
            "model": config.model(),
            "sdk_versions": _sdk_versions(),
        }
        self.results.append(result)
        results_file = os.environ.get("LAB_RESULTS_FILE")
        if results_file:
            with open(results_file, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(result) + "\n")

    def finish(self) -> int:
        for warning in replay_warnings():
            print(f"note: {warning}")
        failed = [r for r in self.results if not r["passed"]]
        passed = len(self.results) - len(failed)
        print(f"Lab {self.lab}: {passed} of {len(self.results)} checkpoints passed.")
        return 1 if failed else 0
