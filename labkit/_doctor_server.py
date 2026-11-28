"""A one-tool MCP server that `python -m labkit.doctor` starts over stdio to prove MCP works here."""

from mcp.server import MCPServer

mcp = MCPServer("labkit-doctor")


@mcp.tool()
def echo(text: str) -> str:
    """Return the text unchanged."""
    return text


if __name__ == "__main__":
    mcp.run()
