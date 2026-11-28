"""Offline tests for the behaviors the reviews and the lab builders asked labkit to guarantee,
for the scripts and workflows that run the labs (scripts/run_labs.py, make check, CI), and for
what the guides say about the recordings (README.md, FACILITATOR.md, LAB_SPEC.md section 5.8).

Every test here runs with sockets blocked and no credentials (tests/conftest.py).
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import anthropic
import httpx2
import pytest

FIXTURES = Path(__file__).parent / "fixtures"
REPO = Path(__file__).resolve().parent.parent
WORKFLOWS = REPO / ".github" / "workflows"

pytestmark = pytest.mark.usefixtures("offline")


# Replay of a multipart upload (lab 06 skills)

def test_skills_upload_replays_through_the_real_sdk():
    from labkit import captured_requests, make_client

    client = make_client(FIXTURES / "hand_written_skill_upload.json")
    skill = client.skills.create(files=[("s/SKILL.md", b"---\nname: s\ndescription: d\n---\n")])
    assert skill.id == "skill_01TEST"
    body = captured_requests()[0]["body"]
    assert body["_multipart"] is True and body["_bytes"] > 0


# Checkpoint behavior

def _checks(monkeypatch, tmp_path, *argv):
    monkeypatch.setattr(sys, "argv", ["check.py", *argv])
    from labkit import Checks

    return Checks(lab="99", lab_dir=tmp_path)


def test_a_skipped_checkpoint_does_not_run_its_body_or_crash(monkeypatch, tmp_path, capsys):
    from labkit import expect

    checks = _checks(monkeypatch, tmp_path)
    ran = []
    with checks.checkpoint(1, "first") as run:
        if run:
            raise NotImplementedError("TODO 1: write run_tool")
    with checks.checkpoint(2, "needs the first", needs=(1,)) as run:
        if run:
            ran.append(2)
        raise NotImplementedError("TODO 1: write run_tool")  # even a body that ignores the flag cannot crash check.py
    with checks.checkpoint(3, "independent", offline=True) as run:
        if run:
            ran.append(3)
            expect(True, "never")
    assert checks.finish() == 1
    out = capsys.readouterr().out
    assert "NOT YET" in out and "TODO 1: write run_tool" in out
    assert "CHECKPOINT SKIPPED [99.2] needs the first\n    needs checkpoint 1 to pass first" in out
    assert "CHECKPOINT PASSED  [99.3] independent" in out
    assert ran == [3]


def test_wrong_result_says_failed_with_the_reason_indented(monkeypatch, tmp_path, capsys):
    from labkit import expect

    checks = _checks(monkeypatch, tmp_path)
    with checks.checkpoint(1, "Prediction check") as run:
        if run:
            expect(False, "the second request held 3 messages, not 1")
    out = capsys.readouterr().out
    assert "CHECKPOINT FAILED  [99.1] Prediction check\n    the second request held 3 messages, not 1" in out


def test_exception_groups_are_reported_by_their_innermost_error(monkeypatch, tmp_path, capsys):
    checks = _checks(monkeypatch, tmp_path)
    with checks.checkpoint(1, "mcp") as run:
        if run:
            raise ExceptionGroup("unhandled errors in a TaskGroup", [ExceptionGroup("inner", [NotImplementedError("TODO 3: call_over_mcp")])])
    out = capsys.readouterr().out
    assert "TODO 3: call_over_mcp" in out
    assert "TaskGroup" not in out


def test_wording_misses_are_notes_not_failures(monkeypatch, tmp_path, capsys):
    checks = _checks(monkeypatch, tmp_path)
    with checks.checkpoint(1, "answer") as run:
        if run:
            checks.wording("processing" in "has not shipped yet", "the answer does not say 'processing'")
    assert checks.finish() == 0
    assert "PASSED  [99.1] answer (wording differs: the answer does not say 'processing')" in capsys.readouterr().out


def test_only_runs_the_named_checkpoint(monkeypatch, tmp_path, capsys):
    checks = _checks(monkeypatch, tmp_path, "--only", "2")
    seen = []
    for n in (1, 2, 3):
        with checks.checkpoint(n, f"c{n}") as run:
            if run:
                seen.append(n)
    assert seen == [2]
    assert checks.finish() == 0


def test_prediction_gate(monkeypatch, tmp_path, capsys):
    import types

    checks = _checks(monkeypatch, tmp_path)
    with pytest.raises(SystemExit):
        checks.prediction(types.SimpleNamespace(PREDICTION=""))
    assert "Write your prediction in starter.py first" in capsys.readouterr().out
    assert checks.prediction(types.SimpleNamespace(PREDICTION="B")) == "b"
    checks.reveal("b", "b", "the second request held one message")
    assert "You predicted b. What happened: b." in capsys.readouterr().out


# Async errors through the real MCP client

def test_run_async_raises_the_real_error_from_inside_an_mcp_client():
    from mcp import Client
    from mcp.server import MCPServer

    from labkit import run_async

    server = MCPServer("t")

    @server.tool()
    def ping() -> str:
        """Return pong."""
        return "pong"

    async def main():
        async with Client(server):
            raise NotImplementedError("TODO 2: to_claude_tool")

    with pytest.raises(NotImplementedError, match="TODO 2"):
        run_async(main)


# Record mode

def test_record_mode_skips_transient_responses_and_writes_a_pending_file(tmp_path, monkeypatch):
    from labkit.replay import Cassette, RecordTransport

    cassette = Cassette(tmp_path / "lab99.json")
    transport = RecordTransport(cassette)
    statuses = iter([429, 200])

    def fake_send(request, **kwargs):
        return httpx2.Response(next(statuses), json={"ok": True}, headers={"retry-after": "1"}, request=request)

    monkeypatch.setattr(transport._inner, "send", fake_send)
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages", json={"x": 1})
    first = transport.handle_request(request)
    assert first.status_code == 429 and first.headers["retry-after"] == "1"  # retry headers reach the SDK
    transport.handle_request(httpx2.Request("POST", "https://api.anthropic.com/v1/messages", json={"x": 1}))
    assert not (tmp_path / "lab99.json").exists()
    saved = json.loads((tmp_path / "lab99.json.new").read_text())
    assert [i["response"]["status"] for i in saved["interactions"]] == [200]


def test_strict_replay_reads_the_shared_flag_parser(monkeypatch):
    from labkit import make_client, model

    monkeypatch.setenv("LAB_REPLAY_STRICT", "on")
    client = make_client(FIXTURES / "hand_written_message.json")
    with pytest.raises(anthropic.BadRequestError, match="differs"):
        client.messages.create(model=model(), max_tokens=1024, messages=[{"role": "user", "content": "Something else"}])


# Memory folder listings (lab 03): the size column comes from the local disk, so replay ignores it

LISTING_HEADER = "Here're the files and directories up to 2 levels deep in /memories, excluding hidden items:\n"
RECORDED_LISTING = LISTING_HEADER + "96B\t/memories\n96B\t/memories/customers/\n98B\t/memories/customers/C-200.md"
OTHER_DISK_LISTING = LISTING_HEADER + "4K\t/memories\n4K\t/memories/customers/\n98B\t/memories/customers/C-200.md"


def _memory_request(listing: str, question: str = "Are the Scree boots in my size in stock?") -> dict:
    """A Messages request the way lab 03's loop builds one: the question, Claude's view of /memories, your result."""
    return {"method": "POST", "path": "/v1/messages", "body": {
        "model": "claude-opus-5-5", "max_tokens": 16000,
        "messages": [
            {"role": "user", "content": question},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_1", "name": "memory",
                                               "input": {"command": "view", "path": "/memories"}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": listing, "is_error": False}]},
        ]}}


def _cassette_of(tmp_path, request: dict):
    from labkit.replay import Cassette

    reply = {"status": 200, "headers": {"content-type": "application/json"}, "body": {"id": "msg_1"}}
    return Cassette(tmp_path / "lab99.json", [{"request": request, "response": reply}])


@pytest.mark.parametrize("strict", ["", "1"], ids=["replay", "strict replay"])
def test_replay_ignores_the_size_column_of_a_memory_folder_listing(tmp_path, monkeypatch, strict):
    """The same request from a disk that reports other folder sizes: no note, and strict replay accepts it."""
    monkeypatch.setenv("LAB_REPLAY_STRICT", strict)
    recorded, sent = _memory_request(RECORDED_LISTING), _memory_request(OTHER_DISK_LISTING)
    assert sent["body"] != recorded["body"]  # the two bodies do differ, in the size column alone
    cassette = _cassette_of(tmp_path, recorded)
    assert cassette.next_interaction(sent)["response"]["body"] == {"id": "msg_1"}
    assert cassette.warnings == []
    # Neither side was changed to make them match: checks still read the sizes your code really sent.
    assert sent["body"]["messages"][2]["content"][0]["content"] == OTHER_DISK_LISTING
    assert cassette.interactions[0]["request"]["body"]["messages"][2]["content"][0]["content"] == RECORDED_LISTING


FILE_VIEW = "Here's the content of /memories/customers/C-200.md with line numbers:\n     1\t- Boot size: US 10 wide"


@pytest.mark.parametrize("recorded, sent", [
    (RECORDED_LISTING, RECORDED_LISTING.replace("C-200.md", "C-100.md")),
    (RECORDED_LISTING, RECORDED_LISTING + "\n12B\t/memories/customers/extra.md"),
    (RECORDED_LISTING, RECORDED_LISTING.replace("96B\t/memories/customers/", "96B\t/elsewhere/customers/")),
    (FILE_VIEW, FILE_VIEW.replace("US 10 wide", "US 9 narrow")),
    (FILE_VIEW + "\n     2\t96B\t/memories", FILE_VIEW + "\n     2\t4K\t/memories"),
], ids=["another file", "one more line", "a path outside /memories", "a file's text", "a size inside a file's text"])
def test_replay_still_reports_every_other_difference_in_a_memory_result(tmp_path, monkeypatch, recorded, sent):
    from labkit.replay import ReplayError

    monkeypatch.setenv("LAB_REPLAY_STRICT", "")
    cassette = _cassette_of(tmp_path, _memory_request(recorded))
    cassette.next_interaction(_memory_request(sent))
    assert cassette.warnings == ["API call 1: your request differs from the recorded one (/v1/messages). "
                                 "Replies are still the recorded ones."]

    monkeypatch.setenv("LAB_REPLAY_STRICT", "1")
    with pytest.raises(ReplayError, match="API call 1: your request differs from the recorded one"):
        _cassette_of(tmp_path, _memory_request(recorded)).next_interaction(_memory_request(sent))


def test_a_size_outside_a_tool_result_is_compared_as_written(tmp_path, monkeypatch):
    """Only tool results hold listings. The same text in a customer's message is your code's own wording."""
    monkeypatch.setenv("LAB_REPLAY_STRICT", "")
    cassette = _cassette_of(tmp_path, _memory_request(RECORDED_LISTING, question="96B\t/memories"))
    cassette.next_interaction(_memory_request(RECORDED_LISTING, question="4K\t/memories"))
    assert len(cassette.warnings) == 1


def test_cassette_headers_and_result_rows_name_the_installed_sdk_versions():
    """mcp 2.3.0 has no __version__ attribute, so the versions come from the package metadata, as the doctor's do."""
    from importlib.metadata import version

    from labkit.replay import _sdk_versions

    found = _sdk_versions()
    assert found["anthropic"] == version("anthropic")
    assert found["mcp"] == version("mcp")
    assert "unknown" not in found.values()
    if importlib.util.find_spec("claude_agent_sdk") is None:
        assert "claude_agent_sdk" not in found  # the optional extra is left out when it is not installed
    else:
        assert found["claude_agent_sdk"] == version("claude-agent-sdk")


# Agent SDK recordings

def test_agent_init_message_is_scrubbed_before_saving():
    from labkit.agent import scrub

    init = {"type": "system", "subtype": "init", "cwd": "/Users/someone/project", "apiKeySource": "ANTHROPIC_API_KEY",
            "plugins": [{"name": "x", "path": "/Users/someone/.claude/plugins/x"}], "tools": ["mcp__shop__lookup_order"],
            "mcp_servers": [{"name": "shop", "status": "connected"}], "session_id": "s", "model": "claude-opus-5-5"}
    kept = scrub(init)
    assert "cwd" not in kept and "plugins" not in kept and "apiKeySource" not in kept
    assert kept["tools"] == ["mcp__shop__lookup_order"]


def test_no_committed_fixture_holds_a_local_path():
    for path in list(REPO.glob("labs/*/fixtures/*.json")) + list(REPO.glob("demo/fixtures/*.json")) + list(FIXTURES.glob("*.json")):
        text = path.read_text(encoding="utf-8")
        assert "/Users/" not in text and "/home/" not in text and '"cwd"' not in text, path


# .env reading

def test_dotenv_with_a_byte_order_mark_is_read(tmp_path):
    from labkit.config import read_dotenv

    env = tmp_path / ".env"
    env.write_bytes("﻿ANTHROPIC_API_KEY=sk-ant-test\n".encode("utf-8"))
    assert read_dotenv(env) == {"ANTHROPIC_API_KEY": "sk-ant-test"}


def test_dotenv_saved_as_utf16_is_refused_with_a_message(tmp_path):
    from labkit.config import DotenvError, read_dotenv

    env = tmp_path / ".env"
    env.write_bytes("ANTHROPIC_API_KEY=sk-ant-test\n".encode("utf-16"))
    with pytest.raises(DotenvError) as caught:
        read_dotenv(env)
    assert "recreate .env in your editor" in str(caught.value.code)


# Shop data used by the memory lab

def test_find_products_and_recoverable_stock_errors():
    from labkit import shop

    skus = [m["sku"] for m in shop.find_products("Scree")["matches"]]
    assert skus == ["BOOT-HIKE-10", "BOOT-HIKE-10W"]
    assert [m["sku"] for m in shop.find_products("scree wide")["matches"]] == ["BOOT-HIKE-10W"]
    error = shop.check_stock("BOOT-HIKE-10-WIDE")["error"]
    assert "BOOT-HIKE-10W = Scree mid hiking boot, US 10 wide" in error


def test_fixture_dir_override_points_replay_at_hand_written_cassettes(monkeypatch, tmp_path, capsys):
    """LAB_FIXTURE_DIR swaps the folder, keeps the file name, and the notice never says "recorded"."""
    from labkit.replay import replay_fixture

    lab_path = Path("labs") / "01-first-call" / "fixtures" / "hand_written_message.json"
    assert replay_fixture(lab_path) == lab_path

    fixtures = Path(__file__).parent / "fixtures"
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(fixtures))
    assert replay_fixture(lab_path) == fixtures / "hand_written_message.json"

    monkeypatch.setenv("LAB_REPLAY", "1")
    from labkit import make_client

    client = make_client(lab_path)
    assert client is not None
    notice = capsys.readouterr().err
    if notice:  # printed once per cassette per process; another test may have shown it first
        assert "written by hand" in notice
        assert "recorded on" not in notice


# A missing recording that a lab script does not catch (labkit.replay wraps sys.excepthook)

NO_RECORDING = ("There is no recording for this step yet ({name}). Replay needs one. "
                "Run without --replay if you have an API key, or ask your facilitator.")


def _python(code: str, *args: str, **env_extra: str) -> subprocess.CompletedProcess:
    """Run `python -c code` from the repo root, the way a lab script runs, with no credentials."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_TRACEBACK", "LAB_FIXTURE_DIR", "LAB_REPLAY")}
    env.update(env_extra)
    return subprocess.run([sys.executable, "-c", code, *args], cwd=REPO, env=env, capture_output=True, text=True, timeout=120)


def test_an_uncaught_missing_recording_prints_its_message_and_no_traceback(tmp_path):
    code = f"from labkit import make_client\nmake_client({str(tmp_path / 'lab99.json')!r})\n"
    done = _python(code, "--replay")
    assert done.returncode == 1
    assert done.stderr.strip() == NO_RECORDING.format(name="lab99.json")
    assert done.stdout == ""

    with_traceback = _python(code, "--replay", LAB_TRACEBACK="1")  # a maintainer can still see where it came from
    assert with_traceback.returncode == 1
    assert "Traceback" in with_traceback.stderr and "labkit.replay.ReplayError: There is no recording" in with_traceback.stderr


def test_a_missing_recording_inside_async_code_reads_the_same(tmp_path):
    """Lab 04 makes its client inside the coroutine that run_async runs."""
    code = ("from labkit import make_async_client, run_async\n"
            "async def main():\n"
            f"    make_async_client({str(tmp_path / 'lab98.json')!r})\n"
            "run_async(main)\n")
    done = _python(code, "--replay")
    assert done.returncode == 1
    assert done.stderr.strip() == NO_RECORDING.format(name="lab98.json")


def test_every_other_uncaught_error_keeps_its_traceback():
    done = _python("import labkit.replay\nraise ValueError('not a replay problem')\n")
    assert done.returncode == 1
    assert "Traceback" in done.stderr and "ValueError: not a replay problem" in done.stderr


# Each public name loads its module on first use

def test_importing_only_the_shop_loads_no_sdk_and_reads_no_dotenv():
    """The MCP servers in labs 04 and 05 import only `shop`: no SDK import, and .env stays unread."""
    code = ("import sys\nfrom labkit import shop\nshop.check_stock('TENT-2P-FERN')\n"
            "print(sorted(m for m in ('anthropic', 'httpx2', 'claude_agent_sdk', 'labkit.config', 'labkit.client', 'labkit.replay')"
            " if m in sys.modules))\n")
    done = _python(code)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[]"


def test_the_first_api_import_still_reads_the_replay_flag():
    done = _python("import os\nfrom labkit import make_client, mode\nprint(mode(), os.environ.get('LAB_REPLAY'))\n", "--replay")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "replay 1"


def test_every_public_name_still_resolves():
    import labkit
    from labkit import replay

    for name in labkit.__all__:
        assert getattr(labkit, name) is not None, name
    assert labkit.ReplayError is replay.ReplayError
    assert labkit.replay is replay and labkit.shop.shop_name()
    assert set(labkit.__all__) <= set(dir(labkit))
    with pytest.raises(AttributeError):
        labkit.no_such_name  # noqa: B018


# NOT YET can name the file a TODO lives in, and result rows say where replies came from

def test_not_yet_names_the_file_a_todo_lives_in(monkeypatch, tmp_path, capsys):
    checks = _checks(monkeypatch, tmp_path)
    elsewhere = NotImplementedError("TODO 1: write the description")
    elsewhere.where = "little-pika-returns/SKILL.md"  # lab 06's TODO 1 is not in starter.py
    with checks.checkpoint(1, "The folder is a valid skill") as run:
        if run:
            raise elsewhere
    with checks.checkpoint(2, "Prediction check") as run:
        if run:
            raise NotImplementedError("TODO 2: in ask_with_skill()")
    out = capsys.readouterr().out
    assert "    TODO 1: write the description (in little-pika-returns/SKILL.md; did you save the file?)" in out
    assert "    TODO 2: in ask_with_skill() (in starter.py; did you save the file?)" in out


def test_result_rows_say_whether_the_replies_were_recorded_or_written_by_hand(monkeypatch, tmp_path):
    results = tmp_path / "results.jsonl"
    monkeypatch.setenv("LAB_RESULTS_FILE", str(results))
    monkeypatch.delenv("LAB_FIXTURE_DIR", raising=False)
    checks = _checks(monkeypatch, tmp_path)
    with checks.checkpoint(1, "from a recording") as run:
        if run:
            pass
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(FIXTURES / "labs"))
    with checks.checkpoint(2, "from the hand-written cassettes") as run:
        if run:
            pass
    rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines()]
    assert [row["replies"] for row in rows] == ["recorded", "hand-written"]


# The doctor's replay check (lab 00)

def test_the_doctor_warns_and_does_not_fail_when_lab_01s_recording_is_missing(monkeypatch, tmp_path):
    from labkit import doctor

    monkeypatch.setattr(doctor, "RESULTS", [])
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(tmp_path))  # an empty folder: no cassette anywhere
    doctor.check_replay_lab01()
    assert doctor.RESULTS == [("warn", "replay lab 01",
                               "lab 01's recording, lab01.json, is missing, so replay cannot run; "
                               "get labs/01-first-call/fixtures/lab01.json back from the repository")]


def test_the_doctor_replays_lab_01_from_the_recording_the_repository_ships(monkeypatch):
    """With no override, the doctor's replay check answers from labs/01-first-call/fixtures/lab01.json."""
    from labkit import doctor

    monkeypatch.setattr(doctor, "RESULTS", [])
    monkeypatch.delenv("LAB_FIXTURE_DIR", raising=False)
    doctor.check_replay_lab01()
    assert doctor.RESULTS == [("ok", "replay lab 01", "the solution passes from the recording")]


def test_the_doctors_replay_run_never_records_or_writes_the_callers_results(monkeypatch, tmp_path):
    """`make verify-live` runs lab 00 first with LAB_RECORD=1 and LAB_RESULTS_FILE set."""
    from labkit import doctor

    monkeypatch.setattr(doctor, "RESULTS", [])
    results = tmp_path / "results.jsonl"
    monkeypatch.setenv("LAB_RECORD", "1")
    monkeypatch.setenv("LAB_RESULTS_FILE", str(results))
    monkeypatch.setenv("LAB_FIXTURE_DIR", str(FIXTURES / "labs"))
    doctor.check_replay_lab01()
    assert doctor.RESULTS == [("ok", "replay lab 01",
                               "the solution passes from hand-written test replies (LAB_FIXTURE_DIR), not a recording")]
    assert not results.exists()


# LAB_REPLAY and LAB_RECORD: a value labkit cannot read as on or off

# What a learner got by removing "# " from the LAB_REPLAY line of an earlier .env.example, which held its description too.
DESCRIBED_ON_THE_SAME_LINE = "1     answer every call from the lab's fixtures/ (no key, no network)"


def test_the_doctor_fails_a_replay_or_record_value_labkit_cannot_read(monkeypatch):
    from labkit import config, doctor

    monkeypatch.setattr(doctor, "RESULTS", [])
    # A stand-in for the .env file: the repository's own .env is never read here.
    monkeypatch.setattr(config, "read_dotenv", lambda *args, **kwargs: {"LAB_REPLAY": DESCRIBED_ON_THE_SAME_LINE})
    monkeypatch.setenv("LAB_REPLAY", DESCRIBED_ON_THE_SAME_LINE)  # labkit copies .env into the environment when it loads
    monkeypatch.setenv("LAB_RECORD", "yes please")
    assert config.replay_enabled() is False and config.mode() == "live"  # read as off, with no message: why the doctor checks

    doctor.check_modes()
    assert [(status, name) for status, name, _ in doctor.RESULTS] == [("FAIL", "LAB_REPLAY"), ("FAIL", "LAB_RECORD")]
    replay_line, record_line = (detail for _, _, detail in doctor.RESULTS)
    assert replay_line.startswith(".env sets it to ") and "1     answer every call" in replay_line
    assert "labkit reads that as off, so your runs would call the live API." in replay_line
    assert replay_line.endswith("Write exactly LAB_REPLAY=1, with nothing after it on the line, or remove the line.")
    assert record_line.startswith("your shell sets it to 'yes please'. labkit reads that as off, so nothing would be recorded.")


@pytest.mark.parametrize("value", ["1", "true", "YES", "on", " 1 ", "0", "false", "No", "off", ""])
def test_the_doctor_says_nothing_about_a_replay_or_record_value_it_can_read(monkeypatch, value):
    from labkit import config, doctor

    monkeypatch.setattr(doctor, "RESULTS", [])
    monkeypatch.setattr(config, "read_dotenv", lambda *args, **kwargs: {"LAB_RECORD": value})
    monkeypatch.setenv("LAB_REPLAY", value)
    monkeypatch.delenv("LAB_RECORD", raising=False)
    doctor.check_modes()
    assert doctor.RESULTS == []  # no line at all, so the doctor's counts stay as the sheets quote them


def test_every_setting_in_the_example_dotenv_reads_back_as_written(tmp_path):
    """A learner removes "# " from a line of .env.example. What follows the = sign must be the value and nothing else."""
    from labkit.config import read_dotenv, unreadable_switch

    example = (REPO / ".env.example").read_text(encoding="utf-8")
    settings = re.findall(r"^#? ?([A-Z][A-Z0-9_]*)=(.*)$", example, re.M)
    assert {"ANTHROPIC_API_KEY", "LAB_MODEL", "LAB_PROVIDER", "LAB_REPLAY", "LAB_RECORD", "LAB_MAX_RETRIES"} <= {name for name, _ in settings}
    for name, value in settings:
        assert not any(character.isspace() for character in value), f"{name}: a description shares the line with the value"

    uncommented = tmp_path / ".env"
    uncommented.write_text(re.sub(r"(?m)^# (?=[A-Z][A-Z0-9_]*=)", "", example), encoding="utf-8")
    values = read_dotenv(uncommented)
    assert values["LAB_REPLAY"] == "1" and values["LAB_RECORD"] == "1"
    assert not unreadable_switch(values["LAB_REPLAY"]) and not unreadable_switch(values["LAB_RECORD"])


# scripts/run_labs.py: replay for a lab with a recording, and for one without

def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"script_{name}", REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# A stand-in for a lab's check.py: it notes what reached it, then passes.
_FAKE_CHECK = """import json, os, pathlib
seen = {name: os.environ.get(name) for name in ("LAB_REPLAY", "LAB_FIXTURE_DIR", "ANTHROPIC_API_KEY")}
pathlib.Path(__file__).with_name("ran.json").write_text(json.dumps(seen))
"""


@pytest.fixture
def fake_labs(tmp_path, monkeypatch):
    """Three stand-in labs: one that records nothing (like lab 00), one with no recording, one with a recording."""
    run_labs = _load_script("run_labs")
    root = tmp_path / "repo"
    for folder, fixtures in (("00-setup", None), ("01-norecording", [".gitkeep"]), ("02-recorded", [".gitkeep", "lab02.json"])):
        lab = root / "labs" / folder
        lab.mkdir(parents=True)
        (lab / "check.py").write_text(_FAKE_CHECK, encoding="utf-8")
        for name in fixtures or []:
            (lab / "fixtures").mkdir(exist_ok=True)
            (lab / "fixtures" / name).write_text("{}", encoding="utf-8")
    hand_written = root / "tests" / "fixtures" / "labs"
    hand_written.mkdir(parents=True)
    monkeypatch.setattr(run_labs, "ROOT", root)
    monkeypatch.setattr(run_labs, "LABS", root / "labs")
    monkeypatch.setattr(run_labs, "HAND_WRITTEN", hand_written)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    monkeypatch.setenv("LAB_FIXTURE_DIR", "/somewhere/else")  # inherited values never decide the fixtures

    def main(*argv: str) -> tuple[int, str, dict]:
        monkeypatch.setattr(sys, "argv", ["run_labs.py", "--results", str(tmp_path / "results.jsonl"), *argv])
        for ran in root.glob("labs/*/ran.json"):
            ran.unlink()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = run_labs.main()
        seen = {p.parent.name: json.loads(p.read_text(encoding="utf-8")) for p in root.glob("labs/*/ran.json")}
        return code, out.getvalue(), seen

    return run_labs, main, tmp_path / "summary.md", hand_written


def test_recording_state_reads_the_fixtures_folder(fake_labs):
    run_labs, _, _, _ = fake_labs
    labs = run_labs.LABS
    assert [run_labs.recording_state(labs / name) for name in ("00-setup", "01-norecording", "02-recorded")] == [
        "not needed", "none", "recorded"]


def test_replay_without_a_recording_says_so_in_one_line_and_fails_the_pass(fake_labs):
    """The repository ships a recording for every lab, so a lab without one means replay checked nothing there."""
    _, main, summary, _ = fake_labs
    code, out, seen = main("--solution", "--mode", "replay")
    assert code == 1
    assert ("01-norecording: no recording in its fixtures/ folder, so replay has nothing to answer from. "
            "`make verify-live` records it, and it needs ANTHROPIC_API_KEY.") in out
    assert "01-norecording           FAILED (no recording: make verify-live records it; it needs a key)" in out
    assert out.count("FAILED") == 1  # the two labs that ran passed
    assert set(seen) == {"00-setup", "02-recorded"}  # the lab with no recording never ran
    assert seen["02-recorded"] == {"LAB_REPLAY": "1", "LAB_FIXTURE_DIR": None, "ANTHROPIC_API_KEY": None}
    said = summary.read_text(encoding="utf-8")
    assert "No recording: lab 01 did not run" in said and "pending" not in said
    rows = [json.loads(line) for line in (summary.parent / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(row["lab"], row["passed"], row["title"]) for row in rows] == [
        ("01", False, "replay has no recording for this lab")]  # so the nightly issue names it


def test_hand_written_replays_the_test_cassettes_only_where_no_recording_exists(fake_labs):
    _, main, summary, hand_written = fake_labs
    code, out, seen = main("--solution", "--mode", "replay", "--hand-written")
    assert code == 0
    assert seen["01-norecording"]["LAB_FIXTURE_DIR"] == str(hand_written)
    assert ("01-norecording has no recording, so this run replays the hand-written test cassettes in "
            "tests/fixtures/labs. Their replies were written by hand and were never recorded.") in out
    assert "01-norecording           passed (hand-written replies: no recording)" in out
    # A lab that has a recording replays its own recording, flag or not.
    assert seen["02-recorded"]["LAB_FIXTURE_DIR"] is None and seen["00-setup"]["LAB_FIXTURE_DIR"] is None
    assert summary.read_text(encoding="utf-8").strip() == (
        "No recording: lab 01 replayed the hand-written test cassettes in tests/fixtures/labs, "
        "which were never recorded.")


def test_hand_written_is_refused_outside_replay(fake_labs):
    _, main, _, _ = fake_labs
    with pytest.raises(SystemExit) as stopped, contextlib.redirect_stderr(io.StringIO()) as err:
        main("--solution", "--mode", "record", "--hand-written")
    assert stopped.value.code == 2 and "--hand-written works only with --mode replay" in err.getvalue()


def test_the_nightly_issue_marks_hand_written_rows_and_names_a_lab_with_no_recording(tmp_path, monkeypatch):
    rows = [{"lab": "02", "checkpoint": 2, "title": "Prediction check", "passed": False, "reason": "boom",
             "replies": "hand-written"},
            {"lab": "03", "checkpoint": 0, "title": "replay has no recording for this lab", "passed": False,
             "reason": "its fixtures/ folder holds no recording", "mode": "replay", "replies": None}]  # run_labs.py's row
    (tmp_path / "r.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    report = _load_script("nightly_report")
    monkeypatch.setattr(sys, "argv", ["nightly_report.py", "--before", str(tmp_path / "b.json"),
                                      "--after", str(tmp_path / "a.json"), "--results", str(tmp_path / "r.jsonl")])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert report.main() == 0
    assert "| 02 | replay, hand-written | 2: Prediction check | boom |" in out.getvalue()
    assert "| 03 | replay | 0: replay has no recording for this lab | its fixtures/ folder holds no recording |" in out.getvalue()
    assert "Rows marked hand-written replayed the test cassettes in tests/fixtures/labs" in out.getvalue()
    assert "pending" not in out.getvalue()


# make check and the workflows

def test_make_check_replays_the_recordings_and_not_the_hand_written_cassettes():
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    target = makefile[makefile.index("\ncheck: test\n"):makefile.index("\ncheck-starters:")]
    commands = [line.strip() for line in target.splitlines() if line.startswith("\t")]
    assert commands == ["$(UV) run python scripts/run_labs.py --solution --mode replay"]
    starters = makefile[makefile.index("\ncheck-starters:\n"):makefile.index("\ndemo:")]
    assert "$(UV) run python scripts/run_labs.py --mode replay\n" in starters
    for stale in ("for now", "pending", "until"):
        assert stale not in makefile, f"the Makefile still says {stale!r}"


def test_both_workflows_replay_the_recordings_by_default():
    for name in ("ci.yml", "nightly.yml"):
        text = (WORKFLOWS / name).read_text(encoding="utf-8")
        replays = [line for line in text.splitlines() if "run_labs.py" in line and "--mode replay" in line]
        assert replays and not any("--hand-written" in line for line in replays), name
        assert "job summary" in text, f"{name} says where a lab with no recording is named"
        for stale in ("hand-written", "pending", "until"):
            assert stale not in text, f"{name} still says {stale!r}"


def test_every_lab_and_every_demo_step_has_a_recording_that_is_not_hand_written():
    """What `make check`, CI, and a learner's --replay answer from: one recording per independently runnable step."""
    expected = {
        "labs/01-first-call/fixtures": ["lab01.json"],
        "labs/02-first-tool/fixtures": ["lab02-answer.json", "lab02-first.json"],
        "labs/03-memory/fixtures": ["lab03-session1.json", "lab03-session2.json"],
        "labs/04-mcp-server/fixtures": ["lab04.json"],
        "labs/05-agent-sdk/fixtures": ["lab05.json"],
        "labs/06-skills/fixtures": ["lab06-offtopic.json", "lab06-returns.json", "lab06-upload.json"],
        "demo/fixtures": [f"demo-step{number}.json" for number in range(1, 7)],
    }
    for folder, names in expected.items():
        found = sorted(path.name for path in (REPO / folder).glob("*.json"))
        assert found == names, folder
        for name in names:
            data = json.loads((REPO / folder / name).read_text(encoding="utf-8"))
            stamp = str(data.get("recorded_at"))
            assert data.get("format") == 1 and stamp[:4].isdigit() and stamp.endswith("Z"), (folder, name, stamp)


def test_the_key_reaches_only_the_live_step_and_the_pins_and_permissions_hold():
    ci = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    nightly = (WORKFLOWS / "nightly.yml").read_text(encoding="utf-8")
    assert "secrets." not in ci
    assert nightly.count("secrets.ANTHROPIC_API_KEY") == 2  # HAS_KEY's yes or no, and the live step
    assert "HAS_KEY: ${{ secrets.ANTHROPIC_API_KEY != '' }}" in nightly
    live = nightly[nightly.index("      - name: Live pass\n"):nightly.index("      - name: Quick references")]
    assert "ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}" in live
    for text in (ci, nightly):
        assert "uses: actions/checkout@v7.0.1\n        with:\n          persist-credentials: false\n" in text
        assert "uses: astral-sh/setup-uv@v10.4.0\n" in text
        assert "\npermissions:\n  contents: read\n" in text
    assert "\npermissions:\n  contents: read\n  issues: write\n\n" in nightly


# What the guides say about the live run comes from the recordings

TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
LAB_FOLDERS = ("01-first-call", "02-first-tool", "03-memory", "04-mcp-server", "05-agent-sdk", "06-skills")


def _measured(paths: list[Path]) -> dict:
    """Requests and tokens the API reported in these recordings.

    Messages format: the usage object of every /v1/messages response. Agent SDK format: the usage
    object of Claude Code's result message, and its num_turns as the number of requests.
    """
    total = dict.fromkeys(("requests", "thinking", *TOKEN_KEYS), 0)
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("kind") == "agent-sdk":
            result = next(message for message in data["messages"] if message["type"] == "result")
            usages, total["requests"] = [result["usage"]], total["requests"] + result["num_turns"]
        else:
            bodies = [interaction["response"].get("body") or {} for interaction in data["interactions"]]
            usages = [body["usage"] for body in bodies if isinstance(body, dict) and body.get("type") == "message"]
            total["requests"] += len(usages)
        for usage in usages:
            for key in TOKEN_KEYS:
                total[key] += usage.get(key) or 0
            total["thinking"] += (usage.get("output_tokens_details") or {}).get("thinking_tokens") or 0
    return total


def _spec_cells(measured: dict) -> str:
    """The measured cells of a LAB_SPEC.md 5.8 row: requests, input, output, thinking, cache write, cache read."""
    return " | ".join(f"{measured[key]:,}" for key in ("requests", "input_tokens", "output_tokens", "thinking",
                                                       "cache_creation_input_tokens", "cache_read_input_tokens"))


def test_the_measured_token_tables_are_the_sums_of_the_recordings():
    """README.md and LAB_SPEC.md 5.8 give token counts measured in the one live run. They are sums over the
    committed recordings, so a new recording has to bring new tables with it."""
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    spec = (REPO / "LAB_SPEC.md").read_text(encoding="utf-8")
    section_5_8 = spec[spec.index("### 5.8 Cost summary"):spec.index("## 6. Open questions")]
    recordings = sorted(REPO.glob("labs/*/fixtures/*.json")) + sorted(REPO.glob("demo/fixtures/*.json"))
    days = {json.loads(path.read_text(encoding="utf-8"))["recorded_at"][:10] for path in recordings}
    assert len(days) == 1, days
    label = f"Measured on {days.pop()}, one run"
    measured_section = readme[readme.index("### Measured token usage"):readme.index("### Re-recording")]
    assert label in section_5_8 and label in measured_section

    def readme_row(start: str, measured: dict) -> str:
        row = next((line for line in measured_section.splitlines() if line.startswith(start)), None)
        assert row, f"README.md's measured table has no row that starts {start!r}"
        assert row.startswith(f"{start} {measured['requests']:,} | {measured['input_tokens']:,}"), row
        assert f" | {measured['output_tokens']:,} | " in row, row
        return row

    labs = []
    for folder in LAB_FOLDERS:
        measured = _measured(sorted((REPO / "labs" / folder / "fixtures").glob("*.json")))
        labs.append(measured)
        number = folder[:2]
        assert re.search(rf"^\| {number} \| [^|]+ \| {re.escape(_spec_cells(measured))} \|$", section_5_8, re.M), (number, measured)
        row = readme_row(f"| {number} |", measured)
        for key, words in (("cache_creation_input_tokens", "written to the cache"), ("cache_read_input_tokens", "read from it")):
            if measured[key]:
                assert f"{measured[key]:,} {words}" in row, row
    all_labs = {key: sum(lab[key] for lab in labs) for key in labs[0]}
    assert re.search(rf"^\| All six labs \| [^|]+ \| {re.escape(_spec_cells(all_labs))} \|$", section_5_8, re.M), all_labs
    readme_row("| All six labs |", all_labs)

    steps = []
    for number in range(1, 7):
        measured = _measured([REPO / "demo" / "fixtures" / f"demo-step{number}.json"])
        steps.append(measured)
        assert re.search(rf"^\| {number} [A-Za-z]+ \| {re.escape(_spec_cells(measured))} \|$", section_5_8, re.M), (number, measured)
    whole_demo = {key: sum(step[key] for step in steps) for key in steps[0]}
    assert re.search(rf"^\| Whole demo \| {re.escape(_spec_cells(whole_demo))} \|$", section_5_8, re.M), whole_demo
    row = readme_row("| The demo, six steps |", whole_demo)
    assert f"{whole_demo['cache_creation_input_tokens']:,} written to the cache" in row
    assert f"{whole_demo['cache_read_input_tokens']:,} read from it" in row


def test_the_guides_say_what_has_run_and_keep_the_limits_that_remain():
    recordings = sorted(REPO.glob("labs/*/fixtures/*.json")) + sorted(REPO.glob("demo/fixtures/*.json"))
    recorded_on = json.loads(recordings[0].read_text(encoding="utf-8"))["recorded_at"][:10]
    for name in ("README.md", "FACILITATOR.md"):
        text = (REPO / name).read_text(encoding="utf-8")
        assert recorded_on in text, f"{name} does not date the live run"
        for stale in ("has run against the live API yet", "none exist yet", "nce the recordings exist", "ntil the recordings exist",
                      "ntil the first recording exists", "nce the demo's recordings exist", "placeholders until the first live run",
                      "hold only `.gitkeep`", "### The first live run"):
            assert stale not in text, f"{name} still says {stale!r}"
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    status = readme[readme.index("## Verification status"):readme.index("## The nightly freshness run")]
    for part in ("What has run:", "What has not run:", "### Measured token usage", "### Re-recording"):
        assert part in status, part
    # One run on one machine is all there is, and the status says so for as long as that is true.
    for limit in ("one machine", "Windows", "Codespace", "Amazon Bedrock", "GitHub Actions", "Model behavior can change between runs",
                  "**Estimates"):
        assert limit in status, f"the status section no longer names this limit: {limit}"
