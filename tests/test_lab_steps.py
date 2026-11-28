"""Acceptance test for the lab sheets (LAB_SPEC.md section 5.5).

From a clean copy of labs/, in replay, every lab's Steps run as its sheet writes them,
together with the partial states around them: the untouched starter, the starter with
every TODO open, then the starter after each TODO in turn, with the solution's code for
the finished TODOs, and finally the solution. Each run either passes the checkpoints its
step promises or prints NOT YET naming the next TODO, and no run prints a bare traceback.

Every run is a subprocess with no credentials, and replay reads the hand-written cassettes
in tests/fixtures/labs (LAB_FIXTURE_DIR). Their replies were written by hand in the
documented response shape, so the partial states here read replies the tests control.
They are test data, not recordings, and no run here calls the live API. Each lab's own
recordings, made in the live run of 2026-11-27, are in its fixtures/ folder: `make check`
replays every solution from them, and the last test below runs each sheet's finished
commands against them too.
"""

from __future__ import annotations

import ast
import difflib
import importlib.util
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
# A TODO named the way the starters name them: "TODO 1:", "TODO 2a:". Mentions without the
# colon ("TODO 1 is in my_server.py") are prose, not the TODO itself.
TODO_ID = re.compile(r"TODO (\d+[a-z]?):")
# Never reach a lab run: credentials, live and record switches, and anything that changes output.
DROPPED = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_BASE_URL", "LAB_MODEL",
           "LAB_PROVIDER", "LAB_RECORD", "LAB_RESULTS_FILE", "LAB_TRACEBACK", "LAB_REPLAY_STRICT", "LAB_CLEANUP",
           "LAB_LEARNER", "GITHUB_STEP_SUMMARY")

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py: no credentials, HOME is an empty folder


# What each lab promises, taken from its sheet


@dataclass(frozen=True)
class Step:
    """One command from a sheet's Steps, run after the TODOs in `after` are finished."""

    sheet_step: str
    after: tuple[str, ...]
    command: str  # exactly as the sheet writes it
    exit: int
    output: tuple[str, ...] = ()  # each must appear in stdout or stderr
    not_yet: str | None = None  # the TODO a NOT YET line must name


@dataclass(frozen=True)
class Lab:
    number: str
    folder: str
    todos: tuple[str, ...]  # in the order the sheet meets them
    titles: tuple[str, ...]  # checkpoint titles, in order
    steps: tuple[Step, ...]
    # (the file you work in, the finished file it is compared with), both in the lab folder
    pairs: tuple[tuple[str, str], ...] = (("starter.py", "solution.py"),)
    # TODOs that a plain run of starter.py cannot reach, because they live in another file
    # that the run never calls into before the next TODO (lab 04's TODO 1 is in the server).
    unseen_by_starter: tuple[str, ...] = ()
    needs_agent_sdk: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def total(self) -> int:
        return len(self.titles)

    def cmd(self, script: str) -> str:
        return f"uv run python labs/{self.folder}/{script}"


def _lab01() -> Lab:
    lab = "uv run python labs/01-first-call/"
    return Lab("01", "01-first-call", ("1", "2"),
               ("Prediction check", "Requests carry the history", "You paid for the history", "Request hygiene"), (
        Step("1", (), lab + "starter.py", 1, not_yet="1"),
        Step("3", ("1",), lab + "starter.py", 1, ("Without history: ", "content blocks: "), not_yet="2"),
        Step("4", ("1",), lab + "check.py --only 1", 0,
             ("    You predicted a. What happened: b.", "CHECKPOINT PASSED  [01.1] Prediction check",
              "Lab 01: 1 of 1 checkpoints passed.")),
        Step("6", ("1", "2"), lab + "check.py", 0, ("Lab 01: 4 of 4 checkpoints passed.",)),
        Step("7", ("1", "2"), lab + "starter.py", 0, ("Without history: ", "With history:    ", "Input tokens: call 1 = ")),
        Step("7", ("1", "2"), lab + 'solution.py "Which order did I mention?"', 0,
             ("Replay answers only the recorded question. Run without --replay to ask your own.", "With history:    ")),
    ))


def _lab02() -> Lab:
    lab = "uv run python labs/02-first-tool/"
    return Lab("02", "02-first-tool", ("1", "2a", "2b", "2c"),
               ("Errors go back to Claude, not up your stack", "Prediction check", "One message holds every result",
                "The answer uses what your code returned", "Request hygiene"), (
        Step("2", ("1",), lab + "check.py --only 1", 0,
             ("CHECKPOINT PASSED  [02.1] Errors go back to Claude, not up your stack", "Lab 02: 1 of 1 checkpoints passed.")),
        Step("3", ("1", "2a"), lab + "starter.py", 1, ("[api] call 1 -> stop_reason=tool_use", "content blocks: "), not_yet="2b"),
        Step("3", ("1", "2a"), lab + "check.py --only 2", 0,
             ("CHECKPOINT PASSED  [02.2] Prediction check", "    You predicted a. What happened: b.")),
        Step("4", ("1", "2a", "2b"), lab + "check.py --only 3", 0, ("CHECKPOINT PASSED  [02.3] One message holds every result",)),
        Step("5", ("1", "2a", "2b", "2c"), lab + "starter.py", 0,
             ("[api] call 1 -> stop_reason=tool_use", "[your code] lookup_order('PK-1004')", "API calls: ")),
        Step("6", ("1", "2a", "2b", "2c"), lab + "check.py", 0, ("Lab 02: 5 of 5 checkpoints passed.",)),
    ))


def _lab03() -> Lab:
    lab = "uv run python labs/03-memory/"
    return Lab("03", "03-memory", ("1", "2"),
               ("One folder per customer", "Your handler refuses paths outside /memories", "Prediction check",
                "It used the memory to answer"), (
        Step("1", (), lab + "starter.py --reset", 0,
             ("There is no memory folder yet (labs/03-memory/memories), so there is nothing to delete.",)),
        Step("2", ("1",), lab + "check.py --only 1", 0, ("CHECKPOINT PASSED  [03.1] One folder per customer",)),
        Step("3", ("1", "2"), lab + "check.py --only 2", 0,
             ("CHECKPOINT PASSED  [03.2] Your handler refuses paths outside /memories",)),
        Step("4", ("1", "2"), lab + "starter.py session1", 0,
             ("--- session 1 (C-200) ---", "[memory] view /memories", "Memory files: labs/03-memory/memories/C-200/memories/")),
        Step("5", ("1", "2"), lab + "starter.py session2", 0,
             ("--- session 2 (C-200), new message list ---", "    your code sent back:")),
        Step("6", ("1", "2"), lab + "check.py", 0, ("Lab 03: 4 of 4 checkpoints passed.",)),
    ))


def _lab04() -> Lab:
    lab = "uv run python labs/04-mcp-server/"
    return Lab("04", "04-mcp-server", ("1", "2", "3"),
               ("Your server answers without any model", "Tools convert to plain definitions",
                "MCP results become tool_result blocks", "Prediction check", "Same answer as lab 02, different plumbing"), (
        Step("1", (), lab + "peek_server.py", 0,
             ("[mcp] tool: check_stock", "[mcp] no model and no API key were involved")),
        Step("2", ("1",), lab + "check.py --only 1", 0, ("CHECKPOINT PASSED  [04.1] Your server answers without any model",)),
        Step("3", ("1", "2"), lab + "check.py --only 2", 0, ("CHECKPOINT PASSED  [04.2] Tools convert to plain definitions",)),
        Step("4", ("1", "2", "3"), lab + "check.py --only 3", 0,
             ("CHECKPOINT PASSED  [04.3] MCP results become tool_result blocks",)),
        Step("5", ("1", "2", "3"), lab + "starter.py", 0,
             ("[mcp] tools: lookup_order, check_stock", "[mcp] call_tool lookup_order {'order_id': 'PK-1004'}",
              "[api] call 1 -> stop_reason=tool_use")),
        Step("6", ("1", "2", "3"), lab + "check.py", 0, ("Lab 04: 5 of 5 checkpoints passed.",)),
    ), pairs=(("starter.py", "solution.py"), ("my_server.py", "shop_server.py")), unseen_by_starter=("1",))


def _lab05() -> Lab:
    lab = "uv run python labs/05-agent-sdk/"
    return Lab("05", "05-agent-sdk", ("1", "2", "3"),
               ("It can only touch your tools", "Prediction check", "The agent finished and answered"), (
        # The sheet's step 2 covers TODO 1 and TODO 2, and shows what checkpoint 1 says while TODO 2 is open.
        Step("2", ("1",), lab + "check.py --only 1", 1, not_yet="2"),
        Step("2", ("1", "2"), lab + "check.py --only 1", 0,
             ("CHECKPOINT PASSED  [05.1] It can only touch your tools", "Lab 05: 1 of 1 checkpoints passed.")),
        Step("3", ("1", "2"), lab + "starter.py", 1,
             ("[agent] tool_use mcp__shop__lookup_order", "[agent] done: success", "[agent] usage: "), not_yet="3"),
        Step("4", ("1", "2", "3"), lab + "check.py", 0, ("Lab 05: 3 of 3 checkpoints passed.",)),
    ), needs_agent_sdk=True)


def _lab06() -> Lab:
    lab = "uv run python labs/06-skills/"
    return Lab("06", "06-skills", ("1", "2"),
               ("The folder is a valid skill", "Prediction check", "The script decided, not the prompt",
                "The answer matches the shop's rules", "Closed when not needed", "Request hygiene"), (
        Step("2", ("1",), lab + "check.py --only 1", 0,
             ("CHECKPOINT PASSED  [06.1] The folder is a valid skill", "Lab 06: 1 of 1 checkpoints passed.")),
        Step("3", ("1", "2"), lab + "starter.py", 0,
             ("[skills] uploaded little-pika-returns as ", "[container] ", "--- off-topic question ---")),
        Step("4", ("1", "2"), lab + "check.py", 0, ("Lab 06: 6 of 6 checkpoints passed.",)),
        Step("5", ("1", "2"), lab + "starter.py --delete", 0, ("[skills] nothing to delete in replay",)),
    ), extra={"1": "skill_description"})


LABS = (_lab01(), _lab02(), _lab03(), _lab04(), _lab05(), _lab06())
NEEDS_SDK = pytest.mark.skipif(importlib.util.find_spec("claude_agent_sdk") is None,
                               reason="lab 05 needs the Agent SDK, the optional `agent` extra")


def lab_params():
    return [pytest.param(lab, id=lab.folder, marks=[NEEDS_SDK] if lab.needs_agent_sdk else []) for lab in LABS]


# Running a command the way a learner types it


def copy_of_labs(tmp_path: Path) -> Path:
    """A clean copy of labs/ (no memory folder, no saved skill id, no pending recordings). Returns its root."""
    root = tmp_path / "repo"
    shutil.copytree(REPO / "labs", root / "labs",
                    ignore=shutil.ignore_patterns("__pycache__", "memories", ".skill_id", "*.json.new"))
    return root


def run(root: Path, command: str, hand_written: bool = True) -> subprocess.CompletedProcess:
    """Run one sheet command from the copy's root, in replay, with no key: `uv run python X` becomes this Python.

    hand_written=False leaves LAB_FIXTURE_DIR out, so replay reads the recordings in the copy's own fixtures/ folders.
    """
    assert command.startswith("uv run python "), command
    argv = shlex.split(command[len("uv run python "):])
    env = {k: v for k, v in os.environ.items() if k not in DROPPED and k != "LAB_FIXTURE_DIR"}
    env.update({"LAB_REPLAY": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    if hand_written:
        env["LAB_FIXTURE_DIR"] = str(HAND_WRITTEN)
    return subprocess.run([sys.executable, *argv, "--replay"], cwd=root, env=env,
                          capture_output=True, text=True, timeout=240)


def shown(command: str, done: subprocess.CompletedProcess) -> str:
    return f"\n$ {command} --replay  (exit {done.returncode})\n--- stdout\n{done.stdout}\n--- stderr\n{done.stderr}"


def not_yet_todos(output: str) -> list[str]:
    """The TODO named by each NOT YET line, in order. Lab scripts print `NOT YET: TODO 2: ...`;
    check.py prints `NOT YET  [NN.k] title` with the TODO on the next, indented line."""
    lines, named = output.splitlines(), []
    for index, line in enumerate(lines):
        if line.startswith("NOT YET: "):
            found = re.match(r"NOT YET: TODO (\w+):", line)
        elif line.startswith("NOT YET ") and index + 1 < len(lines):
            found = re.match(r"\s+TODO (\w+):", lines[index + 1])
        else:
            continue
        assert "did you save the file?" in (line + (lines[index + 1] if index + 1 < len(lines) else "")), line
        named.append(found.group(1) if found else "?")
    return named


def assert_clean(command: str, done: subprocess.CompletedProcess) -> None:
    """No bare traceback, and every replayed reply is labeled as written by hand, never as recorded."""
    both = done.stdout + done.stderr
    assert "Traceback" not in both, shown(command, done)
    assert "recorded on" not in done.stderr, shown(command, done)


# Finishing TODOs with the solution's code


def finished_source(work: str, finished: str, todos: set[str]) -> str:
    """`work` with the solution's code in every hunk that names a finished TODO.

    The two files differ only where a TODO is (plus their docstrings and the lines that
    say which file is which), so each differing hunk that names "TODO n:" is that TODO.
    """
    a, b = work.splitlines(keepends=True), finished.splitlines(keepends=True)
    out: list[str] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        named = set(TODO_ID.findall("".join(a[i1:i2])))
        out += b[j1:j2] if tag != "equal" and named and named <= todos else a[i1:i2]
    return "".join(out)


def todo_hunks(work: str, finished: str) -> list[set[str]]:
    a, b = work.splitlines(keepends=True), finished.splitlines(keepends=True)
    return [set(TODO_ID.findall("".join(a[i1:i2])))
            for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if tag != "equal"]


def solution_description() -> str:
    """Lab 06's TODO 1, finished: the DESCRIPTION the solution writes into the SKILL.md it uploads."""
    tree = ast.parse((REPO / "labs" / "06-skills" / "solution.py").read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "DESCRIPTION")
    return ast.literal_eval(node.value)


def finish(root: Path, lab: Lab, todos: tuple[str, ...]) -> None:
    """Make the copy's work files hold the solution's code for `todos` and the starter's code elsewhere."""
    folder = root / "labs" / lab.folder
    for work, done in lab.pairs:
        original = (REPO / "labs" / lab.folder / work).read_text(encoding="utf-8")
        current = (folder / work).read_text(encoding="utf-8")
        prediction = re.search(r'^PREDICTION = "[abc]?"', current, re.M)
        updated = finished_source(original, (folder / done).read_text(encoding="utf-8"), set(todos))
        if prediction:  # keep the prediction the learner set
            updated = re.sub(r'^PREDICTION = ""', prediction.group(0), updated, count=1, flags=re.M)
        (folder / work).write_text(updated, encoding="utf-8")
    if lab.extra.get("1") == "skill_description":
        skill_md = folder / "little-pika-returns" / "SKILL.md"
        original = (REPO / "labs" / lab.folder / "little-pika-returns" / "SKILL.md").read_text(encoding="utf-8")
        if "1" in todos:
            line = next(line for line in original.splitlines() if line.startswith("description:"))
            original = original.replace(line, f'description: "{solution_description()}"', 1)
        skill_md.write_text(original, encoding="utf-8")


def set_prediction(root: Path, lab: Lab, letter: str = "a") -> None:
    starter = root / "labs" / lab.folder / "starter.py"
    source = starter.read_text(encoding="utf-8")
    assert source.count('PREDICTION = ""') == 1, starter
    starter.write_text(source.replace('PREDICTION = ""', f'PREDICTION = "{letter}"', 1), encoding="utf-8")


def steps_section(lab_folder: str) -> str:
    sheet = (REPO / "labs" / lab_folder / "README.md").read_text(encoding="utf-8")
    return sheet[sheet.index("## Steps\n"):sheet.index("\n## Checkpoint")]


def fenced_commands(text: str) -> list[str]:
    """Every `uv run python ...` line inside a fenced code block."""
    commands, inside = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside = not inside
        elif inside and line.strip().startswith("uv run python "):
            commands.append(line.strip())
    return commands


# The plans match the sheets


@pytest.mark.parametrize("lab", lab_params())
def test_every_step_command_is_the_sheets_own_and_every_sheet_command_is_performed(lab):
    section = steps_section(lab.folder)
    in_sheet = fenced_commands(section)
    for step in lab.steps:
        assert step.command in in_sheet, f"step {step.sheet_step}: {step.command!r} is not a command in the sheet's Steps"
    assert set(in_sheet) <= {step.command for step in lab.steps}, set(in_sheet) - {step.command for step in lab.steps}
    for step in lab.steps:
        assert set(step.after) <= set(lab.todos)
        assert list(step.after) == list(lab.todos[:len(step.after)]), "steps finish the TODOs in the sheet's order"


@pytest.mark.parametrize("lab", lab_params())
def test_each_todo_is_one_hunk_between_the_starter_and_the_solution(lab):
    """The partial states are only meaningful if each TODO maps to exactly one difference."""
    seen: list[str] = []
    for work, done in lab.pairs:
        folder = REPO / "labs" / lab.folder
        for named in todo_hunks((folder / work).read_text(encoding="utf-8"), (folder / done).read_text(encoding="utf-8")):
            assert len(named) <= 1, f"{work}: one hunk holds TODOs {sorted(named)}"
            seen += sorted(named)
    expected = [todo for todo in lab.todos if lab.extra.get(todo) is None]
    assert sorted(seen) == sorted(expected), (seen, lab.todos)


# The acceptance test itself


def _check_full_run(lab: Lab, k: int, command: str, done: subprocess.CompletedProcess) -> None:
    """A whole check.py run on the starter with lab.todos[:k] finished."""
    text = done.stdout + done.stderr
    if k == len(lab.todos):
        assert done.returncode == 0, shown(command, done)
        for number, title in enumerate(lab.titles, start=1):
            assert f"CHECKPOINT PASSED  [{lab.number}.{number}] {title}" in done.stdout, shown(command, done)
        assert f"Lab {lab.number}: {lab.total} of {lab.total} checkpoints passed." in done.stdout
        return
    assert done.returncode == 1, shown(command, done)
    named = not_yet_todos(text)
    assert named and named[0] == lab.todos[k], f"expected NOT YET naming TODO {lab.todos[k]} first, got {named}" + shown(command, done)
    assert "CHECKPOINT FAILED" not in done.stdout, "an open TODO must read as NOT YET, never as a failure" + shown(command, done)
    if "What happened" in done.stdout:  # the reveal prints only once the prediction checkpoint passed
        assert re.search(rf"CHECKPOINT PASSED  \[{lab.number}\.\d\] Prediction check", done.stdout), shown(command, done)


def _starter_run(lab: Lab, k: int, command: str, done: subprocess.CompletedProcess) -> None:
    """A plain run of starter.py with lab.todos[:k] finished."""
    reachable = [todo for todo in lab.todos[k:] if todo not in lab.unseen_by_starter]
    if not reachable:
        assert done.returncode == 0, shown(command, done)
        assert not not_yet_todos(done.stdout + done.stderr), shown(command, done)
        assert done.stdout.strip(), "the finished starter prints the assistant's answer" + shown(command, done)
        return
    assert done.returncode == 1, shown(command, done)
    assert not_yet_todos(done.stderr) == [reachable[0]], shown(command, done)


def _step_run(step: Step, done: subprocess.CompletedProcess) -> None:
    assert done.returncode == step.exit, f"sheet step {step.sheet_step}" + shown(step.command, done)
    for expected in step.output:
        assert expected in done.stdout + done.stderr, f"sheet step {step.sheet_step}: missing {expected!r}" + shown(step.command, done)
    named = not_yet_todos(done.stdout + done.stderr)
    if step.not_yet:
        assert named and named[0] == step.not_yet, f"sheet step {step.sheet_step}: NOT YET names {named}" + shown(step.command, done)
    else:
        assert not named, f"sheet step {step.sheet_step}: unexpected NOT YET {named}" + shown(step.command, done)


@pytest.mark.parametrize("lab", lab_params())
def test_the_sheets_steps_and_every_partial_state_in_replay(lab, tmp_path):
    root = copy_of_labs(tmp_path)
    check, starter = lab.cmd("check.py"), lab.cmd("starter.py")

    # The untouched starter: check.py waits for the prediction; starter.py names the first TODO it reaches.
    gate = run(root, check)
    assert gate.returncode == 2 and GATE in gate.stdout, shown(check, gate)
    assert "CHECKPOINT" not in gate.stdout and "What happened" not in gate.stdout
    assert_clean(check, gate)
    untouched = run(root, starter)
    _starter_run(lab, 0, starter, untouched)
    assert_clean(starter, untouched)

    # With PREDICTION set: every TODO open, then each TODO in turn. In each state, the sheet's own
    # commands for that state run first, in the sheet's order, then a whole check.py and a plain
    # starter.py run, unless a step just ran the same command.
    set_prediction(root, lab)
    for k in range(len(lab.todos) + 1):
        finished = lab.todos[:k]
        finish(root, lab, finished)
        ran: set[str] = set()
        for step in (s for s in lab.steps if s.after == finished):
            done = run(root, step.command)
            _step_run(step, done)
            assert_clean(step.command, done)
            ran.add(step.command)
        if check not in ran:
            done = run(root, check)
            _check_full_run(lab, k, check, done)
            assert_clean(check, done)
        if starter not in ran and k > 0:  # k == 0 is the untouched run above
            done = run(root, starter)
            _starter_run(lab, k, starter, done)
            assert_clean(starter, done)


@pytest.mark.parametrize("lab", lab_params())
def test_the_solution_passes_every_checkpoint_and_prints_an_answer(lab, tmp_path):
    root = copy_of_labs(tmp_path)
    checked = run(root, lab.cmd("check.py --solution"))
    assert checked.returncode == 0, shown("check.py --solution", checked)
    for number, title in enumerate(lab.titles, start=1):
        assert f"CHECKPOINT PASSED  [{lab.number}.{number}] {title}" in checked.stdout, shown("check.py --solution", checked)
    assert f"Lab {lab.number}: {lab.total} of {lab.total} checkpoints passed." in checked.stdout
    assert "written by hand" in checked.stderr, "replay says the replies were written by hand"
    assert_clean("check.py --solution", checked)

    answered = run(root, lab.cmd("solution.py"))
    assert answered.returncode == 0, shown("solution.py", answered)
    assert answered.stdout.strip() and not not_yet_todos(answered.stdout + answered.stderr), shown("solution.py", answered)
    assert_clean("solution.py", answered)


def test_lab_00_steps_and_checkpoint_in_replay(tmp_path):
    """Lab 00 has no TODOs: its doctor step and its checkpoint pass on this machine, with no key."""
    root = copy_of_labs(tmp_path)
    sheet = (REPO / "labs" / "00-setup" / "README.md").read_text(encoding="utf-8")
    doctor, checkpoint = "uv run python -m labkit.doctor", "uv run python labs/00-setup/check.py"
    assert doctor in fenced_commands(steps_section("00-setup")) and checkpoint in fenced_commands(sheet)

    ran = run(root, doctor)
    assert ran.returncode == 0, shown(doctor, ran)
    assert re.search(r"^labkit doctor \d{4}-\d{2}-\d{2}: \d+ ok, \d+ warn, 0 failed \| ", ran.stdout, re.M), shown(doctor, ran)
    # LAB_FIXTURE_DIR points replay at the hand-written cassettes, and the doctor says so instead of "recording".
    assert re.search(r"^ok\s+replay lab 01: the solution passes from hand-written test replies", ran.stdout, re.M), shown(doctor, ran)
    assert_clean(doctor, ran)

    checked = run(root, checkpoint)
    assert checked.returncode == 0, shown(checkpoint, checked)
    assert "CHECKPOINT PASSED  [00.1] The doctor reports no FAIL line" in checked.stdout
    assert_clean(checkpoint, checked)


# The same finished commands, answered from each lab's own recordings


@pytest.mark.parametrize("lab", lab_params())
def test_the_finished_starter_passes_from_the_labs_own_recording(lab, tmp_path):
    """What a learner with no key gets from --replay: with every TODO finished, check.py and starter.py
    answer from the recordings in the lab's own fixtures/ folder, and labkit says when they were recorded."""
    root = copy_of_labs(tmp_path)
    set_prediction(root, lab)
    finish(root, lab, lab.todos)
    check, starter = lab.cmd("check.py"), lab.cmd("starter.py")

    checked = run(root, check, hand_written=False)
    assert checked.returncode == 0, shown(check, checked)
    for number, title in enumerate(lab.titles, start=1):
        assert f"CHECKPOINT PASSED  [{lab.number}.{number}] {title}" in checked.stdout, shown(check, checked)
    assert f"Lab {lab.number}: {lab.total} of {lab.total} checkpoints passed." in checked.stdout
    assert re.search(r"^    You predicted a\. What happened: [abc]\.$", checked.stdout, re.M), shown(check, checked)
    assert re.search(r"^REPLAY: replies were recorded on \d{4}-\d{2}-\d{2}; ", checked.stderr, re.M), shown(check, checked)
    assert "written by hand" not in checked.stderr, shown(check, checked)
    assert "Traceback" not in checked.stdout + checked.stderr, shown(check, checked)

    plain = run(root, starter, hand_written=False)
    assert plain.returncode == 0, shown(starter, plain)
    assert plain.stdout.strip() and not not_yet_todos(plain.stdout + plain.stderr), shown(starter, plain)
    assert "recorded on" in plain.stderr and "written by hand" not in plain.stderr, shown(starter, plain)
    assert "Traceback" not in plain.stdout + plain.stderr, shown(starter, plain)
