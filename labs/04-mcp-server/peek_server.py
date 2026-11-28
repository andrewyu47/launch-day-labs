"""Provided. Talk to the finished tool server directly, with no model anywhere.

    uv run python labs/04-mcp-server/peek_server.py

This file connects a client to shop_server.py inside this one process (no
subprocess, no network). The client lists the server's tools and calls one of
them. Before it connects, it removes any API key from its own environment, so nothing
here could reach a model even by accident. Your shell and your .env file are
not touched. The [server] line comes from the server's own logging.
"""

import json
import os

from mcp import Client

import shop_server  # the finished server in this folder. Importing it does not start it.
from labkit import run_async

# A key exported in your shell is in this process's environment too. Drop it before connecting.
# Nothing here reads .env: this file imports only the shop's data and run_async from labkit.
for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
    os.environ.pop(name, None)


async def peek() -> dict:
    async with Client(shop_server.mcp) as mcp_client:  # in memory: the client holds the server object itself
        name = mcp_client.server_info.name if mcp_client.server_info else "the server"
        print(f"[mcp] connected to {name} in memory (protocol {mcp_client.protocol_version})")
        listed = await mcp_client.list_tools()
        for tool in listed.tools:
            print(f"[mcp] tool: {tool.name}")
            print(f"        description:  {tool.description}")
            print(f"        input_schema: {json.dumps(tool.input_schema)}")
        arguments = {"sku": "TENT-2P-FERN"}
        print(f"[mcp] call_tool check_stock {arguments}", flush=True)
        result = await mcp_client.call_tool("check_stock", arguments)
        text = "".join(part.text for part in result.content if part.type == "text")
        print(f"[mcp] result (is_error={result.is_error}): {text}")
    print("[mcp] no model and no API key were involved")
    return {"tools": [tool.name for tool in listed.tools], "result": text, "is_error": result.is_error}


if __name__ == "__main__":
    run_async(peek)
