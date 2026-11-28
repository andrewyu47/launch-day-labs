"""The demo: one customer's story through all six labs.

    uv run python demo/demo.py                 live: each step calls the Claude API with your key
    uv run python demo/demo.py --replay        no key and no network: each step answers from its recording
    uv run python demo/demo.py --no-pause      run straight through, without waiting for Enter
    uv run python demo/demo.py --steps 4 5 6   only some of the steps
    uv run python demo/demo.py --record        maintainers: live, and save each step's replies in demo/fixtures/

Sam Okafor, customer C-200 of Little Pika Gear Co., asks about his order and his boots, then
asks to return a jacket. The shop, Sam, and all of the shop's data are invented. Each step
runs the finished file of one lab, its solution.py, so the demo shows exactly what the labs
build. Before each step the demo prints a line for the presenter to say and waits for Enter.
A step that fails prints why, and the demo goes on to the next one.

Replay answers each step from its recording in demo/fixtures/, one file per step, and each
step prints the date its replies were recorded. A maintainer makes the recordings by running
this file with --record and a key. If a step's recording is missing, --replay says so for
that step and goes on.

A live run costs about $0.22 at list prices. That figure is computed from the token counts
the API reported in the one run recorded on 2026-11-27 (LAB_SPEC.md section 5.8 has the
table). It is an estimate of the bill, not a bill, and another run can differ.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

# labkit reads --replay from the command line before it loads .env, so replay never loads a key.
from labkit import captured_requests, leaf_exception, make_client, mode
from labkit.replay import HAND_WRITTEN, ReplayError, pending_path, replay_fixture, replay_warnings

ROOT = Path(__file__).resolve().parent.parent
LABS = ROOT / "labs"
FIXTURES = Path(__file__).resolve().parent / "fixtures"  # one recording per step: demo-step1.json and so on

SAM_FIRST ="Hi, I'm Sam Okafor. My order number is PK-1004. Please keep it in mind."
SAM_RETURN = "Hi, it's Sam Okafor. I'd like to return the rain jacket from order PK-1003. Can I?"

RULE = "-" * 72
_TEMPORARY: list[Path] = []  # folders this run made (a memory folder, a skill id file); removed at the end


class StepProblem(Exception):
    """The step ran, but the thing it is there to show did not happen."""


# Helpers


def solution(lab: str):
    """Import one lab's finished file, labs/<lab>/solution.py, without running its __main__ block."""
    path = LABS / lab / "solution.py"
    spec = importlib.util.spec_from_file_location(f"demo_lab{lab[:2]}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def temporary_folder(prefix: str) -> Path:
    folder = Path(tempfile.mkdtemp(prefix=prefix))
    _TEMPORARY.append(folder)
    return folder


def bodies_since(count: int) -> list[dict]:
    """The body of every request a labkit client sent after the first `count` requests of this run."""
    return [request["body"] or {} for request in captured_requests()[count:]]


def json_lines(printed: list[str]) -> list[dict]:
    """Every line of container output that parses as a JSON object."""
    rows = []
    for text in printed:
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def shown(path: Path) -> str:
    """A path relative to the repository when it is inside it."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


# The six steps. Each one sets the lab's fixture to this step's own recording, then calls the
# lab's own functions, so the requests come from the code the labs teach.


def step_stateless(fixture: Path) -> None:
    """Step 1, lab 01: a follow-up question sent without the history, then with it."""
    lab = solution("01-first-call")
    lab.FIXTURE = fixture  # this step's recording
    lab.FIRST = SAM_FIRST  # Sam's order number; the lab itself uses another customer's
    count = len(captured_requests())
    lab.main([])  # lab 01's own run: forgetful(), then remembering()
    sizes = [len(body.get("messages") or []) for body in bodies_since(count)]
    print(f"Messages in each request: {', '.join(map(str, sizes))}. Only the last one resent the history.")
    if sizes[-1:] != [3]:
        raise StepProblem(f"the last request held {sizes[-1:] or 'no'} messages, not 3")


def step_tools(fixture: Path) -> None:
    """Step 2, lab 02: Claude asks for lookups, and our code runs them."""
    lab = solution("02-first-tool")
    result = lab.answer(make_client(fixture), lab.QUESTION)  # lab 02's loop; the [your code] lines are our code running
    print(result["answer"])
    ran = ", ".join(f"{name}({', '.join(map(repr, tool_input.values()))})" for name, tool_input in result["tool_calls"])
    print(f"API calls: {result['api_calls']}. Our code ran: {ran or 'nothing'}.")
    if ("lookup_order", {"order_id": "PK-1004"}) not in result["tool_calls"]:
        raise StepProblem("Claude answered without asking our code to look up PK-1004. Run the step again")


def step_memory(fixture: Path) -> None:
    """Step 3, lab 03: session 1 saves Sam's size in a file; session 2 starts empty and reads it back."""
    lab = solution("03-memory")
    lab.MEMORY_ROOT = temporary_folder("pika-demo-memory-")  # an empty memory folder for this run
    lab.FIXTURES = {"session1": fixture, "session2": fixture}  # both sessions answer from this step's one recording
    print("Session 1: Sam asks the assistant to remember his size.")
    first = lab.session("session1", lab.CUSTOMER, lab.SESSION_1)
    print(first["answer"])
    folder = lab.MEMORY_ROOT / lab.CUSTOMER / "memories"
    notes = [path for path in sorted(folder.rglob("*")) if path.is_file() and path.read_text(encoding="utf-8").strip()]
    if not notes:
        raise StepProblem("session 1 saved no memory file, so session 2 has nothing to read back. Run the step again")
    for path in notes:
        print(f"The memory file our code wrote: {path}")
        for line in path.read_text(encoding="utf-8").splitlines():
            print(f"    {line}".rstrip())
    print("Session 2: a new conversation, with a new message list.")
    count = len(captured_requests())
    second = lab.session("session2", lab.CUSTOMER, lab.SESSION_2)
    print(second["answer"])
    opening = bodies_since(count)[0].get("messages") or []
    print(f"Session 2's first request held {len(opening)} message. The size came back in a tool result from our code.")
    if len(opening) != 1:
        raise StepProblem(f"session 2's first request held {len(opening)} messages, not 1")


def step_mcp(fixture: Path) -> None:
    """Step 4, lab 04: the same question, with the tools behind a local MCP server."""
    lab = solution("04-mcp-server")
    lab.FIXTURE = fixture  # this step's recording; the MCP server itself always runs for real
    count = len(captured_requests())
    result = lab.main([])  # lab 04's own run: starts shop_server.py over stdio, then lab 02's loop
    names = sorted({str(tool.get("name")) for body in bodies_since(count) for tool in body.get("tools") or []})
    print(f"Tools in the requests to the Claude API: {', '.join(names)}. Our program made {len(result['mcp_calls'])} MCP calls.")
    if not result["mcp_calls"]:
        raise StepProblem("Claude answered without a tool call, so the MCP server was never used. Run the step again")


def step_agent(fixture: Path) -> None:
    """Step 5, lab 05: the same question again, with the Agent SDK running the loop."""
    try:
        lab = solution("05-agent-sdk")
    except ModuleNotFoundError as missing:
        if missing.name != "claude_agent_sdk":
            raise
        raise StepProblem("this step needs the Agent SDK. Install it once with: uv sync --extra agent") from None
    lab.FIXTURE = fixture  # this step's recording
    summary = lab.main([])  # lab 05's own run: prints each [agent] line, how the run ended, and the answer
    if summary["subtype"] != "success":
        raise StepProblem(f"the agent's run ended with {summary['subtype']!r}, not 'success'")


def step_skill(fixture: Path) -> None:
    """Step 6, lab 06: a return question, answered with the uploaded skill."""
    lab = solution("06-skills")
    lab.refuse_on_bedrock()  # skills are not on Amazon Bedrock; this stops with the lab's own message
    lab.SKILL_ID_FILE = temporary_folder("pika-demo-skill-") / ".skill_id"  # the lab's own .skill_id stays as it is
    if mode() != "replay":
        lab.refresh_snapshot()  # the skill's copy of the shop data, as lab 06 does before each upload
    client = make_client(fixture)
    skill_id = lab.upload_skill(client)
    try:
        print("Server-side steps take time. In the run recorded on 2026-11-27 each question came back within about 12 seconds. Allow a minute or more (an estimate).")
        result = lab.ask_with_skill(client, skill_id, SAM_RETURN)
        lab.show(result)  # each [container] line is a command Claude ran on Anthropic's side
    finally:
        if mode() != "replay":
            lab.delete_skill(client, skill_id)  # a live demo leaves no skill behind
    verdicts = [row for row in json_lines(result["stdout"]) if row.get("sku") == "JKT-RAIN-M-BLU"]
    if not verdicts:
        raise StepProblem("the container never ran check_return.py for the rain jacket. Run the step again")
    verdict = verdicts[-1]
    reasons = "; ".join(verdict.get("reasons") or []) or "no reason given"
    print(f"The skill's script decided, not the prompt. Can it come back: {'yes' if verdict.get('eligible') else 'no'} ({reasons}).")


STEPS = [
    {
        "number": 1, "title": "Stateless", "lab": "01-first-call", "run": step_stateless,
        "say": "A plain call carries no conversation state. Watch the request grow because we resend the history.",
        "sam": f'"{SAM_FIRST}" Then, in a second call: "What was my order number?"',
    },
    {
        "number": 2, "title": "Tools", "lab": "02-first-tool", "run": step_tools,
        "say": "Claude asks, our code looks it up. Here is our code running.",
        "sam": '"Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"',
    },
    {
        "number": 3, "title": "Memory", "lab": "03-memory", "run": step_memory,
        "say": "New session, empty history. The preference comes back from a file we control.",
        "sam": 'He gives his boot size in session 1. In session 2: "Are the Scree boots in my size in stock?"',
    },
    {
        "number": 4, "title": "MCP", "lab": "04-mcp-server", "run": step_mcp,
        "say": "Same tools, now behind an MCP server any MCP host can use. The model sees plain tools.",
        "sam": "The question from step 2 again, answered through the MCP server.",
    },
    {
        "number": 5, "title": "Agent", "lab": "05-agent-sdk", "run": step_agent,
        "say": "No loop code. The Agent SDK runs the same loop.",
        "sam": "The question from step 2 again, answered by an agent.",
    },
    {
        "number": 6, "title": "Skill", "lab": "06-skills", "run": step_skill,
        "say": "The return procedure is a folder. Claude opened it only when the question needed it.",
        "sam": f'"{SAM_RETURN}" The jacket was delivered 48 days ago.',
    },
]


# Running the demo


def fixture_for(number: int) -> Path:
    return FIXTURES / f"demo-step{number}.json"


def where_replies_come_from(number: int) -> str:
    """One line for the presenter: live, recorded on a date, written by hand for tests, or missing."""
    fixture = fixture_for(number)
    current = mode()
    if current == "live":
        return "live, from the Claude API"
    if current == "record":
        return f"live, from the Claude API, saved to {shown(fixture)} when the step finishes"
    source = replay_fixture(fixture)  # the repository's tests point this at hand-written data
    if not source.exists():
        return f"none: no recording at {shown(source)}"
    try:
        recorded_at = str(json.loads(source.read_text(encoding="utf-8")).get("recorded_at", ""))
    except ValueError:
        return f"{shown(source)}, which is not a readable recording"
    if recorded_at == HAND_WRITTEN:
        return f"written by hand for testing and never recorded ({shown(source)})"
    return f"recorded on {recorded_at[:10] or 'an unknown date'} ({shown(source)})"


def reason_for(error: BaseException) -> str:
    if isinstance(error, (ReplayError, StepProblem)):
        return str(error)
    if isinstance(error, SystemExit):
        return str(error.code) if isinstance(error.code, str) else f"it stopped with exit code {error.code}"
    if isinstance(error, NotImplementedError):
        return f"NOT YET: {error}"
    return f"{type(error).__name__}: {error}"


def wait_for_enter() -> None:
    try:
        input("Press Enter to run this step. ")
    except EOFError:  # no keyboard, for example when the output is piped: carry on
        print()


def run_step(step: dict, pause: bool) -> str | None:
    """Print the presenter's lines, run one step, and return None when it finished, or why it did not."""
    number, fixture = step["number"], fixture_for(step["number"])
    print(f"\n{RULE}\nStep {number} of {len(STEPS)}: {step['title']} (lab {step['lab'][:2]}, labs/{step['lab']}/solution.py)\n{RULE}")
    print(f'Say: "{step["say"]}"')
    print(f"Sam: {step['sam']}")
    print(f"Replies: {where_replies_come_from(number)}")
    if pause:
        wait_for_enter()
    print(flush=True)
    if mode() == "record":
        pending_path(fixture).unlink(missing_ok=True)  # never promote a recording left by an earlier run
    notes_before = len(replay_warnings())
    try:
        step["run"](fixture)
    except (Exception, SystemExit) as raised:  # noqa: BLE001  (a failed step is reported, and the demo goes on)
        error = leaf_exception(raised)
        if isinstance(error, KeyboardInterrupt):
            raise error from None
        if os.environ.get("LAB_TRACEBACK"):
            traceback.print_exception(error)
        reason = reason_for(error)
        print(f"STEP {number} DID NOT FINISH: {reason}")
        print("The demo goes on to the next step.")
        return reason
    finally:
        sys.stdout.flush()
        for note in replay_warnings()[notes_before:]:
            print(f"note: {note}")
    if mode() == "record":
        pending = pending_path(fixture)
        if pending.exists():
            os.replace(pending, fixture)
            print(f"Saved this step's recording: {shown(fixture)}")
        else:
            print("This step saved no recording.")
    return None


def banner(selected: list[dict]) -> None:
    print("Little Pika Gear Co.: one customer's story through the labs. Sam Okafor (C-200) is the customer.")
    print("The shop, Sam, and all of the shop's data are invented.")
    current = mode()
    if current == "replay":
        print("Mode: replay. No key and no network: each step answers from its recording, and the labs' own code builds the requests.")
    elif current == "record":
        print("Mode: record. Each step calls the Claude API live and saves its replies in demo/fixtures/ when it finishes.")
    else:
        print("Mode: live. Each step calls the Claude API with your key. A whole run costs about $0.22 at list prices, "
              "by the token counts of the one run recorded on 2026-11-27 (an estimate).")
        if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
            print("Note: no ANTHROPIC_API_KEY is set in this shell or in .env, so the live steps will stop with an error.")
            print("Step 5 is the exception: if this machine is signed in to Claude Code, the agent can run on that login, "
                  "and the usage goes to that account.")
    if len(selected) < len(STEPS):
        print(f"Steps in this run: {', '.join(str(step['number']) for step in selected)}.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The Little Pika Gear Co. demo: one customer through all six labs.")
    parser.add_argument("--replay", action="store_true", help="answer from recordings, with no key and no network (same as LAB_REPLAY=1)")
    parser.add_argument("--no-pause", action="store_true", help="run every step without waiting for Enter")
    parser.add_argument("--steps", type=int, nargs="+", metavar="N", help="run only these steps, such as --steps 4 5 6")
    parser.add_argument("--record", action="store_true", help="maintainers: call the API live and save each step's replies in demo/fixtures/")
    args = parser.parse_args(argv)
    if args.replay:
        os.environ["LAB_REPLAY"] = "1"
    if args.record:
        os.environ["LAB_RECORD"] = "1"
    mode()  # stops here, with labkit's message, when both --replay and --record are on

    wanted = set(args.steps or [step["number"] for step in STEPS])
    unknown = sorted(wanted - {step["number"] for step in STEPS})
    if unknown:
        parser.error(f"there is no step {', '.join(map(str, unknown))}; the steps are 1 to {len(STEPS)}")
    selected = [step for step in STEPS if step["number"] in wanted]

    banner(selected)
    unfinished: list[tuple[int, str]] = []
    try:
        for step in selected:
            reason = run_step(step, pause=not args.no_pause)
            if reason is not None:
                unfinished.append((step["number"], reason))
    except KeyboardInterrupt:
        print("\nThe demo was stopped.")
        return 130
    finally:
        for folder in _TEMPORARY:
            shutil.rmtree(folder, ignore_errors=True)

    print(f"\n{RULE}")
    print(f"Steps finished: {len(selected) - len(unfinished)} of {len(selected)}.")
    if unfinished and mode() == "replay" and all("no recording" in reason for _, reason in unfinished):
        print("No step that ran has a recording. With a key, run the demo live: uv run python demo/demo.py")
    else:
        for number, reason in unfinished:
            print(f"    Step {number} did not finish: {reason[:200]}")
    return 1 if unfinished else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
