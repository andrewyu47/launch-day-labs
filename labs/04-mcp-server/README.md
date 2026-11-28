# Lab 04: Serve tools over MCP

## Predict

Count the string `mcp` in the request bodies your program sends to the Claude API in this lab.

* **(a)** zero
* **(b)** once per tool
* **(c)** in every request

Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do.

## The question this lab settles

What does the model see of MCP?

Little Pika Gear Co. and all of its data are invented for these labs.

## Time

30 minutes solo, 35 in a room. Both are estimates until the pilot.

The async code is provided. You will not write any, apart from one `await` in TODO 3.

## You will need

* The repo, synced once with `uv sync`. The `mcp` package is part of that install, so this lab needs no extra.
* Nothing else for steps 1 to 4. They never call the Claude API, so they need no key or recording: the server runs on your machine.
* For steps 5 and 6, and for a run of `solution.py`, a key in `.env`, or the `--replay` flag. They call the Claude API. In the live run of 2026-11-27, one pass of this lab's checks used 2,672 input tokens and 230 output tokens, which is about $0.02 at list prices. The token counts are that one run's, and the dollar figure is an estimate.
* **Read-and-run track.** If your Python is rusty, make the prediction and run `uv run python labs/04-mcp-server/solution.py` instead of doing the TODOs. Then do "Now break it" and "Say it to a customer" with everyone else. This is a full way to do the lab, and `check.py --solution` shows you the reveal.

**Replay.** `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.

With `--replay`, steps 5 and 6 answer from this lab's recording, `fixtures/lab04.json`, with no key and no network. The replies were recorded on 2026-11-27. Your MCP server is never replayed: it runs for real in every mode.

## From the last lab

From lab 02: the loop and both tools carry over unchanged, and only the place the tools live is new.

## Steps

Run every command from the repo root. The commands are the same in bash, zsh, Git Bash, and PowerShell.

### Step 1: Look at the server with no model

Set `PREDICTION` in `starter.py` if you have not yet. Then run:

```
uv run python labs/04-mcp-server/peek_server.py
```

It connects a client to the finished server, `shop_server.py`, inside one process. The client lists the server's tools and calls `check_stock`, with no model and no key involved. Each description and `input_schema` comes from a function's docstring and type hints.

<details>
<summary>Expected output</summary>

```
[mcp] connected to little-pika-shop in memory (protocol 2026-07-28)
[mcp] tool: lookup_order
        description:  Look up one Little Pika Gear Co. order by its id, such as PK-1001. Call this whenever the customer mentions an order id or asks about an order's status, items, or delivery.
        input_schema: {"type": "object", "properties": {"order_id": {"description": "Order id, such as PK-1001", "title": "Order Id", "type": "string"}}, "required": ["order_id"], "title": "lookup_orderArguments"}
[mcp] tool: check_stock
        description:  Check how many units of one product SKU are in stock and, when none are, the restock date. Call this when the customer asks whether something is available. SKUs appear in order lookups.
        input_schema: {"type": "object", "properties": {"sku": {"description": "Product SKU, such as TENT-2P-FERN", "title": "Sku", "type": "string"}}, "required": ["sku"], "title": "check_stockArguments"}
[mcp] call_tool check_stock {'sku': 'TENT-2P-FERN'}
[server] check_stock('TENT-2P-FERN')
[mcp] result (is_error=False): {"sku": "TENT-2P-FERN", "name": "Fernbrook 2-person tent", "in_stock": 4}
[mcp] no model and no API key were involved
```

</details>

### Step 2: TODO 1, in `my_server.py`

Finish `check_stock()`: get the SKU's stock from the shop's data, the way `lookup_order()` just above it gets an order. Lab 05 uses the finished server, so you cannot break the next lab. Then run:

```
uv run python labs/04-mcp-server/check.py --only 1
```

<details>
<summary>Hint 1</summary>

`shop.check_stock(sku)` returns a dict. When the dict has an `"error"` key, raise `ToolError` with that message. Otherwise return `json.dumps()` of the dict. `lookup_order()` has the same shape.

</details>

<details>
<summary>Hint 2</summary>

```python
    result = shop.check_stock(sku)
    if "error" in result:
        raise ToolError(result["error"])
    return json.dumps(result)
```

</details>

### Step 3: TODO 2, in `starter.py`

Finish `to_claude_tool()`: turn one tool from the server's list into a tool definition for the Messages API. Then run:

```
uv run python labs/04-mcp-server/check.py --only 2
```

<details>
<summary>Hint 1</summary>

Return a dict with the keys from lab 02's `TOOLS` apart from `strict`: `name`, `description`, `input_schema`. Read each value from the attribute of `mcp_tool` with the same name. In mcp 2.x those names are snake_case, so it is `input_schema`, not `inputSchema`. Leave `strict` out: the server's schemas do not set `additionalProperties` to false, which strict needs.

</details>

<details>
<summary>Hint 2</summary>

```python
    return {
        "name": mcp_tool.name,
        "description": mcp_tool.description,
        "input_schema": mcp_tool.input_schema,
    }
```

</details>

### Step 4: TODO 3, in `starter.py`

Finish `call_over_mcp()`: ask the server to run one tool, and shape its reply as a `tool_result` block. Then run:

```
uv run python labs/04-mcp-server/check.py --only 3
```

<details>
<summary>Hint 1</summary>

`await mcp_client.call_tool(name, tool_input)` returns a result with `.content`, a list of parts, and `.is_error`. Join the `.text` of the parts whose `.type` is `"text"`. Return `{"type": "tool_result", "content": <that one string>, "is_error": <the result's is_error>}`. The provided `recorded_call()` adds the `tool_use_id`.

</details>

<details>
<summary>Hint 2</summary>

```python
    result = await mcp_client.call_tool(name, tool_input)
    text = "".join(part.text for part in result.content if part.type == "text")
    return {"type": "tool_result", "content": text, "is_error": result.is_error}
```

</details>

### Step 5: Run the starter

This step calls the Claude API, so it needs a key or `--replay`.

```
uv run python labs/04-mcp-server/starter.py
```

The `[mcp]` lines come from your client; the `[server]` lines, on stderr, come from the server process.

<details>
<summary>Expected output</summary>

```
[mcp] connected to little-pika-shop over stdio (protocol 2026-07-28)
[mcp] tools: lookup_order, check_stock
[api] call 1 -> stop_reason=tool_use
[mcp] call_tool lookup_order {'order_id': 'PK-1004'}
[server] lookup_order('PK-1004')
[api] call 2 -> stop_reason=tool_use
[mcp] call_tool check_stock {'sku': 'BOOT-HIKE-10'}
[server] check_stock('BOOT-HIKE-10')
[api] call 3 -> stop_reason=end_turn
Order PK-1004 hasn't shipped yet and is still processing. It has one pair of Scree mid hiking boots in US 10, and they're out of stock right now. They're expected back on November 28, 2026.
```

These lines are from the run recorded on 2026-11-27. `--replay` prints them again, with a `REPLAY:` line on stderr that gives that date. On a live run the last line is Claude's wording, so yours will differ, and the number of API calls can differ too.

</details>

### Step 6: Run every checkpoint

```
uv run python labs/04-mcp-server/check.py
```

Checkpoint 4 is the reveal.

<details>
<summary>Expected output</summary>

```
Lab 04: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [04.1] Your server answers without any model
CHECKPOINT PASSED  [04.2] Tools convert to plain definitions
CHECKPOINT PASSED  [04.3] MCP results become tool_result blocks
[mcp] connected to little-pika-shop over stdio (protocol 2026-07-28)
[mcp] tools: lookup_order, check_stock
[api] call 1 -> stop_reason=tool_use
[mcp] call_tool lookup_order {'order_id': 'PK-1004'}
[server] lookup_order('PK-1004')
[api] call 2 -> stop_reason=tool_use
[mcp] call_tool check_stock {'sku': 'BOOT-HIKE-10'}
[server] check_stock('BOOT-HIKE-10')
[api] call 3 -> stop_reason=end_turn
    You predicted <your letter>. What happened: a.
    Evidence: 0 occurrences of "mcp" in 3 requests to the Claude API; your program made 2 MCP calls
CHECKPOINT PASSED  [04.4] Prediction check
CHECKPOINT PASSED  [04.5] Same answer as lab 02, different plumbing
Lab 04: 5 of 5 checkpoints passed.
```

The two counts in the evidence line come from your run.

</details>

## Checkpoints

Each checkpoint prints `CHECKPOINT PASSED`, `NOT YET` when a TODO is still open, or `CHECKPOINT FAILED` when a result is wrong, with the reason on the next line. Checkpoints 1 to 3 never call the Claude API.

### Checkpoint 1: Your server answers without any model

```
uv run python labs/04-mcp-server/check.py --only 1
```

<details>
<summary>Expected output, and what it checks</summary>

```
Lab 04: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [04.1] Your server answers without any model
Lab 04: 1 of 1 checkpoints passed.
```

While TODO 1 is open you see this instead:

```
NOT YET            [04.1] Your server answers without any model
    TODO 1: return the shop's stock for this SKU as a JSON string (in my_server.py; did you save the file?)
```

The check connects a client to `my_server.py` inside its own process. `check_stock("BOOT-HIKE-10")` must parse to `in_stock` 0 and `restock_date` 2026-11-28, while an unknown SKU and `lookup_order("PK-9999")` must come back with `is_error` set. A server hides a crash from its clients, which see only `Error executing tool check_stock`, so the check then calls your function directly to name the real error.

</details>

### Checkpoint 2: Tools convert to plain definitions

```
uv run python labs/04-mcp-server/check.py --only 2
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [04.2] Tools convert to plain definitions
```

For every tool the server lists, `to_claude_tool()` returns exactly the keys `name`, `description` and `input_schema`, holding the server's values, with no `strict` key.

</details>

### Checkpoint 3: MCP results become tool_result blocks

```
uv run python labs/04-mcp-server/check.py --only 3
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [04.3] MCP results become tool_result blocks
```

Against your server, `call_over_mcp()` returns `type` `"tool_result"` and `content` as one string. `is_error` is False for PK-1004 and True for PK-9999.

</details>

### Checkpoint 4: Prediction check

```
uv run python labs/04-mcp-server/check.py --only 4
```

It runs `answer()`, which starts your server as a subprocess and asks the question, so it needs a key or `--replay`.

<details>
<summary>Expected output, and what it checks</summary>

```
    You predicted <your letter>. What happened: a.
    Evidence: 0 occurrences of "mcp" in 3 requests to the Claude API; your program made 2 MCP calls
CHECKPOINT PASSED  [04.4] Prediction check
```

The check reads every request your program sent to the Claude API. In each body the string `mcp` appears zero times in any case, and the tools offered are exactly `lookup_order` and `check_stock`, with no `mcp_servers` key or `mcp_toolset` tool. Your program also made one MCP call for each `tool_use` block Claude sent, and at least one in all. The count skips the random strings the API itself issued (thinking signatures and ids), where three letters can line up by chance.

</details>

### Checkpoint 5: Same answer as lab 02, different plumbing

```
uv run python labs/04-mcp-server/check.py --only 5
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [04.5] Same answer as lab 02, different plumbing
```

The `tool_result` your program sent for `lookup_order` holds `"status": "processing"`, and the answer names the 28th. The loop may take at most six API calls.

</details>

## Now break it

Two minutes. In `my_server.py`, rename the function `check_stock` to `stock_level`: the name after `def`, nothing else. Write one line: what tool names will Claude's request carry now? Then run the starter:

```
uv run python labs/04-mcp-server/starter.py
```

<details>
<summary>What happens</summary>

The `[mcp] tools:` line now reads `lookup_order, stock_level`, and that list is what your request offered Claude. The tool list comes from the server at run time, and the model just sees names. With a key, expect Claude to ask for `stock_level` and give the same answer; this edit has not been run live. In replay, the replies were recorded before your edit, so they still ask for `check_stock`, and your server answers `Unknown tool: check_stock`. The replayed answer still names the 28th only because it was recorded too.

</details>

Rename it back when you are done. On the read-and-run track, make the same rename in `shop_server.py` and run `solution.py`, or `peek_server.py` if you have no key. Then rename it back, because lab 05 starts `shop_server.py` and asks for `check_stock` by name.

## Say it to a customer

Two minutes, in pairs. The customer asks: "Do we need MCP to use tools?" One of you answers aloud. Then compare the answer with the first question in [quickref.md](quickref.md).

## If it fails

The rows for this lab come first. The shared rows for setup, keys, and network follow.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'mcp.server.fastmcp'. This is mcp 2.x, where FastMCP was renamed to MCPServer ...` (observed offline, mcp 2.3.0) | Code or a tutorial written for mcp 1.x | `from mcp.server import MCPServer`, then `mcp = MCPServer("little-pika-shop")` |
| `AttributeError: 'Tool' object has no attribute 'inputSchema'. Did you mean: 'input_schema'?` (observed offline, mcp 2.3.0) | v1 camelCase | `input_schema` (and `is_error`, `structured_content`) |
| `ImportError: cannot import name 'McpError' from 'mcp' (...). Did you mean: 'MCPError'?` or `ImportError: cannot import name 'streamablehttp_client' from 'mcp.client.streamable_http'` (both observed offline, mcp 2.3.0) | v1 names | `MCPError`; for HTTP, `Client("http://.../mcp")`. The mcp v2 migration guide lists the other renames |
| `ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)` (observed offline, mcp 2.3.0) | An error inside `async with Client(...)`, wrapped by anyio | The real error is the innermost one: read the last block of the traceback. labkit's `run_async` and `check.py` already unwrap it |
| `Failed to parse JSONRPC message from server`, then a traceback ending in `Invalid JSON: expected value at line 1 column 1 [type=json_invalid, input_value='...', input_type=str]` (observed offline, mcp 2.3.0, with a `print()` at import; the run went on). A hang or a timeout *(expected, not yet observed)* | Something printed to stdout in the server. `input_value` shows what was printed | Use `logging`, which writes to stderr, and remove `print` from the server |
| The server's `SyntaxError` on stderr, then `mcp.shared.exceptions.MCPError: Connection closed` (observed offline, mcp 2.3.0) | A typo in `my_server.py` | Run `uv run python labs/04-mcp-server/my_server.py` alone to see the error. `check.py --only 1` names it too |
| `can't open file '...': [Errno 2] No such file or directory` on stderr, then `MCPError: Connection closed` (observed offline, mcp 2.3.0) | A wrong server path, such as a relative path run from another folder | Build the path from `Path(__file__).parent`, and use `sys.executable` as the command |
| The server cannot see an environment variable you set | The server process gets only an allow-list of your variables: `HOME`, `LOGNAME`, `PATH`, `SHELL`, `TERM` and `USER` on macOS and Linux, a longer list on Windows (read in the installed mcp 2.3.0 source) | Pass `env=` in `StdioServerParameters` |
| `RuntimeError: Client must be used within an async context manager` (observed offline, mcp 2.3.0) | Calling the client outside `async with` | Keep calls inside the block |
| A tool result that says only `Error executing tool check_stock` (observed offline, mcp 2.3.0) | The tool raised something other than `ToolError`, such as the `NotImplementedError` of an open TODO 1, or returned a dict where a string was due | `check.py --only 1` names the real error, and the server logs its traceback on stderr |
| A tool result `Error executing tool check_stock: 1 validation error for check_stockArguments ... Field required` (observed offline, mcp 2.3.0) | Claude or your code sent the wrong argument name | Check the `tool_input` keys against `input_schema` |
| A tool result `Unknown tool: check_stock` (observed offline, mcp 2.3.0) | The server has no tool by that name, as after the "Now break it" rename | Compare the name with the `[mcp] tools:` line |
| Ctrl-C does not stop a stdio server on Windows *(expected, not yet observed)* | Console signal handling | Close the terminal window, or end the `python` process in Task Manager |

### Setup, keys, and network

These rows are shared by every lab. They are [section 2.6 of the series spec](../../LAB_SPEC.md#26-shared-failure-rows-every-sheet-reproduces-these), reproduced here.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `uv: command not found` (bash) or `uv is not recognized` (PowerShell) | uv is not installed, or the terminal was opened before installing it | Install from https://docs.astral.sh/uv/ and open a new terminal |
| uv says its version is too old for this project | `[tool.uv] required-version` in `pyproject.toml` | `uv self update` |
| uv cannot download Python or packages, or reports a certificate error | A corporate proxy or TLS inspection | Set `HTTPS_PROXY` (bash `export HTTPS_PROXY=http://proxy:port`, PowerShell `$env:HTTPS_PROXY="http://proxy:port"`); ask IT for the company root certificate; or open the repo in a Codespace (`.devcontainer/`) |
| The first `uv sync` takes minutes | It downloads Python and the packages; `uv sync --extra agent` adds about 370 MB for the Agent SDK | Run it the day before (lab 00 is pre-work) |
| `ModuleNotFoundError: No module named 'labkit'` | The file was run with plain `python`, or with the editor's Run button | Run through `uv run python ...` from the repo root |
| A system or conda Python is used | The command did not go through uv | `uv run` reads `.python-version` (3.12) and uses the repo's `.venv` |
| A key in `.env` is ignored, an old key is used | `ANTHROPIC_API_KEY` is exported in your shell profile, and the shell wins over `.env` | `uv run python -m labkit.doctor` says which source wins; unset the shell one (bash `unset ANTHROPIC_API_KEY`, PowerShell `Remove-Item Env:ANTHROPIC_API_KEY`) |
| `.env` is ignored | Saved as `.env.txt` (Windows hides the extension), or not at the repo root | Rename it to exactly `.env` next to `pyproject.toml`; the doctor lists stray `.env*` files |
| `... is not plain text (it looks like UTF-16 ...)` | `.env` was written with a PowerShell `>` redirect | Delete it and recreate it in your editor, saved as UTF-8 |
| The doctor says the key has a quote mark or a space | Pasted with smart quotes or a line break | Copy it again from the Console into a plain-text editor |
| `credit balance is too low` *(expected, not yet observed)* | A personal key with no credits | Add credits, use the room's key, or `--replay` |
| `anthropic.APIConnectionError` or a timeout | No network, a captive portal (hotel Wi-Fi sign-in page), or a proxy you have not set | Open a browser page to clear the portal; set `HTTPS_PROXY`; or `--replay` |
| `CERTIFICATE_VERIFY_FAILED` | `SSL_CERT_FILE` is set to a missing or stale bundle (conda sets one on some platforms). Without it, httpx2 uses the operating system trust store on macOS and Windows | Unset `SSL_CERT_FILE`. On Linux, WSL, or a container, point it at your company bundle |
| `RateLimitError` (429) | Rate limits belong to the organization and workspace, not the key, so a room shares them | Wait and rerun; the facilitator staggers rows or switches rows to `--replay` |
| 529 `overloaded_error` *(expected, not yet observed)* | High load on the API | Rerun in a minute, or `--replay` |
| The code looks right but the TODO is still reported open | The file was not saved | Save, then rerun |
| `SyntaxError` with odd quote marks, or `IndentationError` | Code pasted from a slide or PDF with smart quotes, or mixed tabs and spaces | Retype the quotes; use the hint's code block, which is plain text |
| Replay: `There is no recording for this step yet` | The step's recording is missing from your copy. The repository ships one for every lab step | Restore the lab's `fixtures/` folder from the repository (a fresh clone has it), or run the step live with a key |
| Replay: `Your code just made API call N ... the recording for this step holds M` | Your loop makes an extra call, or you ran one step twice in a process | Compare your loop with Hint 2; each step runs in its own process |
| Replay: `note: API call N: your request differs from the recorded one` | Your wording or order differs from the recording. Replies are still the recorded ones | Usually fine; the checks still test your requests |
| Your editor's AI completion suggests `FastMCP`, `content[0].text`, `temperature`, or `inputSchema` | It learned from older code | Follow the sheet; these are the shapes this series corrects |

## What you can do now

You can put tools behind an MCP server once and reach them from your own code or from any MCP host, Claude Code included. "MCP is a feature of the model" is not how it works: your program spoke MCP, and the model saw two plain tools. So when a customer asks whether they need MCP, you can say what it buys them: one tool server that many apps can share.

## Precisely speaking

> With the MCP connector (beta), the Messages API itself can act as the MCP client for a remote server. On the Claude API the request carries an `mcp_servers` entry and a matching `mcp_toolset` in `tools`, under the beta header `mcp-client-2026-09-15`. The connector supports tool calls only, and the server must be publicly reachable over HTTP, so a local stdio server like this one cannot be connected. That moves the client into Anthropic's API, not into the model: the model still never speaks MCP. An MCP server can also offer resources and prompts; this lab uses only its tools.

## Go further

Serve the same file over Streamable HTTP. Change the last line of `my_server.py` to `mcp.run(transport="streamable-http", port=8765)`, and start it in a second terminal with `uv run python labs/04-mcp-server/my_server.py`. In `answer()`, change `Client(server)` to `Client("http://127.0.0.1:8765/mcp")`, then run the starter with a key. Then read the [MCP connector page](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector) and write down what you would need to let Anthropic's API be the client instead.

This task has not been run for this sheet. The address comes from the installed mcp 2.3.0 source, where `run(transport="streamable-http")` serves `http://127.0.0.1:<port>/mcp`.
