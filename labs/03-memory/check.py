"""Checkpoints for lab 03.

    uv run python labs/03-memory/check.py              # check starter.py
    uv run python labs/03-memory/check.py --only 1     # one checkpoint
    uv run python labs/03-memory/check.py --solution   # check the reference
    uv run python labs/03-memory/check.py --replay     # no key: answer from the recordings

Checkpoints 1 and 2 make no API call. Checkpoints 3 and 4 run session 1 and then
session 2 in this one process, each with its own client, its own recording, and a
new message list, and they read the requests your code really sent. Every run
starts by deleting the memory folder, so live and replay runs both start clean.
It deletes only a folder named memories inside this lab's folder: if MEMORY_ROOT
points anywhere else, the run stops with a message and deletes nothing.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
from pathlib import Path

from anthropic.tools import BetaLocalFilesystemMemoryTool

from labkit import Checks, captured_requests, expect
from labkit.replay import ReplayError

SAM = "C-200"
MEMORY_TOOL = {"type": "memory_20250818", "name": "memory"}

checks = Checks(lab="03")
module = checks.load()
predicted = checks.prediction(module)


def shown(path: Path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:  # Windows: the folder is on another drive
        return str(path)


# Every run starts with an empty memory folder, live or replay. This comes after the
# prediction gate, so a run that stops there deletes nothing. It deletes a whole folder with
# everything in it, so it deletes only a folder named memories inside the folder of the file it
# checks, which is where MEMORY_ROOT points as shipped. After a stray edit to MEMORY_ROOT, the
# run stops here and deletes nothing.
memory_root = Path(module.MEMORY_ROOT).resolve()
if memory_root.name != "memories" or checks.target.parent.resolve() not in memory_root.parents:
    print(f"MEMORY_ROOT in {checks.target.name} is {memory_root}. check.py deletes the memory folder before every run, "
          f"and it only deletes a folder named memories inside {shown(checks.target.parent)}, so it stopped here and "
          'deleted nothing. Set MEMORY_ROOT back to Path(__file__).parent / "memories", then run this again.')
    raise SystemExit(2)
shutil.rmtree(memory_root, ignore_errors=True)

_runs: dict = {}


def run_sessions() -> dict:
    """Run session 1, then session 2, once per check run, and keep the requests each one sent."""
    if not _runs:
        runs = {}
        for name, text in (("session1", module.SESSION_1), ("session2", module.SESSION_2)):
            first = len(captured_requests())
            try:
                with contextlib.redirect_stdout(io.StringIO()):  # the session prints each tool call; keep this report short
                    result = module.session(name, SAM, text)
            except ReplayError as no_recording:  # --replay, and this step's recording is missing
                expect(False, str(no_recording))
            runs[name] = {"result": result, "requests": [request["body"] for request in captured_requests()[first:]]}
        _runs.update(runs)
    return _runs


def blocks(requests: list[dict], role: str, kind: str) -> list[dict]:
    """Every content block of one type, from one role, in the last request of a session.

    The last request carries the whole conversation, so it holds every tool_use Claude
    sent and every tool_result your code sent back.
    """
    found = []
    for message in (requests[-1]["messages"] if requests else []):
        if message["role"] == role and isinstance(message["content"], list):
            found += [block for block in message["content"] if isinstance(block, dict) and block.get("type") == kind]
    return found


def text_of(result_block: dict) -> str:
    content = result_block.get("content", "")
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") for part in content if isinstance(part, dict))


def memory_notes() -> list[Path]:
    """Sam's memory files on disk that hold some text."""
    folder = Path(module.MEMORY_ROOT) / SAM / "memories"
    files = [path for path in sorted(folder.rglob("*")) if path.is_file() and not path.name.startswith(".")]
    return [path for path in files if path.read_text(encoding="utf-8", errors="replace").strip()]


def handler_result(tool_input: dict, memory, what: str) -> dict:
    """Call run_tool for a memory command that must come back as a result, never as an exception."""
    try:
        result = module.run_tool("memory", tool_input, memory)
    except NotImplementedError as raised:
        if str(raised).startswith("TODO"):
            raise  # an open TODO: labkit reports it as NOT YET
        expect(False, f"{what} raised NotImplementedError: {raised}. Catch Exception in run_tool and return the text with is_error True.")
    except Exception as error:  # noqa: BLE001  (any exception here is the thing being checked)
        expect(False, f"{what} raised {type(error).__name__}: {error}. "
                      "Catch Exception in run_tool and return the text with is_error True, so Claude can read it and try again.")
    expect(
        isinstance(result, dict) and result.get("type") == "tool_result" and "content" in result and "is_error" in result,
        f'run_tool should return the same shape as the shop tools, {{"type": "tool_result", "content": ..., "is_error": ...}}; {what} returned {result!r}',
    )
    expect(isinstance(result["content"], str), f"the content run_tool returned for {what} is a {type(result['content']).__name__}, not text")
    return result


with checks.checkpoint(1, "One folder per customer", offline=True) as run:
    if run:
        rosa, sam = module.memory_for("C-100"), module.memory_for("C-200")
        for memory in (rosa, sam):
            expect(
                isinstance(memory, BetaLocalFilesystemMemoryTool),
                f"memory_for() should return a BetaLocalFilesystemMemoryTool, not {type(memory).__name__}",
            )
        expect(
            Path(rosa.base_path).resolve() != Path(sam.base_path).resolve(),
            "memory_for('C-100') and memory_for('C-200') use the same folder, so two customers would share one memory",
        )
        for customer_id, memory in (("C-100", rosa), ("C-200", sam)):
            folder = Path(memory.base_path).resolve()
            expect(folder.name == customer_id, f"the folder for {customer_id} is named {folder.name!r}; name it after the customer id")
            expect(
                folder.parent == Path(module.MEMORY_ROOT).resolve(),
                f"the folder for {customer_id} is {shown(folder)}; put it directly inside MEMORY_ROOT, so --reset and this check can find it",
            )

with checks.checkpoint(2, "Your handler refuses paths outside /memories", offline=True) as run:
    if run:
        memory = module.memory_for(SAM)
        listing = handler_result({"command": "view", "path": "/memories"}, memory, "a view of /memories")
        expect(
            listing["is_error"] is False and "/memories" in listing["content"],
            f"a view of /memories should come back with the folder's listing and is_error False; it came back as {listing!r}",
        )
        outside = handler_result({"command": "view", "path": "/memories/../../../etc"}, memory, "a path that climbs out of /memories")
        expect(outside["is_error"] is True, f"a path that climbs out of /memories came back without is_error True: {outside!r}")
        malformed = handler_result({"command": "view"}, memory, "a view command with no path")
        expect(malformed["is_error"] is True, f"a view command with no path came back without is_error True: {malformed!r}")

memory_paths: list[str] = []
with checks.checkpoint(3, "Prediction check", needs=(1, 2)) as run:
    if run:
        runs = run_sessions()
        first, second = runs["session1"]["requests"], runs["session2"]["requests"]

        for session_name, requests in (("session 1", first), ("session 2", second)):
            for number, body in enumerate(requests, start=1):
                expect(
                    any(isinstance(tool, dict) and all(tool.get(k) == v for k, v in MEMORY_TOOL.items()) for tool in body.get("tools", [])),
                    f"{session_name}'s request {number} did not offer the memory tool, so Claude could not ask for a file. "
                    'Keep {"type": "memory_20250818", "name": "memory"} in TOOLS',
                )

        writes = [
            block for block in blocks(first, "assistant", "tool_use")
            if block["name"] == "memory"
            and block["input"].get("command") in ("create", "str_replace")
            and str(block["input"].get("path", "")).startswith("/memories")
        ]
        expect(
            writes,
            "session 1 ended without Claude asking to create or edit a file under /memories. "
            "That is the model's choice on this run: run check.py again, and if it repeats, compare TOOLS and SYSTEM with solution.py",
        )
        notes = memory_notes()
        expect(notes, f"Claude asked to write a memory file, but no file with text in it exists under MEMORY_ROOT/{SAM}/memories/")
        expect(
            len(second[0]["messages"]) == 1,
            f"session 2's first request held {len(second[0]['messages'])} messages, not 1: start each session with a new list",
        )

        views = {
            block["id"] for block in blocks(second, "assistant", "tool_use")
            if block["name"] == "memory" and block["input"].get("command") == "view"
        }
        sent_back = [text_of(block) for block in blocks(second, "user", "tool_result") if block.get("tool_use_id") in views]
        first_lines = [
            next(line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip())
            for path in notes
        ]
        expect(
            any(line in text for line in first_lines for text in sent_back),
            "no tool_result your code sent for a memory view in session 2 holds the first line of the memory file. "
            "Check that both sessions use the same folder for this customer, and that run_tool returns what the handler replies",
        )
        checks.reveal(predicted, "c", "session 2 began with 1 message; the file's text reached Claude in the tool_result your code sent")
        memory_paths = [shown(path) for path in notes]
if memory_paths:
    print(f"    open the memory file in your editor: {', '.join(memory_paths)}")

with checks.checkpoint(4, "It used the memory to answer", needs=(3,)) as run:
    if run:
        runs = run_sessions()
        second = runs["session2"]["requests"]
        answer = runs["session2"]["result"]["answer"]

        asked = blocks(second, "assistant", "tool_use")
        results = {block.get("tool_use_id"): block for block in blocks(second, "user", "tool_result")}
        stock_calls = [
            block for block in asked
            if block["name"] == "check_stock" and str(block["input"].get("sku", "")).strip().upper() == "BOOT-HIKE-10W"
        ]
        called = ", ".join(
            f"{block['name']}({', '.join(repr(value) for value in block['input'].values())})" for block in asked if block["name"] != "memory"
        )
        expect(
            stock_calls,
            f"in session 2 Claude never asked your code to run check_stock for BOOT-HIKE-10W (it asked for: {called or 'no shop tool'}). "
            "That is the model's choice on this run: run check.py again",
        )
        stock = text_of(results.get(stock_calls[-1]["id"], {}))
        try:
            in_stock = json.loads(stock).get("in_stock")
        except (ValueError, AttributeError):
            in_stock = None
        expect(in_stock == 3, f'the tool_result for check_stock on BOOT-HIKE-10W should hold "in_stock": 3, but it held: {stock[:160]}')

        notes_text = " ".join(path.read_text(encoding="utf-8", errors="replace") for path in memory_notes()).lower()
        checks.wording("wide" in notes_text or "10w" in notes_text, "the memory file does not mention 'wide' or '10W'")
        checks.wording("text" in notes_text or "sms" in notes_text, "the memory file does not mention 'text' or 'SMS'")
        checks.wording("3" in answer or "three" in answer.lower(), "the answer does not say that 3 are in stock")
        if "PK-1004" in answer.upper():
            print("    Bonus: the answer also brought up open order PK-1004.")

raise SystemExit(checks.finish())
