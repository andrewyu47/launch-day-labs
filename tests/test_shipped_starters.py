"""Offline tests for tests/shipped.py and for what tests/conftest.py does with it.

The repository's tests read each lab's starter files as shipped. In a copy where a lab has
been started, the tests for that lab are skipped with a reason instead of failing. The tests
here build their own files in a temporary folder, so they pass in such a copy too.
"""

from __future__ import annotations

import os
import types
from pathlib import Path

import pytest

import shipped


def build_as_shipped(root: Path) -> Path:
    """Write every file a learner edits under `root`, each the way it ships: no prediction, every TODO open."""
    for files in shipped.LEARNER_FILES.values():
        for name, todos in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix == ".md":
                text = '---\nname: little-pika-returns\ndescription: ""   # TODO 1: what this skill does\n---\n'
            else:
                text = "".join(f'    raise NotImplementedError("TODO {number}: do this step")\n' for number in range(1, todos + 1))
                if path.name == "starter.py":
                    text = 'PREDICTION = ""  # set to "a", "b" or "c" before you run check.py\n' + text
            path.write_text(text, encoding="utf-8")
    return root


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {path.name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_files_that_read_as_shipped_change_nothing(tmp_path):
    assert shipped.changes(build_as_shipped(tmp_path)) == {}


def test_a_prediction_or_a_finished_todo_names_its_lab_and_file(tmp_path):
    root = build_as_shipped(tmp_path)
    edit(root / "labs/01-first-call/starter.py", 'PREDICTION = ""', 'PREDICTION = "a"')  # the first thing lab 01 asks for
    edit(root / "labs/02-first-tool/starter.py", '    raise NotImplementedError("TODO 1: do this step")\n', "    return {}\n")
    edit(root / "labs/04-mcp-server/my_server.py", '    raise NotImplementedError("TODO 1: do this step")\n', "    return '{}'\n")
    edit(root / "labs/06-skills/little-pika-returns/SKILL.md", 'description: ""', 'description: "Decide a return. Use when asked."')
    (root / "labs/05-agent-sdk/starter.py").unlink()
    assert shipped.changes(root) == {
        "01": ["labs/01-first-call/starter.py: PREDICTION is set"],
        "02": ["labs/02-first-tool/starter.py: 3 of 4 TODOs still open"],
        "04": ["labs/04-mcp-server/my_server.py: 0 of 1 TODOs still open"],
        "05": ["labs/05-agent-sdk/starter.py is missing"],
        "06": ["labs/06-skills/little-pika-returns/SKILL.md: 0 of 1 TODOs still open"],
    }  # lab 03 is untouched, so its tests still run


def test_the_reason_says_what_changed_and_what_to_run_instead():
    said = shipped.reason("01", ["labs/01-first-call/starter.py: PREDICTION is set"])
    assert said == ("lab 01 is no longer as shipped (labs/01-first-call/starter.py: PREDICTION is set). The tests for lab 01 "
                    "are for maintainers and read its starter files as shipped. To check your own work, run the lab's "
                    "check.py or `make check-starters`.")


def collected(module: str, lab: str | None = None) -> types.SimpleNamespace:
    """A stand-in for one collected test: its module, the lab it was parametrized with, and the markers it was given."""
    item = types.SimpleNamespace(module=types.SimpleNamespace(__name__=module), markers=[])
    if lab is not None:
        item.callspec = types.SimpleNamespace(params={"lab": types.SimpleNamespace(number=lab)})
    item.add_marker = item.markers.append
    return item


def test_only_the_tests_of_a_changed_lab_are_skipped_and_each_says_why():
    items = [collected("test_lab01"), collected("test_lab01"), collected("test_lab02"), collected("test_lab_steps", "01"),
             collected("test_lab_steps", "03"), collected("test_lab_steps"), collected("test_demo"), collected("test_labkit_behaviors")]
    changed = {"01": ["labs/01-first-call/starter.py: PREDICTION is set"]}
    assert shipped.skip_changed_labs(items, changed) == {"01": 3}
    assert [len(item.markers) for item in items] == [1, 1, 0, 1, 0, 0, 0, 0]
    marker = items[0].markers[0]
    assert marker.name == "skip" and marker.kwargs["reason"] == shipped.reason("01", changed["01"])
    assert shipped.skip_changed_labs(items, {}) == {}


def test_the_starters_in_this_repository_read_as_shipped():
    """On a maintainer's machine and on CI every starter is as shipped, and the table in tests/shipped.py matches the files.

    In a copy where a lab has been started this cannot hold, so it is skipped there with the reason, like the lab's own tests.
    """
    changed = shipped.changes()
    if changed and not os.environ.get("CI"):
        pytest.skip("; ".join(shipped.reason(lab, what) for lab, what in sorted(changed.items())))
    assert changed == {}
