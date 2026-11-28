"""Offline tests for lab 05, Build an agent with the Agent SDK.

Every lab script runs in its own process from the repository root, in replay mode, with no
credentials. Replay never starts Claude Code or the MCP server: labkit.agent feeds the messages in
tests/fixtures/labs/lab05.json through the Agent SDK's own initialize handshake and message parser.
That file is written by hand in the Claude Code stream-json shape that the installed SDK's parser
reads. It is test data, not a recording, so each test controls the messages it reads, and no test
here calls the live API or starts a live Claude Code. The lab's own recording, made in the live
run of 2026-11-27, is labs/05-agent-sdk/fixtures/lab05.json; a test reads it only where it says so.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# The lab's scripts import the Agent SDK, the optional `agent` extra. Tests that read only files run without it.
needs_sdk = pytest.mark.skipif(importlib.util.find_spec("claude_agent_sdk") is None,
                               reason="lab 05 needs the Agent SDK: uv sync --extra agent")

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "labs" / "05-agent-sdk"
SHOP_SERVER = REPO / "labs" / "04-mcp-server" / "shop_server.py"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
CASSETTE = HAND_WRITTEN / "lab05.json"
GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
TITLES = ("It can only touch your tools", "Prediction check", "The agent finished and answered")
EVIDENCE = (
    "    Evidence: the agent's turns were tool_use and tool_result blocks, "
    "billed as input and output tokens on claude-opus-5-5"
)
SKIPPED_IN_REPLAY = "    skipped in replay: needs the live Claude Code runtime"
NO_RECORDING = (
    "There is no recording for this agent run yet (lab05.json). "
    "Run without --replay if you have an API key, or ask your facilitator."
)
NO_SDK = "No module named 'claude_agent_sdk'. This lab needs the Agent SDK: run uv sync --extra agent, then run this again."
REPLAY_SENTENCE = (
    "`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. "
    "It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the \"Now break it\" runs in labs 01 and 05."
)
STEP_1_SENTENCE = (
    "`setting_sources=[]` keeps your settings files and CLAUDE.md out. "
    "`strict_mcp_config=True` keeps your other MCP servers out."
)
SYSTEM = (  # LAB_SPEC.md section 3.4
    "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
    "Answer in two or three short sentences. Use the tools to look things up instead of guessing.\n"
    "If you cannot find something, say so and ask for the order id."
)
PROMPT = "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"  # lab 02's QUESTION
SHOP_TOOLS = ["mcp__shop__lookup_order", "mcp__shop__check_stock"]
AGENT_LINES = [  # what run_agent() prints in replay, one line per message, from the hand-written cassette
    "[agent] session started, tools: mcp__shop__lookup_order, mcp__shop__check_stock",
    "[agent] MCP server shop: connected",
    "[agent] tool_use mcp__shop__lookup_order {'order_id': 'PK-1004'}",
    "[agent] tool_result (from the recording)",
    "[agent] tool_use mcp__shop__check_stock {'sku': 'BOOT-HIKE-10'}",
    "[agent] tool_result (from the recording)",
]
DONE_LINES = [  # what main() prints from the ResultMessage
    "[agent] done: success in 3 turns, about $0.02",
    "[agent] usage: input_tokens=3950, output_tokens=214   (lab 01 printed the same meter)",
]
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

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


def run(script: Path, *args: str, **extra_env: str) -> subprocess.CompletedProcess:
    """Run a lab script the way a learner does, in replay, with no key in the environment."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_PROVIDER", "LAB_RESULTS_FILE",
                        "LAB_TRACEBACK")}
    env.update({"LAB_REPLAY": "1", "LAB_FIXTURE_DIR": str(HAND_WRITTEN)}, **extra_env)
    return subprocess.run([sys.executable, str(script), *args, "--replay"], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=180)


def no_traceback(done: subprocess.CompletedProcess) -> None:
    assert "Traceback" not in done.stdout + done.stderr, done.stdout + done.stderr


def recorded_answer() -> str:
    return json.loads(CASSETTE.read_text(encoding="utf-8"))["messages"][-1]["result"]


def function_span(source: str, name: str) -> tuple[int, int]:
    """First and last line (1-based, inclusive) of a top-level function, async or not."""
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node.lineno, node.end_lineno
    raise AssertionError(f"no top-level function named {name}")


def with_functions(target: str, donor: str, *names: str) -> str:
    """`target` with the named functions replaced by the versions in `donor`."""
    for name in names:
        d_first, d_last = function_span(donor, name)
        first, last = function_span(target, name)
        lines = target.splitlines()
        target = "\n".join(lines[:first - 1] + donor.splitlines()[d_first - 1:d_last] + lines[last:]) + "\n"
    return target


def solution_line(name: str) -> str:
    """The solution's one-line assignment of `name` inside build_options()."""
    match = re.search(rf"^    {name} = .+$", (LAB / "solution.py").read_text(encoding="utf-8"), re.M)
    assert match, f"solution.py assigns no {name}"
    return match.group(0)


def replace_once(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    assert source.count(old) == 1, f"{old!r} should appear once in {path.name}"
    path.write_text(source.replace(old, new), encoding="utf-8")


def finish(copy: Path, *todos: int) -> None:
    """Finish TODOs in a lab copy with the solution's code, the way the sheet's Hint 2 does it."""
    starter = copy / "starter.py"
    source = starter.read_text(encoding="utf-8")
    for todo, name in ((1, "mcp_servers"), (2, "allowed_tools")):
        if todo in todos:  # replace the raise line, as the sheet says; the TODO comment stays
            [line] = [line for line in source.splitlines() if f'raise NotImplementedError("TODO {todo}:' in line]
            source = source.replace(line, solution_line(name))
    if 3 in todos:
        source = with_functions(source, (LAB / "solution.py").read_text(encoding="utf-8"), "tool_uses")
    starter.write_text(source, encoding="utf-8")


@pytest.fixture
def lab_copy(tmp_path):
    """A copy of the lab with PREDICTION set to a wrong letter. Tests edit the copy, never the real files.

    The copy sits beside a copy of lab 04's shop_server.py, because SHOP_SERVER is a path relative to the lab.
    """
    copy = tmp_path / "labs" / "05-agent-sdk"
    shutil.copytree(LAB, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "labs" / "04-mcp-server").mkdir()
    shutil.copy(SHOP_SERVER, tmp_path / "labs" / "04-mcp-server" / "shop_server.py")
    replace_once(copy / "starter.py", 'PREDICTION = ""', 'PREDICTION = "b"')
    return copy


def load(path: Path):
    """Import a lab file in this process without running its __main__ block."""
    spec = importlib.util.spec_from_file_location(f"lab05_test_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def outside_details(text: str) -> str:
    return re.sub(r"<details>.*?</details>", "", text, flags=re.S)


def section(text: str, heading: str) -> str:
    """The body of one `## heading` section."""
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert match, f"no section {heading!r}"
    return match.group(1)


# The tests the build brief asks for

@needs_sdk
def test_solution_passes_every_checkpoint_in_replay():
    done = run(LAB / "check.py", "--solution")
    assert done.returncode == 0, done.stdout + done.stderr
    for number, title in enumerate(TITLES, start=1):
        assert f"CHECKPOINT PASSED  [05.{number}] {title}" in done.stdout
    assert "Lab 05: 3 of 3 checkpoints passed." in done.stdout
    lines = done.stdout.splitlines()
    start = lines.index(AGENT_LINES[0])
    assert lines[start:start + len(AGENT_LINES)] == AGENT_LINES  # the agent ran once, for checkpoints 2 and 3
    assert "    num_turns: 3\n    What happened: a.\n" + EVIDENCE + "\nCHECKPOINT PASSED  [05.2]" in done.stdout
    assert SKIPPED_IN_REPLAY in done.stdout  # the live half of checkpoint 3 says why it did not run
    assert done.stdout.count("[agent] session started") == 1
    assert "written by hand" in done.stderr and "recorded on" not in done.stderr
    no_traceback(done)


@needs_sdk
def test_untouched_starter_stops_at_the_prediction_gate():
    done = run(LAB / "check.py")
    assert done.returncode == 2
    assert GATE in done.stdout
    assert "CHECKPOINT" not in done.stdout and "What happened" not in done.stdout
    no_traceback(done)


@needs_sdk
def test_starter_with_every_todo_open_says_not_yet_and_names_todo_1(lab_copy):
    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert re.search(r"NOT YET\s+\[05\.1\] It can only touch your tools\n"
                     r"    TODO 1: .*\(in starter\.py; did you save the file\?\)", done.stdout), done.stdout
    assert "CHECKPOINT SKIPPED [05.2] Prediction check\n    needs checkpoint 1 to pass first" in done.stdout
    assert "CHECKPOINT SKIPPED [05.3] The agent finished and answered\n    needs checkpoint 2 to pass first" in done.stdout
    assert "What happened" not in done.stdout and "Evidence" not in done.stdout  # no reveal before it passes
    assert "[agent]" not in done.stdout  # a skipped checkpoint never starts the agent
    assert "Lab 05: 0 of 3 checkpoints passed." in done.stdout
    no_traceback(done)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    assert "NOT YET: TODO 1: in build_options()" in plain.stderr and "did you save the file?" in plain.stderr
    no_traceback(plain)


@needs_sdk
def test_solution_prints_the_assistants_answer():
    done = run(LAB / "solution.py")
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == AGENT_LINES + DONE_LINES + [recorded_answer()]
    assert "28" in recorded_answer()
    assert "written by hand" in done.stderr
    no_traceback(done)


# The partial states of the sheet's Steps (LAB_SPEC.md section 5.5)

@needs_sdk
def test_step_2_after_todo_1_checkpoint_1_names_todo_2(lab_copy):
    finish(lab_copy, 1)
    only = run(lab_copy / "check.py", "--only", "1")
    assert only.returncode == 1
    assert re.search(r"NOT YET\s+\[05\.1\] It can only touch your tools\n    TODO 2: .*did you save the file\?\)",
                     only.stdout), only.stdout
    no_traceback(only)


@needs_sdk
def test_step_2_after_todos_1_and_2_checkpoint_1_passes(lab_copy):
    finish(lab_copy, 1, 2)
    only = run(lab_copy / "check.py", "--only", "1")
    assert only.returncode == 0, only.stdout + only.stderr
    assert "CHECKPOINT PASSED  [05.1] It can only touch your tools" in only.stdout
    assert "Lab 05: 1 of 1 checkpoints passed." in only.stdout
    assert "[agent]" not in only.stdout  # checkpoint 1 never starts the agent
    no_traceback(only)


@needs_sdk
def test_step_3_the_starter_runs_and_stops_at_todo_3_after_the_answer(lab_copy):
    finish(lab_copy, 1, 2)
    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    assert plain.stdout.splitlines() == AGENT_LINES + DONE_LINES + [recorded_answer()]
    assert "NOT YET: TODO 3: in tool_uses()" in plain.stderr and "(in starter.py; did you save the file?)" in plain.stderr
    no_traceback(plain)


@needs_sdk
def test_the_reveal_arrives_after_todos_1_and_2(lab_copy):
    finish(lab_copy, 1, 2)
    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [05.1]" in full.stdout
    assert "    You predicted b. What happened: a.\n" + EVIDENCE + "\nCHECKPOINT PASSED  [05.2] Prediction check" in full.stdout
    assert re.search(r"NOT YET\s+\[05\.3\] The agent finished and answered\n    TODO 3: ", full.stdout), full.stdout
    assert "Lab 05: 2 of 3 checkpoints passed." in full.stdout
    no_traceback(full)


@needs_sdk
def test_step_4_after_todo_3_every_checkpoint_passes(lab_copy):
    finish(lab_copy, 1, 2, 3)
    full = run(lab_copy / "check.py")
    assert full.returncode == 0, full.stdout + full.stderr
    assert "Lab 05: 3 of 3 checkpoints passed." in full.stdout
    assert "    You predicted b. What happened: a.\n" + EVIDENCE in full.stdout
    no_traceback(full)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 0, plain.stderr
    assert plain.stdout.splitlines() == AGENT_LINES + DONE_LINES + [recorded_answer()]
    no_traceback(plain)


# --only, a custom question in replay, and a missing recording

@needs_sdk
@pytest.mark.parametrize("number", [2, 3])  # 1 runs alone in the step tests above
def test_only_runs_one_checkpoint(number):
    done = run(LAB / "check.py", "--solution", "--only", str(number))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"CHECKPOINT PASSED  [05.{number}] {TITLES[number - 1]}" in done.stdout
    assert "Lab 05: 1 of 1 checkpoints passed." in done.stdout
    no_traceback(done)


@needs_sdk
def test_a_custom_question_in_replay_asks_the_recorded_one():
    done = run(LAB / "solution.py", "Do you have the tent in stock?")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[0] == "Replay answers only the recorded question. Run without --replay to ask your own."
    assert lines[-1] == recorded_answer()


@needs_sdk
def test_replay_without_a_recording_runs_checkpoint_1_and_explains_the_rest(tmp_path):
    empty = tmp_path / "no-recordings"
    empty.mkdir()
    done = run(LAB / "check.py", "--solution", LAB_FIXTURE_DIR=str(empty))
    assert done.returncode == 1
    assert "CHECKPOINT PASSED  [05.1]" in done.stdout
    assert "CHECKPOINT FAILED  [05.2] Prediction check\n    " + NO_RECORDING in done.stdout
    assert "CHECKPOINT SKIPPED [05.3]" in done.stdout
    assert "What happened" not in done.stdout
    no_traceback(done)

    plain = run(LAB / "solution.py", LAB_FIXTURE_DIR=str(empty))
    assert plain.returncode == 1
    assert plain.stderr.strip() == NO_RECORDING  # the message, with no traceback around it
    assert plain.stdout == ""


def own_recording() -> dict:
    """The lab's own recording, which `make verify-live` made: labs/05-agent-sdk/fixtures/lab05.json."""
    return json.loads((LAB / "fixtures" / "lab05.json").read_text(encoding="utf-8"))


@needs_sdk
def test_the_labs_own_fixtures_folder_is_what_replay_reads_by_default():
    """Without LAB_FIXTURE_DIR, replay reads labs/05-agent-sdk/fixtures/lab05.json, the lab's own recording."""
    recording = own_recording()
    result = next(message for message in recording["messages"] if message["type"] == "result")
    done = run(LAB / "solution.py", LAB_FIXTURE_DIR="")
    assert done.returncode == 0, done.stderr
    assert f"REPLAY: replies were recorded on {recording['recorded_at'][:10]}" in done.stderr
    assert "written by hand" not in done.stderr  # these replies are a recording, and labkit says so
    assert done.stdout.splitlines()[-1] == result["result"]
    assert done.stdout.count("[agent] tool_result (from the recording)") == 2  # replay never starts the MCP server
    no_traceback(done)


# Mistakes the checks exist to catch, and the sheet's "Now break it"

@needs_sdk
def test_now_break_it_checkpoint_1_names_the_tool_you_removed(lab_copy):
    finish(lab_copy, 1, 2, 3)
    replace_once(lab_copy / "starter.py", '"mcp__shop__lookup_order", "mcp__shop__check_stock"]', '"mcp__shop__lookup_order"]')
    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [05.1] It can only touch your tools\n"
            "    allowed_tools should name exactly mcp__shop__lookup_order and mcp__shop__check_stock. "
            "It holds ['mcp__shop__lookup_order']") in done.stdout  # the exact text the sheet shows
    no_traceback(done)


@needs_sdk
@pytest.mark.parametrize(("old", "new", "reason"), [
    ('"command": sys.executable', '"command": "python"', "the shop server's command should be sys.executable"),
    ('"args": [str(SHOP_SERVER)]', '"args": [SHOP_SERVER]', "args[0] should be a string, str(SHOP_SERVER), not a PosixPath"),
    ('"args": [str(SHOP_SERVER)]', '"args": ["shop_server.py"]', "args[0] should be the path of lab 04's shop_server.py"),
    ('{"shop": {', '{"little-pika-shop": {', "mcp_servers should be a dict that names one server 'shop'"),
    ('"mcp__shop__lookup_order", "mcp__shop__check_stock"]', '"lookup_order", "check_stock"]',
     "allowed_tools should name exactly mcp__shop__lookup_order and mcp__shop__check_stock"),
    ("tools=[],", "tools=None,", "tools should be [], so the agent has no built-in tools"),
    ('setting_sources=[],', 'setting_sources=["user", "project"],', "setting_sources should be []"),
])
def test_checkpoint_1_names_each_setting_that_lets_more_in(lab_copy, old, new, reason):
    if os.name == "nt" and "PosixPath" in reason:
        pytest.skip("the class name is WindowsPath there")
    finish(lab_copy, 1, 2)
    replace_once(lab_copy / "starter.py", old, new)
    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert "CHECKPOINT FAILED  [05.1] It can only touch your tools\n    " + reason in done.stdout, done.stdout
    no_traceback(done)


@pytest.mark.skipif(os.name == "nt", reason="symlinks need extra rights on Windows")
def test_without_the_agent_sdk_check_py_says_what_to_install(tmp_path):
    """Hide the installed claude_agent_sdk from Python, without uninstalling anything, and run the lab.

    python -S skips site-packages; PYTHONPATH then lists every installed package except the Agent SDK,
    so Python's own import system fails to find it, as on a machine without the agent extra.
    """
    import anthropic

    packages = Path(anthropic.__file__).resolve().parent.parent  # the site-packages folder this Python uses
    mirror = tmp_path / "site-packages-without-the-agent-sdk"
    mirror.mkdir()
    for entry in packages.iterdir():
        if not entry.name.startswith("claude_agent_sdk"):
            (mirror / entry.name).symlink_to(entry)
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    env.update({"PYTHONPATH": os.pathsep.join([str(mirror), str(REPO)]), "LAB_REPLAY": "1"})

    checked = subprocess.run([sys.executable, "-S", str(LAB / "check.py"), "--solution", "--replay"], cwd=REPO,
                             env=env, capture_output=True, text=True, timeout=120)
    assert checked.returncode == 1
    assert checked.stderr.strip() == NO_SDK
    no_traceback(checked)

    plain = subprocess.run([sys.executable, "-S", str(LAB / "solution.py"), "--replay"], cwd=REPO,
                           env=env, capture_output=True, text=True, timeout=120)
    assert plain.stderr.strip().splitlines()[-1] == "ModuleNotFoundError: No module named 'claude_agent_sdk'"  # the sheet's row


@needs_sdk
def test_an_error_result_keeps_its_messages_when_claude_code_exits_with_an_error_code(tmp_path, monkeypatch, capsys):
    """After an error result, Claude Code exits non-zero and the SDK raises. run_agent() keeps what arrived first.

    The transport below replays a hand-written error run, then raises ProcessError the way the SDK's
    subprocess transport does when the process exits with code 1. The SDK turns that into ResultError.
    """
    from claude_agent_sdk import ProcessError

    from labkit.agent import ReplayCLITransport

    run_so_far = json.loads(CASSETTE.read_text(encoding="utf-8"))["messages"][:4]  # init, a lookup, its result
    stopped = {"type": "result", "subtype": "error_max_turns", "is_error": True, "duration_ms": 1, "duration_api_ms": 1,
               "num_turns": 8, "session_id": run_so_far[0]["session_id"]}
    cassette = tmp_path / "lab05.json"
    cassette.write_text(json.dumps({"format": 1, "kind": "agent-sdk", "recorded_at": "hand-written",
                                    "messages": run_so_far + [stopped]}), encoding="utf-8")

    class ExitsWithAnErrorCode(ReplayCLITransport):
        async def read_messages(self):
            async for message in super().read_messages():
                yield message
            raise ProcessError("Command failed", exit_code=1)

    solution = load(LAB / "solution.py")
    monkeypatch.setattr(solution, "agent_transport", lambda fixture, prompt, options: ExitsWithAnErrorCode(cassette))
    summary = solution.main([])
    out = capsys.readouterr().out
    assert summary["subtype"] == "error_max_turns" and summary["is_error"] is True
    assert summary["tool_uses"] == ["mcp__shop__lookup_order"]
    assert "[agent] done: error_max_turns in 8 turns, cost not reported, is_error=True" in out
    assert out.splitlines()[-1] == "(no answer: error_max_turns)"

    # Without a result first, the error is not swallowed.
    cassette.write_text(json.dumps({"format": 1, "kind": "agent-sdk", "recorded_at": "hand-written",
                                    "messages": run_so_far}), encoding="utf-8")
    with pytest.raises(ProcessError):
        solution.main([])


@needs_sdk
def test_the_options_become_the_command_line_the_comments_describe():
    """Offline, from the installed SDK: the flags the subprocess transport would start Claude Code with.

    Replay never applies these options (a custom transport skips them), so this is the one offline proof that
    build_options() serializes for a live run. SubprocessCLITransport is the SDK's internal default transport.
    """
    from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

    from labkit import model

    solution = load(LAB / "solution.py")
    options = solution.build_options()
    options.cli_path = "claude"  # so no binary is looked up; nothing is started
    command = SubprocessCLITransport(prompt=PROMPT, options=options)._build_command()

    def value_of(flag: str) -> str:
        return command[command.index(flag) + 1]

    assert value_of("--tools") == ""  # no built-in tools
    assert value_of("--allowedTools") == ",".join(SHOP_TOOLS)
    assert value_of("--permission-mode") == "dontAsk"
    assert "--strict-mcp-config" in command
    assert "--setting-sources=" in command  # an empty list, not left out
    assert value_of("--system-prompt") == SYSTEM
    assert value_of("--model") == model()
    assert value_of("--max-turns") == "8" and value_of("--max-budget-usd") == "0.5"
    servers = json.loads(value_of("--mcp-config"))["mcpServers"]
    assert servers == {"shop": {"type": "stdio", "command": sys.executable, "args": [str(SHOP_SERVER)]}}


# The files themselves

def test_starter_and_solution_differ_only_in_the_todo_functions():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    assert starter.count('raise NotImplementedError("TODO ') == 3 and 'NotImplementedError("TODO' not in solution
    for todo in (1, 2, 3):
        assert starter.count(f"# TODO {todo}:") == 1 and starter.count(f'NotImplementedError("TODO {todo}:') == 1
    assert re.search(r'^PREDICTION = ""  # set to "a", "b" or "c" before you run check\.py$', starter, re.M)

    def body(source: str) -> str:  # everything from the imports down
        return source[source.index("\nimport argparse"):]

    assert body(with_functions(starter, solution, "build_options", "tool_uses")) == body(solution)
    assert [n.name for n in ast.parse(solution).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))] == [
        "build_options", "run_agent", "tool_uses", "summarize", "main"]  # in the order the learner meets them


def test_lab_files_follow_the_series_rules():
    for name in ("starter.py", "solution.py"):
        source = (LAB / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert isinstance(tree.body[1], ast.Assign) and tree.body[1].targets[0].id == "PREDICTION", "PREDICTION comes first"
        assert tree.body[1].value.value == ""
        for banned in ("temperature", "top_p", "top_k", "thinking=", "tool_choice", "content[0]"):
            assert banned not in source, f"{name} holds {banned}"
        imported = {alias.name for node in tree.body if isinstance(node, ast.ImportFrom) and node.module == "labkit"
                    for alias in node.names}
        assert imported <= {"make_client", "make_async_client", "agent_transport", "run_async", "model", "shop"}
        module = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
                  if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("SYSTEM", "PROMPT")}
        assert module == {"SYSTEM": SYSTEM, "PROMPT": PROMPT}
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
    for option in ("**(a)** the Messages API, with the `tool_use` and `tool_result` blocks from lab 02",
                   "**(b)** a separate agent API with its own step types",
                   "**(c)** a model on your machine"):
        assert option in predict
    assert "Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do." in predict
    assert section(sheet, "The question this lab settles").strip().startswith("What is an agent calling while it works?")

    before_the_reveal = outside_details(sheet[sheet.index("## The question this lab settles"):sheet.index("## What you can do now")])
    for giveaway in ("Messages API", "What happened", "Evidence:", "same loop", "same meter", "billed as",
                     "not a different", "not a separate", "the answer is"):
        assert giveaway not in before_the_reveal, f"{giveaway!r} gives the answer away before the reveal"
    for expected_output in ("CHECKPOINT PASSED  [05.", "NOT YET            [05.", "What happened:", "Evidence:",
                            "[agent] tool_use", "[agent] tool_result", "num_turns:"):
        assert expected_output not in outside_details(sheet), f"{expected_output!r} must sit inside a <details> block"

    steps = section(sheet, "Steps")
    assert STEP_1_SENTENCE in steps
    for todo in ("TODO 1 and TODO 2", "TODO 3"):
        step = re.search(rf"^### Step \d: {todo}, .*?(?=^### |\Z)", steps, re.S | re.M)
        assert step, f"no step for {todo}"
        assert "<summary>Hint 1</summary>" in step.group(0) and "<summary>Hint 2</summary>" in step.group(0)
    assert "uv run python labs/05-agent-sdk/check.py --only 1" in steps
    assert "uv run python labs/05-agent-sdk/starter.py" in steps

    needs = section(sheet, "You will need")
    assert REPLAY_SENTENCE in needs
    assert "Read-and-run track" in needs and "uv sync --extra agent" in needs
    # Where replay's messages come from, and when they were recorded: the date is the recording's own.
    assert "this lab's recording, `fixtures/lab05.json`" in needs
    assert f"recorded on {own_recording()['recorded_at'][:10]}" in needs
    assert "It never starts Claude Code or your MCP server" in needs
    for stale in ("Replay is not available for this lab yet", "stays empty until", "until this lab's recording exists",
                  "Once the recording exists", "once this lab's recording exists", "hand-written test data"):
        assert stale not in sheet, f"the sheet still says {stale!r}"
    assert "From lab 04: the finished `shop_server.py`, started by the agent instead of by your client." in sheet

    assert "### Setup, keys, and network" in section(sheet, "If it fails")
    assert NO_RECORDING in section(sheet, "If it fails")  # the exact message, observed in the tests above
    assert NO_SDK in section(sheet, "If it fails")
    assert section(sheet, "Precisely speaking").strip().startswith("> ")
    assert "Managed Agents" in section(sheet, "Precisely speaking")
    assert "has not been run for this sheet" in section(sheet, "Go further")
    lowered = sheet.lower()
    for word in BANNED_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", lowered), f"the sheet uses {word!r}"


def test_the_sheet_shows_the_code_the_tests_finish_the_todos_with():
    """Hint 2 is the code. It must match the solution, which is what the step tests above apply."""
    steps = section((LAB / "README.md").read_text(encoding="utf-8"), "Steps")
    hints = re.findall(r"<summary>Hint 2</summary>\s*(.*?)</details>", steps, re.S)
    code = [block for hint in hints for block in re.findall(r"```python\n(.*?)```", hint, re.S)]
    assert code[:2] == [solution_line("mcp_servers") + "\n", solution_line("allowed_tools") + "\n"]
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    first, last = function_span(solution, "tool_uses")
    assert code[2] == "\n".join(solution.splitlines()[first + 1:last]) + "\n"  # the body, below the docstring


def step_3_expected_output() -> list[str]:
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    step = re.search(r"^### Step 3: .*?(?=^### )", sheet, re.S | re.M).group(0)
    return re.search(r"<summary>Expected output</summary>\s*```\n(.*?)```", step, re.S).group(1).splitlines()


def test_the_sheet_quotes_the_recorded_run():
    """Step 3's expected output holds what the lab's own recording holds: the tools, the usage, and the answer."""
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    step_3 = step_3_expected_output()
    recording = own_recording()
    init = next(m for m in recording["messages"] if m["type"] == "system" and m.get("subtype") == "init")
    result = next(m for m in recording["messages"] if m["type"] == "result")
    usage = result["usage"]
    assert step_3[0] == "[agent] session started, tools: " + ", ".join(init["tools"])
    meter = f"input_tokens={usage['input_tokens']}, output_tokens={usage['output_tokens']}"
    for key in ("cache_creation_input_tokens", "cache_read_input_tokens"):  # the lab prints these only when they are not zero
        if usage.get(key):
            meter += f", {key}={usage[key]}"
    assert f"[agent] usage: {meter}   (lab 01 printed the same meter)" in step_3
    assert f"[agent] done: success in {result['num_turns']} turns, about ${result['total_cost_usd']:.2f}" in step_3
    assert step_3[-2] == result["result"] and "28" in result["result"]
    assert f"recorded on {recording['recorded_at'][:10]}" in sheet
    assert step_3[-1].startswith("NOT YET: TODO 3: in tool_uses(), return the name of every ToolUseBlock, in order")
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    assert re.search(r'NotImplementedError\("(TODO 3: [^"]+)"\)', starter).group(1) in step_3[-1]
    assert re.search(r'NotImplementedError\("(TODO 2: [^"]+)"\)', starter).group(1) in section(sheet, "Steps")


@needs_sdk
def test_the_sheet_shows_the_output_the_lab_prints_from_its_recording():
    """Step 3's expected output is the replay of the lab's own recording, in live form: only the tool_result wording differs."""
    done = run(LAB / "solution.py", LAB_FIXTURE_DIR="")  # no override, so replay reads labs/05-agent-sdk/fixtures/
    assert done.returncode == 0, done.stderr
    live_form = [line.replace("(from the recording)", "(from your MCP server)") for line in done.stdout.splitlines()]
    assert step_3_expected_output()[:-1] == live_form


def test_quickref_has_its_six_parts_and_verified_lines():
    quickref = (LAB / "quickref.md").read_text(encoding="utf-8")
    assert len(quickref.splitlines()) <= 60
    assert re.findall(r"^## (.+)$", quickref, re.M) == list(QUICKREF_PARTS)
    assert section(quickref, "The answer").strip() == (
        "The Agent SDK runs the same Messages API tool loop for you, on your machine.")
    questions = re.findall(r'^\*\*"(.+\?)"\*\*', section(quickref, "Customer questions"), re.M)
    assert questions == ["Is the Agent SDK a different API?", "Where does it run?", "How do we stop it doing too much?"]
    assert section(quickref, "Who sends what to whom").strip() == (
        "`your code -> Claude Code (local) -> Claude API: messages + tools; Claude Code -> your MCP server: tools/call`")
    status = section(quickref, "Status and availability")
    for platform in ("| Claude API |", "| Amazon Bedrock |", "| Google Cloud |", "| Microsoft Foundry |"):
        assert platform in status
    for url in ("https://code.claude.com/docs/en/agent-sdk/quickstart", "https://platform.claude.com/docs/en/managed-agents/overview"):
        assert re.search(rf"^Verified on \d{{4}}-\d{{2}}-\d{{2}} against {re.escape(url)}$", status, re.M), url
    assert "written from the documentation and has not been run against a live account" in status
    assert section(quickref, "The request shape").strip().startswith("```python")
    lowered = quickref.lower()
    for word in BANNED_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", lowered), f"the quickref uses {word!r}"


def test_the_cassette_is_marked_hand_written_and_shaped_like_claude_code_output():
    from labkit import shop
    from labkit.agent import _INIT_KEEP

    data = json.loads(CASSETTE.read_text(encoding="utf-8"))
    assert (data["format"], data["kind"], data["recorded_at"]) == (1, "agent-sdk", "hand-written")
    assert "Hand-written" in data["recorded_with"]["note"] and "Not a recording" in data["recorded_with"]["note"]
    messages = data["messages"]
    assert [m["type"] for m in messages] == ["system", "assistant", "assistant", "user", "assistant", "user", "assistant", "result"]
    assert set(messages[0]) <= set(_INIT_KEEP)  # what labkit's recorder keeps of an init message, and nothing more
    assert "control_request" not in json.dumps(messages) and "control_response" not in json.dumps(messages)

    assistants = [m["message"] for m in messages if m["type"] == "assistant"]
    shapes = [[block["type"] for block in message["content"]] for message in assistants]
    assert shapes == [["thinking"], ["tool_use"], ["tool_use"], ["text"]]  # Claude may or may not think first
    uses = [block for message in assistants for block in message["content"] if block["type"] == "tool_use"]
    assert [(u["name"], u["input"]) for u in uses] == [(SHOP_TOOLS[0], {"order_id": "PK-1004"}),
                                                     (SHOP_TOOLS[1], {"sku": "BOOT-HIKE-10"})]
    results = [block for m in messages if m["type"] == "user" for block in m["message"]["content"]]
    assert [r["tool_use_id"] for r in results] == [u["id"] for u in uses]
    # The tool results are what lab 04's server returns for these inputs, not invented data.
    assert [r["content"][0]["text"] for r in results] == [json.dumps(shop.lookup_order("PK-1004")),
                                                         json.dumps(shop.check_stock("BOOT-HIKE-10"))]

    result = messages[-1]
    assert result["result"] == assistants[-1]["content"][0]["text"] and "28" in result["result"]
    per_call = {message["id"]: message["usage"] for message in assistants}  # one usage per API response
    for key in ("input_tokens", "output_tokens"):
        assert result["usage"][key] == sum(usage[key] for usage in per_call.values())
    assert result["modelUsage"]["claude-opus-5-5"]["inputTokens"] == result["usage"]["input_tokens"]
    assert result["modelUsage"]["claude-opus-5-5"]["outputTokens"] == result["usage"]["output_tokens"]
    assert result["num_turns"] == len(per_call) and result["permission_denials"] == []


def test_the_labs_own_fixture_folder_holds_its_recording_and_never_hand_written_data():
    """labs/05-agent-sdk/fixtures/ holds the recording `make verify-live` made, and never hand-written data."""
    assert (LAB / "fixtures" / ".gitkeep").exists()
    recordings = sorted((LAB / "fixtures").glob("*.json"))
    assert [path.name for path in recordings] == ["lab05.json"]
    for path in recordings:
        data = json.loads(path.read_text(encoding="utf-8"))
        stamp = str(data.get("recorded_at"))
        assert stamp != "hand-written" and stamp[:4].isdigit() and data.get("kind") == "agent-sdk", path
        # What labkit's recorder keeps of the init message, and nothing more: no path, no key source.
        from labkit.agent import _INIT_KEEP

        init = next(m for m in data["messages"] if m["type"] == "system" and m.get("subtype") == "init")
        assert set(init) <= set(_INIT_KEEP), sorted(set(init) - set(_INIT_KEEP))
