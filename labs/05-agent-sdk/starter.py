"""Lab 05 starter: the shop assistant as an agent, built with the Claude Agent SDK.

Run it:    uv run python labs/05-agent-sdk/starter.py
Check it:  uv run python labs/05-agent-sdk/check.py

This lab needs the Agent SDK, once: uv sync --extra agent. The shop, Little Pika Gear Co., and
its data are invented. The async code is provided. You write TODO 1 and TODO 2 in
build_options() and TODO 3 in tool_uses(), each a few lines. The lab sheet is README.md in
this folder.
"""

PREDICTION = ""  # set to "a", "b" or "c" before you run check.py

import argparse
import os
import sys
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ProcessError,
    ResultMessage,
    SystemMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    query,
)

import labkit
from labkit import agent_transport, model, run_async

FIXTURE = Path(__file__).parent / "fixtures" / "lab05.json"  # what --replay answers from
SHOP_SERVER = Path(__file__).parents[1] / "04-mcp-server" / "shop_server.py"  # lab 04's finished server
SYSTEM = (
    "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
    "Answer in two or three short sentences. Use the tools to look things up instead of guessing.\n"
    "If you cannot find something, say so and ask for the order id."
)
PROMPT = "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"


def build_options() -> ClaudeAgentOptions:
    """The agent's settings: the server it may start, the tools it may call, and its limits."""
    # TODO 1: describe one MCP server, named "shop", that the agent starts over stdio. Its command
    #         is the Python that runs this file, and its only argument is the path of SHOP_SERVER,
    #         as a string. Replace the raise below with that dict, and name it `mcp_servers`.
    raise NotImplementedError("TODO 1: in build_options(), describe the shop's MCP server as mcp_servers")

    # TODO 2: list the two shop tools the agent may call without asking, by the full names the
    #         agent knows them by: mcp__<server name>__<tool name>. Replace the raise below with
    #         that list, and name it `allowed_tools`.
    raise NotImplementedError("TODO 2: in build_options(), list the two shop tools in allowed_tools")

    return ClaudeAgentOptions(
        mcp_servers=mcp_servers,  # from TODO 1
        allowed_tools=allowed_tools,  # from TODO 2: these tools run without asking
        model=model(),
        system_prompt=SYSTEM,  # a string, so the SDK sends this prompt and not Claude Code's own
        tools=[],  # no built-in tools; also turns tool search off, so your two MCP tools load up front
        strict_mcp_config=True,  # only the servers passed here: skips ~/.claude.json, .mcp.json, plugin and claude.ai servers
        permission_mode="dontAsk",  # anything not in allowed_tools is denied
        setting_sources=[],  # no user, project, or local settings, CLAUDE.md, or .claude/ skills
        env={"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"},  # auto memory loads regardless of setting_sources
        max_turns=8,  # the run stops after 8 turns
        max_budget_usd=0.50,  # the budget is a client-side estimate; the run stops soon after it
    )


async def run_agent(prompt: str = PROMPT) -> list:
    """Provided. Run the agent on one prompt and return every message it sent, in order.

    Prints one [agent] line for each step, as the message for it arrives.
    """
    options = build_options()
    if os.environ.get("LAB_PROVIDER", "").strip().lower() == "bedrock":  # written from the docs, not run
        region = os.environ.get("LAB_AWS_REGION") or os.environ.get("AWS_REGION")
        if not region:
            raise SystemExit("LAB_PROVIDER=bedrock needs a region: set LAB_AWS_REGION or AWS_REGION.")
        options.env |= {"CLAUDE_CODE_USE_MANTLE": "1", "AWS_REGION": region}  # Claude Code on Bedrock's Mantle endpoint
    replaying = os.environ.get("LAB_REPLAY", "").strip().lower() in ("1", "true", "yes", "on")  # --replay sets this

    messages = []
    try:
        # transport is None when live, so the SDK starts Claude Code itself; only replay and record use one
        async for message in query(prompt=prompt, options=options, transport=agent_transport(FIXTURE, prompt, options)):
            messages.append(message)
            if isinstance(message, SystemMessage) and message.subtype == "init":
                print("[agent] session started, tools: " + (", ".join(message.data.get("tools") or []) or "none"))
                for server in message.data.get("mcp_servers") or []:
                    print(f"[agent] MCP server {server.get('name')}: {server.get('status')}")
            elif isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        print(f"[agent] tool_use {block.name} {block.input}")
            elif isinstance(message, UserMessage) and isinstance(message.content, list):
                for block in message.content:
                    if isinstance(block, ToolResultBlock) and block.is_error:  # from the server, or a denied call
                        print(f"[agent] tool_result is_error=True: {str(block.content)[:160]}")
                    elif isinstance(block, ToolResultBlock):
                        print(f"[agent] tool_result ({'from the recording' if replaying else 'from your MCP server'})")
    except ProcessError:
        # After a result that is an error (error_max_turns, for example), Claude Code exits with an
        # error code and the SDK raises. The ResultMessage that says what went wrong arrived first.
        if not any(isinstance(message, ResultMessage) for message in messages):
            raise
    return messages


def tool_uses(messages: list) -> list[str]:
    """The name of every tool the agent called, in the order it called them."""
    # TODO 3: go through every AssistantMessage in `messages`, and through the blocks in its
    #         content. Return the name of each ToolUseBlock, in the order they appear.
    raise NotImplementedError("TODO 3: in tool_uses(), return the name of every ToolUseBlock, in order")


def summarize(messages: list) -> dict:
    """Provided. What check.py reads, as plain data: the tools the agent called, and how the run ended.

    The stream can also hold message types this lab does not read, such as StreamEvent,
    RateLimitEvent, and ConversationResetMessage. They are skipped.
    """
    result = next((message for message in reversed(messages) if isinstance(message, ResultMessage)), None)
    tool_results = [
        block
        for message in messages
        if isinstance(message, UserMessage) and isinstance(message.content, list)
        for block in message.content
        if isinstance(block, ToolResultBlock)
    ]
    return {
        "tool_uses": tool_uses(messages),
        "tool_results": len(tool_results),
        "answer": getattr(result, "result", None),
        "num_turns": getattr(result, "num_turns", None),
        "cost_usd": getattr(result, "total_cost_usd", None),
        "subtype": getattr(result, "subtype", None),
        "is_error": getattr(result, "is_error", None),
        "usage": getattr(result, "usage", None),
        "model_usage": getattr(result, "model_usage", None),
        "permission_denials": getattr(result, "permission_denials", None),
    }


def main(argv: list[str]) -> dict:
    """Provided. Run the agent on one question, print how the run ended and the answer, and return the summary."""
    parser = argparse.ArgumentParser(description="Lab 05: the shop assistant as an agent.")
    parser.add_argument("question", nargs="?", default=PROMPT, help="a question of your own (live runs only)")
    args, _ = parser.parse_known_args(argv)  # leaves labkit's --replay flag alone
    prompt = args.question
    replaying = os.environ.get("LAB_REPLAY", "").strip().lower() in ("1", "true", "yes", "on")  # --replay sets this
    if replaying and prompt != PROMPT:
        print("Replay answers only the recorded question. Run without --replay to ask your own.")
        prompt = PROMPT

    messages = run_async(run_agent, prompt)
    result = next((message for message in reversed(messages) if isinstance(message, ResultMessage)), None)
    if result is None:
        raise RuntimeError("The agent stopped without a ResultMessage. Read the [agent] lines above.")

    turns = f"{result.num_turns} turn" + ("" if result.num_turns == 1 else "s")
    cost = "cost not reported" if result.total_cost_usd is None else f"about ${result.total_cost_usd:.2f}"
    print(f"[agent] done: {result.subtype} in {turns}, {cost}" + (", is_error=True" if result.is_error else ""))
    usage = result.usage or {}
    meter = f"input_tokens={usage.get('input_tokens')}, output_tokens={usage.get('output_tokens')}"
    for key in ("cache_creation_input_tokens", "cache_read_input_tokens"):
        if usage.get(key):  # shown only when Claude Code used prompt caching
            meter += f", {key}={usage[key]}"
    print(f"[agent] usage: {meter}   (lab 01 printed the same meter)")
    for denial in result.permission_denials or []:
        print(f"[agent] permission denied: {denial.get('tool_name') if isinstance(denial, dict) else denial}")
    print(result.result if result.result is not None else f"(no answer: {'; '.join(result.errors or []) or result.subtype})")
    return summarize(messages)  # summarize() reads tool_uses(), so an open TODO 3 stops the run here


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except NotImplementedError as todo:
        # An open TODO stops the run here and names itself, with no traceback to read.
        raise SystemExit(f"NOT YET: {todo} (in {Path(__file__).name}; did you save the file?)") from None
    except labkit.replay.ReplayError as no_recording:
        # --replay was asked for, and this lab's recording is missing.
        raise SystemExit(str(no_recording)) from None
