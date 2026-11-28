"""Offline tests for lab 03, "Give your assistant memory".

Every lab script runs in its own process from the repository root, in replay mode, with no
credentials, on a copy of the lab folder, so a test never touches a real memory folder. The
replies come from tests/fixtures/labs/lab03-session1.json and lab03-session2.json, which are
written by hand in the documented Messages API response shape. They are test data, not
recordings, so each test controls the replies it reads, and no test here calls the live API.
The lab's own recordings, made in the live run of 2026-11-27, are in labs/03-memory/fixtures/;
a test reads them only where it says so.

The folder listings your code sends back hold each folder's size on disk, which depends on the
file system. labkit's replay compares requests with that column blanked, so no test here needs
a particular disk: test_requests_match_the_cassettes_apart_from_folder_sizes compares the
bodies the same way, and test_replay_reads_the_same_when_the_disk_reports_other_folder_sizes
runs the lab with every folder reported at 4096 bytes, as a Linux disk commonly reports a small
folder. That test emulates the sizes on the machine that runs it. It is not a run on Linux.
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "labs" / "03-memory"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
CASSETTES = {name: HAND_WRITTEN / f"lab03-{name}.json" for name in ("session1", "session2")}
GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
TITLES = ("One folder per customer", "Your handler refuses paths outside /memories", "Prediction check", "It used the memory to answer")
EVIDENCE = "session 2 began with 1 message; the file's text reached Claude in the tool_result your code sent"
REPLAY_SENTENCE = (
    "`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. "
    "It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the \"Now break it\" runs in labs 01 and 05."
)
SHEET_PARTS = [
    "Predict", "The question this lab settles", "Time", "You will need", "From the last lab", "Steps", "Checkpoints",
    "Now break it", "Say it to a customer", "If it fails", "What you can do now", "Precisely speaking", "Go further",
]
QUICKREF_PARTS = [
    "The answer, in customer words", "Three customer questions", "Who sends what to whom",
    "Status and availability", "Do not say", "The request shape",
]
BANNED_WORDS = ("leverage", "seamless", "unlock", "elevate", "delve", "empower", "cutting-edge", "passionate",
                "journey", "supercharge", "robust")
DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash, as code points so this file can scan itself
LOCAL_PATH = re.compile(r"/(?:Users|home)/\w")  # an absolute home folder; this pattern does not match its own source

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


@pytest.fixture(autouse=True)
def hand_written_cassettes(monkeypatch):
    """In-process tests read the hand-written cassettes too."""
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(HAND_WRITTEN))


def run(script: Path, *args: str, **extra_env: str) -> subprocess.CompletedProcess:
    """Run a lab script the way a learner does, in replay, with no key in the environment."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_RESULTS_FILE", "LAB_TRACEBACK",
                        "LAB_REPLAY_STRICT")}
    env.update({"LAB_REPLAY": "1", "LAB_FIXTURE_DIR": str(HAND_WRITTEN)}, **extra_env)
    return subprocess.run([sys.executable, str(script), *args, "--replay"], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=180)


def no_traceback(done: subprocess.CompletedProcess) -> None:
    assert "Traceback" not in done.stdout + done.stderr, done.stdout + done.stderr


def function_source(source: str, name: str) -> tuple[int, int]:
    """First and last line (1-based, inclusive) of a top-level function in `source`."""
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return node.lineno, node.end_lineno


def with_solution_code(starter: str, *finished: str) -> str:
    """The starter's source with the named functions replaced by the solution's versions."""
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    for name in finished:
        s_first, s_last = function_source(solution, name)
        replacement = solution.splitlines()[s_first - 1:s_last]
        first, last = function_source(starter, name)
        lines = starter.splitlines()
        starter = "\n".join(lines[:first - 1] + replacement + lines[last:]) + "\n"
    return starter


@pytest.fixture
def lab_copy(tmp_path):
    """A copy of the lab folder with no memory folder in it. Tests edit and run the copy, never the real lab."""
    copy = tmp_path / "03-memory"
    shutil.copytree(LAB, copy, ignore=shutil.ignore_patterns("__pycache__", "memories"))
    return copy


def predict(copy: Path, letter: str = "a") -> None:
    starter = copy / "starter.py"
    source = starter.read_text(encoding="utf-8")
    assert 'PREDICTION = ""' in source
    starter.write_text(source.replace('PREDICTION = ""', f'PREDICTION = "{letter}"', 1), encoding="utf-8")


def finish_todos(copy: Path, *finished: str) -> None:
    starter = copy / "starter.py"
    starter.write_text(with_solution_code(starter.read_text(encoding="utf-8"), *finished), encoding="utf-8")


def replace_in(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    assert old in source, f"{old!r} is not in {path.name}"
    path.write_text(source.replace(old, new), encoding="utf-8")


def cassette(name: str) -> dict:
    return json.loads(CASSETTES[name].read_text(encoding="utf-8"))


def final_text(name: str) -> str:
    """The answer in a session's last recorded reply."""
    content = cassette(name)["interactions"][-1]["response"]["body"]["content"]
    return "".join(block["text"] for block in content if block["type"] == "text")


def memory_file(copy: Path) -> Path:
    return copy / "memories" / "C-200" / "memories" / "preferences.md"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The four tests the build brief asks for

def test_solution_passes_every_checkpoint_in_replay(lab_copy):
    done = run(lab_copy / "check.py", "--solution")
    assert done.returncode == 0, done.stdout + done.stderr
    for number, title in enumerate(TITLES, start=1):
        assert f"CHECKPOINT PASSED  [03.{number}] {title}\n" in done.stdout
    assert "Lab 03: 4 of 4 checkpoints passed." in done.stdout
    assert f"    What happened: c.\n    Evidence: {EVIDENCE}\nCHECKPOINT PASSED  [03.3] Prediction check\n" in done.stdout
    assert re.search(r"\n    open the memory file in your editor: \S*03-memory/memories/C-200/memories/preferences\.md\n", done.stdout)
    assert "wording differs" not in done.stdout  # the hand-written replies mention wide, text, and 3
    assert done.stderr.count("written by hand") == 2 and "recorded on" not in done.stderr  # one notice per cassette
    no_traceback(done)


def test_untouched_starter_stops_at_the_prediction_gate_and_deletes_nothing(lab_copy):
    kept = memory_file(lab_copy)
    kept.parent.mkdir(parents=True)
    kept.write_text("- Boot size: US 10 wide\n", encoding="utf-8")

    done = run(lab_copy / "check.py")
    assert done.returncode == 2
    assert GATE in done.stdout
    assert "CHECKPOINT" not in done.stdout and "What happened" not in done.stdout
    assert kept.exists()  # check.py empties the memory folder only after the gate
    no_traceback(done)


def test_starter_with_every_todo_open_says_not_yet_and_names_todo_1(lab_copy):
    predict(lab_copy)
    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    for number in (1, 2):  # checkpoint 2 calls memory_for() too, so TODO 1 is the one to do first
        assert re.search(rf"NOT YET\s+\[03\.{number}\] {re.escape(TITLES[number - 1])}\n"
                         r"    TODO 1: .*\(in starter\.py; did you save the file\?\)\n", done.stdout), done.stdout
    assert "CHECKPOINT SKIPPED [03.3] Prediction check\n    needs checkpoint 1, 2 to pass first" in done.stdout
    assert "CHECKPOINT SKIPPED [03.4] It used the memory to answer\n    needs checkpoint 3 to pass first" in done.stdout
    assert "What happened" not in done.stdout and "Evidence" not in done.stdout  # no reveal before it passes
    assert "Lab 03: 0 of 4 checkpoints passed." in done.stdout
    assert "REPLAY:" not in done.stderr  # no checkpoint got as far as opening a recording
    no_traceback(done)


def test_solution_prints_the_assistants_answer(lab_copy):
    done = run(lab_copy / "solution.py")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[:4] == [
        "--- session 1 (C-200) ---",
        "[memory] view /memories",
        "[memory] create /memories/preferences.md",
        final_text("session1"),
    ]
    assert lines[4].startswith("Memory files: ") and lines[4].endswith("03-memory/memories/C-200/memories/preferences.md")
    assert lines[5:] == [
        "--- session 2 (C-200), new message list ---",
        "[memory] view /memories",
        "[memory] view /memories/preferences.md",
        "    your code sent back:",
        "      # Customer C-200 (Sam)",
        "      - Boot size: US 10 wide",
        "      - Contact preference: updates by text message, not email",
        "[your code] find_products('Scree wide')",
        "[your code] check_stock('BOOT-HIKE-10W')",
        final_text("session2"),
    ]
    assert "10 wide" in final_text("session2") and "3" in final_text("session2")
    no_traceback(done)


# The partial states of the sheet's Steps (LAB_SPEC.md section 5.5)

def test_step_1_reset_works_with_every_todo_open(lab_copy):
    predict(lab_copy)
    memory_file(lab_copy).parent.mkdir(parents=True)

    first = run(lab_copy / "starter.py", "--reset")
    assert first.returncode == 0
    assert first.stdout.startswith("Deleted the memory folder ") and first.stdout.endswith(
        "03-memory/memories. The next session starts with no memory.\n")
    assert not (lab_copy / "memories").exists()

    again = run(lab_copy / "starter.py", "--reset")
    assert again.returncode == 0
    assert again.stdout.startswith("There is no memory folder yet (") and again.stdout.endswith("so there is nothing to delete.\n")
    no_traceback(first)
    no_traceback(again)


@pytest.mark.parametrize("name", ["starter.py", "solution.py"])
@pytest.mark.parametrize("stray", ["another folder", "a folder named memories outside the lab", "the lab folder itself"])
def test_reset_and_check_delete_nothing_when_memory_root_is_not_the_labs_memory_folder(lab_copy, tmp_path, name, stray):
    """--reset and check.py delete a whole folder. One stray edit to MEMORY_ROOT must not aim that at another folder."""
    elsewhere = {"another folder": tmp_path / "elsewhere",
                 "a folder named memories outside the lab": tmp_path / "elsewhere" / "memories",
                 "the lab folder itself": lab_copy}[stray]
    kept = elsewhere / "notes" / "keep.txt"
    kept.parent.mkdir(parents=True)
    kept.write_text("not a memory file\n", encoding="utf-8")
    replace_in(lab_copy / name, 'MEMORY_ROOT = Path(__file__).parent / "memories"', f"MEMORY_ROOT = Path({str(elsewhere)!r})")
    if name == "starter.py":
        predict(lab_copy)

    reset = run(lab_copy / name, "--reset")
    assert reset.returncode == 1 and reset.stdout == ""
    assert "--reset deletes that whole folder. It only deletes a folder named memories inside " in reset.stderr
    assert 'so nothing was deleted. Set MEMORY_ROOT back to Path(__file__).parent / "memories".' in reset.stderr
    assert kept.exists()
    no_traceback(reset)

    checked = run(lab_copy / "check.py", *(["--solution"] if name == "solution.py" else []))
    assert checked.returncode == 2
    assert f"MEMORY_ROOT in {name} is " in checked.stdout
    assert "it only deletes a folder named memories inside " in checked.stdout and "deleted nothing" in checked.stdout
    assert "CHECKPOINT" not in checked.stdout  # it stopped before any checkpoint ran
    assert kept.exists()
    no_traceback(checked)


def test_a_session_with_todo_1_open_stops_before_any_api_call(lab_copy):
    predict(lab_copy)
    done = run(lab_copy / "starter.py", "session1")
    assert done.returncode == 1
    assert done.stdout == "--- session 1 (C-200) ---\n"
    assert "NOT YET: TODO 1:" in done.stderr and "(in starter.py; did you save the file?)" in done.stderr
    assert "REPLAY:" not in done.stderr  # no recording was opened, so no call was made
    no_traceback(done)


def test_step_2_after_todo_1_checkpoint_1_passes_and_checkpoint_2_names_todo_2(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for")

    only = run(lab_copy / "check.py", "--only", "1")
    assert only.returncode == 0, only.stdout + only.stderr
    assert "CHECKPOINT PASSED  [03.1] One folder per customer" in only.stdout
    assert "Lab 03: 1 of 1 checkpoints passed." in only.stdout
    no_traceback(only)

    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [03.1] One folder per customer" in full.stdout
    assert re.search(r"NOT YET\s+\[03\.2\] Your handler refuses paths outside /memories\n    TODO 2: ", full.stdout)
    assert "CHECKPOINT SKIPPED [03.3] Prediction check\n    needs checkpoint 2 to pass first" in full.stdout
    assert "CHECKPOINT SKIPPED [03.4]" in full.stdout and "What happened" not in full.stdout
    no_traceback(full)

    ahead = run(lab_copy / "starter.py", "session1")  # running ahead of the sheet: one call, then TODO 2 stops it
    assert ahead.returncode == 1
    assert ahead.stdout.splitlines() == ["--- session 1 (C-200) ---", "[memory] view /memories"]
    assert "NOT YET: TODO 2:" in ahead.stderr
    no_traceback(ahead)


def test_step_3_after_todo_2_checkpoint_2_passes(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    done = run(lab_copy / "check.py", "--only", "2")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "CHECKPOINT PASSED  [03.2] Your handler refuses paths outside /memories" in done.stdout
    assert "Lab 03: 1 of 1 checkpoints passed." in done.stdout
    no_traceback(done)


def test_steps_4_and_5_each_session_runs_in_its_own_process(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")

    first = run(lab_copy / "starter.py", "session1")
    assert first.returncode == 0, first.stderr
    asked = cassette("session1")["interactions"][1]["response"]["body"]["content"][0]["input"]
    assert asked["command"] == "create"
    assert memory_file(lab_copy).read_text(encoding="utf-8") == asked["file_text"]  # your handler wrote what Claude asked for
    no_traceback(first)

    second = run(lab_copy / "starter.py", "session2")
    assert second.returncode == 0, second.stderr
    assert ("[memory] view /memories/preferences.md\n    your code sent back:\n      # Customer C-200 (Sam)\n"
            "      - Boot size: US 10 wide\n") in second.stdout
    assert second.stdout.endswith(final_text("session2") + "\n")
    no_traceback(second)


def test_step_6_after_both_todos_every_checkpoint_passes_and_the_reveal_names_c(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    done = run(lab_copy / "check.py")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Lab 03: 4 of 4 checkpoints passed." in done.stdout
    assert f"    You predicted a. What happened: c.\n    Evidence: {EVIDENCE}\n" in done.stdout
    no_traceback(done)


# Mistakes the checks exist to catch, and the failure rows the sheet quotes

def test_one_shared_folder_fails_checkpoint_1_with_the_reason(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    replace_in(lab_copy / "starter.py", "base_path=str(MEMORY_ROOT / customer_id)", "base_path=str(MEMORY_ROOT)")
    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [03.1] One folder per customer\n"
            "    memory_for('C-100') and memory_for('C-200') use the same folder") in done.stdout
    no_traceback(done)


def test_catching_only_tool_error_fails_checkpoint_2_with_the_reason(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    starter = lab_copy / "starter.py"
    replace_in(starter, "from anthropic.tools import BetaLocalFilesystemMemoryTool", "from anthropic.tools import BetaLocalFilesystemMemoryTool, ToolError")
    replace_in(starter, "except Exception as error:", "except ToolError as error:")
    done = run(lab_copy / "check.py", "--only", "2")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [03.2] Your handler refuses paths outside /memories\n"
            "    a view command with no path raised AttributeError: 'NoneType' object has no attribute 'startswith'. "
            "Catch Exception in run_tool") in done.stdout
    no_traceback(done)


def test_an_escaping_tool_error_fails_checkpoint_2_and_ends_a_plain_run(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    starter = lab_copy / "starter.py"
    solution_branch = (
        "        try:\n"
        "            reply = memory.call(tool_input)  # one command: view, create, str_replace, insert, delete, or rename\n"
        "        except Exception as error:  # a path outside /memories, a missing file, or an input it cannot read\n"
        "            return {\"type\": \"tool_result\", \"content\": f\"{type(error).__name__}: {error}\", \"is_error\": True}\n"
        "        return {\"type\": \"tool_result\", \"content\": reply, \"is_error\": False}\n"
    )
    replace_in(starter, solution_branch, "        return {\"type\": \"tool_result\", \"content\": memory.call(tool_input), \"is_error\": False}\n")

    check = run(lab_copy / "check.py", "--only", "2")
    assert check.returncode == 1
    assert ("CHECKPOINT FAILED  [03.2] Your handler refuses paths outside /memories\n"
            "    a path that climbs out of /memories raised ToolError: Path /memories/../../../etc would escape /memories directory.") in check.stdout
    no_traceback(check)

    assert run(lab_copy / "starter.py", "session1").returncode == 0  # the first run writes the file
    again = run(lab_copy / "starter.py", "session1")  # the second run's create meets that file
    assert again.returncode == 1
    assert again.stderr.rstrip().splitlines()[-1] == (
        "anthropic.lib.tools._beta_functions.ToolError: File /memories/preferences.md already exists")  # quoted on the sheet


def test_running_session_1_twice_sends_the_error_back_to_claude(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    assert run(lab_copy / "starter.py", "session1").returncode == 0
    again = run(lab_copy / "starter.py", "session1")
    assert again.returncode == 0, again.stderr
    assert ("[memory] create /memories/preferences.md\n"
            "    your code sent back an error: ToolError: File /memories/preferences.md already exists\n") in again.stdout
    no_traceback(again)


def test_the_memory_tool_left_out_of_tools_fails_the_prediction_check_in_replay_too(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    replace_in(lab_copy / "starter.py", '    {"type": "memory_20250818", "name": "memory"},\n', "")
    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [03.3] Prediction check\n"
            "    session 1's request 1 did not offer the memory tool, so Claude could not ask for a file.") in done.stdout
    assert "What happened" not in done.stdout
    assert "CHECKPOINT SKIPPED [03.4] It used the memory to answer" in done.stdout
    no_traceback(done)


def test_now_break_it_in_replay_shows_your_edit_going_to_claude(lab_copy):
    predict(lab_copy)
    finish_todos(lab_copy, "memory_for", "run_tool")
    assert run(lab_copy / "starter.py", "session1").returncode == 0
    replace_in(memory_file(lab_copy), "US 10 wide", "US 9 narrow")
    done = run(lab_copy / "starter.py", "session2")
    assert done.returncode == 0, done.stderr
    assert "    your code sent back:\n      # Customer C-200 (Sam)\n      - Boot size: US 9 narrow\n" in done.stdout
    assert done.stdout.endswith(final_text("session2") + "\n")  # replay: the replies are the recorded ones
    no_traceback(done)


# --only keeps the recorded call order, a custom question is refused in replay, and a missing recording is explained

@pytest.mark.parametrize("number", [3, 4])  # --only 1 and --only 2 run in the step tests above
def test_only_runs_one_checkpoint_and_still_runs_both_sessions(lab_copy, number):
    done = run(lab_copy / "check.py", "--solution", "--only", str(number))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"CHECKPOINT PASSED  [03.{number}] {TITLES[number - 1]}" in done.stdout
    assert "Lab 03: 1 of 1 checkpoints passed." in done.stdout
    assert done.stderr.count("written by hand") == 2  # both sessions ran, each from its own recording


def test_a_custom_question_in_replay_asks_the_recorded_one_in_the_same_session(lab_copy):
    assert run(lab_copy / "solution.py", "session1").returncode == 0
    done = run(lab_copy / "solution.py", "Do you have the tent in stock?")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[0] == "Replay answers only the recorded question. Run without --replay to ask your own."
    assert lines[1] == "--- session 2 (C-200), new message list ---"  # a question goes to session 2, live or replay
    assert "--- session 1" not in done.stdout and lines[-1] == final_text("session2")
    no_traceback(done)


def test_one_session_by_name(lab_copy):
    done = run(lab_copy / "solution.py", "session2")  # no memory yet: replay still answers, and your code says what it sent
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[0] == "--- session 2 (C-200), new message list ---"
    assert ("[memory] view /memories/preferences.md\n    your code sent back an error: ToolError: "
            "The path /memories/preferences.md does not exist. Please provide a valid path.\n") in done.stdout
    no_traceback(done)


def test_replay_with_no_recording_yet_is_explained_and_the_offline_checkpoints_still_pass(lab_copy, tmp_path):
    """A recordings folder with nothing in it, as the lab was before its first live run."""
    empty = tmp_path / "no-recordings"
    empty.mkdir()
    done = run(lab_copy / "check.py", "--solution", LAB_FIXTURE_DIR=str(empty))
    assert done.returncode == 1
    assert "CHECKPOINT PASSED  [03.1]" in done.stdout and "CHECKPOINT PASSED  [03.2]" in done.stdout
    assert ("CHECKPOINT FAILED  [03.3] Prediction check\n"
            "    There is no recording for this step yet (lab03-session1.json). Replay needs one.") in done.stdout
    assert "CHECKPOINT SKIPPED [03.4]" in done.stdout
    no_traceback(done)


# In process: the requests, and the tool handler

SIZE = re.compile(r"(?m)^\d+(?:\.\d+)?[BKMG]\t(?=/memories)")


def without_folder_sizes(body: dict) -> dict:
    """A request body with the sizes in memory folder listings blanked: they come from the disk."""
    body = json.loads(json.dumps(body))
    for message in body.get("messages", []):
        if isinstance(message.get("content"), list):
            for block in message["content"]:
                if block.get("type") == "tool_result" and isinstance(block.get("content"), str):
                    block["content"] = SIZE.sub("<size>\t", block["content"])
    return body


def test_requests_match_the_cassettes_apart_from_folder_sizes(monkeypatch, tmp_path, capsys):
    from labkit import captured_requests

    solution = load_module(LAB / "solution.py", "lab03_solution_requests")
    monkeypatch.setattr(solution, "MEMORY_ROOT", tmp_path / "memories")
    first = solution.session("session1", "C-200", solution.SESSION_1)
    second = solution.session("session2", "C-200", solution.SESSION_2)

    recorded = [i["request"]["body"] for name in ("session1", "session2") for i in cassette(name)["interactions"]]
    sent = [request["body"] for request in captured_requests()]
    assert len(sent) == len(recorded) == 8
    assert [without_folder_sizes(body) for body in sent] == [without_folder_sizes(body) for body in recorded]

    assert first["answer"] == final_text("session1") and first["api_calls"] == 3
    assert second["answer"] == final_text("session2") and second["api_calls"] == 5
    assert second["first_request_messages"] == [{"role": "user", "content": solution.SESSION_2}]
    assert [name for name, _ in second["tool_calls"]] == ["memory", "memory", "find_products", "check_stock"]
    assert all(result["type"] == "tool_result" and result["is_error"] is False for result in second["tool_results"])
    assert json.loads(second["tool_results"][-1]["content"])["in_stock"] == 3
    printed = capsys.readouterr().out
    assert "[memory] create /memories/preferences.md\n" in printed and "[your code] check_stock('BOOT-HIKE-10W')\n" in printed


# Another disk: the folder sizes in the listings differ, and replay reads the same

OTHER_DISK = REPO / "tests" / "other_disk.py"  # runs a script with every folder reported at another size


@pytest.mark.parametrize("strict", ["", "1"], ids=["replay", "strict replay"])
@pytest.mark.parametrize("fixtures", [HAND_WRITTEN, LAB / "fixtures"], ids=["hand-written cassettes", "the lab's recordings"])
def test_replay_reads_the_same_when_the_disk_reports_other_folder_sizes(lab_copy, fixtures, strict):
    """Linux-style folder sizes, emulated: every folder reports 4096 bytes, where the cassettes hold 64B and 96B.

    Replay prints no note for that difference, and strict replay passes. The sizes are emulated
    on the machine that runs this test; nothing here ran on Linux.
    """
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_RESULTS_FILE", "LAB_TRACEBACK")}
    env.update(LAB_REPLAY="1", LAB_FIXTURE_DIR=str(fixtures), LAB_REPLAY_STRICT=strict)
    done = subprocess.run([sys.executable, str(OTHER_DISK), "4096", str(lab_copy / "check.py"), "--solution", "--replay"],
                          cwd=REPO, env=env, capture_output=True, text=True, timeout=180)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Lab 03: 4 of 4 checkpoints passed." in done.stdout
    assert "note:" not in done.stdout and "differs from the recorded one" not in done.stdout + done.stderr
    # The other sizes did reach the requests: every folder line your code sent says 4K, and none says 64B or 96B.
    assert re.search(r"^\[other disk\] folder sizes in this run's requests: 4K \(\d+ lines\)$", done.stderr, re.M), done.stderr
    no_traceback(done)


def test_run_tool_sends_every_memory_error_back_as_a_result(monkeypatch, tmp_path):
    solution = load_module(LAB / "solution.py", "lab03_solution_run_tool")
    monkeypatch.setattr(solution, "MEMORY_ROOT", tmp_path / "memories")
    memory = solution.memory_for("C-200")
    assert (tmp_path / "memories" / "C-200" / "memories").is_dir()  # the handler makes its folder when it is created

    def memory_call(tool_input: dict) -> dict:
        return solution.run_tool("memory", tool_input, memory)

    listing = memory_call({"command": "view", "path": "/memories"})
    assert listing["type"] == "tool_result" and listing["is_error"] is False
    assert listing["content"].startswith("Here're the files and directories up to 2 levels deep in /memories")

    assert memory_call({"command": "view", "path": "/memories/../../../etc"}) == {
        "type": "tool_result", "content": "ToolError: Path /memories/../../../etc would escape /memories directory", "is_error": True}
    assert memory_call({"command": "view", "path": "/etc/passwd"}) == {  # the sheet quotes this message
        "type": "tool_result", "content": "ToolError: Path must start with /memories, got: /etc/passwd", "is_error": True}
    no_path = memory_call({"command": "view"})
    assert no_path["is_error"] is True and no_path["content"].startswith("AttributeError: ")
    unknown = memory_call({"command": "explode", "path": "/memories"})  # the SDK raises NotImplementedError for this one
    assert unknown == {"type": "tool_result", "content": "NotImplementedError: Unknown command: explode", "is_error": True}

    created = memory_call({"command": "create", "path": "/memories/preferences.md", "file_text": "- Boot size: US 10 wide\n"})
    assert created == {"type": "tool_result", "content": "File created successfully at: /memories/preferences.md", "is_error": False}
    assert memory_call({"command": "create", "path": "/memories/preferences.md", "file_text": "x"}) == {
        "type": "tool_result", "content": "ToolError: File /memories/preferences.md already exists", "is_error": True}
    viewed = memory_call({"command": "view", "path": "/memories/preferences.md"})
    assert viewed["is_error"] is False and "     1\t- Boot size: US 10 wide" in viewed["content"]

    found = solution.run_tool("find_products", {"query": "Scree wide"}, memory)
    assert found["is_error"] is False and [m["sku"] for m in json.loads(found["content"])["matches"]] == ["BOOT-HIKE-10W"]
    stock = solution.run_tool("check_stock", {"sku": "BOOT-HIKE-10W"}, memory)
    assert json.loads(stock["content"])["in_stock"] == 3
    unknown_tool = solution.run_tool("refund_everything", {}, memory)
    assert unknown_tool["is_error"] is True and "There is no tool named 'refund_everything'" in unknown_tool["content"]


# The files themselves

def test_starter_and_solution_differ_only_in_the_two_todo_functions():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    assert starter.count('raise NotImplementedError("TODO ') == 2 and 'NotImplementedError("TODO' not in solution
    assert re.search(r'^PREDICTION = ""  # set to "a", "b" or "c" before you run check\.py$', starter, re.M)

    def body(source: str) -> str:  # everything from the imports down
        return source[source.index("\nimport argparse"):]

    assert body(with_solution_code(starter, "memory_for", "run_tool")) == body(solution)


def test_todo_comments_state_intent_and_never_the_finished_line():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    comments = re.findall(r"# TODO \d:.*(?:\n\s*#.*)*", starter)
    assert [comment[:9] for comment in comments] == ["# TODO 1:", "# TODO 2:"]
    for comment in comments:
        for finished in ("memory.call(", "base_path=", "MEMORY_ROOT /", "except Exception", "str("):
            assert finished not in comment, f"a TODO comment gives away {finished!r}"


def test_lab_files_follow_the_series_rules():
    for name in ("starter.py", "solution.py"):
        source = (LAB / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert isinstance(tree.body[1], ast.Assign) and tree.body[1].targets[0].id == "PREDICTION", "PREDICTION comes first"
        assert tree.body[1].value.value == ""
        for banned in ("temperature", "top_p", "top_k", "thinking=", "tool_choice", "content[0].text"):
            assert banned not in source, f"{name} holds {banned}"
        assert "MAX_TOKENS = 16000" in source and "parse_known_args" in source
        assert "from labkit import make_client, mode, model, shop\n" in source
    for path in [*LAB.glob("*.py"), *LAB.glob("*.md"), Path(__file__), *CASSETTES.values()]:
        text = path.read_text(encoding="utf-8")
        assert not any(dash in text for dash in DASHES), f"{path.name} holds an em dash or an en dash"
        assert not LOCAL_PATH.search(text), f"{path.name} holds a local path"


def test_functions_and_constants_are_the_ones_the_spec_lists():
    for name in ("starter", "solution"):
        module = load_module(LAB / f"{name}.py", f"lab03_{name}_signatures")
        assert module.PREDICTION == "" and module.MAX_TOKENS == 16000
        assert module.FIXTURES == {"session1": LAB / "fixtures" / "lab03-session1.json",
                                   "session2": LAB / "fixtures" / "lab03-session2.json"}
        assert module.MEMORY_ROOT == LAB / "memories"
        assert module.SYSTEM == (
            "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
            "Answer in two or three short sentences. Use the tools to look things up instead of guessing.\n"
            "If you cannot find something, say so and ask for the order id.\n"
            "Use your memory tool to keep and recall each customer's preferences."
        )
        assert "mcp" not in module.SYSTEM.lower()
        assert [tool["name"] for tool in module.TOOLS] == ["lookup_order", "check_stock", "find_products", "memory"]
        assert module.TOOLS[-1] == {"type": "memory_20250818", "name": "memory"}
        for tool in module.TOOLS[:3]:
            assert tool["strict"] is True and tool["input_schema"]["additionalProperties"] is False
            assert "Call this" in tool["description"]
        assert module.SESSION_1 == ("Hi, I'm Sam, customer C-200. Please remember for next time: "
                                    "I wear US 10 wide in boots, and I want updates by text, not email.")
        assert module.SESSION_2 == "Hi, it's Sam again (C-200). Are the Scree boots in my size in stock?"
        assert list(inspect.signature(module.memory_for).parameters) == ["customer_id"]
        assert list(inspect.signature(module.run_tool).parameters) == ["name", "tool_input", "memory"]
        parameters = inspect.signature(module.session).parameters
        assert list(parameters) == ["name", "customer_id", "text", "max_turns"] and parameters["max_turns"].default == 8
        assert list(inspect.signature(module.main).parameters) == ["argv"]


def test_the_cassettes_are_hand_written_in_the_shape_the_sdk_parses():
    from anthropic.types import Message

    shapes = []
    for name in CASSETTES:
        data = cassette(name)
        assert data["format"] == 1 and data["recorded_at"] == "hand-written"
        note = data["recorded_with"]["note"]
        assert "Hand-written" in note and "Not a recording" in note
        for interaction in data["interactions"]:
            assert (interaction["request"]["method"], interaction["request"]["path"]) == ("POST", "/v1/messages")
            assert set(interaction["response"]["headers"]) <= {"content-type", "request-id"}
            message = Message.model_validate(interaction["response"]["body"])  # strict: the wire shape the SDK expects
            shapes.append([block.type for block in message.content])
    assert ["thinking", "tool_use"] in shapes and ["tool_use"] in shapes  # Claude may or may not think first
    assert shapes[2] == ["text"] and shapes[-1] == ["text"]
    assert len(cassette("session1")["interactions"]) == 3 and len(cassette("session2")["interactions"]) == 5
    assert len(cassette("session2")["interactions"][0]["request"]["body"]["messages"]) == 1


def test_the_labs_own_fixture_folder_holds_its_recordings_and_never_hand_written_data():
    """labs/03-memory/fixtures/ holds the recordings `make verify-live` made, and never hand-written data."""
    assert (LAB / "fixtures" / ".gitkeep").exists()
    recordings = sorted((LAB / "fixtures").glob("*.json"))
    assert [path.name for path in recordings] == ["lab03-session1.json", "lab03-session2.json"]
    for path in recordings:
        stamp = str(json.loads(path.read_text(encoding="utf-8")).get("recorded_at"))
        assert stamp != "hand-written" and stamp[:4].isdigit(), path


# The sheet and the quick reference

def inside_details(text: str, index: int) -> bool:
    return any(found.start() < index < found.end() for found in re.finditer(r"<details>.*?</details>", text, re.S))


def test_the_sheet_has_the_thirteen_parts_in_order_with_the_prediction_first():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", sheet, re.M) == SHEET_PARTS
    title, _, rest = sheet.partition("\n## Predict\n")
    assert title.strip() == "# Lab 03: Give your assistant memory"  # nothing above the prediction
    predict_part = rest[:rest.index("\n## ")]
    assert "(a)" in predict_part and "(b)" in predict_part and "(c)" in predict_part
    assert "Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do." in predict_part
    assert "invented" in predict_part  # said once, near the top, after the question
    assert sheet.index("Memory lives inside the model") > sheet.index("\n## What you can do now")  # the belief, named after the reveal
    assert sheet.index("> The API adds memory instructions") > sheet.index("\n## Precisely speaking")


def test_every_expected_output_on_the_sheet_is_collapsed():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    for marker in ("CHECKPOINT PASSED", "What happened: c", "--- session", "your code sent back:", "There is no memory folder yet"):
        hits = [found.start() for found in re.finditer(re.escape(marker), sheet)]
        assert hits, marker
        for index in hits:
            assert inside_details(sheet, index), f"{marker!r} at character {index} is not inside a <details> block"
    assert sheet.count("<summary>Hint 1</summary>") == 2 and sheet.count("<summary>Hint 2</summary>") == 2


def test_hint_2_is_the_solutions_code():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    hints = re.findall(r"<summary>Hint 2</summary>\s*```python\n(.*?)\n\s*```", sheet, re.S)
    assert len(hints) == 2
    for hint in hints:
        code = "\n".join(line[3:] for line in hint.splitlines())  # the sheet indents list content by three spaces
        assert code in solution, code


def test_the_sheet_says_what_replay_covers_and_quotes_the_recorded_run():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert REPLAY_SENTENCE in sheet
    assert "There is no recording for this step yet" in sheet  # the row for a recording that went missing
    for stale in ("Replay does not work for this lab yet", "holds only a placeholder file", "Use a key for now",
                  "once this lab's recordings exist", "hand-written replies"):
        assert stale not in sheet, f"the sheet still says {stale!r}"

    # What the sheet quotes comes from the lab's own recordings: the date, the file Claude chose, and its answers.
    session_1 = json.loads((LAB / "fixtures" / "lab03-session1.json").read_text(encoding="utf-8"))
    session_2 = json.loads((LAB / "fixtures" / "lab03-session2.json").read_text(encoding="utf-8"))
    recorded_on = session_1["recorded_at"][:10]
    assert session_2["recorded_at"][:10] == recorded_on
    needs = sheet[sheet.index("## You will need"):sheet.index("## From the last lab")]
    assert f"the two recordings in `labs/03-memory/fixtures/`, one for each session, made on {recorded_on}" in needs
    created = [block["input"]["path"] for interaction in session_1["interactions"]
               for block in interaction["response"]["body"]["content"]
               if block["type"] == "tool_use" and block["input"].get("command") == "create"]
    assert len(created) == 1
    assert f"[memory] create {created[0]}" in sheet and f"[memory] view {created[0]}" in sheet
    assert f"labs/03-memory/memories/C-200{created[0]}" in sheet  # the path check.py prints
    for recording in (session_1, session_2):
        final = recording["interactions"][-1]["response"]["body"]
        answer = "".join(block["text"] for block in final["content"] if block["type"] == "text")
        assert answer in sheet, answer


def test_the_sheet_reproduces_the_shared_failure_rows():
    spec = (REPO / "LAB_SPEC.md").read_text(encoding="utf-8")
    section = spec[spec.index("### 2.6 Shared failure rows"):spec.index("### 2.7 ")]
    rows = [line for line in section.splitlines() if line.startswith("| ") and not line.startswith(("| Symptom", "| ---"))]
    assert len(rows) > 15
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    shared = sheet[sheet.index("### Setup, keys, and network"):sheet.index("\n## What you can do now")]
    for row in rows:
        assert row in shared, row


def test_the_sheet_and_quickref_follow_the_writing_rules():
    for path in (LAB / "README.md", LAB / "quickref.md"):
        text = path.read_text(encoding="utf-8").lower()
        for word in BANNED_WORDS:
            assert not re.search(rf"\b{re.escape(word)}", text), f"{path.name} uses {word!r}"


def test_the_quickref_has_its_six_parts_in_order_and_a_verified_line():
    quickref = (LAB / "quickref.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", quickref, re.M) == QUICKREF_PARTS
    assert len(quickref.splitlines()) <= 60
    verified = re.findall(r"Verified on (\d{4}-\d{2}-\d{2}) against (\S+)", quickref)  # scripts/check_quickrefs.py reads this
    assert [url for _, url in verified] == ["https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool"]
    date.fromisoformat(verified[0][0])
    for platform in ("Claude API", "Amazon Bedrock", "Google Cloud", "Microsoft Foundry"):
        assert re.search(rf"^\| {platform} \|", quickref, re.M), platform
    assert "has not been run against a live account" in quickref  # every page that mentions Bedrock says so
    assert quickref.count('**"') == 3  # three customer questions
    assert '{"type": "memory_20250818", "name": "memory"}' in quickref
