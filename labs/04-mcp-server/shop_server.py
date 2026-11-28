"""The finished tool server for Little Pika Gear Co. (the shop and its data are invented).

Lab 04 gives you my_server.py to finish. This file is the same server with
nothing left to do. peek_server.py, solution.py, and lab 05 use this one, so
nothing you change in my_server.py can break the next lab.

Start it alone to prove it has no syntax errors:

    uv run python labs/04-mcp-server/shop_server.py

It then waits for a client on stdin. Press Ctrl-C to stop it.

Over stdio, stdout is the wire to the client. So this file never calls print().
It logs to stderr, and every log line starts with [server].
"""

import json
import logging
import sys
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from labkit import shop

logging.basicConfig(level=logging.INFO, format="[server] %(message)s", stream=sys.stderr)
log = logging.getLogger("little-pika-shop")

mcp = MCPServer("little-pika-shop")


# The decorator turns a typed Python function into a tool: the function name
# becomes the tool name, the docstring becomes the description, and the type
# hints become the input schema.
@mcp.tool()
def lookup_order(order_id: Annotated[str, Field(description="Order id, such as PK-1001")]) -> str:
    """Look up one Little Pika Gear Co. order by its id, such as PK-1001. Call this whenever the customer mentions an order id or asks about an order's status, items, or delivery."""
    log.info("lookup_order(%r)", order_id)
    result = shop.lookup_order(order_id)
    if "error" in result:
        raise ToolError(result["error"])  # reaches the client as a result with is_error set
    return json.dumps(result)


@mcp.tool()
def check_stock(sku: Annotated[str, Field(description="Product SKU, such as TENT-2P-FERN")]) -> str:
    """Check how many units of one product SKU are in stock and, when none are, the restock date. Call this when the customer asks whether something is available. SKUs appear in order lookups."""
    log.info("check_stock(%r)", sku)
    result = shop.check_stock(sku)
    if "error" in result:
        raise ToolError(result["error"])
    return json.dumps(result)


if __name__ == "__main__":
    mcp.run()  # stdio by default
