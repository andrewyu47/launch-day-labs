"""Offline tests for lab 04, Serve tools over MCP.

Every lab script runs in its own process from the repository root, in replay mode, with no
credentials. The MCP server is never replayed: it runs for real, in memory or as a subprocess.
The Claude API replies come from tests/fixtures/labs/lab04.json, which is written by hand in the
documented Messages API response shape. It is test data, not a recording, so each test controls
the replies it reads, and no test here calls the live API. The lab's own recording, made in the
live run of 2026-11-27, is labs/04-mcp-server/fixtures/lab04.json; a test reads it only where it
says so.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "labs" / "04-mcp-server"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
CASSETTE = HAND_WRITTEN / "lab04.json"
GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
TITLES = (
    "Your server answers without any model",
    "Tools convert to plain definitions",
    "MCP results become tool_result blocks",
    "Prediction check",
    "Same answer as lab 02, different plumbing",
)
EVIDENCE = '    Evidence: 0 occurrences of "mcp" in 3 requests to the Claude API; your program made 2 MCP calls'
REPLAY_SENTENCE = (
    "`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. "
    "It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the \"Now break it\" runs in labs 01 and 05."
)
# Built from parts so this file never holds the characters it forbids elsewhere.
DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash
LOCAL_PATHS = ("/" + "Users" + "/", "/" + "home" + "/")
BANNED_WORDS = ("leverage", "seamless", "unlock", "elevate", "delve", "empower", "cutting-edge",
                "passionate", "journey", "supercharge", "robust")
SHEET_PARTS = ("Predict", "The question this lab settles", "Time", "You will need", "From the last lab", "Steps",
               "Checkpoints", "Now break it", "Say it to a customer", "If it fails", "What you can do now",
               "Precisely speaking", "Go further")
QUICKREF_PARTS = ("The answer", "Customer questions", "Who sends what to whom", "Status and availability",
                  "Do not say", "The request shape")
# Section 3.3: lab 05 starts shop_server.py and names these tools, so they must not drift.
DESCRIPTIONS = {
    "lookup_order": "Look up one Little Pika Gear Co. order by its id, such as PK-1001. "
                    "Call this whenever the customer mentions an order id or asks about an order's status, items, or delivery.",
    "check_stock": "Check how many units of one product SKU are in stock and, when none are, the restock date. "
                   "Call this when the customer asks whether something is available. SKUs appear in order lookups.",
}
PARAMETERS = {"lookup_order": ("order_id", "Order id, such as PK-1001"),
              "check_stock": ("sku", "Product SKU, such as TENT-2P-FERN")}

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


def run(script: Path, *args: str, **extra_env: str) -> subprocess.CompletedProcess:
    """Run a lab script the way a learner does, in replay, with no key in the environment."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_RESULTS_FILE", "LAB_TRACEBACK")}
    env.update({"LAB_REPLAY": "1", "LAB_FIXTURE_DIR": str(HAND_WRITTEN)}, **extra_env)
    return subprocess.run([sys.executable, str(script), *args, "--replay"], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=180)


def no_traceback(done: subprocess.CompletedProcess) -> None:
    assert "Traceback" not in done.stdout + done.stderr, done.stdout + done.stderr


def recorded_answer() -> str:
    final = json.loads(CASSETTE.read_text(encoding="utf-8"))["interactions"][-1]["response"]["body"]
    return "".join(block["text"] for block in final["content"] if block["type"] == "text")


def function_span(source: str, name: str) -> tuple[int, int]:
    """First and last line (1-based, inclusive) of a top-level function, async or not, without its decorators."""
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node.lineno, node.end_lineno
    raise AssertionError(f"no top-level function named {name}")


def with_functions(target: str, donor: str, *names: str) -> str:
    """`target` with the named functions replaced by the versions in `donor`."""
    for name in names:
        d_first, d_last = function_span(donor, name)
        replacement = donor.splitlines()[d_first - 1:d_last]
        first, last = function_span(target, name)
        lines = target.splitlines()
        target = "\n".join(lines[:first - 1] + replacement + lines[last:]) + "\n"
    return target


def finish(copy: Path, *todos: int) -> None:
    """Finish TODOs in a lab copy with the reference code: 1 from shop_server.py, 2 and 3 from solution.py."""
    if 1 in todos:
        server = copy / "my_server.py"
        done = (LAB / "shop_server.py").read_text(encoding="utf-8")
        server.write_text(with_functions(server.read_text(encoding="utf-8"), done, "check_stock"), encoding="utf-8")
    names = [{2: "to_claude_tool", 3: "call_over_mcp"}[todo] for todo in todos if todo in (2, 3)]
    if names:
        starter = copy / "starter.py"
        solution = (LAB / "solution.py").read_text(encoding="utf-8")
        starter.write_text(with_functions(starter.read_text(encoding="utf-8"), solution, *names), encoding="utf-8")


def replace_once(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    assert source.count(old) == 1, f"{old!r} should appear once in {path.name}"
    path.write_text(source.replace(old, new), encoding="utf-8")


@pytest.fixture
def lab_copy(tmp_path):
    """A copy of the lab folder with PREDICTION set to a wrong letter. Tests edit the copy, never the real files."""
    copy = tmp_path / "04-mcp-server"
    shutil.copytree(LAB, copy, ignore=shutil.ignore_patterns("__pycache__"))
    replace_once(copy / "starter.py", 'PREDICTION = ""', 'PREDICTION = "b"')
    return copy


def outside_details(text: str) -> str:
    return re.sub(r"<details>.*?</details>", "", text, flags=re.S)


def section(text: str, heading: str) -> str:
    """The body of one `## heading` section."""
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert match, f"no section {heading!r}"
    return match.group(1)


# The tests the build brief asks for

def test_solution_passes_every_checkpoint_in_replay():
    done = run(LAB / "check.py", "--solution", LAB_REPLAY_STRICT="1")  # strict: the requests equal the cassette's
    assert done.returncode == 0, done.stdout + done.stderr
    for number, title in enumerate(TITLES, start=1):
        assert f"CHECKPOINT PASSED  [04.{number}] {title}" in done.stdout
    assert "Lab 04: 5 of 5 checkpoints passed." in done.stdout
    assert "    What happened: a.\n" + EVIDENCE in done.stdout
    assert "note:" not in done.stdout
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
    assert done.returncode == 1
    assert re.search(r"NOT YET\s+\[04\.1\] Your server answers without any model\n"
                     r"    TODO 1: .*\(in my_server\.py; did you save the file\?\)", done.stdout), done.stdout
    assert re.search(r"NOT YET\s+\[04\.2\] Tools convert to plain definitions\n"
                     r"    TODO 2: .*\(in starter\.py; did you save the file\?\)", done.stdout), done.stdout
    assert re.search(r"NOT YET\s+\[04\.3\] MCP results become tool_result blocks\n"
                     r"    TODO 3: .*\(in starter\.py; did you save the file\?\)", done.stdout), done.stdout
    assert "CHECKPOINT SKIPPED [04.4] Prediction check\n    needs checkpoint 1, 2, 3 to pass first" in done.stdout
    assert "CHECKPOINT SKIPPED [04.5]" in done.stdout
    assert "What happened" not in done.stdout and "Evidence" not in done.stdout  # no reveal before it passes
    assert "Lab 04: 0 of 5 checkpoints passed." in done.stdout
    no_traceback(done)


def test_solution_prints_the_assistants_answer():
    done = run(LAB / "solution.py")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert re.fullmatch(r"\[mcp\] connected to little-pika-shop over stdio \(protocol \S+\)", lines[0]), lines[0]
    assert lines[1:] == [
        "[mcp] tools: lookup_order, check_stock",
        "[api] call 1 -> stop_reason=tool_use",
        "[mcp] call_tool lookup_order {'order_id': 'PK-1004'}",
        "[api] call 2 -> stop_reason=tool_use",
        "[mcp] call_tool check_stock {'sku': 'BOOT-HIKE-10'}",
        "[api] call 3 -> stop_reason=end_turn",
        recorded_answer(),
    ]
    assert "28" in recorded_answer()
    # The server is a real process: its own log lines arrive on stderr.
    assert "[server] lookup_order('PK-1004')" in done.stderr and "[server] check_stock('BOOT-HIKE-10')" in done.stderr
    no_traceback(done)


# The partial states of the sheet's Steps (LAB_SPEC.md section 5.5)

def test_step_2_after_todo_1_checkpoint_1_passes(lab_copy):
    finish(lab_copy, 1)

    only = run(lab_copy / "check.py", "--only", "1")
    assert only.returncode == 0, only.stdout + only.stderr
    assert "CHECKPOINT PASSED  [04.1] Your server answers without any model" in only.stdout
    assert "Lab 04: 1 of 1 checkpoints passed." in only.stdout
    no_traceback(only)

    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [04.1]" in full.stdout
    assert re.search(r"NOT YET\s+\[04\.2\] Tools convert to plain definitions\n    TODO 2: ", full.stdout)
    assert re.search(r"NOT YET\s+\[04\.3\] MCP results become tool_result blocks\n    TODO 3: ", full.stdout)
    assert "CHECKPOINT SKIPPED [04.4]" in full.stdout and "What happened" not in full.stdout
    no_traceback(full)


def test_step_3_after_todo_2_checkpoint_2_passes(lab_copy):
    finish(lab_copy, 1, 2)

    only = run(lab_copy / "check.py", "--only", "2")
    assert only.returncode == 0, only.stdout + only.stderr
    assert "CHECKPOINT PASSED  [04.2] Tools convert to plain definitions" in only.stdout
    no_traceback(only)

    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [04.1]" in full.stdout and "CHECKPOINT PASSED  [04.2]" in full.stdout
    assert re.search(r"NOT YET\s+\[04\.3\] MCP results become tool_result blocks\n    TODO 3: ", full.stdout)
    assert "CHECKPOINT SKIPPED [04.4]" in full.stdout and "What happened" not in full.stdout
    no_traceback(full)

    plain = run(lab_copy / "starter.py")  # not a step the sheet asks for yet, but it must name the open TODO
    assert plain.returncode == 1
    assert "NOT YET: TODO 3:" in plain.stderr and "did you save the file?" in plain.stderr
    no_traceback(plain)


def test_steps_4_to_6_after_todo_3_every_checkpoint_passes(lab_copy):
    finish(lab_copy, 1, 2, 3)

    only = run(lab_copy / "check.py", "--only", "3")
    assert only.returncode == 0, only.stdout + only.stderr
    assert "CHECKPOINT PASSED  [04.3] MCP results become tool_result blocks" in only.stdout
    no_traceback(only)

    plain = run(lab_copy / "starter.py")  # step 5
    assert plain.returncode == 0, plain.stderr
    assert "[mcp] tools: lookup_order, check_stock" in plain.stdout
    assert plain.stdout.splitlines()[-1] == recorded_answer()
    no_traceback(plain)

    full = run(lab_copy / "check.py", LAB_REPLAY_STRICT="1")  # step 6; strict: the requests equal the cassette's
    assert full.returncode == 0, full.stdout + full.stderr
    assert "Lab 04: 5 of 5 checkpoints passed." in full.stdout
    assert "    You predicted b. What happened: a.\n" + EVIDENCE in full.stdout
    no_traceback(full)


def test_step_1_peek_server_needs_no_model_and_shows_the_tools_lab_05_starts():
    """peek_server.py prints what the finished server lists. Lab 05 depends on these names, so they must not drift."""
    done = run(LAB / "peek_server.py")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert re.fullmatch(r"\[mcp\] connected to little-pika-shop in memory \(protocol \S+\)", lines[0]), lines[0]
    assert '[mcp] result (is_error=False): {"sku": "TENT-2P-FERN", "name": "Fernbrook 2-person tent", "in_stock": 4}' in lines
    assert lines[-1] == "[mcp] no model and no API key were involved"
    assert "[server] check_stock('TENT-2P-FERN')" in done.stderr
    no_traceback(done)

    tools = {}
    for number, line in enumerate(lines):
        if line.startswith("[mcp] tool: "):
            description = lines[number + 1].split("description:  ", 1)[1]
            schema = json.loads(lines[number + 2].split("input_schema: ", 1)[1])
            tools[line.removeprefix("[mcp] tool: ")] = (description, schema)
    assert list(tools) == ["lookup_order", "check_stock"]
    for name, (description, schema) in tools.items():
        parameter, parameter_description = PARAMETERS[name]
        assert description == DESCRIPTIONS[name]
        assert schema["type"] == "object" and schema["required"] == [parameter]
        assert list(schema["properties"]) == [parameter]
        assert schema["properties"][parameter]["type"] == "string"
        assert schema["properties"][parameter]["description"] == parameter_description
        assert "mcp" not in json.dumps([description, schema]).lower()  # section 3.3: the prediction counts it


# --only keeps the recorded call order, a custom question is refused in replay, and a missing recording is explained

@pytest.mark.parametrize("number", [4, 5])  # 1 to 3 run alone in the step tests above
def test_only_runs_one_checkpoint(number):
    done = run(LAB / "check.py", "--solution", "--only", str(number))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"CHECKPOINT PASSED  [04.{number}] {TITLES[number - 1]}" in done.stdout
    assert "Lab 04: 1 of 1 checkpoints passed." in done.stdout
    assert "note:" not in done.stdout
    no_traceback(done)


def test_a_custom_question_in_replay_asks_the_recorded_one():
    done = run(LAB / "solution.py", "Do you have the tent in stock?")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[0] == "Replay answers only the recorded question. Run without --replay to ask your own."
    assert lines[-1] == recorded_answer()


def test_replay_without_a_recording_still_runs_the_offline_checkpoints(tmp_path):
    empty = tmp_path / "no-recordings"
    empty.mkdir()
    done = run(LAB / "check.py", "--solution", LAB_FIXTURE_DIR=str(empty))
    assert done.returncode == 1
    for number in (1, 2, 3):
        assert f"CHECKPOINT PASSED  [04.{number}]" in done.stdout
    assert ("CHECKPOINT FAILED  [04.4] Prediction check\n"
            "    There is no recording for this step yet (lab04.json).") in done.stdout
    assert "CHECKPOINT SKIPPED [04.5]" in done.stdout
    assert "What happened" not in done.stdout
    no_traceback(done)


# Mistakes the checks exist to catch, and the sheet's "Now break it"

def test_v1_camelcase_fails_checkpoint_2_with_the_attribute_error(lab_copy):
    finish(lab_copy, 1, 2)
    replace_once(lab_copy / "starter.py", "mcp_tool.input_schema,", "mcp_tool.inputSchema,")
    done = run(lab_copy / "check.py", "--only", "2")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [04.2] Tools convert to plain definitions\n"
            "    AttributeError: 'Tool' object has no attribute 'inputSchema'") in done.stdout
    no_traceback(done)


def test_a_crash_inside_check_stock_is_named_not_hidden(lab_copy):
    finish(lab_copy, 1)
    replace_once(lab_copy / "my_server.py", "return json.dumps(result)\n\n\nif __name__",
                 "return result\n\n\nif __name__")
    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [04.1] Your server answers without any model\n"
            "    check_stock returned a dict. Return a string: json.dumps() of the shop's result") in done.stdout
    no_traceback(done)  # the in-process server's crash log stays out of the checkpoint lines


def test_now_break_it_the_request_offers_whatever_the_server_lists(lab_copy):
    finish(lab_copy, 1, 2, 3)
    replace_once(lab_copy / "my_server.py", "def check_stock(", "def stock_level(")
    done = run(lab_copy / "starter.py")
    assert done.returncode == 0, done.stderr
    assert "[mcp] tools: lookup_order, stock_level" in done.stdout
    # The recorded replies predate the rename, so they still ask for check_stock, as the sheet says.
    assert "[mcp] the server answered with an error: Unknown tool: check_stock" in done.stdout
    no_traceback(done)


# The files themselves

def test_my_server_is_the_finished_server_with_todo_1_open():
    mine = (LAB / "my_server.py").read_text(encoding="utf-8")
    finished = (LAB / "shop_server.py").read_text(encoding="utf-8")
    assert mine.count('raise NotImplementedError("TODO 1:') == 1
    assert 'NotImplementedError("TODO' not in finished

    def body(source: str) -> str:  # everything from the imports down
        return source[source.index("\nimport json"):]

    assert body(with_functions(mine, finished, "check_stock")) == body(finished)
    for source in (mine, finished):
        assert 'mcp = MCPServer("little-pika-shop")' in source
        assert 'if __name__ == "__main__":\n    mcp.run()' in source
        calls = [node.func.id for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
        assert "print" not in calls, "over stdio, stdout is the wire: the server logs instead of printing"


def test_starter_and_solution_differ_only_in_the_todo_functions_and_the_server():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    assert starter.count('raise NotImplementedError("TODO ') == 2 and 'NotImplementedError("TODO' not in solution
    assert re.search(r'^PREDICTION = ""  # set to "a", "b" or "c" before you run check\.py$', starter, re.M)
    assert re.search(r'^SERVER = Path\(__file__\)\.parent / "my_server\.py"', starter, re.M)
    assert re.search(r'^SERVER = Path\(__file__\)\.parent / "shop_server\.py"', solution, re.M)

    def body(source: str) -> str:  # everything from the imports down, with the server line set aside
        return re.sub(r"^SERVER = .*$", "SERVER = ...", source[source.index("\nimport argparse"):], flags=re.M)

    assert body(with_functions(starter, solution, "to_claude_tool", "call_over_mcp")) == body(solution)


def test_lab_files_follow_the_series_rules():
    for name in ("starter.py", "solution.py"):
        source = (LAB / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert isinstance(tree.body[1], ast.Assign) and tree.body[1].targets[0].id == "PREDICTION", "PREDICTION comes first"
        assert tree.body[1].value.value == ""
        for banned in ("temperature", "top_p", "top_k", "thinking=", "tool_choice", "content[0].text",
                       "FastMCP", "inputSchema", "isError", '"strict":'):
            assert banned not in source, f"{name} holds {banned}"
        assert "MAX_TOKENS = 16000" in source
        imported = {alias.name for node in tree.body if isinstance(node, ast.ImportFrom) and node.module == "labkit"
                    for alias in node.names}
        assert imported <= {"make_client", "make_async_client", "agent_transport", "run_async", "model", "shop"}
        system = re.search(r"^SYSTEM = \((.*?)^\)", source, re.S | re.M).group(1)
        assert "mcp" not in system.lower(), "the system prompt never holds the string mcp"
    for path in sorted(LAB.glob("*.py")) + sorted(LAB.glob("*.md")) + [Path(__file__), CASSETTE]:
        text = path.read_text(encoding="utf-8")
        for dash in DASHES:
            assert dash not in text, f"{path.name} holds an em dash or an en dash"
        for marker in LOCAL_PATHS:
            assert marker not in text, f"{path.name} holds a local path"


def test_the_sheet_has_the_thirteen_parts_in_order_and_hides_the_answer():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", sheet, re.M) == list(SHEET_PARTS)
    assert sheet.index("## Predict") == sheet.index("\n") + 2, "Predict comes before anything else on the page"

    predict = section(sheet, "Predict")
    for option in ("**(a)** zero", "**(b)** once per tool", "**(c)** in every request"):
        assert option in predict
    assert "Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do." in predict

    before_the_reveal = outside_details(sheet[sheet.index("## The question this lab settles"):sheet.index("## What you can do now")])
    for giveaway in ("0 occurrences", "zero", "never speaks", "never sees", "only ever sees", "What happened"):
        assert giveaway not in before_the_reveal, f"{giveaway!r} gives the answer away before the reveal"
    for expected_output in ("CHECKPOINT PASSED  [04.", "NOT YET            [04.", "What happened:", "Evidence:", "[api] call"):
        assert expected_output not in outside_details(sheet), f"{expected_output!r} must sit inside a <details> block"

    steps = section(sheet, "Steps")
    for todo in ("TODO 1", "TODO 2", "TODO 3"):
        step = re.search(rf"^### Step \d: {todo}, .*?(?=^### |\Z)", steps, re.S | re.M)
        assert step, f"no step for {todo}"
        assert "<summary>Hint 1</summary>" in step.group(0) and "<summary>Hint 2</summary>" in step.group(0)
    assert "Lab 05 uses the finished server, so you cannot break the next lab." in steps
    assert "The async code is provided. You will not write any" in section(sheet, "Time")

    needs = section(sheet, "You will need")
    assert REPLAY_SENTENCE in needs
    assert "Read-and-run track" in needs
    # Where replay's replies come from, and when they were recorded: the date is the recording's own.
    recorded_on = json.loads((LAB / "fixtures" / "lab04.json").read_text(encoding="utf-8"))["recorded_at"][:10]
    assert "this lab's recording, `fixtures/lab04.json`" in needs and f"recorded on {recorded_on}" in needs
    assert "Your MCP server is never replayed: it runs for real in every mode." in needs
    for stale in ("Replay is not available for this lab yet", "stays empty until", "placeholder until the first live run"):
        assert stale not in sheet, f"the sheet still says {stale!r}"

    assert "### Setup, keys, and network" in section(sheet, "If it fails")
    assert section(sheet, "Precisely speaking").strip().startswith("> ")
    lowered = sheet.lower()
    for word in BANNED_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", lowered), f"the sheet uses {word!r}"


def test_quickref_has_its_six_parts_and_a_verified_line():
    quickref = (LAB / "quickref.md").read_text(encoding="utf-8")
    assert len(quickref.splitlines()) <= 60
    assert re.findall(r"^## (.+)$", quickref, re.M) == list(QUICKREF_PARTS)
    assert len(re.findall(r'^\*\*".+\?"\*\*', section(quickref, "Customer questions"), re.M)) == 3
    assert "Do we need MCP to use tools?" in quickref
    assert re.search(r"^Verified on \d{4}-\d{2}-\d{2} against https://platform\.claude\.com/docs/en/agents-and-tools/mcp-connector$",
                     quickref, re.M)
    assert "Bedrock" in quickref and "written from the documentation and has not been run against a live account" in quickref
    assert section(quickref, "The request shape").strip().startswith("```python")
    lowered = quickref.lower()
    for word in BANNED_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", lowered), f"the quickref uses {word!r}"


def test_the_cassette_is_marked_hand_written_and_covers_both_reply_shapes():
    data = json.loads(CASSETTE.read_text(encoding="utf-8"))
    assert data["recorded_at"] == "hand-written"
    assert "Hand-written" in data["recorded_with"]["note"] and "Not a recording" in data["recorded_with"]["note"]
    interactions = data["interactions"]
    shapes = [[block["type"] for block in i["response"]["body"]["content"]] for i in interactions]
    assert shapes == [["thinking", "tool_use"], ["tool_use"], ["thinking", "text"]]  # Claude may or may not think first
    for interaction in interactions:
        request, response = interaction["request"], interaction["response"]
        assert (request["method"], request["path"]) == ("POST", "/v1/messages")
        assert {tool["name"] for tool in request["body"]["tools"]} == {"lookup_order", "check_stock"}
        assert all("strict" not in tool for tool in request["body"]["tools"])
        assert set(response["headers"]) <= {"content-type", "request-id"}  # section 5.4


def test_the_labs_own_fixture_folder_holds_its_recording_and_never_hand_written_data():
    """labs/04-mcp-server/fixtures/ holds the recording `make verify-live` made, and never hand-written data."""
    assert (LAB / "fixtures" / ".gitkeep").exists()
    recordings = sorted((LAB / "fixtures").glob("*.json"))
    assert [path.name for path in recordings] == ["lab04.json"]
    for path in recordings:
        stamp = str(json.loads(path.read_text(encoding="utf-8")).get("recorded_at"))
        assert stamp != "hand-written" and stamp[:4].isdigit(), path
