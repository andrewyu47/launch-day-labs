# Captured failure messages

Written by `scripts/verify_failures.py` (`make verify-failures`). Do not edit it by hand: run the script again.

Run on 2026-11-28, Darwin, Python 3.12.12, anthropic 2.14.0, mcp 2.3.0, claude-agent-sdk 0.2.189. Every run below was offline: no API key, the network blocked inside each run, and the repository's `.env` never read. Where a run needed replies from the API, they came from the hand-written test cassettes in `tests/fixtures/labs/`, which were written by hand and never recorded, unless its How line says it replayed the lab's own recording. Paths are shortened to `<repo>`, `<tmp>`, `<python>`, and `~`.

Triggered: 35 rows, 35 of them printed what the sheet quotes. Not run: 40 rows marked expected, not yet observed; 3 that need the API or the network; 16 that describe a symptom in words. Unaccounted for: 0.

Rows that need the live API are listed and never run here. They stay marked expected, not yet observed, until a live run triggers them and someone saves what it printed.

Where a row names Amazon Bedrock, its facts were written from the documentation. Nothing in this report, and nothing else in this repository, has been run against a live AWS account.

## Lab 00: Check your setup

| Row | Result |
| --- | --- |
| `warn replay lab 01: lab 01's recording, lab01.json, is missing, so replay cannot run; get labs/01-first-ca... | captured; matches the sheet |
| `replay lab 01` fails with any other reason | describes the symptom in words and quotes no message; not run |
| `import claude_agent_sdk` is a `warn` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `claude code binary` fails *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `SSL_CERT_FILE` fails because the file does not exist *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `ANTHROPIC_BASE_URL` is a `warn` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `mcp stdio` fails *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `live call` fails *(expected, not yet observed)* | marked expected, not yet observed; not run |

### `warn replay lab 01: lab 01's recording, lab01.json, is missing, so replay cannot run; ...

How: labkit.doctor's `replay lab 01` check, with replay pointed at an empty folder, as if lab 01's recording were missing.

Captured:

```text
warn  replay lab 01: lab 01's recording, lab01.json, is missing, so replay cannot run; get labs/01-first-call/fixtures/lab01.json back from the repository
```

## Lab 01: Your first Messages API call

| Row | Result |
| --- | --- |
| `TypeError: "Could not resolve authentication method. Expected one of api_key, auth_token, or credentials t... | captured; matches the sheet |
| `anthropic.AuthenticationError` (HTTP 401) *(message text expected, not yet observed)* | marked expected, not yet observed; not run |
| `TypeError: Messages.create() got an unexpected keyword argument 'temperature'` (observed offline, anthropi... | captured; matches the sheet |
| `AttributeError: 'ThinkingBlock' object has no attribute 'text'`, on some runs only (message observed offli... | captured; matches the sheet |
| `anthropic.NotFoundError` about the model *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `anthropic.BadRequestError` (HTTP 400) after you changed an earlier message *(expected, not yet observed)* | marked expected, not yet observed; not run |
| Old SDK behavior | describes the symptom in words and quotes no message; not run |

### `TypeError: "Could not resolve authentication method. Expected one of api_key, auth_tok...

How: `solution.py` in live mode with no key in the environment (the network blocked, `.env` not read).

Captured:

```text
TypeError: "Could not resolve authentication method. Expected one of api_key, auth_token, or credentials to be set. Or for the `Authorization` header to be explicitly omitted"
```

### `TypeError: Messages.create() got an unexpected keyword argument 'temperature'` (observ...

How: `solution.py` with `temperature=0.2` added to the call in `ask()`, in replay.

Captured:

```text
TypeError: Messages.create() got an unexpected keyword argument 'temperature'
```

### `AttributeError: 'ThinkingBlock' object has no attribute 'text'`, on some runs only (me...

How: `check.py --solution` with `reply_text()` reading `response.content[0].text`, in replay against hand-written replies, one of which starts with a thinking block.

Captured:

```text
    AttributeError: 'ThinkingBlock' object has no attribute 'text'
```

## Lab 02: Give Claude a tool

| Row | Result |
| --- | --- |
| `run_tool('lookup_order', {'order_id': 'PK-9999'}) raised AttributeError: 'dict' object has no attribute 's... | captured; matches the sheet |
| `run_tool('refund_everything', {}) raised KeyError: 'refund_everything'` (observed offline, checkpoint 1) | captured; matches the sheet |
| `AttributeError: 'ThinkingBlock' object has no attribute 'text'` in checkpoint 4 (observed offline, from th... | captured; matches the sheet |
| 400 that names `tool_use` ids without `tool_result` blocks after them *(expected, not yet observed; checkpo... | marked expected, not yet observed; not run |
| 400 that a `tool_use` id is unknown *(expected, not yet observed; checkpoint 3 catches the cause offline)* | marked expected, not yet observed; not run |
| 400 `tool_choice: type "tool" and "any" are not supported for this model.` (quoted from the docs; not yet c... | marked expected, not yet observed; not run |
| 400 about the schema *(expected, not yet observed; checkpoint 5 catches the cause in replay)* | marked expected, not yet observed; not run |
| `TypeError` or 400 on `tool_result` content *(expected, not yet observed; checkpoints 1 and 3 catch the cau... | marked expected, not yet observed; not run |
| Loop never ends | describes the symptom in words and quotes no message; not run |
| Claude answers without calling a tool | describes the symptom in words and quotes no message; not run |

### `run_tool('lookup_order', {'order_id': 'PK-9999'}) raised AttributeError: 'dict' object...

How: `check.py --solution --only 1` with `run_tool()` passing `tool_input` as one argument.

Captured:

```text
    run_tool('lookup_order', {'order_id': 'PK-9999'}) raised AttributeError: 'dict' object has no attribute 'strip'. If you passed tool_input as one argument, unpack it: **tool_input
```

### `run_tool('refund_everything', {}) raised KeyError: 'refund_everything'` (observed offl...

How: `check.py --solution --only 1` with `run_tool()` looking up every name in its dict, unknown ones included.

Captured:

```text
    run_tool('refund_everything', {}) raised KeyError: 'refund_everything'. For a name you never defined, return an error result instead of raising
```

### `AttributeError: 'ThinkingBlock' object has no attribute 'text'` in checkpoint 4 (obser...

How: `check.py --solution` with `answer()` reading `response.content[0].text`, in replay against hand-written replies whose last one starts with a thinking block.

Captured:

```text
    AttributeError: 'ThinkingBlock' object has no attribute 'text'
```

## Lab 03: Give your assistant memory

| Row | Result |
| --- | --- |
| Session 2 does not know the size *(expected, not yet observed)* | marked expected, not yet observed; not run |
| Another customer's preferences show up *(expected, not yet observed)* | marked expected, not yet observed; not run |
| The run ends with a traceback whose last line starts `anthropic.lib.tools._beta_functions.ToolError:`, for ... | captured; matches the sheet |
| Session 1 prints `your code sent back an error: ToolError: File /memories/customers/C-200.md already exists... | captured; matches the sheet |
| Old preferences from yesterday's run | describes the symptom in words and quotes no message; not run |
| Someone types real personal data into a prompt | describes the symptom in words and quotes no message; not run |
| Claude writes several cluttered files *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `Memory files: none yet` after session 1, or checkpoint 3 says session 1 ended without a memory write *(exp... | marked expected, not yet observed; not run |

### The run ends with a traceback whose last line starts `anthropic.lib.tools._beta_functio...

How: `solution.py` with the `except` in `run_tool()` catching nothing the handler raises: session 1 run twice in replay of the lab's own recording, then the handler asked for a path outside /memories.

Captured:

```text
anthropic.lib.tools._beta_functions.ToolError: File /memories/customers/C-200.md already exists
anthropic.lib.tools._beta_functions.ToolError: Path must start with /memories, got: /etc
```

### Session 1 prints `your code sent back an error: ToolError: File /memories/customers/C-2...

How: `solution.py session1` run twice in replay of the lab's own recording, so the second run's recorded `create` meets the file the first wrote.

Captured:

```text
    your code sent back an error: ToolError: File /memories/customers/C-200.md already exists
```

## Lab 04: Serve tools over MCP

| Row | Result |
| --- | --- |
| `ModuleNotFoundError: No module named 'mcp.server.fastmcp'. This is mcp 2.x, where FastMCP was renamed to M... | captured; matches the sheet |
| `AttributeError: 'Tool' object has no attribute 'inputSchema'. Did you mean: 'input_schema'?` (observed off... | captured; matches the sheet |
| `ImportError: cannot import name 'McpError' from 'mcp' (...). Did you mean: 'MCPError'?` or `ImportError: c... | captured; matches the sheet |
| `ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)` (observed offline, mcp 2.3.0) | captured; matches the sheet |
| `Failed to parse JSONRPC message from server`, then a traceback ending in `Invalid JSON: expected value at ... | captured; matches the sheet |
| The server's `SyntaxError` on stderr, then `mcp.shared.exceptions.MCPError: Connection closed` (observed of... | captured; matches the sheet |
| `can't open file '...': [Errno 2] No such file or directory` on stderr, then `MCPError: Connection closed` ... | captured; matches the sheet |
| The server cannot see an environment variable you set | describes the symptom in words and quotes no message; not run |
| `RuntimeError: Client must be used within an async context manager` (observed offline, mcp 2.3.0) | captured; matches the sheet |
| A tool result that says only `Error executing tool check_stock` (observed offline, mcp 2.3.0) | captured; matches the sheet |
| A tool result `Error executing tool check_stock: 1 validation error for check_stockArguments ... Field requ... | captured; matches the sheet |
| A tool result `Unknown tool: check_stock` (observed offline, mcp 2.3.0) | captured; matches the sheet |
| Ctrl-C does not stop a stdio server on Windows *(expected, not yet observed)* | marked expected, not yet observed; not run |

### `ModuleNotFoundError: No module named 'mcp.server.fastmcp'. This is mcp 2.x, where Fast...

How: `my_server.py` with the mcp 1.x import `from mcp.server.fastmcp import FastMCP`.

Captured:

```text
ModuleNotFoundError: No module named 'mcp.server.fastmcp'. This is mcp 2.x, where FastMCP was renamed to MCPServer (from mcp.server.mcpserver import MCPServer) and other APIs changed; see the migration guide at https://py.sdk.modelcontextprotocol.io/v2/migration/#fastmcp-renamed-to-mcpserver or p...
```

### `AttributeError: 'Tool' object has no attribute 'inputSchema'. Did you mean: 'input_sch...

How: `check.py --solution --only 2` with `to_claude_tool()` reading the mcp 1.x name `inputSchema`.

Captured:

```text
    AttributeError: 'Tool' object has no attribute 'inputSchema'. Did you mean: 'input_schema'?
```

### `ImportError: cannot import name 'McpError' from 'mcp' (...). Did you mean: 'MCPError'?...

How: the two mcp 1.x imports, `from mcp import McpError` and `from mcp.client.streamable_http import streamablehttp_client`, one run each.

Captured:

```text
ImportError: cannot import name 'McpError' from 'mcp' (<repo>/.venv/lib/python3.12/site-packages/mcp/__init__.py). Did you mean: 'MCPError'?
ImportError: cannot import name 'streamablehttp_client' from 'mcp.client.streamable_http' (<repo>/.venv/lib/python3.12/site-packages/mcp/client/streamable_http.py). Did you mean: 'streamable_http_client'?
```

### `ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)` (observed offline, ...

How: `starter.py` with TODO 2 still open and `main()` calling `anyio.run()` instead of labkit's `run_async()`, in replay.

Captured:

```text
  | ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)
```

### `Failed to parse JSONRPC message from server`, then a traceback ending in `Invalid JSON...

How: `solution.py` in replay, with a `print()` added to `shop_server.py` at import.
Part of this row is marked expected, not yet observed; only the quoted text was captured here.

Captured:

```text
Failed to parse JSONRPC message from server
  Invalid JSON: expected value at line 1 column 1 [type=json_invalid, input_value='little-pika-shop is starting', input_type=str]
```

### The server's `SyntaxError` on stderr, then `mcp.shared.exceptions.MCPError: Connection ...

How: `solution.py` in replay, with a closing parenthesis deleted in `shop_server.py`.

Captured:

```text
SyntaxError: '(' was never closed
mcp.shared.exceptions.MCPError: Connection closed
```

### `can't open file '...': [Errno 2] No such file or directory` on stderr, then `MCPError:...

How: `solution.py` in replay, with `SERVER` naming a file that does not exist.

Captured:

```text
<repo>/.venv/bin/python3: can't open file '<tmp>/labs/04-mcp-server/no_such_server.py': [Errno 2] No such file or directory
mcp.shared.exceptions.MCPError: Connection closed
```

### `RuntimeError: Client must be used within an async context manager` (observed offline, ...

How: a call to `list_tools()` on a `Client` that was never entered with `async with`.

Captured:

```text
RuntimeError: Client must be used within an async context manager
```

### A tool result that says only `Error executing tool check_stock` (observed offline, mcp ...

How: `solution.py` in replay, started against `my_server.py`, whose TODO 1 is still open.

Captured:

```text
mcp.server.mcpserver.exceptions.UnexpectedToolError: Error executing tool check_stock
```

### A tool result `Error executing tool check_stock: 1 validation error for check_stockArgu...

How: `call_tool("check_stock", {"product": ...})` on the finished server, in memory: the argument is named `sku`.

Captured:

```text
Error executing tool check_stock: 1 validation error for check_stockArguments
sku
  Field required [type=missing, input_value={'product': 'BOOT-HIKE-10'}, input_type=dict]
```

### A tool result `Unknown tool: check_stock` (observed offline, mcp 2.3.0)

How: `solution.py` in replay, with `check_stock` renamed to `stock_level` in `shop_server.py` (the Now break it edit).

Captured:

```text
[server] Tool 'check_stock' failed: 'Unknown tool: check_stock'
```

## Lab 05: Build an agent with the Agent SDK

| Row | Result |
| --- | --- |
| `ModuleNotFoundError: No module named 'claude_agent_sdk'` from `starter.py` or `solution.py`, or `No module... | captured; matches the sheet |
| `There is no recording for this agent run yet (lab05.json). Run without --replay if you have an API key, or... | captured; matches the sheet |
| `CHECKPOINT FAILED [05.1] It can only touch your tools` with `allowed_tools should name exactly ...` (obser... | captured; matches the sheet |
| `CLINotFoundError` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| The first run hangs, or the binary is blocked or quarantined *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `Not logged in` or `Invalid API key` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| The agent runs with no key set, or bills somewhere you did not expect *(expected, not yet observed)* | marked expected, not yet observed; not run |
| Connection or certificate errors from the agent while labs 01 to 04 work *(expected, not yet observed)* | marked expected, not yet observed; not run |
| No `mcp__shop__` tools on the `[agent] session started` line, or the `[agent] MCP server shop:` line does n... | marked expected, not yet observed; not run |
| `[agent] permission denied: ...`, and Claude says it cannot look things up *(expected, not yet observed)* | marked expected, not yet observed; not run |
| A `ToolSearch` call appears before your tools *(expected, not yet observed)* | marked expected, not yet observed; not run |
| Other MCP servers or rules you did not write show up *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `[agent] done: error_max_turns` or `error_max_budget_usd` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| First run is slow *(expected, not yet measured)* | marked expected, not yet observed; not run |

### `ModuleNotFoundError: No module named 'claude_agent_sdk'` from `starter.py` or `solutio...

How: `solution.py` and then `check.py --solution`, in replay, with the Agent SDK hidden from Python's import system.

Captured:

```text
ModuleNotFoundError: No module named 'claude_agent_sdk'
No module named 'claude_agent_sdk'. This lab needs the Agent SDK: run uv sync --extra agent, then run this again.
```

### `There is no recording for this agent run yet (lab05.json). Run without --replay if you...

How: `solution.py --replay` with replay pointed at an empty folder.

Captured:

```text
There is no recording for this agent run yet (lab05.json). Run without --replay if you have an API key, or ask your facilitator.
```

### `CHECKPOINT FAILED [05.1] It can only touch your tools` with `allowed_tools should name...

How: `check.py --solution --only 1` with `allowed_tools = ["mcp__shop__*"]`.

Captured:

```text
CHECKPOINT FAILED  [05.1] It can only touch your tools
    allowed_tools should name exactly mcp__shop__lookup_order and mcp__shop__check_stock. It holds ['mcp__shop__*']
```

## Lab 06: Package know-how as a skill

| Row | Result |
| --- | --- |
| `NOT YET [06.1] The folder is a valid skill` with `TODO 1: write the description in little-pika-returns/SKI... | captured; matches the sheet |
| `CHECKPOINT FAILED [06.1]` with `holds a colon followed by a space, which YAML reads as a new key` | captured; matches the sheet |
| 400 on upload about `name` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| 400 on upload: no `SKILL.md` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| Claude answers without opening the skill *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `AttributeError: 'Skill' object has no attribute 'display_title'` (or `'latest_version'`) | captured; matches the sheet |
| A new skill appears every run *(expected, not yet observed)* | marked expected, not yet observed; not run |
| The script fails in the container with a network or import error *(expected, not yet observed)* | marked expected, not yet observed; not run |
| Files from earlier in the turn are gone after a `pause_turn` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| A quiet terminal for a minute *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `Lab 06 cannot run with LAB_PROVIDER=bedrock` | captured; matches the sheet |
| Upload or request refused in a locked-down organization *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `There is no recording for this step yet (lab06-upload.json)` after checkpoint 1 | captured; matches the sheet |

### `NOT YET [06.1] The folder is a valid skill` with `TODO 1: write the description in lit...

How: `check.py --only 1` on the starter as shipped, with only `PREDICTION` set.

Captured:

```text
NOT YET            [06.1] The folder is a valid skill
    TODO 1: write the description in little-pika-returns/SKILL.md: what the skill does and when Claude should use it (in SKILL.md; did you save the file?)
```

### `CHECKPOINT FAILED [06.1]` with `holds a colon followed by a space, which YAML reads as...

How: `check.py --only 1` on the starter, with a description in `SKILL.md` that holds `: ` and no quotes.

Captured:

```text
CHECKPOINT FAILED  [06.1] The folder is a valid skill
    the value of description holds a colon followed by a space, which YAML reads as a new key. Put the whole value in double quotes
```

### `AttributeError: 'Skill' object has no attribute 'display_title'` (or `'latest_version'`)

How: `solution.py` in replay, with `upload_skill()` reading the beta names `display_title`, then `latest_version`, from the upload's reply (one run each).

Captured:

```text
AttributeError: 'Skill' object has no attribute 'display_title'. Did you mean: 'display_name'?
AttributeError: 'Skill' object has no attribute 'latest_version'. Did you mean: 'latest_version_id'?
```

### `Lab 06 cannot run with LAB_PROVIDER=bedrock`

How: `solution.py` in live mode with `LAB_PROVIDER=bedrock` and no AWS settings (the network blocked, `.env` not read).

Captured:

```text
Lab 06 cannot run with LAB_PROVIDER=bedrock: Agent Skills and code execution are not available on Amazon Bedrock. Remove LAB_PROVIDER from .env and from your shell (bash: unset LAB_PROVIDER, PowerShell: Remove-Item Env:LAB_PROVIDER) to run this lab on the Claude API.
```

### `There is no recording for this step yet (lab06-upload.json)` after checkpoint 1

How: `check.py --solution --replay` with replay pointed at an empty folder.

Captured:

```text
There is no recording for this step yet (lab06-upload.json). Replay needs one. Run without --replay if you have an API key, or ask your facilitator.
```

## Setup, keys, and network (every sheet)

From LAB_SPEC.md section 2.6. All 7 sheets reproduce these rows as written there.

| Row | Result |
| --- | --- |
| `uv: command not found` (bash) or `uv is not recognized` (PowerShell) | captured; matches the sheet |
| uv says its version is too old for this project | describes the symptom in words and quotes no message; not run |
| uv cannot download Python or packages, or reports a certificate error | describes the symptom in words and quotes no message; not run |
| The first `uv sync` takes minutes | describes the symptom in words and quotes no message; not run |
| `ModuleNotFoundError: No module named 'labkit'` | captured; matches the sheet |
| A system or conda Python is used | describes the symptom in words and quotes no message; not run |
| A key in `.env` is ignored, an old key is used | describes the symptom in words and quotes no message; not run |
| `.env` is ignored | describes the symptom in words and quotes no message; not run |
| `... is not plain text (it looks like UTF-16 ...)` | captured; matches the sheet |
| The doctor says the key has a quote mark or a space | describes the symptom in words and quotes no message; not run |
| `credit balance is too low` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| `anthropic.APIConnectionError` or a timeout | needs the API or the network; not run |
| `CERTIFICATE_VERIFY_FAILED` | needs the API or the network; not run |
| `RateLimitError` (429) | needs the API or the network; not run |
| 529 `overloaded_error` *(expected, not yet observed)* | marked expected, not yet observed; not run |
| The code looks right but the TODO is still reported open | describes the symptom in words and quotes no message; not run |
| `SyntaxError` with odd quote marks, or `IndentationError` | captured; matches the sheet |
| Replay: `There is no recording for this step yet` | captured; matches the sheet |
| Replay: `Your code just made API call N ... the recording for this step holds M` | captured; matches the sheet |
| Replay: `note: API call N: your request differs from the recorded one` | captured; matches the sheet |
| Your editor's AI completion suggests `FastMCP`, `content[0].text`, `temperature`, or `inputSchema` | describes the symptom in words and quotes no message; not run |

### `uv: command not found` (bash) or `uv is not recognized` (PowerShell)

How: `bash -c 'uv --version'` with an empty PATH (the PowerShell form needs Windows and is not run).

Captured:

```text
/bin/bash: uv: command not found
```

### `ModuleNotFoundError: No module named 'labkit'`

How: lab 01's `starter.py` run by a Python that skips its installed packages (`python -S`), the way a plain `python` outside uv runs it.

Captured:

```text
ModuleNotFoundError: No module named 'labkit'
```

### `... is not plain text (it looks like UTF-16 ...)`

How: labkit's `.env` reader on a `.env` saved as UTF-16 in a temporary folder (the repository's own `.env` is never read).

Captured:

```text
<tmp>/utf16/.env is not plain text (it looks like UTF-16, which a PowerShell redirect writes). Delete it and recreate .env in your editor, saved as UTF-8.
```

### `SyntaxError` with odd quote marks, or `IndentationError`

How: copies of lab 01's files, run one at a time: curly quotes pasted around a string in `starter.py`, a line indented by mistake in `starter.py`, and a tab in `solution.py` where the block is indented with spaces. The tab prints `TabError`, an IndentationError under its own name.

Captured:

```text
SyntaxError: invalid character '“' (U+201C)
IndentationError: unexpected indent
```

### Replay: `There is no recording for this step yet`

How: lab 01's `check.py --solution --replay` with replay pointed at an empty folder.

Captured:

```text
There is no recording for this step yet (lab01.json). Replay needs one. Run without --replay if you have an API key, or ask your facilitator.
```

### Replay: `Your code just made API call N ... the recording for this step holds M`

How: lab 01's `solution.py --replay` against a copy of its hand-written cassette with the last of its four calls removed.

Captured:

```text
[labkit replay] Your code just made API call 4 (POST /v1/messages), but the recording for this step holds 3. Look for an extra loop turn, or a step run twice in one process.
```

### Replay: `note: API call N: your request differs from the recorded one`

How: lab 01's `check.py --solution --replay` with a different system prompt from the one the cassette holds.

Captured:

```text
note: API call 1: your request differs from the recorded one (/v1/messages). Replies are still the recorded ones.
```
