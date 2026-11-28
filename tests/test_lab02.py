"""Offline tests for lab 02.

Every lab script runs in its own process from the repository root, in replay mode, with no
credentials. The replies come from tests/fixtures/labs/lab02-first.json and lab02-answer.json,
which are written by hand in the documented Messages API response shape. They are test data,
not recordings, so each test controls the replies it reads, and no test here calls the live API.
The lab's own recordings, made in the live run of 2026-11-27, are in labs/02-first-tool/fixtures/;
a test reads them only where it says so.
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
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "labs" / "02-first-tool"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
CASSETTES = {"first": HAND_WRITTEN / "lab02-first.json", "answer": HAND_WRITTEN / "lab02-answer.json"}
QUESTION = "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"
GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
TITLES = (
    "Errors go back to Claude, not up your stack",
    "Prediction check",
    "One message holds every result",
    "The answer uses what your code returned",
    "Request hygiene",
)
TODO_FUNCTIONS = ("run_tool", "first_call", "next_messages", "answer")
EVIDENCE = "    Evidence: call 1 stopped at tool_use asking for lookup_order('PK-1004'), and your code had run no tool yet"
REPLAY_SENTENCE = (
    "`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. "
    "It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the \"Now break it\" runs in labs 01 and 05."
)
SHEET_PARTS = (
    "Predict", "The question this lab settles", "Time", "You will need", "From the last lab", "Steps", "Checkpoints",
    "Now break it", "Say it to a customer", "If it fails", "What you can do now", "Precisely speaking", "Go further",
)
BANNED_WORDS = ("leverage", "seamless", "unlock", "elevate", "delve", "empower", "cutting-edge", "passionate",
                "journey", "supercharge", "robust")
DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash (built from code points so this file holds neither)
LOCAL_PATHS = ("/" + "Users/", "/" + "home/")

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


def run(script: Path, *args: str, **extra_env: str) -> subprocess.CompletedProcess:
    """Run a lab script the way a learner does, in replay, with no key in the environment."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_RESULTS_FILE", "LAB_TRACEBACK", "LAB_REPLAY_STRICT")}
    env.update({"LAB_REPLAY": "1", "LAB_FIXTURE_DIR": str(HAND_WRITTEN)}, **extra_env)
    return subprocess.run([sys.executable, str(script), *args, "--replay"], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=180)


def no_traceback(done: subprocess.CompletedProcess) -> None:
    assert "Traceback" not in done.stdout + done.stderr, done.stdout + done.stderr


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
    copy = tmp_path / "02-first-tool"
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


# The four tests the build brief asks for

def test_solution_passes_every_checkpoint_in_replay():
    done = run(LAB / "check.py", "--solution")
    assert done.returncode == 0, done.stdout + done.stderr
    for number, title in enumerate(TITLES, start=1):
        assert f"CHECKPOINT PASSED  [02.{number}] {title}" in done.stdout
    assert "Lab 02: 5 of 5 checkpoints passed." in done.stdout
    assert f"CHECKPOINT PASSED  [02.2] Prediction check\n    What happened: b.\n{EVIDENCE}\n" in done.stdout  # under its own line
    assert "    API calls for the whole answer: 3" in done.stdout
    assert "note:" not in done.stdout  # the solution's requests equal the ones in the cassettes
    assert done.stderr.count("written by hand") == 2 and "recorded on" not in done.stderr  # one notice per cassette
    no_traceback(done)


def test_untouched_starter_stops_at_the_prediction_gate():
    done = run(LAB / "check.py")
    assert done.returncode == 2
    assert GATE in done.stdout
    assert "CHECKPOINT" not in done.stdout and "What happened" not in done.stdout
    no_traceback(done)


def test_starter_with_every_todo_open_says_not_yet_and_names_todo_1(lab_copy):
    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert re.search(r"NOT YET\s+\[02\.1\] Errors go back to Claude, not up your stack\n"
                     r"    TODO 1: .*\(in starter\.py; did you save the file\?\)", done.stdout)
    assert re.search(r"NOT YET\s+\[02\.2\] Prediction check\n    TODO 2a: ", done.stdout)
    assert re.search(r"NOT YET\s+\[02\.3\] One message holds every result\n    TODO 2b: ", done.stdout)
    assert "CHECKPOINT SKIPPED [02.4] The answer uses what your code returned\n    needs checkpoint 2, 3 to pass first" in done.stdout
    assert "CHECKPOINT SKIPPED [02.5] Request hygiene\n    needs checkpoint 2 to pass first" in done.stdout
    assert "What happened" not in done.stdout and "Evidence" not in done.stdout  # no reveal before it passes
    assert "Lab 02: 0 of 5 checkpoints passed." in done.stdout
    no_traceback(done)


def test_solution_prints_the_assistants_answer():
    done = run(LAB / "solution.py")
    assert done.returncode == 0, done.stderr
    final = json.loads(CASSETTES["answer"].read_text(encoding="utf-8"))["interactions"][-1]["response"]["body"]
    answer = "".join(block["text"] for block in final["content"] if block["type"] == "text")
    assert "processing" in answer and "28" in answer
    assert done.stdout.splitlines()[-2:] == [answer, "API calls: 3"]
    no_traceback(done)


def test_solution_shows_each_todo_in_turn_and_runs_your_code_between_calls():
    done = run(LAB / "solution.py")
    assert [line for line in done.stdout.splitlines() if line][:17] == [
        f"Question: {QUESTION}",
        "0. A tool you never defined (run_tool)",
        "run_tool('refund_everything', {}) -> is_error=True",
        "1. One call, with both tools on offer (first_call)",
        "[api] call 1 -> stop_reason=tool_use",
        "content blocks: thinking, tool_use",
        "Claude asked for: lookup_order({'order_id': 'PK-1004'})",
        "tools your code has run: 0",
        "2. Your code runs what Claude asked for (next_messages)",
        "[your code] lookup_order('PK-1004')",
        "the next request would send 3 messages: user, assistant, user",
        "3. The whole loop, in a new conversation (answer)",
        "[api] call 1 -> stop_reason=tool_use",
        "[your code] lookup_order('PK-1004')",
        "[api] call 2 -> stop_reason=tool_use",
        "[your code] check_stock('BOOT-HIKE-10')",
        "[api] call 3 -> stop_reason=end_turn",
    ]


# The partial states of the sheet's Steps (LAB_SPEC.md section 5.5)

def test_step_2_with_every_todo_open_the_starter_stops_at_todo_1(lab_copy):
    done = run(lab_copy / "starter.py")
    assert done.returncode == 1
    assert "NOT YET: TODO 1:" in done.stderr and "did you save the file?" in done.stderr
    assert "[api]" not in done.stdout
    no_traceback(done)


def test_step_2_after_todo_1_checkpoint_1_passes_without_an_api_call(lab_copy):
    finish_todos(lab_copy, "run_tool")

    only = run(lab_copy / "check.py", "--only", "1")
    assert only.returncode == 0, only.stdout + only.stderr
    assert "CHECKPOINT PASSED  [02.1] Errors go back to Claude, not up your stack" in only.stdout
    assert "Lab 02: 1 of 1 checkpoints passed." in only.stdout
    assert "REPLAY:" not in only.stderr  # no recording was opened, because no API call was made
    assert "[your code]" not in only.stdout  # its lookups stay quiet, so nothing above the reveal shows a tool running
    no_traceback(only)

    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [02.1]" in full.stdout
    assert re.search(r"NOT YET\s+\[02\.2\] Prediction check\n    TODO 2a: ", full.stdout)
    assert re.search(r"NOT YET\s+\[02\.3\] One message holds every result\n    TODO 2b: ", full.stdout)
    no_traceback(full)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    assert "run_tool('refund_everything', {}) -> is_error=True" in plain.stdout
    assert "NOT YET: TODO 2a:" in plain.stderr
    no_traceback(plain)


def test_step_3_after_todo_2a_the_starter_shows_call_1_and_the_reveal_passes(lab_copy):
    finish_todos(lab_copy, "run_tool", "first_call")

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    for line in ("[api] call 1 -> stop_reason=tool_use", "content blocks: thinking, tool_use", "tools your code has run: 0"):
        assert line in plain.stdout
    assert "NOT YET: TODO 2b:" in plain.stderr
    no_traceback(plain)

    reveal = run(lab_copy / "check.py", "--only", "2")
    assert reveal.returncode == 0, reveal.stdout + reveal.stderr
    assert f"CHECKPOINT PASSED  [02.2] Prediction check\n    You predicted a. What happened: b.\n{EVIDENCE}\n" in reveal.stdout
    assert "Lab 02: 1 of 1 checkpoints passed." in reveal.stdout
    no_traceback(reveal)


def test_step_4_after_todo_2b_checkpoint_3_passes_without_an_api_call(lab_copy):
    finish_todos(lab_copy, "run_tool", "first_call", "next_messages")

    only = run(lab_copy / "check.py", "--only", "3")
    assert only.returncode == 0, only.stdout + only.stderr
    assert ("[your code] lookup_order('PK-1001')\n[your code] check_stock('TENT-2P-FERN')\n"
            "CHECKPOINT PASSED  [02.3] One message holds every result") in only.stdout
    assert "REPLAY:" not in only.stderr
    no_traceback(only)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    assert "[your code] lookup_order('PK-1004')\nthe next request would send 3 messages: user, assistant, user" in plain.stdout
    assert "NOT YET: TODO 2c:" in plain.stderr
    no_traceback(plain)


def test_steps_5_and_6_after_todo_2c_every_checkpoint_passes(lab_copy):
    finish_todos(lab_copy, *TODO_FUNCTIONS)

    full = run(lab_copy / "check.py", LAB_REPLAY_STRICT="1")  # strict: the requests equal the cassettes'
    assert full.returncode == 0, full.stdout + full.stderr
    assert "Lab 02: 5 of 5 checkpoints passed." in full.stdout
    assert "    You predicted a. What happened: b." in full.stdout
    no_traceback(full)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 0, plain.stderr
    loop = plain.stdout[plain.stdout.index("3. The whole loop"):]
    assert ("[api] call 1 -> stop_reason=tool_use\n[your code] lookup_order('PK-1004')\n"
            "[api] call 2 -> stop_reason=tool_use\n[your code] check_stock('BOOT-HIKE-10')\n"
            "[api] call 3 -> stop_reason=end_turn\n") in loop
    assert plain.stdout.rstrip().endswith("API calls: 3")


# Mistakes the checks exist to catch, each on top of the finished starter

MISTAKES = {
    "results in separate messages": (
        '        {"role": "user", "content": results},  # every result, in one message\n    ]',
        '    ] + [{"role": "user", "content": [result]} for result in results]',
        "CHECKPOINT FAILED  [02.3] One message holds every result\n    next_messages() returned 4 messages.",
    ),
    "assistant turn as text": (
        '{"role": "assistant", "content": response.content},  # Claude\'s turn, unchanged',
        '{"role": "assistant", "content": "I will look that up."},',
        "CHECKPOINT FAILED  [02.3] One message holds every result\n    Claude's turn should hold response.content unchanged",
    ),
    "forced tool choice": (
        "            messages=messages,\n        )",
        '            messages=messages,\n            tool_choice={"type": "any"},\n        )',
        'CHECKPOINT FAILED  [02.5] Request hygiene\n    answer() call 1 forces a tool with tool_choice {"type": "any"}.',
    ),
    "no tools in the loop": (
        "            tools=TOOLS,\n            messages=messages,",
        "            messages=messages,",
        "CHECKPOINT FAILED  [02.5] Request hygiene\n    answer() call 1 offered no tools.",
    ),
    "unknown tool raises": (
        "    if name in tools:\n        content = tools[name](**tool_input)",
        "    if True:\n        content = tools[name](**tool_input)",
        "CHECKPOINT FAILED  [02.1] Errors go back to Claude, not up your stack\n"
        "    run_tool('refund_everything', {}) raised KeyError: 'refund_everything'.",
    ),
    "arguments not unpacked": (
        "content = tools[name](**tool_input)",
        "content = tools[name](tool_input)",
        "    run_tool('lookup_order', {'order_id': 'PK-9999'}) raised AttributeError: 'dict' object has no attribute 'strip'.",
    ),
    "first block read as text": (
        '"answer": "".join(block.text for block in response.content if block.type == "text"),',
        '"answer": response.content[0].text,',
        "CHECKPOINT FAILED  [02.4] The answer uses what your code returned\n    AttributeError: 'ThinkingBlock' object has no attribute 'text'",
    ),
    "strict schema without additionalProperties": (
        '            "required": ["order_id"],\n            "additionalProperties": False,\n',
        '            "required": ["order_id"],\n',
        "CHECKPOINT FAILED  [02.5] Request hygiene\n"
        '    first_call() call 1: tool lookup_order has strict: true, and its input_schema lacks "additionalProperties": false',
    ),
    "loop runs past end_turn": (
        'if response.stop_reason == "end_turn":  # it is done: return the text',
        'if response.stop_reason == "end_turn" and call_number > 99:',
        "[labkit replay] Your code just made API call 4 (POST /v1/messages), but the recording for this step holds 3.",
    ),
}


@pytest.mark.parametrize("mistake", sorted(MISTAKES))
def test_each_mistake_gets_a_reason_and_no_traceback(lab_copy, mistake):
    finish_todos(lab_copy, *TODO_FUNCTIONS)
    old, new, expected = MISTAKES[mistake]
    edit(lab_copy, old, new)
    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert expected in done.stdout, done.stdout
    no_traceback(done)


def test_now_break_it_changes_what_your_code_sends_and_replay_keeps_the_recorded_reply(lab_copy):
    finish_todos(lab_copy, *TODO_FUNCTIONS)
    edit(lab_copy, "    order = shop.lookup_order(order_id)\n",
         '    order = shop.lookup_order(order_id)\n    order["status"] = "delivered"\n')

    check = run(lab_copy / "check.py", "--only", "4")
    assert check.returncode == 1
    assert ("CHECKPOINT FAILED  [02.4] The answer uses what your code returned\n"
            "    the tool_result your code sent for lookup_order says status 'delivered'") in check.stdout
    assert "note: API call 2: your request differs from the recorded one" in check.stdout
    no_traceback(check)

    plain = run(lab_copy / "starter.py")  # the sheet says replay cannot change the answer: the reply is recorded
    assert plain.returncode == 0
    assert "still processing" in plain.stdout


# --only keeps each step on its own recording, a custom question is refused in replay, a missing recording is explained

@pytest.mark.parametrize("number", [1, 2, 3, 4, 5])
def test_only_runs_one_checkpoint_and_each_step_starts_its_own_recording(number):
    done = run(LAB / "check.py", "--solution", "--only", str(number))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"CHECKPOINT PASSED  [02.{number}] {TITLES[number - 1]}" in done.stdout
    assert "Lab 02: 1 of 1 checkpoints passed." in done.stdout
    assert "note:" not in done.stdout
    assert ("REPLAY:" in done.stderr) == (number not in (1, 3))  # checkpoints 1 and 3 open no recording


def test_a_custom_question_in_replay_asks_the_recorded_one():
    done = run(LAB / "solution.py", "Do you have the tent in stock?")
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[:2] == [
        "Replay answers only the recorded question. Run without --replay to ask your own.",
        f"Question: {QUESTION}",
    ]
    assert done.stdout.rstrip().endswith("API calls: 3")


def test_replay_without_a_recording_still_runs_the_offline_checkpoints(tmp_path):
    empty = tmp_path / "no-recordings"
    empty.mkdir()
    done = run(LAB / "check.py", "--solution", LAB_FIXTURE_DIR=str(empty))
    assert done.returncode == 1
    assert "CHECKPOINT PASSED  [02.1]" in done.stdout and "CHECKPOINT PASSED  [02.3]" in done.stdout
    assert "CHECKPOINT FAILED  [02.2] Prediction check\n    There is no recording for this step yet (lab02-first.json)." in done.stdout
    assert "CHECKPOINT SKIPPED [02.4]" in done.stdout and "CHECKPOINT SKIPPED [02.5]" in done.stdout
    assert "What happened" not in done.stdout
    no_traceback(done)


# In this process, with every socket blocked (tests/conftest.py)

def test_the_solution_runs_in_process_with_every_socket_blocked(monkeypatch, capsys):
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(HAND_WRITTEN))
    from labkit import captured_requests

    solution = load(LAB / "solution.py", "lab02_solution_in_process")
    first = solution.first_call(solution.make_client(solution.FIXTURES["first"]), solution.QUESTION)
    assert first["stop_reason"] == "tool_use" and first["block_types"] == ["thinking", "tool_use"]
    assert first["tool_uses"] == [("lookup_order", {"order_id": "PK-1004"})]
    assert solution.CALLS == []  # one call came back, and nothing was looked up

    result = solution.answer(solution.make_client(solution.FIXTURES["answer"]), solution.QUESTION)
    assert result["api_calls"] == 3
    assert result["tool_calls"] == [("lookup_order", {"order_id": "PK-1004"}), ("check_stock", {"sku": "BOOT-HIKE-10"})]
    assert [message["role"] for message in result["messages"]] == ["user", "assistant", "user", "assistant", "user", "assistant"]
    assert len(captured_requests()) == 4
    printed = capsys.readouterr().out
    assert printed.index("[api] call 1") < printed.index("[your code] lookup_order('PK-1004')") < printed.index("[api] call 2")

    from labkit import replay

    replay.reset()  # a fresh cursor, so the next client starts at the recording's first reply
    with pytest.raises(RuntimeError, match="No answer after 1 API calls"):  # the recording's one reply asks for a tool
        solution.answer(solution.make_client(solution.FIXTURES["first"]), solution.QUESTION, max_turns=1)


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens", "model_context_window_exceeded", "stop_sequence", "pause_turn"])
def test_stop_unless_expected_stops_with_the_value(stop_reason):
    solution = load(LAB / "solution.py", f"lab02_solution_stop_{stop_reason}")
    with pytest.raises(RuntimeError, match=re.escape(repr(stop_reason))):
        solution.stop_unless_expected(SimpleNamespace(stop_reason=stop_reason))
    for fine in ("end_turn", "tool_use"):
        solution.stop_unless_expected(SimpleNamespace(stop_reason=fine))


# The files themselves

def test_starter_and_solution_differ_only_in_the_four_todo_functions():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    for todo in ("1", "2a", "2b", "2c"):
        assert f'raise NotImplementedError("TODO {todo}: ' in starter
    assert starter.count('raise NotImplementedError("TODO ') == 4 and 'NotImplementedError("TODO' not in solution
    assert re.search(r'^PREDICTION = ""  # set to "a", "b" or "c" before you run check\.py$', starter, re.M)

    def body(source: str) -> str:  # everything from the imports down
        return source[source.index("\nimport argparse"):]

    assert body(with_solution_code(starter, *TODO_FUNCTIONS)) == body(solution)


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
        assert imported == {"make_client", "mode", "model", "shop"}
    for path in [*LAB.glob("*.py"), *LAB.glob("*.md"), Path(__file__), *CASSETTES.values()]:
        text = path.read_text(encoding="utf-8")
        assert not any(dash in text for dash in DASHES), f"{path.name} holds an em dash or an en dash"
        assert not any(local in text for local in LOCAL_PATHS), f"{path.name} holds a local path"
    for path in LAB.glob("*.md"):
        words = re.findall(r"[a-z-]+", path.read_text(encoding="utf-8").lower())
        assert not set(BANNED_WORDS) & set(words), f"{path.name} uses a word from LAB_SPEC.md section 2.8"


def test_tools_and_system_prompt_match_the_shared_scenario():
    spec = (REPO / "LAB_SPEC.md").read_text(encoding="utf-8")
    tools_section = spec[spec.index("### 3.3 The tools"):spec.index("### 3.4")]
    code = tools_section.split("```python\n", 1)[1].split("```", 1)[0]
    assignment = next(n for n in ast.parse(code).body if isinstance(n, ast.Assign) and n.targets[0].id == "TOOLS")
    tools = ast.literal_eval(assignment.value)
    system = spec[spec.index("### 3.4 The shared system prompt"):].split("```\n", 1)[1].split("```", 1)[0].strip()
    for name in ("starter", "solution"):
        module = load(LAB / f"{name}.py", f"lab02_{name}_scenario")
        assert module.TOOLS == tools
        assert module.SYSTEM == system and "mcp" not in module.SYSTEM.lower()
        assert module.QUESTION == QUESTION


def test_functions_have_the_signatures_the_spec_lists():
    def params(function) -> list[str]:
        return list(inspect.signature(function).parameters)

    for name in ("starter", "solution"):
        module = load(LAB / f"{name}.py", f"lab02_{name}_signatures")
        assert module.PREDICTION == "" and module.MAX_TOKENS == 16000 and module.CALLS == []
        assert module.FIXTURES == {"first": LAB / "fixtures" / "lab02-first.json", "answer": LAB / "fixtures" / "lab02-answer.json"}
        assert params(module.lookup_order) == ["order_id"] and params(module.check_stock) == ["sku"]
        assert params(module.stop_unless_expected) == ["response"]
        assert params(module.run_tool) == ["name", "tool_input"]
        assert params(module.first_call) == ["client", "question"]
        assert params(module.next_messages) == ["messages", "response"]
        assert params(module.answer) == ["client", "question", "max_turns"]
        assert inspect.signature(module.answer).parameters["max_turns"].default == 6
        assert params(module.main) == ["argv"]


def test_the_cassettes_are_marked_hand_written_and_cover_both_reply_shapes():
    shapes = []
    for path in CASSETTES.values():
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["format"] == 1 and data["recorded_at"] == "hand-written"
        note = data["recorded_with"]["note"]
        assert "Hand-written test data" in note and "Not a recording" in note
        for interaction in data["interactions"]:
            request, response = interaction["request"], interaction["response"]
            assert request["method"] == "POST" and request["path"] == "/v1/messages"
            assert [tool["name"] for tool in request["body"]["tools"]] == ["lookup_order", "check_stock"]
            assert "tool_choice" not in request["body"]
            assert response["status"] == 200 and response["body"]["id"].startswith("msg_handwritten_lab02_")
            shapes.append([block["type"] for block in response["body"]["content"]])
    assert len(shapes) == 4
    assert ["tool_use"] in shapes and ["thinking", "tool_use"] in shapes  # Claude may or may not think first
    assert shapes[-1] == ["thinking", "text"]  # so reading content[0].text fails offline, as it can on a live run


def test_the_labs_own_fixture_folder_holds_its_recordings_and_never_hand_written_data():
    """labs/02-first-tool/fixtures/ holds the recordings `make verify-live` made, and never hand-written data."""
    assert (LAB / "fixtures" / ".gitkeep").exists()
    recordings = sorted((LAB / "fixtures").glob("*.json"))
    assert [path.name for path in recordings] == ["lab02-answer.json", "lab02-first.json"]
    for path in recordings:
        stamp = str(json.loads(path.read_text(encoding="utf-8")).get("recorded_at"))
        assert stamp != "hand-written" and stamp[:4].isdigit(), path


# The sheet and the quick reference

def test_the_sheet_has_the_thirteen_parts_in_order_and_predict_comes_first():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert tuple(re.findall(r"^## (.+)$", sheet, re.M)) == SHEET_PARTS
    assert sheet[:sheet.index("## Predict")].strip() == "# Lab 02: Give Claude a tool"
    predict = sheet[sheet.index("## Predict"):sheet.index("## The question this lab settles")]
    assert all(option in predict for option in ("**(a)**", "**(b)**", "**(c)**"))
    assert "Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do." in predict
    assert "invented" in predict  # the shop is made up, said once near the top
    assert REPLAY_SENTENCE in sheet
    # Where replay's replies come from, and when they were recorded: the date is the recordings' own.
    recorded_on = {json.loads(path.read_text(encoding="utf-8"))["recorded_at"][:10] for path in (LAB / "fixtures").glob("*.json")}
    assert len(recorded_on) == 1
    needs = sheet[sheet.index("## You will need"):sheet.index("## From the last lab")]
    assert f"the two recordings in `labs/02-first-tool/fixtures/`, made on {recorded_on.pop()}" in needs
    for stale in ("holds only `.gitkeep`", "cannot run yet", "once this lab's recordings exist", "do not exist yet",
                  "until the first live run"):
        assert stale not in sheet, f"the sheet still says {stale!r}"


def test_the_sheet_hides_every_expected_output_and_says_nothing_of_the_answer_before_the_reveal():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert sheet.count("<details>") == sheet.count("</details>") == sheet.count("<summary>")
    outside = re.sub(r"<details>.*?</details>", "", sheet, flags=re.S)
    assert "CHECKPOINT PASSED  [" in sheet and "CHECKPOINT PASSED  [" not in outside  # every expected output is collapsed
    assert "What happened: b" not in outside and "stop_reason=tool_use" not in outside
    before_reveal = outside[:outside.index("check.py --only 2")]
    for giveaway in ("tool_use", "Claude asks", "only asks", "Claude names", "does not run", "never runs", "CALLS"):
        assert giveaway not in before_reveal, giveaway


def test_every_hint_2_is_the_solutions_code():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    hints = re.findall(r"<summary>Hint 2</summary>.*?```python\n(.*?)```", sheet, re.S)
    assert len(hints) == 4 and len(re.findall(r"<summary>Hint 1</summary>", sheet)) == 4
    for code in hints:
        assert code in solution, code


def test_the_sheet_reproduces_the_shared_failure_rows():
    spec = (REPO / "LAB_SPEC.md").read_text(encoding="utf-8")
    shared = spec[spec.index("### 2.6 Shared failure rows"):spec.index("### 2.7")]
    rows = [line for line in shared.splitlines() if line.startswith("| ") and not line.startswith(("| Symptom", "| ---"))]
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    section = sheet[sheet.index("### Setup, keys, and network"):sheet.index("## What you can do now")]
    assert len(rows) == 21
    for row in rows:
        assert row in section, row


def test_pages_that_mention_bedrock_say_it_was_not_run():
    for name in ("README.md", "quickref.md"):
        text = (LAB / name).read_text(encoding="utf-8")
        if "Bedrock" in text:
            assert "written from the documentation" in text and "not been run against a live account" in text, name


def test_the_quickref_has_its_six_parts_in_order():
    quickref = (LAB / "quickref.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", quickref, re.M) == [
        "The answer", "Customer questions", "Who sends what to whom", "Status and availability", "Do not say", "The request shape",
    ]
    assert len(quickref.splitlines()) <= 60
    assert quickref.count('**"') == 3  # three customer questions
    for platform in ("Claude API", "Amazon Bedrock", "Google Cloud", "Microsoft Foundry"):
        assert f"| {platform} |" in quickref
    verified = re.findall(r"Verified on (\d{4}-\d{2}-\d{2}) against (\S+)", quickref)  # what scripts/check_quickrefs.py reads
    assert verified and all(url.startswith("https://platform.claude.com/docs/en/") for _, url in verified)
    assert quickref.rstrip().endswith("```")  # the request shape comes last
