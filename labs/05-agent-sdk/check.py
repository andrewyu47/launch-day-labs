"""Checkpoints for lab 05.

    uv run python labs/05-agent-sdk/check.py              # check starter.py
    uv run python labs/05-agent-sdk/check.py --only 1     # one checkpoint
    uv run python labs/05-agent-sdk/check.py --solution   # check solution.py
    uv run python labs/05-agent-sdk/check.py --replay     # no key: answer from the recording

Checkpoint 1 reads build_options() and never starts the agent, so it needs no key or recording.
Checkpoints 2 and 3 run the agent once. Live, the SDK starts Claude Code, which starts lab 04's
shop_server.py and calls the Claude API. In replay nothing starts: a recording of the messages
Claude Code sent is fed through the SDK's own parser, so the half of checkpoint 3 that needs the
live runtime is skipped.
"""

import sys
from functools import cache
from pathlib import Path

try:
    from claude_agent_sdk import AssistantMessage, ResultMessage, SystemMessage, ToolResultBlock, ToolUseBlock, UserMessage
except ModuleNotFoundError as missing:
    if missing.name != "claude_agent_sdk":
        raise
    raise SystemExit(f"{missing}. This lab needs the Agent SDK: run uv sync --extra agent, then run this again.") from None

from labkit import Checks, expect, mode, model, run_async
from labkit.replay import ReplayError

checks = Checks(lab="05")
module = checks.load()
predicted = checks.prediction(module)

SHOP_TOOLS = ["mcp__shop__lookup_order", "mcp__shop__check_stock"]


@cache
def agent_run() -> list:
    """Run the agent once per process. Checkpoints 2 and 3 read the same messages."""
    try:
        return run_async(module.run_agent, module.PROMPT)
    except ReplayError as no_recording:
        # --replay was asked for, and this lab's recording is missing.
        expect(False, str(no_recording))


def tool_use_blocks(messages: list) -> list:
    """Every ToolUseBlock the agent sent, with the position of its message in the stream."""
    return [
        (position, block)
        for position, message in enumerate(messages)
        if isinstance(message, AssistantMessage)
        for block in message.content
        if isinstance(block, ToolUseBlock)
    ]


def result_positions(messages: list, tool_use_id: str) -> list[int]:
    """Where a UserMessage carries a tool_result for this id, as a ToolResultBlock or a plain tool_result dict."""
    return [
        position
        for position, message in enumerate(messages)
        if isinstance(message, UserMessage) and isinstance(message.content, list)
        for block in message.content
        if (isinstance(block, ToolResultBlock) and block.tool_use_id == tool_use_id)
        or (isinstance(block, dict) and block.get("type") == "tool_result" and block.get("tool_use_id") == tool_use_id)
    ]


def billed_entry(result: ResultMessage, messages: list) -> tuple[str, dict | None]:
    """The model_usage entry for the model the agent's messages came from, as (model name, counts)."""
    usage = result.model_usage or {}
    names = [message.model for message in messages if isinstance(message, AssistantMessage) and message.model] + [model()]
    for name in names:
        if name in usage:
            return name, usage[name]
    for key, entry in usage.items():  # a dated or provider-prefixed id, such as anthropic.claude-opus-5-5
        if any(name in key or key in name for name in names):
            return key, entry
    return names[0], None


with checks.checkpoint(1, "It can only touch your tools", offline=True) as run:
    if run:
        options = module.build_options()
        expect(options.tools == [], f"tools should be [], so the agent has no built-in tools. It is {options.tools!r}")
        expect(options.strict_mcp_config is True, "strict_mcp_config should be True, so the agent loads only the servers you pass")
        expect(
            options.setting_sources == [],
            f"setting_sources should be [], so no settings files or CLAUDE.md load. It is {options.setting_sources!r}",
        )
        expect(
            options.permission_mode == "dontAsk",
            f"permission_mode should be 'dontAsk', so anything not in allowed_tools is denied. It is {options.permission_mode!r}",
        )
        expect(
            (options.env or {}).get("CLAUDE_CODE_DISABLE_AUTO_MEMORY") == "1",
            "env should set CLAUDE_CODE_DISABLE_AUTO_MEMORY to '1', because auto memory loads whatever setting_sources says",
        )

        servers = options.mcp_servers
        expect(
            isinstance(servers, dict) and isinstance(servers.get("shop"), dict),
            f"mcp_servers should be a dict that names one server 'shop'. It is {servers!r}",
        )
        shop = servers["shop"]
        expect(shop.get("type", "stdio") == "stdio", f"the shop server's type should be 'stdio', not {shop.get('type')!r}")
        expect(
            shop.get("command") == sys.executable,
            "the shop server's command should be sys.executable, the Python that runs this lab, so the server "
            f"can import labkit and mcp. It is {shop.get('command')!r}",
        )
        args = shop.get("args")
        expect(isinstance(args, list) and args, f"the shop server's args should be a list that holds the server's path. It is {args!r}")
        expect(isinstance(args[0], str), f"args[0] should be a string, str(SHOP_SERVER), not a {type(args[0]).__name__}")
        expect(
            Path(args[0]).is_file() and Path(args[0]).resolve() == module.SHOP_SERVER.resolve(),
            f"args[0] should be the path of lab 04's shop_server.py, str(SHOP_SERVER). It is {args[0]!r}",
        )

        allowed = options.allowed_tools
        expect(
            set(allowed) == set(SHOP_TOOLS),
            f"allowed_tools should name exactly {' and '.join(SHOP_TOOLS)}. It holds {allowed!r}",
        )

with checks.checkpoint(2, "Prediction check", needs=(1,)) as run:
    if run:
        messages = agent_run()
        lookups = [(position, block) for position, block in tool_use_blocks(messages) if block.name == SHOP_TOOLS[0]]
        expect(lookups, f"the agent sent no tool_use block for {SHOP_TOOLS[0]}. Read the [agent] lines above")
        position, lookup = lookups[0]
        expect(
            any(later > position for later in result_positions(messages, lookup.id)),
            f"no UserMessage after that tool_use carried a tool_result for its id, {lookup.id}",
        )
        result = next((message for message in reversed(messages) if isinstance(message, ResultMessage)), None)
        expect(result is not None, "the agent's messages ended without a ResultMessage")
        name, counts = billed_entry(result, messages)
        expect(
            counts is not None,
            f"ResultMessage.model_usage has no entry for {name}. It has {sorted(result.model_usage or {})}",
        )
        for key in ("inputTokens", "outputTokens"):
            expect(
                isinstance(counts.get(key), int) and counts[key] > 0,
                f"model_usage for {name} should count {key}. It holds {counts!r}",
            )
        print(f"    num_turns: {result.num_turns}")
        checks.reveal(
            predicted,
            "a",
            f"the agent's turns were tool_use and tool_result blocks, billed as input and output tokens on {name}",
        )

with checks.checkpoint(3, "The agent finished and answered", needs=(2,)) as run:
    if run:
        messages = agent_run()
        last = messages[-1] if messages else None
        if mode() == "replay":
            print("    skipped in replay: needs the live Claude Code runtime (the init message's tool list, permission_denials)")
        else:
            init = next((m for m in messages if isinstance(m, SystemMessage) and m.subtype == "init"), None)
            expect(init is not None, "the agent sent no init message")
            listed = init.data.get("tools") or []
            missing = [name for name in SHOP_TOOLS if name not in listed]  # a subset check: the list can hold other names
            expect(
                not missing,
                f"the init message does not list {', '.join(missing)}. Its MCP servers: {init.data.get('mcp_servers')!r}. "
                "Run shop_server.py by itself to see whether it starts",
            )
            denied = last.permission_denials if isinstance(last, ResultMessage) else None
            expect(
                not denied,
                f"permission_denials should be empty, but dontAsk denied {denied!r}. "
                "The names in allowed_tools must match the tool names in the init message",
            )
        expect(isinstance(last, ResultMessage), f"the last message should be a ResultMessage, not {type(last).__name__}")
        summary = module.summarize(messages)
        expect(summary["subtype"] == "success", f"the run ended with subtype {summary['subtype']!r}, not 'success'")
        expect(summary["is_error"] is False, f"is_error should be False. The result says: {summary['answer']!r}")
        expect("28" in (summary["answer"] or ""), f"the answer should give the restock day, the 28th. It said: {summary['answer']!r}")
        expect(summary["num_turns"] <= 8, f"the run took {summary['num_turns']} turns, and max_turns is 8")
        in_order = [block.name for _, block in tool_use_blocks(messages)]
        expect(
            summary["tool_uses"] == in_order,
            f"tool_uses() should return the name of every ToolUseBlock, in order: {in_order}. It returned {summary['tool_uses']!r}",
        )
        expect(
            all(name in in_order for name in SHOP_TOOLS) and in_order.index(SHOP_TOOLS[0]) < in_order.index(SHOP_TOOLS[1]),
            f"the agent should look up the order, then check the stock. It called {in_order}",
        )

raise SystemExit(checks.finish())
