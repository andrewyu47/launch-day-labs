# Lab 05 quick reference: the Agent SDK

## The answer

The Agent SDK runs the same Messages API tool loop for you, on your machine.

## Customer questions

**"Is the Agent SDK a different API?"** No. Underneath are Messages API calls with `tool_use` and `tool_result`, the loop from lab 02, run for you by Claude Code. *Keeps it true:* Managed Agents is a separate, hosted API (beta), where Anthropic runs the loop and a sandbox.

**"Where does it run?"** On your machine or server, as a Claude Code process the SDK starts. A stdio MCP server, like the lab's, runs there too, started by that process. *Keeps it true:* the model still runs behind the API, so the agent needs a key and a network connection.

**"How do we stop it doing too much?"** `allowed_tools` with `permission_mode="dontAsk"` denies every tool you did not list, and `max_turns` and `max_budget_usd` stop a long run. *Keeps it true:* the budget is a client-side estimate, so the run stops soon after it, not exactly at it.

## Who sends what to whom

`your code -> Claude Code (local) -> Claude API: messages + tools; Claude Code -> your MCP server: tools/call`

## Status and availability

The Agent SDK reaches Claude through Claude Code's provider settings. Per the Agent SDK quickstart:

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | yes, with `ANTHROPIC_API_KEY` | no beta label in the quickstart | none |
| Amazon Bedrock | yes, `CLAUDE_CODE_USE_BEDROCK=1` (this lab's Bedrock path sets `CLAUDE_CODE_USE_MANTLE=1`) | no beta label in the quickstart | none |
| Google Cloud | yes, on Google Cloud's Agent Platform, `CLAUDE_CODE_USE_VERTEX=1` | no beta label in the quickstart | none |
| Microsoft Foundry | yes, `CLAUDE_CODE_USE_FOUNDRY=1` | no beta label in the quickstart | none |

The quickstart also lists Claude Platform on AWS (`CLAUDE_CODE_USE_ANTHROPIC_AWS=1`). Managed Agents is in beta (`managed-agents-2026-04-01`) on the Claude API, Claude Platform on AWS, and Claude Models on Google Cloud (Anthropic managed). This table is written from the documentation and has not been run against a live account on any cloud platform, Amazon Bedrock included.

Verified on 2026-11-27 against https://code.claude.com/docs/en/agent-sdk/quickstart
Verified on 2026-11-27 against https://platform.claude.com/docs/en/managed-agents/overview

## Do not say

* "The agent API." Say: "the Agent SDK, which runs Claude Code's loop."
* "No code." Say: "no loop code."
* "It runs in Anthropic's cloud." Say: "it runs where you run it; Managed Agents is the hosted option."

## The request shape

```python
async for m in query(prompt="Has my order PK-1004 shipped?", options=ClaudeAgentOptions(
        mcp_servers={"shop": {"type": "stdio", "command": sys.executable, "args": ["shop_server.py"]}},
        allowed_tools=["mcp__shop__lookup_order", "mcp__shop__check_stock"],
        permission_mode="dontAsk", tools=[], max_turns=8, max_budget_usd=0.50)):
    ...  # AssistantMessage (tool_use), UserMessage (tool_result), ResultMessage (answer, usage)
```
