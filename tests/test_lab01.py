"""Offline tests for lab 01 (and the lab 00 setup check).

Every lab script runs in its own process from the repository root, in replay mode, with no
credentials. The replies come from tests/fixtures/labs/lab01.json, which is written by hand in
the documented Messages API response shape. It is test data, not a recording, so each test
controls the replies it reads, and no test here calls the live API. The lab's own recording,
made in the live run of 2026-11-27, is labs/01-first-call/fixtures/lab01.json; a test reads it
only where it says so.
"""

from __future__ import annotations

import ast
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "labs" / "01-first-call"
SETUP = REPO / "labs" / "00-setup"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
CASSETTE = HAND_WRITTEN / "lab01.json"
SHEET = LAB / "README.md"
QUICKREF = LAB / "quickref.md"
SPEC = REPO / "LAB_SPEC.md"

GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
TITLES = ("Prediction check", "Requests carry the history", "You paid for the history", "Request hygiene")
REPLAY_SENTENCE = ("`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` "
                   "in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the \"Now break it\" runs in labs 01 and 05.")
SHEET_PARTS = ("Predict", "The question this lab settles", "Time", "You will need", "From the last lab", "Steps",
               "Checkpoints", "Now break it", "Say it to a customer", "If it fails", "What you can do now",
               "Precisely speaking", "Go further")
# Built from pieces so this file does not trip its own checks.
DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash
LOCAL_PATHS = ("/" + "Users/", "/" + "home/")
BANNED_WORDS = ("leverage", "seamless", "unlock", "elevate", "delve", "empower", "cutting-edge", "passionate",
                "journey", "supercharge", "robust")
LABKIT_IMPORTS_ALLOWED = {"make_client", "make_async_client", "agent_transport", "run_async", "model", "shop"}

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


@pytest.fixture(autouse=True)
def hand_written_cassettes(monkeypatch):
    """In-process tests read the hand-written cassette too (labkit.replay.replay_fixture)."""
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(HAND_WRITTEN))


def run(script: Path, *args: str, **extra_env: str) -> subprocess.CompletedProcess:
    """Run a lab script the way a learner does, in replay, with no key in the environment."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_RESULTS_FILE", "LAB_TRACEBACK")}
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
    """A copy of the lab folder with PREDICTION set. Tests edit the copy, never the real starter."""
    copy = tmp_path / "01-first-call"
    shutil.copytree(LAB, copy, ignore=shutil.ignore_patterns("__pycache__"))
    starter = copy / "starter.py"
    source = starter.read_text(encoding="utf-8")
    assert 'PREDICTION = ""' in source
    starter.write_text(source.replace('PREDICTION = ""', 'PREDICTION = "a"', 1), encoding="utf-8")
    return copy


def finish_todos(copy: Path, *finished: str) -> None:
    starter = copy / "starter.py"
    starter.write_text(with_solution_code(starter.read_text(encoding="utf-8"), *finished), encoding="utf-8")


def edit(copy: Path, old: str, new: str) -> None:
    starter = copy / "starter.py"
    source = starter.read_text(encoding="utf-8")
    assert source.count(old) == 1, old
    starter.write_text(source.replace(old, new), encoding="utf-8")


# Reading the lab sheet

def sheet() -> str:
    return SHEET.read_text(encoding="utf-8")


def sheet_hint_2(todo: int) -> str:
    """The code block under "Hint 2: the code for TODO n" in the sheet."""
    found = re.search(rf"<summary>Hint 2: the code for TODO {todo}</summary>\s*```python\n(.*?)```", sheet(), re.S)
    assert found, f"no Hint 2 code block for TODO {todo} in README.md"
    return found.group(1)


def section(text: str, heading: str) -> str:
    """The text under a `## heading` (or `### heading`), up to the next heading of the same level or higher."""
    level = len(heading) - len(heading.lstrip("#"))
    start = text.index(heading + "\n")
    stop = re.compile(rf"^#{{1,{level}}} ", re.M)
    following = stop.search(text, start + len(heading) + 1)
    return text[start:following.start() if following else len(text)]


def outside_details(text: str) -> str:
    return re.sub(r"<details>.*?</details>", "", text, flags=re.S)


def fenced_blocks(text: str) -> list[tuple[int, str]]:
    """(offset, body) of each fenced code block, found line by line so fences pair up correctly."""
    blocks, offset, opened = [], 0, None
    for line in text.splitlines(keepends=True):
        if line.startswith("```"):
            if opened is None:
                opened = (offset, [])
            else:
                blocks.append((opened[0], "".join(opened[1])))
                opened = None
        elif opened is not None:
            opened[1].append(line)
        offset += len(line)
    return blocks


def table_rows(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("| ") and not line.startswith("| ---")]


# The tests the build brief asks for

def test_solution_passes_every_checkpoint_in_replay():
    done = run(LAB / "check.py", "--solution")
    assert done.returncode == 0, done.stdout + done.stderr
    for number, title in enumerate(TITLES, start=1):
        assert f"CHECKPOINT PASSED  [01.{number}] {title}" in done.stdout
    assert "Lab 01: 4 of 4 checkpoints passed." in done.stdout
    assert "    What happened: b.\n    Evidence: call 2's request held 1 message and no order number" in done.stdout
    assert "    input tokens: call 1 = 61, call 2 = 103" in done.stdout
    assert "note:" not in done.stdout  # the solution's requests equal the ones in the cassette
    assert "written by hand" in done.stderr and "recorded on" not in done.stderr
    no_traceback(done)


def test_untouched_starter_stops_at_the_prediction_gate():
    done = run(LAB / "check.py")
    assert done.returncode == 2
    assert GATE in done.stdout
    assert "CHECKPOINT" not in done.stdout and "What happened" not in done.stdout
    no_traceback(done)


def test_starter_with_every_todo_open_says_not_yet_and_names_todo_1(lab_copy):
    done = run(lab_copy / "check.py")
    assert done.returncode != 0
    assert re.search(r"NOT YET\s+\[01\.1\] Prediction check\n    TODO 1: .*\(in starter\.py; did you save the file\?\)", done.stdout)
    for number in (2, 3, 4):
        assert f"CHECKPOINT SKIPPED [01.{number}]" in done.stdout
    assert "What happened" not in done.stdout and "Evidence" not in done.stdout  # no reveal before it passes
    assert "Lab 01: 0 of 4 checkpoints passed." in done.stdout
    no_traceback(done)


def test_solution_prints_the_assistants_answer():
    done = run(LAB / "solution.py")
    assert done.returncode == 0, done.stderr
    replies = [i["response"]["body"]["content"][-1]["text"] for i in json.loads(CASSETTE.read_text())["interactions"]]
    assert done.stdout.splitlines() == [
        f"Without history: {replies[1]}",
        "content blocks: thinking, text",
        f"With history:    {replies[3]}",
        "Input tokens: call 1 = 61, call 2 = 103",
    ]
    assert "PK-1002" not in replies[1] and "PK-1002" in replies[3]
    no_traceback(done)


# The partial states of the sheet's Steps (LAB_SPEC.md section 5.5)

def test_step_1_starter_stops_at_todo_1_and_names_it(lab_copy):
    done = run(lab_copy / "starter.py")
    assert done.returncode == 1
    assert "NOT YET: TODO 1:" in done.stderr and "did you save the file?" in done.stderr
    assert "Without history" not in done.stdout
    no_traceback(done)


def test_steps_3_and_4_after_todo_1_the_starter_answers_and_the_reveal_passes(lab_copy):
    finish_todos(lab_copy, "ask")

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    assert plain.stdout.startswith("Without history: ") and "content blocks: thinking, text" in plain.stdout
    assert "With history" not in plain.stdout
    assert "NOT YET: TODO 2:" in plain.stderr
    no_traceback(plain)

    reveal = run(lab_copy / "check.py", "--only", "1")
    assert reveal.returncode == 0, reveal.stdout + reveal.stderr
    assert "    You predicted a. What happened: b." in reveal.stdout
    assert "CHECKPOINT PASSED  [01.1] Prediction check" in reveal.stdout
    assert "Lab 01: 1 of 1 checkpoints passed." in reveal.stdout
    no_traceback(reveal)

    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [01.1] Prediction check" in full.stdout
    assert re.search(r"NOT YET\s+\[01\.2\] Requests carry the history\n    TODO 2: ", full.stdout)
    assert "CHECKPOINT SKIPPED [01.3] You paid for the history\n    needs checkpoint 2 to pass first" in full.stdout
    assert "CHECKPOINT PASSED  [01.4] Request hygiene" in full.stdout
    no_traceback(full)


def test_step_6_after_todo_2_every_checkpoint_passes(lab_copy):
    finish_todos(lab_copy, "ask", "remembering")

    full = run(lab_copy / "check.py", LAB_REPLAY_STRICT="1")  # strict: the requests equal the cassette's
    assert full.returncode == 0, full.stdout + full.stderr
    assert "Lab 01: 4 of 4 checkpoints passed." in full.stdout
    assert "    You predicted a. What happened: b." in full.stdout
    no_traceback(full)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 0
    assert "With history:    " in plain.stdout and "Input tokens: call 1 = 61, call 2 = 103" in plain.stdout


# The sheet's own code, applied to a copy of the starter

def apply_hint(copy: Path, todo: int) -> None:
    """Replace the open TODO's raise line with the sheet's Hint 2 code, as a learner would."""
    starter = copy / "starter.py"
    lines = starter.read_text(encoding="utf-8").splitlines()
    index = next(i for i, line in enumerate(lines) if f'raise NotImplementedError("TODO {todo}:' in line)
    lines[index:index + 1] = sheet_hint_2(todo).rstrip("\n").splitlines()
    starter.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_sheets_hint_2_code_finishes_each_todo(lab_copy):
    apply_hint(lab_copy, 1)
    reveal = run(lab_copy / "check.py", "--only", "1", LAB_REPLAY_STRICT="1")
    assert reveal.returncode == 0, reveal.stdout + reveal.stderr
    assert "CHECKPOINT PASSED  [01.1] Prediction check" in reveal.stdout

    apply_hint(lab_copy, 2)
    full = run(lab_copy / "check.py", LAB_REPLAY_STRICT="1")
    assert full.returncode == 0, full.stdout + full.stderr
    assert "Lab 01: 4 of 4 checkpoints passed." in full.stdout
    no_traceback(full)


def test_now_break_it_runs_and_checkpoint_2_says_the_history_changed(lab_copy):
    apply_hint(lab_copy, 1)
    apply_hint(lab_copy, 2)
    block = re.search(r"```python\n(.*?)```", section(sheet(), "## Now break it"), re.S).group(1)
    assert "PK-9999" in block
    call_2 = "    answer, second = ask(client, messages)"
    edit(lab_copy, call_2, block + call_2)  # "just before the second ask(...)"

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 0, plain.stdout + plain.stderr
    assert "With history:    " in plain.stdout  # replay answers with the recorded reply, as the sheet warns
    no_traceback(plain)

    checked = run(lab_copy / "check.py")
    assert checked.returncode == 1
    assert "CHECKPOINT PASSED  [01.1] Prediction check" in checked.stdout
    assert ("CHECKPOINT FAILED  [01.2] Requests carry the history\n"
            "    the first message in the last request differs from the one call 1 sent") in checked.stdout
    assert "note: API call 4: your request differs from the recorded one" in checked.stdout
    no_traceback(checked)


# Mistakes the checks exist to catch

def test_a_string_for_the_assistant_turn_fails_checkpoint_2_with_the_reason(lab_copy):
    finish_todos(lab_copy, "ask", "remembering")
    edit(lab_copy, '"content": first.content}', '"content": reply_text(first)}')

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert "CHECKPOINT FAILED  [01.2] Requests carry the history\n    the assistant turn in the last request is a string" in done.stdout
    assert "CHECKPOINT SKIPPED [01.3]" in done.stdout
    assert "note: API call 4: your request differs from the recorded one" in done.stdout
    no_traceback(done)


def test_editing_an_earlier_message_fails_checkpoint_2_offline(lab_copy):
    """The sheet lists a 400 for changing a message before a thinking block; replay gets the same correction."""
    finish_todos(lab_copy, "ask", "remembering")
    call_2 = "    answer, second = ask(client, messages)"
    edit(lab_copy, call_2, '    messages[0]["content"] = messages[0]["content"].replace("PK-1002", "PK-9999")\n' + call_2)

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [01.2] Requests carry the history\n"
            "    the first message in the last request differs from the one call 1 sent. Send earlier turns back "
            "unchanged: on Opus 5.5 a change to a message before a thinking block can return a 400") in done.stdout
    no_traceback(done)


def test_reading_the_first_block_fails_on_a_reply_that_starts_with_thinking(lab_copy):
    finish_todos(lab_copy, "ask")
    edit(lab_copy, "return reply_text(response), response", "return response.content[0].text, response")

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert "CHECKPOINT FAILED  [01.1] Prediction check\n    AttributeError: 'ThinkingBlock' object has no attribute 'text'" in done.stdout
    no_traceback(done)


def test_sampling_parameters_are_refused_by_the_sdk_before_any_request():
    from labkit import captured_requests, make_client, model

    client = make_client(LAB / "fixtures" / "lab01.json")  # LAB_FIXTURE_DIR points this at the hand-written cassette
    with pytest.raises(TypeError, match=r"Messages\.create\(\) got an unexpected keyword argument 'temperature'"):
        client.messages.create(model=model(), max_tokens=16, temperature=0.2, messages=[{"role": "user", "content": "x"}])
    assert captured_requests() == []


def test_no_key_fails_before_any_request_with_the_message_the_sheet_quotes(monkeypatch):
    """Live mode with no credentials: the SDK refuses while it builds the request, so nothing is sent."""
    monkeypatch.delenv("LAB_REPLAY")  # live mode; conftest blocks every socket and removed every credential
    from labkit import captured_requests, make_client, mode, model

    assert mode() == "live"
    client = make_client(LAB / "fixtures" / "lab01.json")
    expected = ('"Could not resolve authentication method. Expected one of api_key, auth_token, or credentials to be set')
    with pytest.raises(TypeError) as caught:
        client.messages.create(model=model(), max_tokens=16, messages=[{"role": "user", "content": "x"}])
    assert str(caught.value).startswith(expected)
    assert expected in sheet()
    assert captured_requests() == []


def test_stop_unless_expected_names_the_stop_reason():
    import importlib.util

    spec = importlib.util.spec_from_file_location("lab01_solution_stop", LAB / "solution.py")
    solution = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(solution)
    assert solution.stop_unless_expected(types.SimpleNamespace(stop_reason="end_turn")) is None
    with pytest.raises(RuntimeError, match=r"stop_reason='refusal'\. Claude declined the request\."):
        solution.stop_unless_expected(types.SimpleNamespace(stop_reason="refusal"))
    with pytest.raises(RuntimeError, match=r"stop_reason='max_tokens'\. The reply was cut off at MAX_TOKENS"):
        solution.reply_text(types.SimpleNamespace(stop_reason="max_tokens", content=[]))


# --only keeps the recorded call order, a custom question is refused in replay, and a missing recording is explained

@pytest.mark.parametrize("number", [2, 3, 4])
def test_only_runs_one_checkpoint_and_still_replays_in_order(number):
    done = run(LAB / "check.py", "--solution", "--only", str(number))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"CHECKPOINT PASSED  [01.{number}] {TITLES[number - 1]}" in done.stdout
    assert "Lab 01: 1 of 1 checkpoints passed." in done.stdout
    assert "note:" not in done.stdout


def test_a_custom_question_in_replay_asks_the_recorded_one():
    done = run(LAB / "solution.py", "Which order did I mention?")
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[0] == "Replay answers only the recorded question. Run without --replay to ask your own."
    assert "With history:    " in done.stdout


def test_replay_without_a_recording_is_explained_without_a_traceback(tmp_path):
    done = run(LAB / "check.py", "--solution", LAB_FIXTURE_DIR=str(tmp_path))
    assert done.returncode == 1
    # On stdout, like every other result, so the doctor's `replay lab 01` line can show it.
    assert done.stdout.splitlines()[-1].startswith("There is no recording for this step yet (lab01.json).")
    assert "CHECKPOINT" not in done.stdout
    no_traceback(done)


# The code files

def test_starter_and_solution_differ_only_in_the_two_todo_functions():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    assert starter.count("raise NotImplementedError(\"TODO ") == 2 and "NotImplementedError(\"TODO" not in solution
    assert re.search(r'^PREDICTION = ""  # set to "a", "b" or "c" before you run check\.py$', starter, re.M)

    def body(source: str) -> str:  # everything from the imports down
        return source[source.index("\nimport argparse"):]

    assert body(with_solution_code(starter, "ask", "remembering")) == body(solution)


def test_lab_files_follow_the_series_rules():
    for name in ("starter.py", "solution.py"):
        source = (LAB / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert isinstance(tree.body[1], ast.Assign) and tree.body[1].targets[0].id == "PREDICTION", "PREDICTION comes first"
        assert tree.body[1].value.value == ""
        for banned in ("temperature", "top_p", "top_k", "thinking=", "tool_choice", "content[0].text"):
            assert banned not in source, f"{name} holds {banned}"
        assert "MAX_TOKENS = 16000" in source
        imported = {alias.name for node in tree.body if isinstance(node, ast.ImportFrom) and node.module == "labkit"
                    for alias in node.names}
        assert imported <= LABKIT_IMPORTS_ALLOWED, f"{name} imports {imported - LABKIT_IMPORTS_ALLOWED} from labkit"
    committed = sorted(LAB.glob("*.py")) + sorted(LAB.glob("*.md")) + sorted(SETUP.glob("*.*")) + [CASSETTE, Path(__file__)]
    for path in committed:
        text = path.read_text(encoding="utf-8")
        assert not any(dash in text for dash in DASHES), f"{path.name} holds an em dash or an en dash"
        assert not any(local in text for local in LOCAL_PATHS), f"{path.name} holds a local path"
        if path != Path(__file__):
            for word in BANNED_WORDS:
                assert not re.search(rf"\b{word}\b", text, re.I), f"{path.name} uses the word {word!r}"


def test_functions_have_the_signatures_the_spec_lists():
    import importlib.util

    for name in ("starter", "solution"):
        spec = importlib.util.spec_from_file_location(f"lab01_{name}_signatures", LAB / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert module.PREDICTION == "" and module.MAX_TOKENS == 16000
        assert module.FIXTURE == LAB / "fixtures" / "lab01.json"
        assert "Use the tools" not in module.SYSTEM and "mcp" not in module.SYSTEM.lower()
        assert list(inspect.signature(module.ask).parameters) == ["client", "messages"]
        for function in (module.forgetful, module.remembering):
            parameters = inspect.signature(function).parameters
            assert list(parameters) == ["client", "follow_up"] and parameters["follow_up"].default == module.FOLLOW_UP
        assert list(inspect.signature(module.main).parameters) == ["argv"]


def test_the_cassette_is_marked_hand_written_and_covers_both_reply_shapes():
    data = json.loads(CASSETTE.read_text(encoding="utf-8"))
    assert data["recorded_at"] == "hand-written"
    assert "Hand-written" in data["recorded_with"]["note"] and "Not a recording" in data["recorded_with"]["note"]
    shapes = [[block["type"] for block in i["response"]["body"]["content"]] for i in data["interactions"]]
    assert len(shapes) == 4
    assert ["text"] in shapes and ["thinking", "text"] in shapes  # Claude may or may not think first
    assert all(i["request"]["path"] == "/v1/messages" for i in data["interactions"])


def test_the_labs_own_fixture_folder_holds_its_recording_and_never_hand_written_data():
    """labs/01-first-call/fixtures/ holds the recording `make verify-live` made, and never hand-written data."""
    assert (LAB / "fixtures" / ".gitkeep").exists()
    recordings = sorted((LAB / "fixtures").glob("*.json"))
    assert [path.name for path in recordings] == ["lab01.json"]
    for path in recordings:
        stamp = str(json.loads(path.read_text(encoding="utf-8")).get("recorded_at"))
        assert stamp != "hand-written" and stamp[:4].isdigit(), path


# The lab sheet and the quick reference

def test_the_sheet_has_the_thirteen_parts_in_order():
    text = sheet()
    assert text.startswith("# Lab 01: Your first Messages API call\n\n## Predict\n")  # the prediction comes first
    headings = re.findall(r"^## (.+)$", text, re.M)
    assert tuple(headings) == SHEET_PARTS
    assert "### Setup, keys, and network" in section(text, "## If it fails")
    assert "Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do." in text
    for option in ("**(a)** PK-1002", "**(b)** that it does not know", "**(c)** the API returns an error"):
        assert option in section(text, "## Predict")
    assert "Read-and-run track" in section(text, "## You will need")
    assert "From lab 00: a machine that passes `labkit.doctor`." in text


def test_the_sheet_keeps_the_answer_behind_the_reveal():
    text = sheet()
    before_reveal = outside_details(text[:text.index("## Checkpoints\n")])
    for give_away in ("What happened", "The answer is", "stateless", "no conversation state", "has no way to know",
                      "PK-9999", "nothing from call 1"):
        assert give_away not in before_reveal, give_away
    spans = [m.span() for m in re.finditer(r"<details>.*?</details>", text, re.S)]
    outputs = [(offset, body) for offset, body in fenced_blocks(text)
               if any(marker in body for marker in ("NOT YET", "CHECKPOINT", "Without history", "What happened"))]
    assert len(outputs) >= 7  # steps 1, 3, and 7, and the four checkpoints
    for offset, body in outputs:
        assert any(start < offset < end for start, end in spans), f"expected output outside <details>: {body[:60]}"
    for step, todo, next_step in ((2, 1, 3), (5, 2, 6)):  # each step with a TODO has both hints, collapsed
        text_of_step = text[text.index(f"**{step}. TODO {todo}"):text.index(f"**{next_step}. ")]
        assert "<details>\n<summary>Hint 1</summary>" in text_of_step
        assert f"<details>\n<summary>Hint 2: the code for TODO {todo}</summary>" in text_of_step


def test_the_sheets_say_what_replay_covers_and_when_its_replies_were_recorded():
    recorded_on = json.loads((LAB / "fixtures" / "lab01.json").read_text(encoding="utf-8"))["recorded_at"][:10]
    for path in (SHEET, SETUP / "README.md"):
        text = path.read_text(encoding="utf-8")
        assert REPLAY_SENTENCE in text, path
        assert f"recorded on {recorded_on}" in text, path  # the date is the recording's own
        assert "There is no recording for this step yet" in text, path  # the row for a recording that went missing
        for stale in ("does not exist yet", "No lab has a recording yet", "once recordings exist", "once this lab's recording exists",
                      "first live run makes", "for now"):
            assert stale not in text, f"{path} still says {stale!r}"
    assert "`fixtures/lab01.json`" in section(sheet(), "## You will need")  # where this lab's replies come from


def test_the_sheets_reproduce_the_shared_failure_rows_of_section_2_6():
    shared = table_rows(section(SPEC.read_text(encoding="utf-8"), "### 2.6 Shared failure rows (every sheet reproduces these)"))
    assert len(shared) > 10
    for path in (SHEET, SETUP / "README.md"):
        text = path.read_text(encoding="utf-8")
        assert table_rows(section(text, "### Setup, keys, and network")) == shared, path
        assert "../../LAB_SPEC.md#26-shared-failure-rows-every-sheet-reproduces-these" in text


def test_every_command_and_link_in_the_sheets_points_at_a_real_file():
    for path in (SHEET, SETUP / "README.md", QUICKREF):
        text = path.read_text(encoding="utf-8")
        for script in re.findall(r"uv run python (labs/\S+?\.py)", text):
            assert (REPO / script).is_file(), f"{path.name} runs {script}, which does not exist"
        for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", text):
            assert (path.parent / target).exists(), f"{path.name} links to {target}, which does not exist"


def test_pages_that_mention_bedrock_say_it_was_not_run():
    for path in (SHEET, QUICKREF):
        text = path.read_text(encoding="utf-8")
        if "Bedrock" in text:
            assert "documentation" in text and "not been run against a live" in text, path


def test_the_quickref_has_its_six_parts_in_order_and_dated_sources():
    text = QUICKREF.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 65, "a quickref is at most about 60 lines"
    order = ["**The answer.**", "## Customer questions", "## Who sends what", "## Status and availability",
             "## Do not say", "## The request shape"]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)
    assert len(re.findall(r'^\*\*"[^"]+\?"\*\*', section(text, "## Customer questions"), re.M)) == 3
    assert section(text, "## Customer questions").count("*Caveat:*") == 3
    assert "->" in section(text, "## Who sends what")
    status = section(text, "## Status and availability")
    for platform in ("Claude API", "Amazon Bedrock", "Google Cloud", "Microsoft Foundry"):
        assert status.count(f"| {platform} |") == 2, platform  # one row in each table
    assert "| Available | GA or beta | Beta header |" in status
    verified = re.findall(r"Verified on (\d{4}-\d{2}-\d{2}) against (\S+)", text)  # the pattern scripts/check_quickrefs.py reads
    assert {url for _, url in verified} == {"https://platform.claude.com/docs/en/build-with-claude/working-with-messages",
                                            "https://platform.claude.com/docs/en/build-with-claude/message-threads"}
    assert 2 <= section(text, "## Do not say").count("\n* ") <= 4
    assert text.rstrip().endswith("```")  # the request shape comes last


# Lab 00

def test_lab_00_check_runs_the_doctor_and_agrees_with_its_summary():
    done = run(SETUP / "check.py", "--solution")  # scripts/run_labs.py passes --solution to every check.py
    summary = re.search(r"^labkit doctor \d{4}-\d{2}-\d{2}: (\d+) ok, (\d+) warn, (\d+) failed \|", done.stdout, re.M)
    assert summary, done.stdout + done.stderr
    failed = int(summary.group(3))
    assert done.returncode == (1 if failed else 0)
    assert ("CHECKPOINT PASSED  [00.1]" in done.stdout) == (failed == 0)
    assert re.search(r"^ok\s+replay lab 01: ", done.stdout, re.M), done.stdout  # lab 01 passes from the hand-written cassette
    assert re.search(r"^ok\s+api key: replay mode", done.stdout, re.M), done.stdout  # replay loads no key
    no_traceback(done)


def test_lab_00_check_explains_a_missing_lab_01_recording(tmp_path):
    """An empty recordings folder, as if lab 01's recording were missing from the checkout. The doctor's line must give the reason."""
    done = run(SETUP / "check.py", LAB_FIXTURE_DIR=str(tmp_path))
    line = next(line for line in done.stdout.splitlines() if "replay lab 01" in line)
    assert "recording" in line, line
    if line.startswith("FAIL"):
        assert done.returncode == 1
        assert "CHECKPOINT FAILED  [00.1] The doctor reports no FAIL line" in done.stdout
        assert "The replay lab 01 line is not about your machine" in done.stdout
    no_traceback(done)
