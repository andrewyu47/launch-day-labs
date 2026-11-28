"""Offline tests for lab 06 (package know-how as a skill).

Every lab script runs in its own process from the repository root, in replay mode, with no
credentials. The replies come from tests/fixtures/labs/lab06-upload.json, lab06-returns.json,
and lab06-offtopic.json, which are written by hand in the documented response shapes. They are
test data, not recordings, so each test controls the replies it reads, and no test here calls
the live API. The lab's own recordings, made in the live run of 2026-11-27, are in
labs/06-skills/fixtures/; a test reads them only where it says so.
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

import pytest

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "labs" / "06-skills"
SKILL = LAB / "little-pika-returns"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
CASSETTES = {step: HAND_WRITTEN / f"lab06-{step}.json" for step in ("upload", "returns", "offtopic")}
SPEC = (REPO / "LAB_SPEC.md").read_text(encoding="utf-8")
GATE = "Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again."
TITLES = (
    "The folder is a valid skill",
    "Prediction check",
    "The script decided, not the prompt",
    "The answer matches the shop's rules",
    "Closed when not needed",
    "Request hygiene",
)
DESCRIPTION = (
    "Decide whether a Little Pika Gear Co. order item can be returned, and draft the reply to the customer. "
    "Use when a customer asks to return, refund, or exchange something they bought."
)
SHIPPED_DESCRIPTION = 'description: ""   # TODO 1: what this skill does and when Claude should use it'
EVIDENCE = (
    "    What happened: c.\n    Evidence: your Messages requests carried the skill id, and your code never sent the "
    "SKILL.md text; Claude opened SKILL.md with: cat /skills/little-pika-returns/SKILL.md"
)
UPLOADED = "[skills] uploaded little-pika-returns as skill_01HandWrittenLab06Test (version skver_01HandWrittenLab06Test)"
# Printed before each question. The seconds come from the recordings' own timestamps, and the minute is an estimate.
WAIT = ("Server-side steps take time. In the run recorded on 2026-11-27 each question came back within about 12 seconds. "
        "Allow a minute or more (an estimate).")
NO_RECORDING = "There is no recording for this step yet (lab06-upload.json)"
DROPPED = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_MODEL", "LAB_RESULTS_FILE", "LAB_TRACEBACK", "LAB_CLEANUP",
           "LAB_LEARNER", "LAB_PROVIDER", "LAB_RECORD", "LAB_REPLAY_STRICT", "LAB_FIXTURE_DIR")

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


def run(script: Path, *args: str, fixtures: Path = HAND_WRITTEN, **extra_env: str) -> subprocess.CompletedProcess:
    """Run a lab script the way a learner does, in replay, with no key in the environment."""
    env = {k: v for k, v in os.environ.items() if k not in DROPPED}
    env.update({"LAB_REPLAY": "1", "LAB_FIXTURE_DIR": str(fixtures)}, **extra_env)
    return subprocess.run([sys.executable, str(script), *args, "--replay"], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=180)


def no_traceback(done: subprocess.CompletedProcess) -> None:
    assert "Traceback" not in done.stdout + done.stderr, done.stdout + done.stderr


def load(name: str):
    """Import a lab file as a module without running its __main__ block."""
    spec = importlib.util.spec_from_file_location(f"lab06_{name}_under_test", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def function_span(source: str, name: str) -> tuple[int, int]:
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return node.lineno, node.end_lineno


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} is not in {path.name} exactly once"
    path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.fixture
def lab_copy(tmp_path):
    """A copy of the lab folder with PREDICTION set. Tests edit the copy, never the real starter."""
    copy = tmp_path / "06-skills"
    shutil.copytree(LAB, copy, ignore=shutil.ignore_patterns("__pycache__", ".skill_id"))
    edit(copy / "starter.py", 'PREDICTION = ""', 'PREDICTION = "a"')
    return copy


def finish_todo_1(copy: Path, line: str = f'description: "{DESCRIPTION}"') -> None:
    """TODO 1 lives in SKILL.md: write the description line."""
    edit(copy / "little-pika-returns" / "SKILL.md", SHIPPED_DESCRIPTION, line)


def finish_todo_2(copy: Path) -> None:
    """TODO 2: ask_with_skill() from solution.py, in place of the starter's."""
    starter = (copy / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")
    s_first, s_last = function_span(solution, "ask_with_skill")
    first, last = function_span(starter, "ask_with_skill")
    lines = starter.splitlines()
    finished = lines[:first - 1] + solution.splitlines()[s_first - 1:s_last] + lines[last:]
    (copy / "starter.py").write_text("\n".join(finished) + "\n", encoding="utf-8")


def script_output(*args: str) -> str:
    done = subprocess.run([sys.executable, "scripts/check_return.py", *args], cwd=SKILL,
                          capture_output=True, text=True, timeout=60)
    return done.stdout


# The tests the build brief asks for

def test_solution_passes_every_checkpoint_in_replay():
    done = run(LAB / "check.py", "--solution")
    assert done.returncode == 0, done.stdout + done.stderr
    for number, title in enumerate(TITLES, start=1):
        assert f"CHECKPOINT PASSED  [06.{number}] {title}\n" in done.stdout  # no wording note either
    assert "Lab 06: 6 of 6 checkpoints passed." in done.stdout
    assert EVIDENCE in done.stdout
    assert "note:" not in done.stdout  # the solution's requests equal the ones in the cassettes
    assert done.stderr.count("written by hand") == 3 and "recorded on" not in done.stderr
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
    assert re.search(
        r"NOT YET\s+\[06\.1\] The folder is a valid skill\n    TODO 1: write the description in "
        r"little-pika-returns/SKILL\.md: .*\(in SKILL\.md; did you save the file\?\)",
        done.stdout,
    ), done.stdout
    for number in range(2, 7):
        assert f"CHECKPOINT SKIPPED [06.{number}]" in done.stdout
    assert "What happened" not in done.stdout and "Evidence" not in done.stdout  # no reveal before it passes
    assert "[skills] uploaded" not in done.stdout  # nothing is uploaded while TODO 1 is open
    assert "Lab 06: 0 of 6 checkpoints passed." in done.stdout
    no_traceback(done)


def test_solution_prints_the_assistants_answer():
    done = run(LAB / "solution.py")
    assert done.returncode == 0, done.stderr
    returns = json.loads(CASSETTES["returns"].read_text(encoding="utf-8"))["interactions"]
    offtopic = json.loads(CASSETTES["offtopic"].read_text(encoding="utf-8"))["interactions"]
    answer = returns[-1]["response"]["body"]["content"][-1]["text"]
    other = offtopic[-1]["response"]["body"]["content"][-1]["text"]
    assert done.stdout.splitlines() == [
        UPLOADED,
        WAIT,
        "[container] cat /skills/little-pika-returns/SKILL.md",
        "[container] cd /skills/little-pika-returns && python3 scripts/check_return.py PK-1001 TENT-2P-FERN",
        "[container] cd /skills/little-pika-returns && python3 scripts/check_return.py PK-1001 STOVE-CAN-MINI",
        answer,
        "--- off-topic question ---",
        WAIT,
        "[container] (no commands)",
        other,
    ]
    assert "tent" in answer and "stove" in answer
    no_traceback(done)


# The partial states of the sheet's Steps (LAB_SPEC.md section 5.5)

def test_step_2_with_every_todo_open_the_starter_names_todo_1_before_any_upload(lab_copy, tmp_path):
    for fixtures in (HAND_WRITTEN, tmp_path / "no-recordings"):  # TODO 1 comes first, recording or not
        done = run(lab_copy / "starter.py", fixtures=fixtures)
        assert done.returncode == 1
        assert "NOT YET: TODO 1: write the description in little-pika-returns/SKILL.md" in done.stderr
        assert "(did you save the file?)" in done.stderr
        assert "[skills] uploaded" not in done.stdout and NO_RECORDING not in done.stderr
        no_traceback(done)


def test_after_todo_1_checkpoint_1_passes_and_todo_2_is_named(lab_copy):
    finish_todo_1(lab_copy)

    only_1 = run(lab_copy / "check.py", "--only", "1")
    assert only_1.returncode == 0, only_1.stdout + only_1.stderr
    assert "CHECKPOINT PASSED  [06.1] The folder is a valid skill\n" in only_1.stdout
    assert "Lab 06: 1 of 1 checkpoints passed." in only_1.stdout

    full = run(lab_copy / "check.py")
    assert full.returncode == 1
    assert "CHECKPOINT PASSED  [06.1] The folder is a valid skill" in full.stdout
    assert re.search(r"NOT YET\s+\[06\.2\] Prediction check\n    TODO 2: in ask_with_skill\(\), ", full.stdout), full.stdout
    for number in range(3, 7):
        assert f"CHECKPOINT SKIPPED [06.{number}]" in full.stdout
    assert "What happened" not in full.stdout
    no_traceback(full)

    plain = run(lab_copy / "starter.py")
    assert plain.returncode == 1
    assert plain.stdout.splitlines() == [UPLOADED, WAIT]
    assert "NOT YET: TODO 2: in ask_with_skill()" in plain.stderr
    no_traceback(plain)


def test_after_todo_2_every_checkpoint_passes_and_the_requests_match_strictly(lab_copy):
    finish_todo_1(lab_copy)
    finish_todo_2(lab_copy)

    full = run(lab_copy / "check.py", LAB_REPLAY_STRICT="1")  # strict: every request equals the cassette's
    assert full.returncode == 0, full.stdout + full.stderr
    assert "Lab 06: 6 of 6 checkpoints passed." in full.stdout
    assert EVIDENCE.replace("    What happened", "    You predicted a. What happened") in full.stdout
    no_traceback(full)

    plain = run(lab_copy / "starter.py", LAB_REPLAY_STRICT="1")
    assert plain.returncode == 0, plain.stderr
    assert "[container] (no commands)" in plain.stdout and "--- off-topic question ---" in plain.stdout


# Mistakes the checks exist to catch

def test_leaving_out_the_code_execution_tool_fails_the_prediction_check(lab_copy):
    finish_todo_1(lab_copy)
    finish_todo_2(lab_copy)
    edit(lab_copy / "starter.py", "            tools=[CODE_EXECUTION],\n", "")

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [06.2] Prediction check\n    your Messages request did not offer the code execution tool, "
            "so Claude had no way to open the skill. Pass tools=[CODE_EXECUTION]") in done.stdout
    assert "CHECKPOINT SKIPPED [06.3]" in done.stdout and "What happened" not in done.stdout
    assert "note: API call 1: your request differs from the recorded one" in done.stdout
    no_traceback(done)


def test_a_request_that_carries_the_skill_text_fails_the_prediction_check(lab_copy):
    finish_todo_1(lab_copy)
    finish_todo_2(lab_copy)
    edit(lab_copy / "starter.py", "            messages=messages,\n        )",
         '            messages=messages,\n            system=(SKILL_DIR / "SKILL.md").read_text(),\n        )')

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert "CHECKPOINT FAILED  [06.2] Prediction check\n    Messages request 1 holds the text of SKILL.md." in done.stdout
    assert "What happened" not in done.stdout
    no_traceback(done)


def test_a_continuation_without_the_container_id_fails_request_hygiene(lab_copy):
    finish_todo_1(lab_copy)
    finish_todo_2(lab_copy)
    edit(lab_copy / "starter.py", 'container = {"id": response.container.id, "skills": skills}', 'container = {"skills": skills}')

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    for number in range(1, 6):
        assert f"CHECKPOINT PASSED  [06.{number}]" in done.stdout
    assert ("CHECKPOINT FAILED  [06.6] Request hygiene\n    Messages request 2 continues a paused turn without the "
            "container id, so it would run in a new container") in done.stdout
    no_traceback(done)


def test_uploading_the_parent_folder_fails_checkpoint_1_with_the_reason(lab_copy):
    edit(lab_copy / "starter.py", 'SKILL_DIR = Path(__file__).parent / "little-pika-returns"', "SKILL_DIR = Path(__file__).parent")

    done = run(lab_copy / "check.py")
    assert done.returncode == 1
    assert ("CHECKPOINT FAILED  [06.1] The folder is a valid skill\n    skill_files() holds no SKILL.md at the top of "
            "the skill folder. Upload the folder that holds SKILL.md, not its parent") in done.stdout
    no_traceback(done)


def test_an_unquoted_description_with_a_colon_fails_checkpoint_1(lab_copy):
    finish_todo_1(lab_copy, "description: Returns: decide whether an item can come back. Use when a customer asks.")

    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert "CHECKPOINT FAILED  [06.1] The folder is a valid skill\n    the value of description holds a colon followed by a space" in done.stdout
    no_traceback(done)


def test_a_description_that_never_says_when_passes_with_a_wording_note(lab_copy):
    finish_todo_1(lab_copy, 'description: "Decides whether a Little Pika Gear Co. order item can be returned."')

    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 0, done.stdout
    assert ("CHECKPOINT PASSED  [06.1] The folder is a valid skill (wording differs: the description does not say "
            "when to use the skill; try a sentence that starts with 'Use when')") in done.stdout


@pytest.mark.parametrize(("name", "reason"), [
    ("Little-Pika-Returns", "it must be 1 to 64 characters of lowercase letters, digits, and hyphens"),
    ("claude-returns", "it cannot contain 'anthropic' or 'claude'"),
])
def test_a_name_that_breaks_the_rules_fails_checkpoint_1(lab_copy, name, reason):
    finish_todo_1(lab_copy)
    edit(lab_copy / "little-pika-returns" / "SKILL.md", "name: little-pika-returns", f"name: {name}")

    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert f"CHECKPOINT FAILED  [06.1] The folder is a valid skill\n    name is {name!r}; {reason}" in done.stdout


def test_a_script_that_misreads_the_window_fails_checkpoint_1(lab_copy):
    finish_todo_1(lab_copy)
    edit(lab_copy / "little-pika-returns" / "scripts" / "check_return.py", "if days > window:", "if days > window + 30:")

    done = run(lab_copy / "check.py", "--only", "1")
    assert done.returncode == 1
    assert "CHECKPOINT FAILED  [06.1] The folder is a valid skill\n    check_return.py says " in done.stdout
    assert "for PK-1003 JKT-RAIN-M-BLU, and the shop's rules say" in done.stdout


# Replay behavior

@pytest.mark.parametrize("number", [2, 5, 6])  # the reveal alone, the off-topic step alone, and hygiene with no earlier calls
def test_only_runs_one_checkpoint_and_still_replays_in_order(number):
    done = run(LAB / "check.py", "--solution", "--only", str(number))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"CHECKPOINT PASSED  [06.{number}] {TITLES[number - 1]}" in done.stdout
    assert "Lab 06: 1 of 1 checkpoints passed." in done.stdout
    assert "note:" not in done.stdout


def test_now_break_it_asks_the_off_topic_question_on_its_own(lab_copy):
    finish_todo_1(lab_copy)
    finish_todo_2(lab_copy)
    done = run(lab_copy / "starter.py", "--question", "Do you sell gift cards?")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[:3] == [UPLOADED, WAIT, "[container] (no commands)"]
    assert len(lines) == 4 and "Replay answers only" not in done.stdout and "--- off-topic" not in done.stdout


def test_a_custom_question_in_replay_asks_the_recorded_one():
    done = run(LAB / "solution.py", "Can I return the headlamp from PK-1005?")
    assert done.returncode == 0, done.stderr
    lines = done.stdout.splitlines()
    assert lines[0] == "Replay answers only the recorded question. Run without --replay to ask your own."
    assert "[container] cat /skills/little-pika-returns/SKILL.md" in lines and "--- off-topic question ---" not in lines


def test_replay_without_a_recording_runs_checkpoint_1_then_explains(tmp_path):
    empty = tmp_path / "no-recordings"
    done = run(LAB / "check.py", "--solution", fixtures=empty)
    assert done.returncode == 1
    assert "CHECKPOINT PASSED  [06.1] The folder is a valid skill" in done.stdout
    assert NO_RECORDING in done.stderr
    assert "Checkpoints 2 to 6 did not run: replay has no recording to answer from." in done.stdout
    assert "CHECKPOINT FAILED" not in done.stdout and "CHECKPOINT SKIPPED" not in done.stdout
    assert done.stdout.rstrip().endswith("Lab 06: 1 of 1 checkpoints passed.")
    no_traceback(done)

    only_1 = run(LAB / "check.py", "--solution", "--only", "1", fixtures=empty)  # checkpoint 1 never needs one
    assert only_1.returncode == 0 and NO_RECORDING not in only_1.stderr

    plain = run(LAB / "solution.py", fixtures=empty)
    assert plain.returncode == 1 and NO_RECORDING in plain.stderr
    no_traceback(plain)


def test_delete_in_replay_needs_no_recording(lab_copy, tmp_path):
    done = run(lab_copy / "starter.py", "--delete", fixtures=tmp_path / "no-recordings")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[skills] nothing to delete in replay: no skill was created."
    no_traceback(done)


def test_cleanup_in_replay_makes_no_extra_call():
    done = run(LAB / "check.py", "--solution", LAB_CLEANUP="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "[skills] nothing to delete in replay: no skill was created." in done.stdout
    assert "[labkit replay]" not in done.stderr


# Amazon Bedrock: refused before anything touches client.skills (in process, sockets blocked, no key)

@pytest.fixture
def bedrock_live(monkeypatch):
    monkeypatch.delenv("LAB_REPLAY", raising=False)
    monkeypatch.setenv("LAB_PROVIDER", "bedrock")
    for name in ("LAB_AWS_REGION", "AWS_REGION", "AWS_DEFAULT_REGION"):
        monkeypatch.delenv(name, raising=False)  # with no region, a missed refusal stops in make_client, never at AWS
    monkeypatch.setattr(sys, "path", list(sys.path))  # check.py's loader adds the lab folder; undo it after


def test_bedrock_is_refused_before_anything_touches_client_skills(bedrock_live):
    import anthropic

    from labkit import captured_requests

    assert "skills" not in dir(anthropic.AnthropicBedrockMantle)  # why the lab must stop first
    for name in ("starter", "solution"):
        module = load(name)
        for call in (lambda: module.main([]), lambda: module.main(["--delete"]),
                     lambda: module.upload_skill(None), lambda: module.delete_skill(None, "skill_01x")):
            with pytest.raises(SystemExit) as stopped:
                call()
            assert stopped.value.code == module.BEDROCK_REFUSAL
    assert "Lab 06 cannot run with LAB_PROVIDER=bedrock" in module.BEDROCK_REFUSAL
    assert captured_requests() == []


def test_check_py_runs_checkpoint_1_then_refuses_on_bedrock(bedrock_live, monkeypatch, capsys):
    from labkit import captured_requests

    monkeypatch.setattr(sys, "argv", [str(LAB / "check.py"), "--solution"])
    assert load("check").main() == 2
    out = capsys.readouterr().out
    assert "CHECKPOINT PASSED  [06.1] The folder is a valid skill" in out
    assert "Lab 06 cannot run with LAB_PROVIDER=bedrock" in out and "[06.2]" not in out
    assert captured_requests() == []


# The files themselves

def test_starter_and_solution_share_every_provided_function():
    starter = (LAB / "starter.py").read_text(encoding="utf-8")
    solution = (LAB / "solution.py").read_text(encoding="utf-8")

    def parts(source: str) -> dict:
        return {node.name if isinstance(node, ast.FunctionDef) else ast.unparse(node.targets[0]): ast.get_source_segment(source, node)
                for node in ast.parse(source).body if isinstance(node, (ast.FunctionDef, ast.Assign))}

    ours, theirs = parts(starter), parts(solution)
    assert set(theirs) - set(ours) == {"DESCRIPTION", "with_description"}
    assert set(ours) <= set(theirs)
    assert {name for name in ours if ours[name] != theirs[name]} == {"skill_files", "ask_with_skill"}
    assert starter.count('raise NotImplementedError("TODO 2') == 1 and 'NotImplementedError("TODO 2' not in solution
    assert re.search(r'^PREDICTION = ""  # set to "a", "b" or "c" before you run check\.py$', starter, re.M)


def test_lab_files_follow_the_series_rules():
    for name in ("starter.py", "solution.py"):
        source = (LAB / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert isinstance(tree.body[1], ast.Assign) and tree.body[1].targets[0].id == "PREDICTION", "PREDICTION comes first"
        assert tree.body[1].value.value == ""
        for banned in ("temperature", "top_p", "top_k", "thinking=", "tool_choice", "content[0].text", "client.beta"):
            assert banned not in source, f"{name} holds {banned}"
        assert "MAX_TOKENS = 16000" in source
        from_labkit = {alias.name for node in tree.body if isinstance(node, ast.ImportFrom) and node.module == "labkit"
                       for alias in node.names}
        assert from_labkit <= {"make_client", "make_async_client", "agent_transport", "run_async", "model", "shop"}

    words = re.search(r"None of these words: ([^.]+)\.", SPEC).group(1).split(", ")
    assert len(words) == 11
    prose = list(LAB.glob("*.md")) + list(LAB.glob("*.py")) + list(SKILL.rglob("*.md")) + list(SKILL.rglob("*.py"))
    for path in prose + list(CASSETTES.values()) + [Path(__file__)]:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text and "\u2013" not in text, f"{path.name} holds an em dash or an en dash"
        assert not any(f"/{root}/" in text for root in ("Users", "home")), f"{path.name} holds a local path"
    for path in prose:
        text = path.read_text(encoding="utf-8").lower()
        for word in words:
            assert not re.search(rf"\b{re.escape(word)}\b", text), f"{path.name} uses {word!r}"


def test_functions_have_the_signatures_the_spec_lists():
    for name in ("starter", "solution"):
        module = load(name)
        assert module.PREDICTION == "" and module.MAX_TOKENS == 16000
        assert module.FIXTURES == {step: LAB / "fixtures" / f"lab06-{step}.json" for step in ("upload", "returns", "offtopic")}
        assert module.SKILL_DIR == SKILL and module.SKILL_ID_FILE == LAB / ".skill_id"
        assert module.QUESTION == "Hi, this is Rosa. On order PK-1001 I'd like to return the tent and the stove. Can I?"
        assert module.OFF_TOPIC == "Do you sell gift cards?"
        assert module.CODE_EXECUTION == {"type": "code_execution_20250825", "name": "code_execution"}
        assert list(inspect.signature(module.refresh_snapshot).parameters) == []
        assert list(inspect.signature(module.skill_files).parameters) == []
        assert list(inspect.signature(module.upload_skill).parameters) == ["client"]
        ask = inspect.signature(module.ask_with_skill).parameters
        assert list(ask) == ["client", "skill_id", "question", "max_continuations"]
        assert ask["question"].default == module.QUESTION and ask["max_continuations"].default == 5
        delete = list(inspect.signature(module.delete_skill).parameters.values())
        assert delete[0].name == "client" and all(p.default is not inspect.Parameter.empty for p in delete[1:])
        assert list(inspect.signature(module.main).parameters) == ["argv"]


def test_the_skill_folder_matches_the_spec():
    skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert skill_md.splitlines()[:4] == ["---", "name: little-pika-returns", SHIPPED_DESCRIPTION, "---"]
    _, frontmatter, body = skill_md.split("---", 2)
    assert "Pika return procedure v1" in body and "Pika return procedure v1" not in frontmatter
    assert "python3 scripts/check_return.py <order_id> <sku>" in body and "POLICY.md" in body
    assert len((SKILL / "POLICY.md").read_text(encoding="utf-8")) > 3 * len(skill_md)  # step 1: notice how short SKILL.md is
    for name in ("orders.json", "products.json"):
        assert (SKILL / "data" / name).read_bytes() == (REPO / "labkit" / "data" / name).read_bytes(), name

    script = (SKILL / "scripts" / "check_return.py").read_text(encoding="utf-8")
    modules = {alias.name.split(".")[0] for node in ast.walk(ast.parse(script)) if isinstance(node, ast.Import) for alias in node.names}
    modules |= {node.module.split(".")[0] for node in ast.walk(ast.parse(script)) if isinstance(node, ast.ImportFrom)}
    assert modules <= set(sys.stdlib_module_names), modules  # the container installs nothing
    assert "date.today" not in script and "datetime.now" not in script  # the shop's clock, never the container's

    solution = load("solution")
    files = solution.skill_files()
    assert solution.skill_description(files) == DESCRIPTION
    assert f'description: "{DESCRIPTION}"' in dict(files)["little-pika-returns/SKILL.md"].decode("utf-8")
    assert all(not any(part.startswith(".") or part == "__pycache__" for part in path.split("/")) for path, _ in files)
    with pytest.raises(NotImplementedError, match="TODO 1: write the description in little-pika-returns/SKILL.md"):
        load("starter").skill_description(load("starter").skill_files())


def test_check_return_agrees_with_the_shop_on_every_order_item():
    from labkit import shop

    for order in json.loads((REPO / "labkit" / "data" / "orders.json").read_text(encoding="utf-8"))["orders"]:
        rows = [json.loads(line) for line in script_output(order["order_id"]).splitlines()]
        assert [row["sku"] for row in rows] == [item["sku"] for item in order["items"]]
        for row in rows:
            truth = shop.return_eligibility(order["order_id"], row["sku"])
            assert {key: row[key] for key in truth} == truth


def test_the_cassettes_are_hand_written_and_hold_what_the_real_files_print():
    data = {step: json.loads(path.read_text(encoding="utf-8")) for step, path in CASSETTES.items()}
    for cassette in data.values():
        assert cassette["format"] == 1 and cassette["recorded_at"] == "hand-written"
        assert "Hand-written" in cassette["recorded_with"]["note"] and "Not a recording" in cassette["recorded_with"]["note"]
    upload, returns, offtopic = (data[step]["interactions"] for step in ("upload", "returns", "offtopic"))
    assert [(i["request"]["method"], i["request"]["path"]) for i in upload] == [("POST", "/v1/skills")]
    assert upload[0]["request"]["body"]["_multipart"] is True
    assert all(i["request"]["path"] == "/v1/messages" for i in returns + offtopic)
    assert [i["response"]["body"]["stop_reason"] for i in returns + offtopic] == ["pause_turn", "end_turn", "end_turn"]
    shapes = [[block["type"] for block in i["response"]["body"]["content"]] for i in returns + offtopic]
    assert shapes[0][0] == "thinking" and all(shape[0] != "thinking" for shape in shapes[1:])  # Claude may or may not think first
    assert returns[1]["request"]["body"]["container"]["id"] == returns[0]["response"]["body"]["container"]["id"]

    skill_md = dict(load("solution").skill_files())["little-pika-returns/SKILL.md"].decode("utf-8")
    blocks = [block for i in returns for block in i["response"]["body"]["content"]]
    ran = {block["id"]: block["input"]["command"] for block in blocks if block["type"] == "server_tool_use"}
    results = [block for block in blocks if block["type"] == "bash_code_execution_tool_result"]
    assert len(results) == len(ran) == 3
    for block in results:
        command = ran[block["tool_use_id"]]
        expected = skill_md if command.endswith("SKILL.md") else script_output(*command.split("check_return.py ")[1].split())
        assert block["content"]["stdout"] == expected, command
    assert not any("check_return.py" in command and "python3" not in command for command in ran.values())  # run, never read


def test_the_labs_own_fixture_folder_holds_its_recordings_and_never_hand_written_data():
    """labs/06-skills/fixtures/ holds the recordings `make verify-live` made, and never hand-written data."""
    assert (LAB / "fixtures" / ".gitkeep").exists()
    recordings = sorted((LAB / "fixtures").glob("*.json"))
    assert [path.name for path in recordings] == ["lab06-offtopic.json", "lab06-returns.json", "lab06-upload.json"]
    for path in recordings:
        stamp = str(json.loads(path.read_text(encoding="utf-8")).get("recorded_at"))
        assert stamp != "hand-written" and stamp[:4].isdigit(), path


def test_the_sheet_quotes_the_recorded_run():
    """What the sheet shows as expected output comes from the lab's own recordings: the commands Claude ran and its answers."""
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    recorded = {step: json.loads((LAB / "fixtures" / f"lab06-{step}.json").read_text(encoding="utf-8"))
                for step in ("upload", "returns", "offtopic")}
    recorded_on = {data["recorded_at"][:10] for data in recorded.values()}
    assert len(recorded_on) == 1
    assert f"made on {recorded_on.pop()}" in sheet[sheet.index("## You will need"):sheet.index("## From the last lab")]

    def blocks(step: str) -> list[dict]:
        return [block for interaction in recorded[step]["interactions"] for block in interaction["response"]["body"]["content"]]

    ran = [block["input"] for block in blocks("returns") if block["type"] == "server_tool_use"]
    assert ran, "the recorded run opened the skill"
    for tool_input in ran:  # each [container] line the sheet shows is a command the recording holds
        command = tool_input["command"]
        shown = f"{command} {tool_input['path']}" if "path" in tool_input else command
        assert f"[container] {shown}\n" in sheet, shown
    assert not [block for block in blocks("offtopic") if block["type"] == "server_tool_use"]  # nothing opened, as the sheet says
    assert sheet.count("[container] (no commands)") >= 2  # step 3's output, and "Now break it"
    for step in ("returns", "offtopic"):
        answer = "".join(block["text"] for block in blocks(step) if block["type"] == "text")
        assert answer.strip() and answer.strip() in sheet, answer


def test_the_wait_line_gives_a_time_the_recordings_bear_out():
    """The line printed before each question quotes the recorded run. Its date and its seconds come from the
    timestamps in the recordings, so a new recording has to bring a new line with it. The minute is an estimate."""
    from datetime import datetime, timedelta

    def stamp(text: str) -> datetime:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))

    def recording(path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    upload = recording(LAB / "fixtures" / "lab06-upload.json")
    created = stamp(upload["interactions"][0]["response"]["body"]["created_at"])  # when the API made the skill
    # recorded_at is when a recording's last reply was saved, in whole seconds, so each real time is under a second later.
    returns = stamp(recording(LAB / "fixtures" / "lab06-returns.json")["recorded_at"])
    offtopic = stamp(recording(LAB / "fixtures" / "lab06-offtopic.json")["recorded_at"])
    assert timedelta(0) < returns - created < timedelta(seconds=12)  # the line: "within about 12 seconds"
    assert timedelta(0) <= offtopic - returns <= timedelta(seconds=4)  # the sheet: "about 3 seconds after that"
    step_6 = recording(REPO / "demo" / "fixtures" / "demo-step6.json")  # the demo prints the line before its question too
    demo_created = stamp(step_6["interactions"][0]["response"]["body"]["created_at"])
    assert timedelta(0) < stamp(step_6["recorded_at"]) - demo_created < timedelta(seconds=12)

    assert f"In the run recorded on {created.date().isoformat()} each question came back within about 12 seconds." in WAIT
    assert WAIT.endswith("Allow a minute or more (an estimate).")
    for path in (LAB / "starter.py", LAB / "solution.py", REPO / "demo" / "demo.py"):
        assert f'print("{WAIT}")' in path.read_text(encoding="utf-8"), path.name
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert sheet.count(f"\n{WAIT}\n") == 2 and "That allowance is an estimate, not a measurement." in sheet
    assert f"\n{WAIT}\n" in SPEC
    for path in (LAB / "README.md", LAB / "starter.py", LAB / "solution.py", REPO / "demo" / "demo.py", REPO / "FACILITATOR.md"):
        assert "30 to 90 seconds" not in path.read_text(encoding="utf-8"), f"{path.name} still gives the earlier, unmeasured range"


def test_the_sheet_has_its_parts_in_order_and_keeps_the_answer_collapsed():
    sheet = (LAB / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", sheet, re.M) == [
        "Predict", "The question this lab settles", "Time", "You will need", "From the last lab", "Steps",
        "Checkpoints", "Now break it", "Say it to a customer", "If it fails", "What you can do now",
        "Precisely speaking", "Go further",
    ]
    assert sheet.index("## Predict") < sheet.index("**(a)**") < sheet.index("## The question this lab settles")
    before_reveal = sheet[sheet.index("## The question this lab settles"):sheet.index("## Checkpoints")]
    visible = re.sub(r"<details>.*?</details>", "", before_reveal, flags=re.S)
    for giveaway in ("What happened", "100 tokens", "always in front", "name and description", "only the name"):
        assert giveaway not in visible, giveaway
    outside = re.sub(r"<details>.*?</details>", "", sheet, flags=re.S)
    assert "CHECKPOINT PASSED" not in outside and "What happened" not in outside  # every expected output is collapsed
    assert sheet.count("<summary>Hint 1</summary>") == 2 and sheet.count("<summary>Hint 2</summary>") == 2

    replay_sentence = re.search(r"What replay covers: (.+?) Use this sentence, word for word", SPEC).group(1)
    assert replay_sentence in sheet
    for stale in ("This lab has no recordings yet", "holds only `.gitkeep`", "once this lab's recordings exist",
                  "not a recorded run", "Plan to run this lab with a key"):
        assert stale not in sheet, f"the sheet still says {stale!r}"
    shared = SPEC[SPEC.index("### 2.6 Shared failure rows"):SPEC.index("### 2.7")]
    rows = [line for line in shared.splitlines() if line.startswith("| ") and not line.startswith(("| Symptom", "| ---"))]
    assert len(rows) == 21 and all(row in sheet for row in rows)


def test_the_quickref_has_its_parts_and_verified_lines():
    quickref = (LAB / "quickref.md").read_text(encoding="utf-8")
    assert len(quickref.splitlines()) <= 60
    assert re.findall(r"^## (.+)$", quickref, re.M) == [
        "Three customer questions", "Who sends what to whom", "Status and availability", "Do not say", "The request shape",
    ]
    assert quickref.index("**The answer:**") < quickref.index("## Three customer questions")
    for row in ("| Claude API | Yes |", "| Amazon Bedrock | No |", "| Google Cloud | Yes", "| Microsoft Foundry | Yes"):
        assert row in quickref
    verified = {url for _, url in re.findall(r"Verified on (\d{4}-\d{2}-\d{2}) against (\S+)", quickref)}
    assert verified == {
        "https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview",
        "https://platform.claude.com/docs/en/build-with-claude/skills-guide",
        "https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool",
    }
    assert "shortcut" in quickref and "live AWS account" in quickref
