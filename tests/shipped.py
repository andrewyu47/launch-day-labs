"""Tell whether the files a learner edits still read as shipped.

The repository's tests are for maintainers. Many of them read a lab's starter files as they
ship: no prediction set, and every TODO open. In a copy where you have started a lab, those
tests would fail for that reason alone. tests/conftest.py uses this module to skip them
instead, and to say why. To check your own work, run the lab's check.py or
`make check-starters`.

A file reads as shipped when PREDICTION is still "" (in a starter.py) and every TODO is still
open. The table below holds the number of open TODOs in each file, so a maintainer who adds or
removes a TODO changes the number here in the same change.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent

# Lab number -> the files a learner edits in that lab, each with its number of open TODOs as shipped.
LEARNER_FILES: dict[str, dict[str, int]] = {
    "01": {"labs/01-first-call/starter.py": 2},
    "02": {"labs/02-first-tool/starter.py": 4},
    "03": {"labs/03-memory/starter.py": 2},
    "04": {"labs/04-mcp-server/starter.py": 2, "labs/04-mcp-server/my_server.py": 1},
    "05": {"labs/05-agent-sdk/starter.py": 3},
    "06": {"labs/06-skills/starter.py": 1, "labs/06-skills/little-pika-returns/SKILL.md": 1},
}
OPEN_TODO = 'raise NotImplementedError("TODO '  # how a Python file marks a TODO that is still open
OPEN_DESCRIPTION = re.compile(r'^description: ""', re.M)  # lab 06's TODO 1 is the description in SKILL.md
UNSET_PREDICTION = re.compile(r'^PREDICTION = ""', re.M)


def changes(repo: Path = REPO) -> dict[str, list[str]]:
    """Lab number -> what no longer reads as shipped in that lab's files. Empty when every file does."""
    found: dict[str, list[str]] = {}
    for lab, files in LEARNER_FILES.items():
        for name, todos in files.items():
            path = repo / name
            if not path.is_file():
                found.setdefault(lab, []).append(f"{name} is missing")
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if path.name == "starter.py" and not UNSET_PREDICTION.search(text):
                found.setdefault(lab, []).append(f"{name}: PREDICTION is set")
            still_open = len(OPEN_DESCRIPTION.findall(text)) if path.suffix == ".md" else text.count(OPEN_TODO)
            if still_open != todos:
                found.setdefault(lab, []).append(f"{name}: {still_open} of {todos} TODOs still open")
    return found


def reason(lab: str, what: list[str]) -> str:
    """Why a lab's tests were skipped, and what to run instead. One line, for pytest's skip reason and its summary."""
    return (f"lab {lab} is no longer as shipped ({'; '.join(what)}). The tests for lab {lab} are for maintainers and "
            f"read its starter files as shipped. To check your own work, run the lab's check.py or `make check-starters`.")


def lab_of(item) -> str | None:
    """The lab one collected test belongs to: a test in tests/test_labNN.py, or a test in test_lab_steps.py run for one lab."""
    module = getattr(getattr(item, "module", None), "__name__", "")
    by_module = re.fullmatch(r"test_lab(\d\d)", module.rsplit(".", 1)[-1])
    if by_module:
        return by_module.group(1)
    params = getattr(getattr(item, "callspec", None), "params", {})
    return getattr(params.get("lab"), "number", None)


def skip_changed_labs(items: list, changed: dict[str, list[str]]) -> dict[str, int]:
    """Mark every test of a changed lab as skipped, with the reason. Returns lab number -> tests skipped."""
    skipped: dict[str, int] = {}
    for item in items:
        lab = lab_of(item)
        if lab in changed:
            item.add_marker(pytest.mark.skip(reason=reason(lab, changed[lab])))
            skipped[lab] = skipped.get(lab, 0) + 1
    return skipped
