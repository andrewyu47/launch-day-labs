"""Trigger each offline failure in the labs' "If it fails" tables, and check each sheet quotes what was printed.

    uv run python scripts/verify_failures.py                 run every offline row, write docs/captured-failures.md
    uv run python scripts/verify_failures.py --sheets 02 04  only these sheets ("shared" is the setup table)
    uv run python scripts/verify_failures.py --list          say how each row is handled, and run nothing
    uv run python scripts/verify_failures.py --output FILE   write the report somewhere else

LAB_SPEC.md section 2.5: a sheet quotes only text that was captured. This script reads the
"If it fails" table of every lab sheet (labs/*/README.md), and the shared rows from LAB_SPEC.md
section 2.6, which every sheet reproduces under "Setup, keys, and network". For each row:

* A row with a trigger below is caused on purpose, in a copy of labs/ in a temporary folder,
  and every text the trigger names must appear in the row and in what the run printed. A "..."
  inside a quote stands for text the sheet leaves out.
* A row marked "expected, not yet observed" (or "not yet captured", "not yet measured") is
  listed and not run. So is a row that needs the API or the network, and a row that describes
  a symptom in words and quotes no message.
* A row that fits none of these, or claims "observed offline" with no trigger here, fails the
  run, so the tables and this script cannot drift apart unnoticed.

It also checks that each sheet's "Setup, keys, and network" table matches LAB_SPEC.md 2.6.

Every run is offline and uses no key. Each one starts with no ANTHROPIC_* or LAB_* variables,
HOME in a temporary folder, and the network blocked inside the Python process. labkit is
imported in replay mode first, so no run reads the repository's .env, even the few that then
switch to live mode to show what happens with no key. Where a run needs replies from the API,
they come from the hand-written test cassettes in tests/fixtures/labs/, which were written by
hand and never recorded, unless the trigger says it replays the lab's own recording. Rows that
need the live API are listed, never run. They stay marked expected, not yet observed, until a
live run triggers them and someone saves what it printed.

Exit code 0 when every triggered row matched and every row is accounted for, 1 otherwise.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LABS = REPO / "labs"
SPEC = REPO / "LAB_SPEC.md"
HAND_WRITTEN = REPO / "tests" / "fixtures" / "labs"
DEFAULT_OUTPUT = REPO / "docs" / "captured-failures.md"
SHARED = "shared"
SHARED_HEADING = "### Setup, keys, and network"
EXPECTED_MARKERS = ("expected, not yet observed", "not yet captured", "not yet measured")
RUN_TIMEOUT = 150  # seconds for one run

# Runs every target with the network blocked, optional modules hidden, and labkit imported in
# replay mode before anything else, so the repository's .env is never read.
RUNNER = r'''
import os, runpy, socket, sys


def _refuse(*args, **kwargs):
    raise OSError("the network is blocked in this run (scripts/verify_failures.py)")


socket.socket.connect = _refuse
socket.socket.connect_ex = _refuse
socket.create_connection = _refuse
socket.getaddrinfo = _refuse

_hidden = [name for name in os.environ.pop("VERIFY_HIDE", "").split(",") if name]
if _hidden:
    class _Hide:
        """Makes these packages look uninstalled: Python's own import error, raised by the import system."""

        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0] in _hidden:
                raise ModuleNotFoundError(f"No module named {fullname!r}", name=fullname)
            return None

    sys.meta_path.insert(0, _Hide())

_live = os.environ.pop("VERIFY_LIVE", "") == "1"
os.environ["LAB_REPLAY"] = "1"  # labkit skips .env in replay mode ...
import labkit.config  # noqa: E402,F401  (... and loads it only once, here)
if _live:
    del os.environ["LAB_REPLAY"]  # now live mode, with no key anywhere

_target, *_args = sys.argv[1:]
sys.argv = [_target, *_args]
sys.path[0] = os.path.dirname(os.path.abspath(_target))
runpy.run_path(_target, run_name="__main__")
'''


# Rows and how each one is handled


@dataclass
class Row:
    sheet: str  # "00" to "06", or "shared"
    symptom: str  # the Symptom cell, as written
    cells: tuple[str, ...]
    source: Path
    line: int


@dataclass
class Trigger:
    sheet: str
    key: str  # a part of the row's Symptom cell that finds the row
    quotes: tuple[str, ...]  # texts quoted in the row (between backticks) that the run must print
    how: str  # one line for the report: what the run does
    run: Callable[["Workspace"], str]
    numbers: bool = False  # the letters N and M in a quote stand for any number
    from_row: bool = False  # take the quotes from the row: every backtick span outside parentheses


@dataclass
class Result:
    row: Row
    kind: str  # matched, failed, expected, api, words, unclassified
    note: str = ""
    trigger: Trigger | None = None
    quotes: tuple[str, ...] = ()  # what the run must print
    missing: list[str] = field(default_factory=list)
    excerpt: list[str] = field(default_factory=list)


TRIGGERS: list[Trigger] = []


def trigger(sheet: str, key: str, *quotes: str, how: str, numbers: bool = False, from_row: bool = False):
    def register(function: Callable[["Workspace"], str]):
        TRIGGERS.append(Trigger(sheet, key, quotes, how, function, numbers, from_row))
        return function

    return register


def quoted_outside_parentheses(cell: str) -> tuple[str, ...]:
    """Every `...` span in a cell that is not inside ( ), where the sheets put notes such as (observed offline)."""
    quotes, depth, in_code, current = [], 0, False, []
    for char in cell:
        if char == "`":
            if in_code and depth == 0:
                quotes.append("".join(current))
            in_code, current = not in_code, []
        elif in_code:
            current.append(char)
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
    return tuple(quotes)


# Rows that are not marked expected and are not run: (sheet, a part of the Symptom cell, why not).
NOT_RUN = [
    ("00", "`replay lab 01` fails with any other reason", "words"),
    ("01", "Old SDK behavior", "words"),
    ("02", "Loop never ends", "words"),
    ("02", "Claude answers without calling a tool", "words"),
    ("03", "Old preferences from yesterday's run", "words"),
    ("03", "Someone types real personal data", "words"),
    ("04", "The server cannot see an environment variable", "words"),
    (SHARED, "uv says its version is too old", "words"),
    (SHARED, "uv cannot download Python or packages", "words"),
    (SHARED, "The first `uv sync` takes minutes", "words"),
    (SHARED, "A system or conda Python is used", "words"),
    (SHARED, "A key in `.env` is ignored", "words"),
    (SHARED, "`.env` is ignored", "words"),
    (SHARED, "The doctor says the key has a quote mark", "words"),
    (SHARED, "The code looks right but the TODO is still reported open", "words"),
    (SHARED, "Your editor's AI completion suggests", "words"),
    (SHARED, "`anthropic.APIConnectionError` or a timeout", "api"),
    (SHARED, "`CERTIFICATE_VERIFY_FAILED`", "api"),
    (SHARED, "`RateLimitError` (429)", "api"),
]
WHY_NOT = {
    "expected": "marked expected, not yet observed; not run",
    "api": "needs the API or the network; not run",
    "words": "describes the symptom in words and quotes no message; not run",
}


# A temporary copy of labs/ for one trigger, and the ways to run things in it


class Workspace:
    def __init__(self, root: Path):
        self.root = root
        self.labs = root / "labs"
        shutil.copytree(LABS, self.labs, ignore=shutil.ignore_patterns("__pycache__", "memories", ".skill_id", "*.json.new"))
        self.home = root / "home"
        self.home.mkdir()
        self.empty = root / "no-recordings"
        self.empty.mkdir()
        self.runner = root / "_run_offline.py"
        self.runner.write_text(RUNNER, encoding="utf-8")
        self._snippets = 0

    def lab(self, name: str) -> Path:
        """The copy of one lab folder, such as lab("04") for labs/04-mcp-server."""
        return next(self.labs.glob(f"{name}-*"))

    def edit(self, path: Path, old: str, new: str) -> None:
        """Change a copied file in one place. A lab file that no longer holds `old` stops the trigger loudly."""
        text = path.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise RuntimeError(f"{path.relative_to(self.root).as_posix()} should hold this text exactly once: {old!r}")
        path.write_text(text.replace(old, new), encoding="utf-8")

    def env(self, **extra: str) -> dict:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("ANTHROPIC_", "LAB_", "AWS_", "VERIFY_")) and k not in ("PYTHONPATH", "PYTHONHOME")}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        env.update(extra)
        return env

    def command(self, args: list[str], env: dict, cwd: Path | None = None) -> str:
        try:
            done = subprocess.run(args, cwd=cwd or self.root, env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=RUN_TIMEOUT)
        except subprocess.TimeoutExpired as late:
            return (late.stdout or b"").decode("utf-8", "replace") + f"\n(stopped after {RUN_TIMEOUT} seconds)"
        return done.stdout.decode("utf-8", "replace") + f"\n(exit code {done.returncode})"

    def python(self, target: Path, *args: str, live: bool = False, fixtures: str | Path | None = "hand-written",
               hide: tuple[str, ...] = (), **extra: str) -> str:
        """Run one Python file through the runner.

        fixtures: "hand-written", "none" (an empty folder), a folder, or None (the lab's own recordings in the copy).
        """
        env = self.env(**extra)
        if live:
            env["VERIFY_LIVE"] = "1"
        else:
            env["LAB_REPLAY"] = "1"
        if fixtures == "hand-written":
            env["LAB_FIXTURE_DIR"] = str(HAND_WRITTEN)
        elif fixtures == "none":
            env["LAB_FIXTURE_DIR"] = str(self.empty)
        elif fixtures is not None:
            env["LAB_FIXTURE_DIR"] = str(fixtures)
        if hide:
            env["VERIFY_HIDE"] = ",".join(hide)
        return self.command([sys.executable, str(self.runner), str(target), *args], env)

    def snippet(self, code: str, *args: str, where: Path | None = None, **options) -> str:
        """Run a few lines of Python, saved beside the lab files they import."""
        self._snippets += 1
        path = (where or self.root) / f"_snippet_{self._snippets}.py"
        path.write_text(textwrap.dedent(code), encoding="utf-8")
        return self.python(path, *args, **options)


# Lab 00


@trigger("00", "replay lab 01: ", from_row=True,
         how="labkit.doctor's `replay lab 01` check, with replay pointed at an empty folder, as if lab 01's recording were missing")
def _doctor_without_a_recording(w: Workspace) -> str:
    return w.snippet("from labkit import doctor\ndoctor.check_replay_lab01()\n", fixtures="none")


# Lab 01


@trigger("01", "Could not resolve authentication method",
         'TypeError: "Could not resolve authentication method. Expected one of api_key, auth_token, or credentials to be set...',
         how="`solution.py` in live mode with no key in the environment (the network blocked, `.env` not read)")
def _no_key(w: Workspace) -> str:
    return w.python(w.lab("01") / "solution.py", live=True)


@trigger("01", "unexpected keyword argument 'temperature'",
         "TypeError: Messages.create() got an unexpected keyword argument 'temperature'",
         how="`solution.py` with `temperature=0.2` added to the call in `ask()`, in replay")
def _temperature(w: Workspace) -> str:
    solution = w.lab("01") / "solution.py"
    w.edit(solution, "        messages=messages,\n    )", "        messages=messages,\n        temperature=0.2,\n    )")
    return w.python(solution, "--replay")


@trigger("01", "`AttributeError: 'ThinkingBlock' object has no attribute 'text'`, on some runs only",
         "AttributeError: 'ThinkingBlock' object has no attribute 'text'",
         how="`check.py --solution` with `reply_text()` reading `response.content[0].text`, in replay against "
             "hand-written replies, one of which starts with a thinking block")
def _first_block_lab01(w: Workspace) -> str:
    lab = w.lab("01")
    w.edit(lab / "solution.py", '    return "".join(block.text for block in response.content if block.type == "text")',
           "    return response.content[0].text")
    return w.python(lab / "check.py", "--solution", "--replay")


# Lab 02


@trigger("02", "raised AttributeError: 'dict' object has no attribute 'strip'",
         "run_tool('lookup_order', {'order_id': 'PK-9999'}) raised AttributeError: 'dict' object has no attribute 'strip'",
         how="`check.py --solution --only 1` with `run_tool()` passing `tool_input` as one argument")
def _not_unpacked(w: Workspace) -> str:
    lab = w.lab("02")
    w.edit(lab / "solution.py", "content = tools[name](**tool_input)", "content = tools[name](tool_input)")
    return w.python(lab / "check.py", "--solution", "--only", "1", "--replay", fixtures="none")


@trigger("02", "raised KeyError: 'refund_everything'",
         "run_tool('refund_everything', {}) raised KeyError: 'refund_everything'",
         how="`check.py --solution --only 1` with `run_tool()` looking up every name in its dict, unknown ones included")
def _unknown_tool_name(w: Workspace) -> str:
    lab = w.lab("02")
    w.edit(lab / "solution.py", "    if name in tools:\n", "    if True:  # every name, as if it were known\n")
    return w.python(lab / "check.py", "--solution", "--only", "1", "--replay", fixtures="none")


@trigger("02", "object has no attribute 'text'` in checkpoint 4",
         "AttributeError: 'ThinkingBlock' object has no attribute 'text'",
         how="`check.py --solution` with `answer()` reading `response.content[0].text`, in replay against hand-written "
             "replies whose last one starts with a thinking block")
def _first_block_lab02(w: Workspace) -> str:
    lab = w.lab("02")
    w.edit(lab / "solution.py", '"answer": "".join(block.text for block in response.content if block.type == "text"),',
           '"answer": response.content[0].text,')
    return w.python(lab / "check.py", "--solution", "--replay")


# Lab 03


@trigger("03", "anthropic.lib.tools._beta_functions.ToolError:",
         "anthropic.lib.tools._beta_functions.ToolError:", "File /memories/customers/C-200.md already exists",
         "Path must start with /memories, got: ...",
         how="`solution.py` with the `except` in `run_tool()` catching nothing the handler raises: session 1 run twice "
             "in replay of the lab's own recording, then the handler asked for a path outside /memories")
def _handler_error_escapes(w: Workspace) -> str:
    lab = w.lab("03")
    w.edit(lab / "solution.py", "        except Exception as error:", "        except ZeroDivisionError as error:")
    first = w.python(lab / "solution.py", "session1", "--replay", fixtures=None)  # the lab's own recording
    again = w.python(lab / "solution.py", "session1", "--replay", fixtures=None)
    outside = w.snippet("""
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location("lab03_solution", Path(__file__).with_name("solution.py"))
        lab = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lab)
        lab.run_tool("memory", {"command": "view", "path": "/etc"}, lab.memory_for("C-200"))
    """, where=lab, fixtures="none")
    return "\n".join((first, again, outside))


@trigger("03", "your code sent back an error: ToolError: File /memories/customers/C-200.md already exists",
         "your code sent back an error: ToolError: File /memories/customers/C-200.md already exists",
         how="`solution.py session1` run twice in replay of the lab's own recording, so the second run's recorded "
             "`create` meets the file the first wrote")
def _session_one_twice(w: Workspace) -> str:
    solution = w.lab("03") / "solution.py"
    return (w.python(solution, "session1", "--replay", fixtures=None) + "\n"
            + w.python(solution, "session1", "--replay", fixtures=None))


# Lab 04


@trigger("04", "No module named 'mcp.server.fastmcp'",
         "ModuleNotFoundError: No module named 'mcp.server.fastmcp'. This is mcp 2.x, where FastMCP was renamed to MCPServer ...",
         how="`my_server.py` with the mcp 1.x import `from mcp.server.fastmcp import FastMCP`")
def _fastmcp(w: Workspace) -> str:
    server = w.lab("04") / "my_server.py"
    w.edit(server, "from mcp.server import MCPServer", "from mcp.server.fastmcp import FastMCP")
    return w.python(server, fixtures=None)


@trigger("04", "has no attribute 'inputSchema'",
         "AttributeError: 'Tool' object has no attribute 'inputSchema'. Did you mean: 'input_schema'?",
         how="`check.py --solution --only 2` with `to_claude_tool()` reading the mcp 1.x name `inputSchema`")
def _input_schema(w: Workspace) -> str:
    lab = w.lab("04")
    w.edit(lab / "solution.py", '"input_schema": mcp_tool.input_schema,', '"input_schema": mcp_tool.inputSchema,')
    return w.python(lab / "check.py", "--solution", "--only", "2", "--replay", fixtures="none")


@trigger("04", "cannot import name 'McpError' from 'mcp'",
         "ImportError: cannot import name 'McpError' from 'mcp' (...). Did you mean: 'MCPError'?",
         "ImportError: cannot import name 'streamablehttp_client' from 'mcp.client.streamable_http'",
         how="the two mcp 1.x imports, `from mcp import McpError` and "
             "`from mcp.client.streamable_http import streamablehttp_client`, one run each")
def _v1_names(w: Workspace) -> str:
    error_class = w.snippet("from mcp import McpError\n", fixtures=None)
    http_client = w.snippet("from mcp.client.streamable_http import streamablehttp_client\n", fixtures=None)
    return error_class + "\n" + http_client


@trigger("04", "ExceptionGroup: unhandled errors in a TaskGroup",
         "ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)",
         how="`starter.py` with TODO 2 still open and `main()` calling `anyio.run()` instead of labkit's `run_async()`, in replay")
def _task_group(w: Workspace) -> str:
    starter = w.lab("04") / "starter.py"
    w.edit(starter, "    result = run_async(answer, question)", "    import anyio\n    result = anyio.run(answer, question)")
    return w.python(starter, "--replay")


@trigger("04", "Failed to parse JSONRPC message from server",
         "Failed to parse JSONRPC message from server",
         "Invalid JSON: expected value at line 1 column 1 [type=json_invalid, input_value='...', input_type=str]",
         how="`solution.py` in replay, with a `print()` added to `shop_server.py` at import")
def _print_at_import(w: Workspace) -> str:
    lab = w.lab("04")
    w.edit(lab / "shop_server.py", 'mcp = MCPServer("little-pika-shop")\n',
           'mcp = MCPServer("little-pika-shop")\nprint("little-pika-shop is starting")\n')
    return w.python(lab / "solution.py", "--replay")


@trigger("04", "The server's `SyntaxError` on stderr",
         "SyntaxError", "mcp.shared.exceptions.MCPError: Connection closed",
         how="`solution.py` in replay, with a closing parenthesis deleted in `shop_server.py`")
def _server_syntax_error(w: Workspace) -> str:
    lab = w.lab("04")
    w.edit(lab / "shop_server.py", 'mcp = MCPServer("little-pika-shop")\n', 'mcp = MCPServer("little-pika-shop"\n')
    return w.python(lab / "solution.py", "--replay")


@trigger("04", "can't open file '...': [Errno 2] No such file or directory",
         "can't open file '...': [Errno 2] No such file or directory", "MCPError: Connection closed",
         how="`solution.py` in replay, with `SERVER` naming a file that does not exist")
def _wrong_server_path(w: Workspace) -> str:
    solution = w.lab("04") / "solution.py"
    w.edit(solution, 'SERVER = Path(__file__).parent / "shop_server.py"', 'SERVER = Path(__file__).parent / "no_such_server.py"')
    return w.python(solution, "--replay")


@trigger("04", "Client must be used within an async context manager",
         "RuntimeError: Client must be used within an async context manager",
         how="a call to `list_tools()` on a `Client` that was never entered with `async with`")
def _outside_async_with(w: Workspace) -> str:
    return w.snippet("""
        import anyio
        from mcp import Client
        import shop_server

        async def main():
            client = Client(shop_server.mcp)
            await client.list_tools()

        anyio.run(main)
    """, where=w.lab("04"), fixtures=None)


@trigger("04", "A tool result that says only `Error executing tool check_stock`",
         "Error executing tool check_stock",
         how="`solution.py` in replay, started against `my_server.py`, whose TODO 1 is still open")
def _open_todo_in_the_server(w: Workspace) -> str:
    solution = w.lab("04") / "solution.py"
    w.edit(solution, 'SERVER = Path(__file__).parent / "shop_server.py"', 'SERVER = Path(__file__).parent / "my_server.py"')
    return w.python(solution, "--replay")


@trigger("04", "1 validation error for check_stockArguments",
         "Error executing tool check_stock: 1 validation error for check_stockArguments ... Field required",
         how="`call_tool(\"check_stock\", {\"product\": ...})` on the finished server, in memory: the argument is named `sku`")
def _wrong_argument_name(w: Workspace) -> str:
    return w.snippet("""
        import anyio
        from mcp import Client
        import shop_server

        async def main():
            async with Client(shop_server.mcp) as client:
                result = await client.call_tool("check_stock", {"product": "BOOT-HIKE-10"})
                print(f"is_error={result.is_error}")
                print("".join(part.text for part in result.content if part.type == "text"))

        anyio.run(main)
    """, where=w.lab("04"), fixtures=None)


@trigger("04", "A tool result `Unknown tool: check_stock`",
         "Unknown tool: check_stock",
         how="`solution.py` in replay, with `check_stock` renamed to `stock_level` in `shop_server.py` (the Now break it edit)")
def _renamed_tool(w: Workspace) -> str:
    lab = w.lab("04")
    w.edit(lab / "shop_server.py", "def check_stock(", "def stock_level(")
    return w.python(lab / "solution.py", "--replay")


# Lab 05


@trigger("05", "`ModuleNotFoundError: No module named 'claude_agent_sdk'`",
         "ModuleNotFoundError: No module named 'claude_agent_sdk'",
         "No module named 'claude_agent_sdk'. This lab needs the Agent SDK: run uv sync --extra agent, then run this again.",
         how="`solution.py` and then `check.py --solution`, in replay, with the Agent SDK hidden from Python's import system")
def _no_agent_sdk(w: Workspace) -> str:
    lab = w.lab("05")
    plain = w.python(lab / "solution.py", "--replay", hide=("claude_agent_sdk",))
    checked = w.python(lab / "check.py", "--solution", "--replay", hide=("claude_agent_sdk",))
    return plain + "\n" + checked


@trigger("05", "There is no recording for this agent run yet (lab05.json)",
         "There is no recording for this agent run yet (lab05.json). Run without --replay if you have an API key, or ask your facilitator.",
         how="`solution.py --replay` with replay pointed at an empty folder")
def _no_agent_recording(w: Workspace) -> str:
    return w.python(w.lab("05") / "solution.py", "--replay", fixtures="none")


@trigger("05", "allowed_tools should name exactly",
         "CHECKPOINT FAILED  [05.1] It can only touch your tools", "allowed_tools should name exactly ...",
         how='`check.py --solution --only 1` with `allowed_tools = ["mcp__shop__*"]`')
def _wildcard_tools(w: Workspace) -> str:
    lab = w.lab("05")
    w.edit(lab / "solution.py", 'allowed_tools = ["mcp__shop__lookup_order", "mcp__shop__check_stock"]',
           'allowed_tools = ["mcp__shop__*"]')
    return w.python(lab / "check.py", "--solution", "--only", "1", "--replay", fixtures="none")


# Lab 06


@trigger("06", "`NOT YET [06.1] The folder is a valid skill`",
         "NOT YET [06.1] The folder is a valid skill", "TODO 1: write the description in little-pika-returns/SKILL.md",
         how="`check.py --only 1` on the starter as shipped, with only `PREDICTION` set")
def _description_empty(w: Workspace) -> str:
    lab = w.lab("06")
    w.edit(lab / "starter.py", 'PREDICTION = ""', 'PREDICTION = "a"')
    return w.python(lab / "check.py", "--only", "1", "--replay", fixtures="none")


@trigger("06", "holds a colon followed by a space",
         "CHECKPOINT FAILED [06.1]", "holds a colon followed by a space, which YAML reads as a new key",
         how="`check.py --only 1` on the starter, with a description in `SKILL.md` that holds `: ` and no quotes")
def _description_unquoted(w: Workspace) -> str:
    lab = w.lab("06")
    w.edit(lab / "starter.py", 'PREDICTION = ""', 'PREDICTION = "a"')
    w.edit(lab / "little-pika-returns" / "SKILL.md",
           'description: ""   # TODO 1: what this skill does and when Claude should use it',
           "description: Little Pika Gear Co. returns: use when a customer asks to return something")
    return w.python(lab / "check.py", "--only", "1", "--replay", fixtures="none")


@trigger("06", "has no attribute 'display_title'",
         "AttributeError: 'Skill' object has no attribute 'display_title'", "'latest_version'",
         how="`solution.py` in replay, with `upload_skill()` reading the beta names `display_title`, then `latest_version`, "
             "from the upload's reply (one run each)")
def _beta_names(w: Workspace) -> str:
    outputs = []
    for name in ("display_title", "latest_version"):
        lab = w.lab("06")
        solution = lab / f"solution_{name}.py"
        shutil.copy(lab / "solution.py", solution)
        w.edit(solution, "(version {skill.latest_version_id})", "(version {skill." + name + "})")
        outputs.append(w.python(solution, "--replay"))
    return "\n".join(outputs)


@trigger("06", "Lab 06 cannot run with LAB_PROVIDER=bedrock",
         "Lab 06 cannot run with LAB_PROVIDER=bedrock",
         how="`solution.py` in live mode with `LAB_PROVIDER=bedrock` and no AWS settings (the network blocked, `.env` not read)")
def _bedrock(w: Workspace) -> str:
    return w.python(w.lab("06") / "solution.py", live=True, LAB_PROVIDER="bedrock")


@trigger("06", "There is no recording for this step yet (lab06-upload.json)",
         "There is no recording for this step yet (lab06-upload.json)",
         how="`check.py --solution --replay` with replay pointed at an empty folder")
def _no_upload_recording(w: Workspace) -> str:
    return w.python(w.lab("06") / "check.py", "--solution", "--replay", fixtures="none")


# The shared rows (LAB_SPEC.md section 2.6)


@trigger(SHARED, "`uv: command not found` (bash)", "uv: command not found",
         how="`bash -c 'uv --version'` with an empty PATH (the PowerShell form needs Windows and is not run)")
def _no_uv(w: Workspace) -> str:
    bash = shutil.which("bash")
    if not bash:
        return "(bash is not installed on this machine, so this row could not be triggered)"
    empty_path = w.root / "empty-path"
    empty_path.mkdir()
    return w.command([bash, "-c", "uv --version"], w.env(PATH=str(empty_path)))


@trigger(SHARED, "`ModuleNotFoundError: No module named 'labkit'`", "ModuleNotFoundError: No module named 'labkit'",
         how="lab 01's `starter.py` run by a Python that skips its installed packages (`python -S`), the way a plain "
             "`python` outside uv runs it")
def _no_labkit(w: Workspace) -> str:
    return w.command([sys.executable, "-S", str(w.lab("01") / "starter.py")], w.env())


@trigger(SHARED, "is not plain text (it looks like UTF-16", "... is not plain text (it looks like UTF-16 ...)",
         how="labkit's `.env` reader on a `.env` saved as UTF-16 in a temporary folder (the repository's own `.env` is never read)")
def _utf16_dotenv(w: Workspace) -> str:
    folder = w.root / "utf16"
    folder.mkdir()
    return w.snippet("""
        import sys
        from pathlib import Path
        from labkit.config import read_dotenv

        env_file = Path(sys.argv[1]) / ".env"
        env_file.write_bytes("ANTHROPIC_API_KEY=not-a-real-key\\n".encode("utf-16"))
        read_dotenv(env_file)
    """, str(folder), fixtures=None)


@trigger(SHARED, "Replay: `There is no recording for this step yet`", "There is no recording for this step yet",
         how="lab 01's `check.py --solution --replay` with replay pointed at an empty folder")
def _no_recording(w: Workspace) -> str:
    return w.python(w.lab("01") / "check.py", "--solution", "--replay", fixtures="none")


@trigger(SHARED, "Replay: `Your code just made API call N", "Your code just made API call N ... the recording for this step holds M",
         numbers=True,
         how="lab 01's `solution.py --replay` against a copy of its hand-written cassette with the last of its four calls removed")
def _one_call_too_many(w: Workspace) -> str:
    import json

    short = w.root / "short-cassettes"
    short.mkdir()
    cassette = json.loads((HAND_WRITTEN / "lab01.json").read_text(encoding="utf-8"))
    cassette["interactions"] = cassette["interactions"][:-1]
    (short / "lab01.json").write_text(json.dumps(cassette), encoding="utf-8")
    return w.python(w.lab("01") / "solution.py", "--replay", fixtures=short)


@trigger(SHARED, "Replay: `note: API call N", "note: API call N: your request differs from the recorded one", numbers=True,
         how="lab 01's `check.py --solution --replay` with a different system prompt from the one the cassette holds")
def _request_differs(w: Workspace) -> str:
    lab = w.lab("01")
    w.edit(lab / "solution.py", '"Answer in two or three short sentences.\\n"', '"Answer in one short sentence.\\n"')
    return w.python(lab / "check.py", "--solution", "--replay")


@trigger(SHARED, "`SyntaxError` with odd quote marks", from_row=True,
         how="copies of lab 01's files, run one at a time: curly quotes pasted around a string in `starter.py`, a line "
             "indented by mistake in `starter.py`, and a tab in `solution.py` where the block is indented with spaces. "
             "The tab prints `TabError`, an IndentationError under its own name")
def _pasted_code(w: Workspace) -> str:
    runs = []
    for name, old, new in (
        ("curly", 'FOLLOW_UP = "What was my order number?"', "FOLLOW_UP = “What was my order number?”"),
        ("indented", "MAX_TOKENS = 16000", "    MAX_TOKENS = 16000"),
        ("tabs", '    messages.append({"role": "assistant", "content": first.content})',
         '\tmessages.append({"role": "assistant", "content": first.content})'),
    ):
        copy = w.lab("01") / f"starter_{name}.py"
        shutil.copy(w.lab("01") / "solution.py" if name == "tabs" else w.lab("01") / "starter.py", copy)
        w.edit(copy, old, new)
        runs.append(w.python(copy, fixtures=None))
    return "\n".join(runs)


# Reading the tables


def split_cells(line: str) -> list[str]:
    """The cells of one Markdown table row. A | inside backticks belongs to the cell."""
    cells, current, in_code = [], [], False
    for char in line.strip().removeprefix("|").removesuffix("|"):
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    cells.append("".join(current).strip())
    return cells


def table_rows(lines: list[str], first: int, last: int, sheet: str, source: Path) -> list[Row]:
    rows = []
    for number in range(first, last):
        line = lines[number]
        if not line.startswith("|"):
            continue
        cells = split_cells(line)
        if cells[0] == "Symptom" or all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append(Row(sheet, cells[0], tuple(cells), source, number + 1))
    return rows


def sheet_tables(readme: Path, sheet: str) -> tuple[list[Row], list[Row]]:
    """A sheet's own failure rows, and its copy of the shared rows."""
    lines = readme.read_text(encoding="utf-8").splitlines()
    start = next((n for n, line in enumerate(lines) if line.strip() == "## If it fails"), None)
    if start is None:
        return [], []
    end = next((n for n in range(start + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
    shared = next((n for n in range(start, end) if lines[n].startswith(SHARED_HEADING)), end)
    return table_rows(lines, start, shared, sheet, readme), table_rows(lines, shared, end, SHARED, readme)


def spec_shared_rows() -> list[Row]:
    lines = SPEC.read_text(encoding="utf-8").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith("### 2.6 "))
    end = next((n for n in range(start + 1, len(lines)) if lines[n].startswith("### ")), len(lines))
    return table_rows(lines, start, end, SHARED, SPEC)


# Matching


def pattern(quote: str, numbers: bool) -> re.Pattern:
    """A quote as a regular expression: any run of spaces matches any whitespace, and "..." matches what was left out."""
    pieces = []
    for piece in quote.split("..."):
        words = []
        for word in piece.split():
            escaped = re.escape(word)
            if numbers:
                escaped = re.sub(r"(?<![A-Za-z])[NM](?![A-Za-z])", r"\\d+", escaped)
            words.append(escaped)
        if words:
            pieces.append(r"\s+".join(words))
    return re.compile(r"(?s:.{0,800}?)".join(pieces))


def without_source_lines(output: str) -> str:
    """The output without the lines of source code a traceback quotes.

    A traceback prints each frame's code, and that code holds the message text itself, as in
    raise ToolError(f"Path must start with /memories, got: {path}"). A quote must match what
    was printed as the error, never the code that would print it.
    """
    frame = re.compile(r'^(?P<lead>[ |+]*)File "[^"]*", line \d+')  # exception groups indent frames with | marks
    kept, source = [], None
    for line in output.splitlines():
        found = frame.match(line)
        if found:
            source = found.group("lead") + "  "  # the frame's code, and any ^^^ marks under it, sit two spaces deeper
            continue
        if source is not None and line.startswith(source):
            continue
        source = None
        kept.append(line)
    return "\n".join(kept)


def excerpt(output: str, match: re.Match, most: int = 4) -> list[str]:
    """The printed lines a match spans, at most `most` of them."""
    start = output.rfind("\n", 0, match.start()) + 1
    end = output.find("\n", match.end())
    lines = output[start: end if end != -1 else len(output)].splitlines()
    if len(lines) > most:
        lines = lines[:2] + ["..."] + lines[-1:]
    return [line if len(line) <= 300 else line[:297] + "..." for line in lines]


def scrubber(root: Path) -> Callable[[str], str]:
    """Replace this machine's paths, so the report holds no local path."""
    places = {str(root): "<tmp>", os.path.realpath(root): "<tmp>", str(REPO): "<repo>",
              os.path.realpath(sys.base_prefix): "<python>", sys.base_prefix: "<python>",
              tempfile.gettempdir(): "<tmp>", os.path.realpath(tempfile.gettempdir()): "<tmp>", str(Path.home()): "~"}
    ordered = sorted(places.items(), key=lambda item: len(item[0]), reverse=True)
    leftover = re.compile(r"(?:/Users|/home|/private|/var/folders)/[^\s'\"),]*|[A-Za-z]:\\Users\\[^\s'\"),]*")

    def scrub(text: str) -> str:
        for place, name in ordered:
            if place and len(place) > 3:
                text = text.replace(place, name)
        return leftover.sub("<path>", text)

    return scrub


def run_trigger(result: Result, keep: bool) -> Result:
    found = result.trigger
    root = Path(tempfile.mkdtemp(prefix="verify-failures-"))
    try:
        try:
            output = found.run(Workspace(root))
        except Exception as error:  # noqa: BLE001  (a trigger that cannot set itself up is reported, not raised)
            result.kind, result.note = "failed", f"the trigger could not run: {type(error).__name__}: {error}"
            return result
        scrub = scrubber(root)
        printed = without_source_lines(output)
        for quote in result.quotes:
            match = pattern(quote, found.numbers).search(printed)
            if not match:
                result.missing.append(quote)
                continue
            for line in excerpt(printed, match):
                if scrub(line) not in result.excerpt:
                    result.excerpt.append(scrub(line))
        if result.missing:
            result.kind = "failed"
            tail = [scrub(line) for line in output.strip().splitlines()[-12:]]
            result.note = "printed, last lines:\n" + "\n".join(tail)
        else:
            result.kind = "matched"
        return result
    finally:
        if not keep:
            shutil.rmtree(root, ignore_errors=True)


# The run


def classify(row: Row) -> Result:
    for found in TRIGGERS:
        if found.sheet == row.sheet and found.key in row.symptom:
            quotes = quoted_outside_parentheses(row.symptom) if found.from_row else found.quotes
            absent = [quote for quote in quotes if f"`{quote}`" not in row.symptom]
            if absent or not quotes:
                what = f"no longer quotes {absent[0]!r}" if absent else "quotes no message"
                return Result(row, "failed", f"the row {what}; update the sheet or this script", found)
            return Result(row, "pending", trigger=found, quotes=quotes)
    lowered = row.symptom.lower()
    if "observed offline" in lowered:
        return Result(row, "unclassified", "the row says it was observed offline, and this script has no trigger for it")
    if any(marker in lowered for marker in EXPECTED_MARKERS):
        return Result(row, "expected")
    for sheet, key, kind in NOT_RUN:
        if sheet == row.sheet and key in row.symptom:
            return Result(row, kind)
    return Result(row, "unclassified", "this script has no trigger and no reason to leave the row out; add one")


def label(row: Row, width: int = 110) -> str:
    text = " ".join(row.symptom.split())
    return text if len(text) <= width else text[: width - 3] + "..."


def versions() -> str:
    found = []
    for name in ("anthropic", "mcp", "claude-agent-sdk"):
        try:
            found.append(f"{name} {version(name)}")
        except PackageNotFoundError:
            found.append(f"{name} not installed")
    return ", ".join(found)


def report(results: list[Result], titles: dict[str, str], copies: list[str], output: Path) -> None:
    counts = {kind: sum(1 for r in results if r.kind == kind) for kind in ("matched", "failed", "expected", "api", "words", "unclassified")}
    lines = [
        "# Captured failure messages",
        "",
        "Written by `scripts/verify_failures.py` (`make verify-failures`). Do not edit it by hand: run the script again.",
        "",
        f"Run on {date.today().isoformat()}, {platform.system()}, Python {platform.python_version()}, {versions()}. "
        "Every run below was offline: no API key, the network blocked inside each run, and the repository's `.env` never read. "
        "Where a run needed replies from the API, they came from the hand-written test cassettes in `tests/fixtures/labs/`, "
        "which were written by hand and never recorded, unless its How line says it replayed the lab's own recording. "
        "Paths are shortened to `<repo>`, `<tmp>`, `<python>`, and `~`.",
        "",
        f"Triggered: {counts['matched'] + counts['failed']} rows, {counts['matched']} of them printed what the sheet quotes. "
        f"Not run: {counts['expected']} rows marked expected, not yet observed; {counts['api']} that need the API or the "
        f"network; {counts['words']} that describe a symptom in words. Unaccounted for: {counts['unclassified']}.",
        "",
        "Rows that need the live API are listed and never run here. They stay marked expected, not yet observed, "
        "until a live run triggers them and someone saves what it printed.",
        "",
        "Where a row names Amazon Bedrock, its facts were written from the documentation. Nothing in this report, "
        "and nothing else in this repository, has been run against a live AWS account.",
    ]
    for sheet in sorted({r.row.sheet for r in results}, key=lambda s: (s == SHARED, s)):
        rows = [r for r in results if r.row.sheet == sheet]
        lines += ["", f"## {titles.get(sheet, sheet)}", ""]
        if sheet == SHARED:
            lines += [f"From LAB_SPEC.md section 2.6. {copies[0]}" if copies else "From LAB_SPEC.md section 2.6.", ""]
        lines += ["| Row | Result |", "| --- | --- |"]
        for r in rows:
            outcome = {"matched": "captured; matches the sheet", "failed": "**does not match**",
                       "unclassified": "**not accounted for**"}.get(r.kind, WHY_NOT.get(r.kind, r.kind))
            lines.append(f"| {label(r.row).replace('|', chr(92) + '|')} | {outcome} |")
        for r in rows:
            if r.trigger is None and r.kind != "unclassified":
                continue
            lines += ["", f"### {label(r.row, 90)}", ""]
            if r.trigger:
                lines.append(f"How: {r.trigger.how}.")
            if "observed" in r.row.symptom and any(m in r.row.symptom.lower() for m in EXPECTED_MARKERS):
                lines.append("Part of this row is marked expected, not yet observed; only the quoted text was captured here.")
            if r.missing:
                lines.append("Not printed: " + "; ".join(f"`{quote}`" for quote in r.missing))
            if r.note:
                lines += ["", "```text", r.note, "```"]
            if r.excerpt:
                lines += ["", "Captured:", "", "```text", *r.excerpt, "```"]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Trigger the offline failure rows of every lab sheet and check the quotes.")
    parser.add_argument("--sheets", nargs="+", metavar="NN", help="only these sheets: 00 to 06, and shared for the setup rows")
    parser.add_argument("--list", action="store_true", help="say how each row is handled, and run nothing")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help=f"where to write the report (default {DEFAULT_OUTPUT.relative_to(REPO)})")
    parser.add_argument("--jobs", type=int, default=4, help="how many triggers run at once")
    parser.add_argument("--keep", action="store_true", help="keep each trigger's temporary folder, to look at afterwards")
    args = parser.parse_args(argv)

    readmes = {path.parent.name[:2]: path for path in sorted(LABS.glob("[0-9][0-9]-*/README.md"))}
    titles = {sheet: path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip() for sheet, path in readmes.items()}
    titles[SHARED] = "Setup, keys, and network (every sheet)"
    wanted = set(args.sheets or [*readmes, SHARED])

    rows: list[Row] = []
    problems: list[str] = []
    shared = spec_shared_rows()
    copies_checked = 0
    for sheet, readme in readmes.items():
        own, copy = sheet_tables(readme, sheet)
        if sheet in wanted:
            rows += own
        if not copy:
            problems.append(f"labs/{readme.parent.name}/README.md has no '{SHARED_HEADING}' table")
            continue
        copies_checked += 1
        if [r.cells for r in copy] != [r.cells for r in shared]:
            differs = next((n for n, (a, b) in enumerate(zip(copy, shared), start=1) if a.cells != b.cells), min(len(copy), len(shared)) + 1)
            problems.append(f"labs/{readme.parent.name}/README.md: its '{SHARED_HEADING}' table differs from LAB_SPEC.md 2.6 at row {differs}")
    if SHARED in wanted:
        rows += shared

    results = [classify(row) for row in rows]
    used = {(r.trigger.sheet, r.trigger.key) for r in results if r.trigger}
    for found in TRIGGERS:
        if found.sheet in wanted and (found.sheet, found.key) not in used:
            problems.append(f"no row in sheet {found.sheet} holds {found.key!r} any more; update this script")

    if args.list:
        for r in results:
            how = r.trigger.how if r.trigger else WHY_NOT.get(r.kind, r.note)
            print(f"{r.row.sheet:6}  {'run' if r.kind == 'pending' else r.kind:12}  {label(r.row, 70)}\n        {how}")
        for problem in problems:
            print(f"PROBLEM  {problem}")
        return 1 if problems or any(r.kind in ("failed", "unclassified") for r in results) else 0

    pending = [r for r in results if r.kind == "pending"]
    print(f"Triggering {len(pending)} rows offline ({args.jobs} at a time). Each run uses a copy of labs/ in a temporary folder.", flush=True)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for done in pool.map(lambda r: run_trigger(r, args.keep), pending):
            status = "ok" if done.kind == "matched" else "FAILED"
            print(f"{status:7} {done.row.sheet:6}  {label(done.row, 90)}", flush=True)
            for quote in done.missing:
                print(f"            not printed: {quote}")
            if done.kind == "failed" and not done.missing:
                print(f"            {done.note}")

    copies = [f"All {copies_checked} sheets reproduce these rows as written there."] if copies_checked == len(readmes) and not any("differs" in p for p in problems) else []
    report(results, titles, copies, args.output)

    for r in results:
        if r.kind in ("failed", "unclassified") and not any(r is ran for ran in pending):
            print(f"FAILED  {r.row.sheet:6}  {label(r.row, 90)}\n            {r.note}")
    for problem in problems:
        print(f"PROBLEM {problem}")
    bad = [r for r in results if r.kind in ("failed", "unclassified")]
    counts = {kind: sum(1 for r in results if r.kind == kind) for kind in ("matched", "expected", "api", "words")}
    print(f"\n{counts['matched']} of {len(pending)} triggered rows printed what the sheet quotes. Not run: {counts['expected']} expected, "
          f"not yet observed; {counts['api']} need the API or the network; {counts['words']} describe a symptom in words.")
    print(f"Report: {args.output.resolve().relative_to(REPO) if args.output.resolve().is_relative_to(REPO) else args.output}")
    return 1 if bad or problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
