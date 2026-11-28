# Lab 04 quick reference: MCP

## The answer

MCP is how your app reaches tool servers; the model only ever sees plain tool definitions.

## Customer questions

**"Do we need MCP to use tools?"** No. Tools work as plain definitions in the request, as in lab 02. MCP is worth it when the same tools should serve several apps or hosts. *Keeps it true:* an MCP server is one more process to run and secure, so one app with two tools may not need it.

**"Does MCP give the model access to our systems?"** No more than any tool: your MCP client calls the server and decides what to send back. *Keeps it true:* the server reaches whatever its own code and credentials can reach, so scope them like any other service.

**"Can Anthropic's API call our MCP server?"** Yes, with the MCP connector, for a server reachable over HTTP; tool calls only; beta. *Keeps it true:* a local stdio server like the lab's cannot be connected, and connector traffic is not eligible for zero data retention.

## Who sends what to whom

`your code -> MCP server: tools/list, tools/call; your code -> Claude API: plain tools + tool_result`

## Status and availability

The MCP connector, where Anthropic's API is the MCP client, per its docs page:

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | yes | beta | `mcp-client-2026-09-15` or `mcp-client-2025-11-20` |
| Claude Platform on AWS | yes | beta | `mcp-client-2025-11-20` |
| Amazon Bedrock | no (not listed) | | |
| Google Cloud, Anthropic managed | yes | beta | `mcp-client-2026-09-15` or `mcp-client-2025-11-20` |
| Google Cloud Vertex AI | no (not listed) | | |
| Microsoft Foundry | yes | beta | `mcp-client-2025-11-20` |

A local MCP client, as in this lab, needs no connector: the API sees only plain client tools (lab 02's quickref covers where those are available). This table is written from the documentation and has not been run against a live account on any cloud platform, Amazon Bedrock included.

Verified on 2026-11-27 against https://platform.claude.com/docs/en/agents-and-tools/mcp-connector

## Do not say

* "Claude speaks MCP." Say: "your app speaks MCP."
* "MCP is a model feature." Say: "a protocol between apps and tool servers."
* "The connector works with any MCP server." Say: "with a server reachable over HTTP, for tool calls."
* "MCP replaces tool use." Say: "MCP delivers the tools; Claude still asks for them with tool_use."

## The request shape

```python
async with Client(StdioServerParameters(command=sys.executable, args=["shop_server.py"])) as c:
    tools = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
             for t in (await c.list_tools()).tools]          # goes into messages.create(tools=tools)
    result = await c.call_tool("check_stock", {"sku": "BOOT-HIKE-10"})   # when Claude asks
```
