"""Run every lab's check.py and print one summary. Used by `make check`, `make verify-live`, and the nightly job.

    uv run python scripts/run_labs.py --solution --mode replay                  # what `make check` runs
    uv run python scripts/run_labs.py --solution --mode record                  # needs ANTHROPIC_API_KEY
    uv run python scripts/run_labs.py --labs 01 02 --mode live
    uv run python scripts/run_labs.py --solution --mode replay --hand-written   # for the repository's own tests

Each lab runs in its own process, so one lab's state never leaks into the next.
Results land in --results (JSON lines) for scripts/nightly_report.py.

Replay answers from the recordings in each lab's fixtures/ folder, which the
repository ships. A lab whose fixtures/ folder holds no .json file has no recording,
so replay cannot check it: replay mode prints one line for that lab, does not run
it, and counts it as failed. `make verify-live` (with a key) records it. With
--hand-written, such a lab replays the repository's own test cassettes in
tests/fixtures/labs instead, and every run of it says so: those replies were
written by hand and were never recorded. A lab that has a recording always
replays its recording, with or without the flag.

In record mode, labkit writes each new recording as `<fixture>.json.new`. This
script renames those files over the committed fixtures only when the lab's
checks passed, so a failed or partial recording never replaces a good one.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABS = ROOT / "labs"
HAND_WRITTEN = ROOT / "tests" / "fixtures" / "labs"
MODES = {"replay": {"LAB_REPLAY": "1"}, "record": {"LAB_RECORD": "1"}, "live": {}}
# Set per lab by this script only: replay or record, and where replay reads its cassettes.
_CONTROLLED = ("LAB_REPLAY", "LAB_RECORD", "LAB_FIXTURE_DIR")


def recording_state(lab_dir: Path) -> str:
    """"recorded", "none" (no recording), or "not needed" (a lab with no fixtures/ folder, such as lab 00)."""
    fixtures = lab_dir / "fixtures"
    if not fixtures.is_dir():
        return "not needed"
    return "recorded" if any(fixtures.glob("*.json")) else "none"


def _rows_for(results: Path, lab: str) -> int:
    if not results.exists():
        return 0
    return sum(1 for line in results.read_text(encoding="utf-8").splitlines() if line.strip() and json.loads(line).get("lab") == lab)


def _append(results: Path, row: dict) -> None:
    with results.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")


def _promote_recordings(lab_dir: Path, keep: bool) -> list[str]:
    """Rename fixtures/*.json.new to *.json when `keep`, else leave them for inspection."""
    moved = []
    for pending in sorted((lab_dir / "fixtures").glob("*.json.new")):
        if keep:
            pending.replace(pending.with_suffix(""))
            moved.append(pending.with_suffix("").name)
    return moved


def _job_summary(line: str) -> None:
    """Add one line to the GitHub Actions job summary, when running there."""
    path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def _labs_list(numbers: list[str]) -> str:
    return ("lab " if len(numbers) == 1 else "labs ") + ", ".join(numbers)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=sorted(MODES), default="replay")
    parser.add_argument("--solution", action="store_true", help="check solution.py (default: starter.py)")
    parser.add_argument("--labs", nargs="*", help="lab numbers to run, such as 01 03 (default: all)")
    parser.add_argument("--results", default=str(ROOT / ".lab-results.jsonl"))
    parser.add_argument("--timeout", type=int, default=600, help="seconds per lab")
    parser.add_argument("--hand-written", action="store_true",
                        help="replay mode only: a lab with no recording replays the hand-written test cassettes "
                             "in tests/fixtures/labs, which were never recorded, and every such run says so")
    args = parser.parse_args()

    if args.hand_written and args.mode != "replay":
        parser.error("--hand-written works only with --mode replay")
    if args.hand_written and not HAND_WRITTEN.is_dir():
        print(f"--hand-written needs the test cassettes in {HAND_WRITTEN.relative_to(ROOT)}, which are missing.")
        return 2
    if args.mode in ("record", "live") and not os.environ.get("ANTHROPIC_API_KEY"):
        print(f"--mode {args.mode} calls the real API and needs ANTHROPIC_API_KEY in the environment.")
        return 2

    results = Path(args.results)
    results.unlink(missing_ok=True)
    lab_dirs = sorted(p for p in LABS.glob("[0-9][0-9]-*") if p.is_dir()) if LABS.exists() else []
    if args.labs:
        lab_dirs = [p for p in lab_dirs if p.name[:2] in set(args.labs)]
    if not lab_dirs:
        print("No labs found under labs/. Nothing to check yet.")
        return 0

    env = {k: v for k, v in os.environ.items() if k not in _CONTROLLED}
    env.update(MODES[args.mode])
    env["LAB_RESULTS_FILE"] = str(results)
    if args.mode == "replay":
        # Replay must work with no credentials at all. Prove it by removing them.
        for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
            env.pop(name, None)

    summary: list[tuple[str, str]] = []
    not_recorded: list[str] = []  # labs that did not run because replay had nothing to answer from
    hand_written: list[str] = []  # labs that replayed the hand-written test cassettes
    for lab in lab_dirs:
        check = lab / "check.py"
        number = lab.name[:2]
        if not check.exists():
            summary.append((lab.name, "not built yet"))
            continue
        lab_env, label, replies = dict(env), args.mode, None
        if args.mode == "replay" and recording_state(lab) == "none":
            if not args.hand_written:
                # The repository ships a recording for every lab, so a missing one means replay checked nothing here.
                print(f"\n{lab.name}: no recording in its fixtures/ folder, so replay has nothing to answer from. "
                      "`make verify-live` records it, and it needs ANTHROPIC_API_KEY.", flush=True)
                summary.append((lab.name, "FAILED (no recording: make verify-live records it; it needs a key)"))
                _append(results, {"lab": number, "checkpoint": 0, "title": "replay has no recording for this lab",
                                  "passed": False, "reason": "its fixtures/ folder holds no recording", "mode": args.mode,
                                  "replies": None})
                not_recorded.append(number)
                continue
            lab_env["LAB_FIXTURE_DIR"] = str(HAND_WRITTEN)
            label, replies = "replay, hand-written replies", "hand-written"
            hand_written.append(number)
        command = [sys.executable, str(check)] + (["--solution"] if args.solution else [])
        print(f"\n=== {lab.name} ({label}) ===", flush=True)
        if replies:
            print(f"{lab.name} has no recording, so this run replays the hand-written test cassettes in "
                  "tests/fixtures/labs. Their replies were written by hand and were never recorded.", flush=True)
        before = _rows_for(results, number)
        try:
            completed = subprocess.run(command, cwd=ROOT, env=lab_env, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            summary.append((lab.name, f"FAILED (timed out after {args.timeout}s)"))
            _append(results, {"lab": number, "checkpoint": 0, "title": "lab run", "passed": False,
                              "reason": f"timed out after {args.timeout}s", "mode": args.mode, "replies": replies})
            continue
        passed = completed.returncode == 0
        if not passed and _rows_for(results, number) == before:
            # check.py died before its first checkpoint (for example an import error after a new SDK major).
            _append(results, {"lab": number, "checkpoint": 0, "title": "check.py did not reach a checkpoint", "passed": False,
                              "reason": f"exit code {completed.returncode}, see the run log", "mode": args.mode,
                              "replies": replies})
        status = "passed" if passed else "FAILED"
        if replies:
            status += " (hand-written replies: no recording)"
        if args.mode == "record":
            moved = _promote_recordings(lab, keep=passed)
            status += f" (saved {', '.join(moved)})" if moved else (" (new recording kept as .json.new)" if not passed else "")
        summary.append((lab.name, status))

    print("\n=== summary ===")
    for name, status in summary:
        print(f"{name:24} {status}")
    if hand_written:
        line = (f"No recording: {_labs_list(hand_written)} replayed the hand-written test cassettes "
                "in tests/fixtures/labs, which were never recorded.")
        print(line)
        _job_summary(line)
    if not_recorded:
        line = (f"No recording: {_labs_list(not_recorded)} did not run, because replay has no recording "
                "to answer from. `make verify-live` records them; it needs ANTHROPIC_API_KEY.")
        print(line)
        _job_summary(line)
    return 1 if any(status.startswith("FAILED") for _, status in summary) else 0


if __name__ == "__main__":
    raise SystemExit(main())
