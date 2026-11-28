"""Lab 04 starter: the shop assistant, with its tools behind a local tool server.

Run it:    uv run python labs/04-mcp-server/starter.py
Check it:  uv run python labs/04-mcp-server/check.py

The shop, Little Pika Gear Co., and its data are invented. The async code in
this file is provided. You write TODO 1 in my_server.py, then TODO 2 and TODO 3
here. Each one is one to three lines. The lab sheet is README.md in this folder.
"""

PREDICTION = ""  # set to "a", "b" or "c" before you run check.py

import argparse
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

from labkit import make_async_client, model, run_async

FIXTURE = Path(__file__).parent / "fixtures" / "lab04.json"  # what --replay answers from
SERVER = Path(__file__).parent / "my_server.py"  # your server (TODO 1 is in that file)
MAX_TOKENS = 16000  # a cap, not a target: you pay for the tokens Claude writes, not for the cap
SYSTEM = (
    "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
    "Answer in two or three short sentences. Use the tools to look things up instead of guessing.\n"
    "If you cannot find something, say so and ask for the order id."
)
QUESTION = "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"
MCP_CALLS = []  # recorded_call() appends (name, input) here for every call your program makes to the server


def to_claude_tool(mcp_tool) -> dict:
    """Turn one tool from the server's list into a tool definition for the Messages API."""
    # TODO 2: return a dict with the keys a Messages API tool definition needs: the ones lab 02's
    # TOOLS used, apart from "strict". Read each value from the matching field of mcp_tool.
    raise NotImplementedError("TODO 2: build a Messages API tool definition from one of the server's tools")


async def call_over_mcp(mcp_client, name: str, tool_input: dict) -> dict:
    """Ask the server to run one tool. Shape its reply as a tool_result block, without the tool_use_id."""
    # TODO 3: await the call on mcp_client for this tool name and input. Join the text parts of
    # the reply into one string. Return a tool_result dict, with is_error taken from the reply.
    raise NotImplementedError("TODO 3: call the tool on the server and return a tool_result dict")


async def recorded_call(mcp_client, block) -> dict:
    """Provided. Make the MCP call for one tool_use block, and keep a record of it."""
    MCP_CALLS.append((block.name, block.input))
    print(f"[mcp] call_tool {block.name} {block.input}")
    result = await call_over_mcp(mcp_client, block.name, block.input)
    if result.get("is_error"):
        print(f"[mcp] the server answered with an error: {result.get('content')}")
    return {"tool_use_id": block.id, **result}


def stop_unless_expected(response) -> None:
    """Provided. Raise when Claude stopped for a reason this loop does not handle."""
    if response.stop_reason in ("end_turn", "tool_use"):
        return
    raise RuntimeError(
        f"Claude stopped with stop_reason={response.stop_reason!r}, which this loop does not handle. "
        "refusal: read response.stop_details. max_tokens: raise MAX_TOKENS."
    )


async def answer(question: str, max_turns: int = 6) -> dict:
    """Provided. Lab 02's loop with one change: the tools, and their results, come from the server."""
    server = StdioServerParameters(
        command=sys.executable,  # the same Python that runs this file
        args=[str(SERVER)],
        # The server process does not inherit your environment. Name what it should get.
        env={"LAB_REPLAY": os.environ.get("LAB_REPLAY", "")},
    )
    api_client = make_async_client(FIXTURE)

    async with Client(server) as mcp_client:  # starts the server process and connects to it
        name = mcp_client.server_info.name if mcp_client.server_info else "the server"
        print(f"[mcp] connected to {name} over stdio (protocol {mcp_client.protocol_version})")
        listed = await mcp_client.list_tools()
        tools = [to_claude_tool(tool) for tool in listed.tools]
        print("[mcp] tools: " + ", ".join(tool["name"] for tool in tools))

        messages = [{"role": "user", "content": question}]
        tool_results = []
        for api_calls in range(1, max_turns + 1):
            response = await api_client.messages.create(
                model=model(), max_tokens=MAX_TOKENS, system=SYSTEM, tools=tools, messages=messages
            )
            print(f"[api] call {api_calls} -> stop_reason={response.stop_reason}")
            stop_unless_expected(response)
            if response.stop_reason == "end_turn":
                return {
                    "answer": "".join(block.text for block in response.content if block.type == "text"),
                    "api_calls": api_calls,
                    "mcp_calls": list(MCP_CALLS),
                    "tool_names": [tool["name"] for tool in tools],
                    "tool_results": tool_results,
                }
            results = [await recorded_call(mcp_client, block) for block in response.content if block.type == "tool_use"]
            tool_results += results
            messages += [
                {"role": "assistant", "content": response.content},  # unchanged, thinking blocks included
                {"role": "user", "content": results},  # every result in one message
            ]
    raise RuntimeError(f"No final answer after {max_turns} API calls. Read the stop_reason lines above.")


def main(argv: list[str]) -> dict:
    """Provided. Ask the assistant one question and print its answer."""
    parser = argparse.ArgumentParser(description="Ask the Little Pika Gear Co. assistant one question.")
    parser.add_argument("question", nargs="?", default=QUESTION, help="a question of your own (live runs only)")
    args, _ = parser.parse_known_args(argv)  # leaves labkit's --replay flag alone
    question = args.question
    replaying = os.environ.get("LAB_REPLAY", "").strip().lower() in ("1", "true", "yes", "on")
    if replaying and question != QUESTION:
        print("Replay answers only the recorded question. Run without --replay to ask your own.")
        question = QUESTION
    result = run_async(answer, question)
    print(result["answer"])
    return result


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except NotImplementedError as todo:
        # An open TODO stops the run here and names itself, with no traceback to read.
        raise SystemExit(f"NOT YET: {todo} (in {Path(__file__).name}; did you save the file?)") from None
