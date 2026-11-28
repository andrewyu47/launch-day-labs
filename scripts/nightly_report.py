"""Turn the nightly run's results into a GitHub issue body.

    python3 scripts/nightly_report.py --before versions-before.json --after versions-after.json \
        --results .lab-results.jsonl --results-live .lab-results-live.jsonl > issue.md

Uses only the standard library, so the workflow runs it with the system python3
instead of the freshly upgraded environment. Prints nothing and exits 0 when
every checkpoint passed.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

PACKAGES = ("anthropic", "mcp", "claude-agent-sdk", "httpx2", "pydantic", "anyio")


def read_jsonl(path: str | None) -> list[dict]:
    if not path or not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def read_versions(path: str) -> dict:
    return json.loads(Path(path).read_text()) if Path(path).exists() else {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--results-live")
    parser.add_argument("--tests-failed", action="store_true", help="labkit's own tests failed in this run")
    args = parser.parse_args()

    before, after = read_versions(args.before), read_versions(args.after)
    runs = [("replay", read_jsonl(args.results)), ("live", read_jsonl(args.results_live))]
    failures = [(mode, r) for mode, rows in runs for r in rows if not r.get("passed")]
    if not failures and not args.tests_failed:
        return 0

    lines = ["The nightly freshness run found something that no longer passes.", ""]
    if args.tests_failed:
        lines += ["**labkit's offline tests failed** (`pytest`). Lab failures below may come from labkit itself, not the labs.", ""]
    if any(r.get("replies") == "hand-written" for _, rows in runs for r in rows):
        lines += ["Rows marked hand-written replayed the test cassettes in tests/fixtures/labs, which were "
                  "written by hand and never recorded.", ""]
    lines += ["| Lab | Mode | Checkpoint | Reason |", "| --- | --- | --- | --- |"]
    for mode, r in failures:
        if r.get("reason", "").startswith("skipped"):
            continue
        reason = r.get("reason", "").replace("|", "\\|").replace("\n", " ")[:300]
        shown_mode = f"{mode}, hand-written" if r.get("replies") == "hand-written" else mode
        lines.append(f"| {r.get('lab')} | {shown_mode} | {r.get('checkpoint')}: {r.get('title')} | {reason} |")
    lines += ["", "SDK versions:", "", "| Package | Locked (before) | Newest (after) |", "| --- | --- | --- |"]
    for name in PACKAGES:
        mark = "" if before.get(name) == after.get(name) else " (changed)"
        lines.append(f"| {name} | {before.get(name, '?')} | {after.get(name, '?')}{mark} |")
    run_url = os.environ.get("RUN_URL")
    if run_url:
        lines += ["", f"Run log: {run_url}"]
    lines += ["", "Opened by .github/workflows/nightly.yml."]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
