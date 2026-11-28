"""Checkpoints for lab 04.

    uv run python labs/04-mcp-server/check.py              # check starter.py and my_server.py
    uv run python labs/04-mcp-server/check.py --only 1     # one checkpoint
    uv run python labs/04-mcp-server/check.py --solution   # check solution.py and shop_server.py
    uv run python labs/04-mcp-server/check.py --replay     # no key: answer API calls from the recording

Checkpoints 1 to 3 never call the Claude API, so they need no key or recording.
They connect a client to your server inside this process. Checkpoints 4 and 5 run answer(),
which starts the server as a real subprocess in every mode. Only the Claude API
replies can come from a recording, and every checkpoint reads the requests your
code really sent.
"""

import importlib.util
import json
import logging
from contextlib import contextmanager
from functools import cache

from mcp import Client

from labkit import Checks, captured_exchanges, captured_requests, expect, run_async
from labkit.replay import ReplayError

checks = Checks(lab="04")
module = checks.load()
predicted = checks.prediction(module)

SERVER_FILE = module.SERVER  # my_server.py for the starter, shop_server.py for the solution
# Strings the API issued, not words anyone chose: thinking signatures and ids are random characters,
# so a chance run of three letters in one of them says nothing about what your program sent.
ISSUED_BY_THE_API = ("signature", "data", "id", "tool_use_id")


@cache
def server_module():
    """Import the server file once. A syntax error in it is reported by each checkpoint that needs it."""
    spec = importlib.util.spec_from_file_location(f"lab04_{SERVER_FILE.stem}", SERVER_FILE)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    # The server object now runs inside this process, so its log lines (and the traceback it logs
    # when a tool crashes) would land between the checkpoint lines. The server that answer() starts
    # is a separate process and still logs.
    logging.disable(logging.CRITICAL)
    expect(hasattr(loaded, "mcp"), f"{SERVER_FILE.name} must keep the name mcp for its MCPServer object")
    return loaded


@cache
def answered() -> dict:
    """Run answer() once per process. Replay answers API calls in the recorded order, even with --only."""
    try:
        return run_async(module.answer, module.QUESTION)
    except ReplayError as no_recording:
        # --replay was asked for, and this lab has no recording to answer from.
        expect(False, str(no_recording))


@contextmanager
def reported_in(path):
    """Name `path` in a NOT YET line, for a TODO that lives outside starter.py."""
    original, checks.target = checks.target, path
    try:
        yield
    finally:
        checks.target = original


def text_of(result) -> str:
    return "".join(part.text for part in result.content if part.type == "text")


def without_issued_strings(value):
    if isinstance(value, dict):
        return {key: without_issued_strings(item) for key, item in value.items() if key not in ISSUED_BY_THE_API}
    if isinstance(value, list):
        return [without_issued_strings(item) for item in value]
    return value


def tool_uses_in_responses(name: str | None = None) -> list[dict]:
    """Every tool_use block in every API response this process received, oldest first."""
    return [
        block
        for exchange in captured_exchanges()
        if isinstance(exchange["response"]["body"], dict)
        for block in exchange["response"]["body"].get("content") or []
        if block.get("type") == "tool_use" and (name is None or block.get("name") == name)
    ]


with reported_in(SERVER_FILE), checks.checkpoint(1, "Your server answers without any model", offline=True) as run:
    if run:
        server = server_module()

        async def ask_the_server():
            async with Client(server.mcp) as mcp_client:  # in memory: no subprocess, no model, no key
                names = [tool.name for tool in (await mcp_client.list_tools()).tools]
                if "check_stock" not in names:
                    return names, None, None, None
                return (
                    names,
                    await mcp_client.call_tool("check_stock", {"sku": "BOOT-HIKE-10"}),
                    await mcp_client.call_tool("check_stock", {"sku": "NO-SUCH-SKU"}),
                    await mcp_client.call_tool("lookup_order", {"order_id": "PK-9999"}),
                )

        names, stock, unknown_sku, missing_order = run_async(ask_the_server)
        if stock is None:
            raise NotImplementedError(
                f"TODO 1: {SERVER_FILE.name} lists {', '.join(names) or 'no tools'}, and no tool named check_stock. "
                "Keep the function name check_stock"
            )
        expect("lookup_order" in names, f"{SERVER_FILE.name} should still list lookup_order. It lists {', '.join(names)}")
        if stock.is_error and text_of(stock).strip() == "Error executing tool check_stock":
            # The server hides a crash from its clients. Call the function itself to see what happened:
            # an open TODO raises NotImplementedError("TODO 1: ...") right here, which reads as NOT YET.
            returned = server.check_stock("BOOT-HIKE-10")
            expect(
                isinstance(returned, str),
                f"check_stock returned a {type(returned).__name__}. Return a string: json.dumps() of the shop's result",
            )
            expect(False, "check_stock crashed inside the server, so the client saw only: Error executing tool check_stock")
        expect(not stock.is_error, f"check_stock('BOOT-HIKE-10') came back as an error: {text_of(stock)}")
        try:
            found = json.loads(text_of(stock))
        except ValueError:
            found = None
        expect(
            isinstance(found, dict),
            f"check_stock should return json.dumps() of the shop's result. The client received: {text_of(stock)[:120]!r}",
        )
        expect(found.get("in_stock") == 0, f"BOOT-HIKE-10 has 0 in stock, but the server said {found.get('in_stock')!r}")
        expect(
            found.get("restock_date") == "2026-11-28",
            f"BOOT-HIKE-10 is restocked on 2026-11-28, but the server said {found.get('restock_date')!r}",
        )
        expect(
            unknown_sku.is_error,
            "check_stock('NO-SUCH-SKU') should come back with is_error set: raise ToolError with the shop's "
            "error message when the result has an \"error\" key",
        )
        expect(missing_order.is_error, "lookup_order('PK-9999') should come back with is_error set")

with checks.checkpoint(2, "Tools convert to plain definitions", offline=True) as run:
    if run:
        server = server_module()

        async def list_the_tools():
            async with Client(server.mcp) as mcp_client:
                return (await mcp_client.list_tools()).tools

        listed = run_async(list_the_tools)
        expect(listed, f"{SERVER_FILE.name} lists no tools")
        for tool in listed:
            converted = module.to_claude_tool(tool)
            expect(isinstance(converted, dict), f"to_claude_tool() should return a dict, not {type(converted).__name__}")
            expect(
                "strict" not in converted,
                "leave strict out: the server's schemas do not set additionalProperties to false, which strict needs",
            )
            expect(
                set(converted) == {"name", "description", "input_schema"},
                f"to_claude_tool() should return exactly the keys name, description, input_schema. "
                f"For {tool.name} it returned {sorted(converted)}",
            )
            expect(converted["name"] == tool.name, f"name should be {tool.name!r}, not {converted['name']!r}")
            expect(converted["description"] == tool.description, f"{tool.name}: description should be the server's description")
            expect(converted["input_schema"] == tool.input_schema, f"{tool.name}: input_schema should be the server's input_schema")

with checks.checkpoint(3, "MCP results become tool_result blocks", offline=True) as run:
    if run:
        server = server_module()

        async def call_twice():
            async with Client(server.mcp) as mcp_client:
                return (
                    await module.call_over_mcp(mcp_client, "lookup_order", {"order_id": "PK-1004"}),
                    await module.call_over_mcp(mcp_client, "lookup_order", {"order_id": "PK-9999"}),
                )

        good, bad = run_async(call_twice)
        for result in (good, bad):
            expect(isinstance(result, dict), f"call_over_mcp() should return a dict, not {type(result).__name__}")
            expect(result.get("type") == "tool_result", f"type should be 'tool_result', not {result.get('type')!r}")
            expect(
                isinstance(result.get("content"), str),
                f"content should be one string, the text of the MCP result, not {type(result.get('content')).__name__}",
            )
        expect('"status": "processing"' in good["content"], "the result for PK-1004 should hold the order the server returned")
        expect(good.get("is_error") is False, f"is_error should be False for PK-1004, not {good.get('is_error')!r}")
        expect(bad.get("is_error") is True, f"is_error should be True for PK-9999 (read it from the MCP result), not {bad.get('is_error')!r}")

with checks.checkpoint(4, "Prediction check", needs=(1, 2, 3)) as run:
    if run:
        answered()
        bodies = [request["body"] for request in captured_requests() if request["path"].startswith("/v1/messages")]
        expect(bodies, "answer() sent no request to the Claude API")
        for number, body in enumerate(bodies, start=1):
            expect("mcp_servers" not in body, f"request {number} has an mcp_servers key. This lab's client is your program, not the API")
            kinds = [tool.get("type") for tool in body.get("tools", [])]
            expect("mcp_toolset" not in kinds, f"request {number} lists an mcp_toolset. Send the converted tool definitions instead")
            names = {tool.get("name") for tool in body.get("tools", [])}
            expect(
                names == {"lookup_order", "check_stock"},
                f"request {number} should offer exactly lookup_order and check_stock, but it offers {sorted(str(n) for n in names)}",
            )
            count = json.dumps(without_issued_strings(body)).lower().count("mcp")
            expect(count == 0, f'request {number} to the Claude API holds the string "mcp" {count} time(s)')
        asked = len(tool_uses_in_responses())
        made = len(module.MCP_CALLS)
        expect(made > 0, "your program made no MCP calls, so Claude answered without the server")
        expect(made == asked, f"Claude asked for {asked} tool call(s), but your program made {made} MCP call(s)")
        checks.reveal(
            predicted,
            "a",
            f'0 occurrences of "mcp" in {len(bodies)} requests to the Claude API; your program made {made} MCP calls',
        )

with checks.checkpoint(5, "Same answer as lab 02, different plumbing", needs=(4,)) as run:
    if run:
        result = answered()
        asked_for_the_order = {block.get("id") for block in tool_uses_in_responses("lookup_order")}
        order_results = [
            block
            for request in captured_requests()
            for message in (request["body"] or {}).get("messages", [])
            if message["role"] == "user" and isinstance(message["content"], list)
            for block in message["content"]
            if block.get("type") == "tool_result" and block.get("tool_use_id") in asked_for_the_order
        ]
        expect(order_results, "no request carried a tool_result for lookup_order")
        expect(
            '"status": "processing"' in str(order_results[-1].get("content")),
            "the tool_result for lookup_order should hold what the server returned for PK-1004 (status processing)",
        )
        expect("28" in result["answer"], f"the answer should give the restock day, the 28th. It said: {result['answer']!r}")
        expect(result["api_calls"] <= 6, f"answer() took {result['api_calls']} API calls. Six is the limit")

raise SystemExit(checks.finish())
