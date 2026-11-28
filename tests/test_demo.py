"""Offline tests for demo/demo.py.

The demo runs in a subprocess, the way a presenter runs it. In most tests its replies come
from the hand-written cassettes in tests/fixtures/demo/, which LAB_FIXTURE_DIR points replay
at. Those were written by hand for these tests and were never recorded. The demo's own
recordings, which `uv run python demo/demo.py --record` makes with a key, are in
demo/fixtures/, and one test replays them.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DEMO = REPO / "demo" / "demo.py"
DEMO_FIXTURES = REPO / "demo" / "fixtures"
HAND_WRITTEN = Path(__file__).parent / "fixtures" / "demo"
OTHER_DISK = Path(__file__).parent / "other_disk.py"  # runs a script with every folder reported at another size
STEPS = {1: "Stateless", 2: "Tools", 3: "Memory", 4: "MCP", 5: "Agent", 6: "Skill"}

# Built from parts so this file never holds the characters and words it forbids elsewhere.
DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash
LOCAL_PATHS = ("/" + "Users" + "/", "/" + "home" + "/", "/var/" + "folders")
BANNED_WORDS = ("leverage", "seamless", "unlock", "elevate", "delve", "empower", "cutting-edge",
                "passionate", "journey", "supercharge", "robust")

needs_sdk = pytest.mark.skipif(importlib.util.find_spec("claude_agent_sdk") is None,
                               reason="step 5 needs the Agent SDK: uv sync --extra agent")

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py: no key, no network, HOME in a temp folder


def run_demo(*args: str, fixtures: Path | None = HAND_WRITTEN, stdin: str | None = None, strict: bool = False,
             folder_bytes: int | None = None) -> subprocess.CompletedProcess:
    """Run the demo in replay with no key in its environment. fixtures=None replays the demo's own recordings.

    strict=True sets LAB_REPLAY_STRICT=1. folder_bytes runs the demo through tests/other_disk.py, which makes
    every folder report that size, the way another file system would.
    """
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("ANTHROPIC_") and k not in ("LAB_RECORD", "LAB_MODEL", "LAB_PROVIDER", "LAB_RESULTS_FILE",
                                                           "LAB_REPLAY_STRICT", "LAB_TRACEBACK", "LAB_FIXTURE_DIR")}
    env["LAB_REPLAY"] = "1"
    if strict:
        env["LAB_REPLAY_STRICT"] = "1"
    if fixtures is not None:
        env["LAB_FIXTURE_DIR"] = str(fixtures)
    through = [] if folder_bytes is None else [str(OTHER_DISK), str(folder_bytes)]
    return subprocess.run([sys.executable, *through, str(DEMO), "--replay", *args], cwd=REPO, env=env, input=stdin,
                          stdin=None if stdin is not None else subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=300)


def lab_state() -> dict:
    """Files a demo run must never create in the lab folders."""
    return {
        "memory folder": (REPO / "labs" / "03-memory" / "memories").exists(),
        "skill id": (REPO / "labs" / "06-skills" / ".skill_id").exists(),
        "pending recordings": sorted(p.name for p in DEMO_FIXTURES.glob("*.json.new")),
    }


@needs_sdk
def test_the_demo_runs_all_six_steps_in_replay_and_exits_0():
    before = lab_state()
    done = run_demo("--no-pause")
    out = done.stdout
    assert done.returncode == 0, out + done.stderr
    for number, title in STEPS.items():
        assert f"Step {number} of 6: {title} (lab 0{number}," in out, out
    assert out.count('Say: "') == 6
    assert out.count("Replies: written by hand for testing and never recorded") == 6  # each step says where its replies came from
    assert "Steps finished: 6 of 6." in out
    assert "DID NOT FINISH" not in out
    assert "Traceback" not in out + done.stderr, done.stderr
    assert "written by hand" in done.stderr and "recorded on" not in done.stderr  # labkit's own notice, on stderr

    # What each step is there to show, from the labs' own code
    assert "Messages in each request: 1, 1, 1, 3." in out
    assert "With history:    Your order number is PK-1004." in out
    assert "[your code] lookup_order('PK-1004')" in out
    assert "[memory] create /memories/preferences.md" in out
    assert "Session 2's first request held 1 message." in out
    assert "[your code] check_stock('BOOT-HIKE-10W')" in out
    assert "[mcp] call_tool lookup_order {'order_id': 'PK-1004'}" in out
    assert "Tools in the requests to the Claude API: check_stock, lookup_order." in out
    assert "[agent] tool_use mcp__shop__lookup_order {'order_id': 'PK-1004'}" in out
    assert "[container] cd /skills/little-pika-returns && python3 scripts/check_return.py PK-1003 JKT-RAIN-M-BLU" in out
    assert "Can it come back: no (delivered 48 days ago, past the 30-day window)." in out

    # The cassettes hold the requests the demo sends. Step 3's memory listings also hold folder sizes from the
    # disk the cassette was made on, and replay compares requests with that column blanked, so this holds on
    # any disk. test_step_3_replays_the_same_when_the_disk_reports_other_folder_sizes emulates another one.
    assert "note: API call" not in out
    assert lab_state() == before  # memory went to a temporary folder, and replay saved no skill id and no recording


@needs_sdk
def test_the_demo_replays_its_own_recordings_with_no_key():
    """What `uv run python demo/demo.py --replay` does for a presenter with no key: every step answers from demo/fixtures/."""
    before = lab_state()
    done = run_demo("--no-pause", fixtures=None)
    out = done.stdout
    assert done.returncode == 0, out + done.stderr
    assert "Steps finished: 6 of 6." in out and "DID NOT FINISH" not in out
    for number in STEPS:
        recording = DEMO_FIXTURES / f"demo-step{number}.json"
        recorded_on = json.loads(recording.read_text(encoding="utf-8"))["recorded_at"][:10]
        assert f"Replies: recorded on {recorded_on} (demo/fixtures/demo-step{number}.json)" in out, out
    assert "written by hand" not in out + done.stderr  # these replies are recordings, and the demo says so
    assert "recorded on" in done.stderr  # labkit's own notice
    assert "Traceback" not in out + done.stderr, done.stderr
    # What the recorded run showed, from the labs' own code
    assert "Messages in each request: 1, 1, 1, 3." in out
    assert "[your code] lookup_order('PK-1004')" in out
    assert "Session 2's first request held 1 message." in out
    assert "Tools in the requests to the Claude API: check_stock, lookup_order." in out
    assert "[agent] tool_use mcp__shop__lookup_order {'order_id': 'PK-1004'}" in out
    assert "Can it come back: no (delivered 48 days ago, past the 30-day window)." in out
    assert lab_state() == before


@pytest.mark.parametrize("strict", [False, True], ids=["replay", "strict replay"])
@pytest.mark.parametrize("fixtures", [HAND_WRITTEN, None], ids=["hand-written cassette", "the demo's recording"])
def test_step_3_replays_the_same_when_the_disk_reports_other_folder_sizes(fixtures, strict):
    """Linux-style folder sizes, emulated: every folder reports 4096 bytes, where the cassettes hold 64B and 96B.

    Step 3 prints no note for that difference, and strict replay finishes the step. The sizes are
    emulated on the machine that runs this test; nothing here ran on Linux.
    """
    before = lab_state()
    done = run_demo("--no-pause", "--steps", "3", fixtures=fixtures, strict=strict, folder_bytes=4096)
    out = done.stdout
    assert done.returncode == 0, out + done.stderr
    assert "Steps finished: 1 of 1." in out and "DID NOT FINISH" not in out
    assert "note:" not in out and "differs from the recorded one" not in out + done.stderr
    assert "Session 2's first request held 1 message." in out
    # The other sizes did reach the requests: every folder line the demo sent says 4K, and none says 64B or 96B.
    assert re.search(r"^\[other disk\] folder sizes in this run's requests: 4K \(\d+ lines\)$", done.stderr, re.M), done.stderr
    assert "Traceback" not in out + done.stderr, done.stderr
    assert lab_state() == before


def test_a_step_with_no_recording_is_reported_and_the_demo_goes_on(tmp_path):
    """An empty recordings folder, as if every step's recording were missing. Each step says so, and the next one runs."""
    empty = tmp_path / "no-recordings"
    empty.mkdir()
    done = run_demo(fixtures=empty, stdin="\n" * 6)  # pauses before each step, so Enter six times
    out = done.stdout
    assert done.returncode == 1, out + done.stderr
    assert out.count("Press Enter to run this step.") == 6
    for number in STEPS:
        assert f"Step {number} of 6:" in out
        assert f"STEP {number} DID NOT FINISH: There is no recording for this" in out, out
    assert out.count("The demo goes on to the next step.") == 6
    assert out.count("Replies: none: no recording at") == 6
    assert "Steps finished: 0 of 6." in out
    assert "No step that ran has a recording. With a key, run the demo live: uv run python demo/demo.py" in out
    assert "Traceback" not in out + done.stderr, done.stderr


def test_steps_runs_only_the_steps_named():
    done = run_demo("--no-pause", "--steps", "2", "6")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Step 2 of 6:" in done.stdout and "Step 6 of 6:" in done.stdout
    assert "Step 1 of 6:" not in done.stdout and "Step 4 of 6:" not in done.stdout
    assert "Steps in this run: 2, 6." in done.stdout
    assert "Steps finished: 2 of 2." in done.stdout

    unknown = run_demo("--no-pause", "--steps", "7")
    assert unknown.returncode == 2
    assert "there is no step 7; the steps are 1 to 6" in unknown.stderr


def test_the_hand_written_cassettes_say_what_they_are():
    cassettes = sorted(HAND_WRITTEN.glob("*.json"))
    assert [path.name for path in cassettes] == [f"demo-step{number}.json" for number in STEPS]
    for path in cassettes:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
        assert data["recorded_at"] == "hand-written", path.name
        note = data["recorded_with"]["note"]
        assert note.startswith("Hand-written test data") and "Not a recording" in note, path.name
        for local in LOCAL_PATHS:
            assert local not in text, (path.name, local)
    assert json.loads((HAND_WRITTEN / "demo-step5.json").read_text(encoding="utf-8"))["kind"] == "agent-sdk"


def test_the_demos_own_fixtures_folder_never_holds_hand_written_data():
    """demo/fixtures/ holds the recordings that --record makes, one per step, and never hand-written data."""
    assert (DEMO_FIXTURES / ".gitkeep").exists()
    for path in DEMO_FIXTURES.glob("*.json"):
        assert json.loads(path.read_text(encoding="utf-8")).get("recorded_at") != "hand-written", path.name


@pytest.mark.parametrize("name", ["demo/demo.py", "README.md", "FACILITATOR.md"])
def test_the_demo_and_the_guides_follow_the_writing_rules(name):
    text = (REPO / name).read_text(encoding="utf-8")
    for dash in DASHES:
        assert dash not in text, f"{name} holds a dash the writing rules forbid"
    lowered = text.lower()
    for word in BANNED_WORDS:
        assert word not in lowered, f"{name} uses {word!r}"
    for local in LOCAL_PATHS:
        assert local not in text, f"{name} holds a local path"
