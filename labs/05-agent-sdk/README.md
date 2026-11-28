# Lab 05: Build an agent with the Agent SDK

## Predict

While the agent runs, what is it calling?

* **(a)** the Messages API, with the `tool_use` and `tool_result` blocks from lab 02
* **(b)** a separate agent API with its own step types
* **(c)** a model on your machine

Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do.

## The question this lab settles

What is an agent calling while it works?

Little Pika Gear Co. and all of its data are invented for these labs.

## Time

25 minutes solo, 30 in a room. Both are estimates until the pilot.

The async code is provided. You fill in two settings in `build_options()` and one short function, `tool_uses()`.

## You will need

* The Agent SDK, installed once with `uv sync --extra agent`. The package bundles a Claude Code binary and adds about 370 MB, so run it before the session. A plain `uv sync` later removes it again, so keep using `uv sync --extra agent`.
* Nothing else for steps 1 and 2. Checkpoint 1 reads your settings and never starts the agent, so it needs no key or recording.
* For steps 3 and 4, and for a run of `solution.py`, a key in `.env`, or the `--replay` flag. The agent runs Claude Code, which reads the key from its environment, and labkit copies the key from `.env` into the environment when a lab starts. If you are signed in to Claude Code on this machine, the agent can run on that login when no key is set, so set the key to bill where you expect. In the live run of 2026-11-27, one run of this lab cost about $0.01 by Claude Code's own estimate.
* **Read-and-run track.** If your Python is rusty, make the prediction and run `uv run python labs/05-agent-sdk/solution.py` instead of doing the TODOs. Then do "Now break it" and "Say it to a customer" with everyone else. This is a full way to do the lab, and `check.py --solution` shows you the reveal.

**Replay.** `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.

With `--replay`, steps 3 and 4 answer from this lab's recording, `fixtures/lab05.json`, with no key and no network. It was recorded on 2026-11-27. Replay feeds the messages Claude Code sent during that run through the SDK's own parser. It never starts Claude Code or your MCP server, so the half of checkpoint 3 that needs them is skipped.

## From the last lab

From lab 04: the finished `shop_server.py`, started by the agent instead of by your client.

## Steps

Run every command from the repo root. The commands are the same in bash, zsh, Git Bash, and PowerShell.

### Step 1: Read `build_options()`

Set `PREDICTION` in `starter.py` if you have not yet. Then read `build_options()` in `starter.py`, with the comment on each field it provides. Two of them keep your own setup away from the agent. `setting_sources=[]` keeps your settings files and CLAUDE.md out. `strict_mcp_config=True` keeps your other MCP servers out.

### Step 2: TODO 1 and TODO 2, in `starter.py`

In `build_options()`, replace each `raise` line with the value its TODO describes: the shop's MCP server as `mcp_servers` (TODO 1), and the tools the agent may call without asking as `allowed_tools` (TODO 2). Then run:

```
uv run python labs/05-agent-sdk/check.py --only 1
```

<details>
<summary>Hint 1</summary>

`mcp_servers` is a dict from a server name to its settings. A stdio server's settings are a dict with `"type": "stdio"`, a `"command"`, and a list of `"args"`. The command is `sys.executable`, the Python that runs this file, and the one argument is `str(SHOP_SERVER)`.

The agent knows an MCP tool by its full name, `mcp__<server name>__<tool name>`. The shop server's tools are `lookup_order` and `check_stock`, as in lab 04.

</details>

<details>
<summary>Hint 2</summary>

```python
    mcp_servers = {"shop": {"type": "stdio", "command": sys.executable, "args": [str(SHOP_SERVER)]}}
```

```python
    allowed_tools = ["mcp__shop__lookup_order", "mcp__shop__check_stock"]
```

</details>

<details>
<summary>Expected output</summary>

```
Lab 05: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [05.1] It can only touch your tools
Lab 05: 1 of 1 checkpoints passed.
```

While TODO 2 is still open you see this instead:

```
NOT YET            [05.1] It can only touch your tools
    TODO 2: in build_options(), list the two shop tools in allowed_tools (in starter.py; did you save the file?)
```

</details>

### Step 3: Run the starter

This step needs a key or `--replay`.

```
uv run python labs/05-agent-sdk/starter.py
```

Each line that starts with `[agent]` is one message the SDK handed to your code, printed as it arrives. Read the last two `[agent]` lines: how the run ended, and what it used. The first run is slower while Claude Code starts and connects to your MCP server. After the answer, the run stops at TODO 3, your next step.

<details>
<summary>Expected output</summary>

```
[agent] session started, tools: mcp__shop__check_stock, mcp__shop__lookup_order
[agent] MCP server shop: connected
[agent] tool_use mcp__shop__lookup_order {'order_id': 'PK-1004'}
[agent] tool_result (from your MCP server)
[agent] tool_use mcp__shop__check_stock {'sku': 'BOOT-HIKE-10'}
[agent] tool_result (from your MCP server)
[agent] done: success in 3 turns, about $0.01
[agent] usage: input_tokens=6, output_tokens=278, cache_creation_input_tokens=1662, cache_read_input_tokens=2702   (lab 01 printed the same meter)
Your order PK-1004 hasn't shipped yet. It's still processing, and you placed it on November 19. The Scree mid hiking boots in US 10 are out of stock right now and should be back tomorrow, November 28, 2026. The out-of-stock boots are probably why the order hasn't shipped, though the order record doesn't say so.
NOT YET: TODO 3: in tool_uses(), return the name of every ToolUseBlock, in order (in starter.py; did you save the file?)
```

This is what the run recorded on 2026-11-27 printed, followed by the line your starter adds while TODO 3 is open. That `NOT YET` line goes to stderr. A run of your own prints its own token counts and cost, and Claude words the answer its own way. It can also take a different number of turns. Most of the input sits in the two cache fields, because Claude Code caches its prompt. The word `tomorrow` in the answer dates from the day of the recording, and nothing your code sent held that date ("Precisely speaking" has more). If the first line lists more tools than your two, that is fine: the checks look only for yours. In replay, each `tool_result` line says `(from the recording)`.

</details>

### Step 4: TODO 3, in `starter.py`

Finish `tool_uses()`: return the name of every tool the agent called, in the order it called them. Then run every checkpoint:

```
uv run python labs/05-agent-sdk/check.py
```

Checkpoint 2 is the reveal.

<details>
<summary>Hint 1</summary>

`messages` is the list `run_agent()` returned. Keep the messages that are an `AssistantMessage`. Each one has `.content`, a list of blocks. Keep the blocks that are a `ToolUseBlock`, and collect each one's `.name`. Test both with `isinstance()`. A message can hold a `ThinkingBlock` or a `TextBlock` instead, so do not assume where a tool call sits.

</details>

<details>
<summary>Hint 2</summary>

```python
    return [
        block.name
        for message in messages
        if isinstance(message, AssistantMessage)
        for block in message.content
        if isinstance(block, ToolUseBlock)
    ]
```

</details>

<details>
<summary>Expected output</summary>

```
Lab 05: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [05.1] It can only touch your tools
[agent] session started, tools: mcp__shop__check_stock, mcp__shop__lookup_order
[agent] MCP server shop: connected
[agent] tool_use mcp__shop__lookup_order {'order_id': 'PK-1004'}
[agent] tool_result (from your MCP server)
[agent] tool_use mcp__shop__check_stock {'sku': 'BOOT-HIKE-10'}
[agent] tool_result (from your MCP server)
    num_turns: 3
    You predicted <your letter>. What happened: a.
    Evidence: the agent's turns were tool_use and tool_result blocks, billed as input and output tokens on claude-opus-5-5
CHECKPOINT PASSED  [05.2] Prediction check
CHECKPOINT PASSED  [05.3] The agent finished and answered
Lab 05: 3 of 3 checkpoints passed.
```

The `[agent]` lines and `num_turns` come from your run. In replay, checkpoint 3 also prints `skipped in replay: needs the live Claude Code runtime (the init message's tool list, permission_denials)` before its result.

</details>

## Checkpoints

Each checkpoint prints `CHECKPOINT PASSED`, `NOT YET` when a TODO is still open, or `CHECKPOINT FAILED` when a result is wrong, with the reason on the next line. Checkpoint 1 never starts the agent. Checkpoints 2 and 3 share one run of it.

### Checkpoint 1: It can only touch your tools

```
uv run python labs/05-agent-sdk/check.py --only 1
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [05.1] It can only touch your tools
```

On `build_options()`: `tools` is `[]`, `strict_mcp_config` is True, `setting_sources` is `[]`, `permission_mode` is `"dontAsk"`, `env` sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY` to `"1"`, and `allowed_tools` holds exactly `mcp__shop__lookup_order` and `mcp__shop__check_stock`. The server named `shop` has `sys.executable` as its command, and its first argument is the path of lab 04's `shop_server.py`, as a string.

</details>

### Checkpoint 2: Prediction check

```
uv run python labs/05-agent-sdk/check.py --only 2
```

It runs the agent, so it needs a key or `--replay`.

<details>
<summary>Expected output, and what it checks</summary>

After the `[agent]` lines of the run:

```
    num_turns: 3
    You predicted <your letter>. What happened: a.
    Evidence: the agent's turns were tool_use and tool_result blocks, billed as input and output tokens on claude-opus-5-5
CHECKPOINT PASSED  [05.2] Prediction check
```

The check reads the typed messages the SDK handed back, not printed text. An `AssistantMessage` holds a `ToolUseBlock` named `mcp__shop__lookup_order`, and a later `UserMessage` holds the `tool_result` for that block's id. The `ResultMessage` has a `model_usage` entry for the model, with input and output token counts. The reveal needs only TODO 1 and TODO 2.

</details>

### Checkpoint 3: The agent finished and answered

```
uv run python labs/05-agent-sdk/check.py --only 3
```

<details>
<summary>Expected output, and what it checks</summary>

After the `[agent]` lines of the run:

```
CHECKPOINT PASSED  [05.3] The agent finished and answered
```

The last message is a `ResultMessage` with `subtype` `"success"` and `is_error` False. Its `result` names the 28th and `num_turns` is at most 8. `tool_uses()` returns the name of every tool call in the stream, in order, and the order lookup comes before the stock check. A live run also checks the half that replay cannot: the init message lists both `mcp__shop__` tools, and `permission_denials` is empty. In replay that half prints `skipped in replay: needs the live Claude Code runtime`, and the rest still runs.

</details>

## Now break it

Two minutes. In `build_options()`, remove `"mcp__shop__check_stock"` from `allowed_tools`. Write one line: what will the agent do when it needs the stock? Then run the starter with a key:

```
uv run python labs/05-agent-sdk/starter.py
```

<details>
<summary>What happens</summary>

Expected from the permissions docs, and not yet seen in a live run of this lab: the agent still has the tool, because `allowed_tools` approves tools and does not hide them. Claude asks for `mcp__shop__check_stock`, and `dontAsk` turns the permission prompt into a denial. The `tool_result` line comes back with `is_error=True`, and the run ends with an `[agent] permission denied: mcp__shop__check_stock` line, read from `permission_denials` in the result. The agent asked, and `dontAsk` denied it. Claude then answers without the stock.

Without a key, run `uv run python labs/05-agent-sdk/check.py --only 1` instead. Replay cannot show a denial, because Claude Code handles permissions, but checkpoint 1 catches the change offline:

```
CHECKPOINT FAILED  [05.1] It can only touch your tools
    allowed_tools should name exactly mcp__shop__lookup_order and mcp__shop__check_stock. It holds ['mcp__shop__lookup_order']
```

</details>

Put the name back when you are done. On the read-and-run track, make the same edit in `solution.py` and run it. Put the name back afterwards.

## Say it to a customer

Two minutes, in pairs. The customer asks: "Is the Agent SDK a different API?" One of you answers aloud. Then compare the answer with the first question in [quickref.md](quickref.md).

## If it fails

The rows for this lab come first. The shared rows for setup, keys, and network follow.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'claude_agent_sdk'` from `starter.py` or `solution.py`, or `No module named 'claude_agent_sdk'. This lab needs the Agent SDK: run uv sync --extra agent, then run this again.` from `check.py` (both observed offline, with the package hidden from Python) | The `agent` extra is not installed, or a later plain `uv sync` removed it | `uv sync --extra agent` |
| `There is no recording for this agent run yet (lab05.json). Run without --replay if you have an API key, or ask your facilitator.` (observed offline, with replay pointed at an empty folder) | The recording, `fixtures/lab05.json`, is missing from your copy of the repository | Restore `labs/05-agent-sdk/fixtures/` from the repository (a fresh clone has it), or run with a key. Checkpoint 1 runs without either |
| `CHECKPOINT FAILED  [05.1] It can only touch your tools` with `allowed_tools should name exactly ...` (observed offline) | The list is not exactly the two full names. A wildcard such as `mcp__shop__*` works in the SDK, but this lab asks for the names | Use the two full names from Hint 2 |
| `CLINotFoundError` *(expected, not yet observed)* | The source distribution was installed (for example on ARM64 Windows), so there is no bundled Claude Code binary | Install Claude Code natively, or set `cli_path` |
| The first run hangs, or the binary is blocked or quarantined *(expected, not yet observed)* | Endpoint security scanning the bundled Claude Code binary on first launch | Wait and rerun; ask IT to allow it; or follow along with `--replay`, which never starts the binary |
| `Not logged in` or `Invalid API key` *(expected, not yet observed)* | `ANTHROPIC_API_KEY` not in this process's environment; the SDK does not read `.env` | labkit loads `.env` into the environment on import; otherwise set it in the shell (bash `export ANTHROPIC_API_KEY=...`, PowerShell `$env:ANTHROPIC_API_KEY="..."`) |
| The agent runs with no key set, or bills somewhere you did not expect *(expected, not yet observed)* | If you are signed in to Claude Code, the agent can run on that login when no key is set | Set `ANTHROPIC_API_KEY` so the lab bills where you expect. With both present in the live run of 2026-11-27, Claude Code printed that `ANTHROPIC_API_KEY or another auth source is set and takes precedence over your claude.ai login`. That was one machine and one run |
| Connection or certificate errors from the agent while labs 01 to 04 work *(expected, not yet observed)* | Claude Code is a separate program: it reads `HTTPS_PROXY`, and takes extra certificates from `NODE_EXTRA_CA_CERTS`, not `SSL_CERT_FILE` (Claude Code network configuration docs) | Set `HTTPS_PROXY` and, behind TLS inspection, `NODE_EXTRA_CA_CERTS` to your company bundle (bash `export NODE_EXTRA_CA_CERTS=/path/to/bundle.pem`, PowerShell `$env:NODE_EXTRA_CA_CERTS="C:\path\to\bundle.pem"`) |
| No `mcp__shop__` tools on the `[agent] session started` line, or the `[agent] MCP server shop:` line does not say `connected` *(expected, not yet observed)* | Wrong server path, or the server crashed on start | Run `uv run python labs/04-mcp-server/shop_server.py` by itself (Ctrl-C stops it); `check.py --only 1` checks the path |
| `[agent] permission denied: ...`, and Claude says it cannot look things up *(expected, not yet observed)* | Tool names in `allowed_tools` do not match `mcp__shop__<tool>` (`dontAsk` denies the rest) | Copy the names from the `[agent] session started` line |
| A `ToolSearch` call appears before your tools *(expected, not yet observed)* | `tools=[]` was removed, so tool search defers your MCP tools | Put `tools=[]` back |
| Other MCP servers or rules you did not write show up *(expected, not yet observed)* | `strict_mcp_config` or `setting_sources=[]` removed, or auto memory on | Keep both, and the `env` line |
| `[agent] done: error_max_turns` or `error_max_budget_usd` *(expected, not yet observed)* | Guards tripped | Raise `max_turns`; the budget is an estimate, so leave headroom |
| First run is slow *(expected, not yet measured)* | The first turn waits for a stdio MCP server to connect (up to `MCP_TIMEOUT`, 30 seconds by default, per the MCP docs), plus Claude Code start-up | Expected; wait for it |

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

You can turn a tool server into a working agent in about 20 lines and explain what the Agent SDK supplies: the loop and the MCP client you wrote by hand, along with permissions and retries. "An agent needs a different kind of model call" is not true of the Agent SDK: it runs the same Messages API loop you wrote in labs 02 and 04, with `tool_use` going out and `tool_result` coming back, metered in the same input and output tokens. You can tell a customer when they would pick it over writing the loop themselves, or over Managed Agents.

## Precisely speaking

> Managed Agents (beta, header `managed-agents-2026-04-01`) is a separate API where Anthropic hosts the loop and a sandbox, so "not a different API" is true of the Agent SDK and not of every agent product. With a string `system_prompt`, your prompt replaces Claude Code's system prompt. Claude Code still adds some context of its own: in the recorded run the reply says the boots are back "tomorrow", and nothing your code sent held the day's date. `setting_sources=[]` still leaves some inputs in: Claude Code reads `~/.claude.json` and managed policy settings either way, and loads auto memory unless you turn it off, which is why this lab also sets `strict_mcp_config` and the auto memory variable. In the run recorded on 2026-11-27, the result's usage counted 6 plain input tokens, 1,662 written to the cache and 2,702 read from it, because Claude Code caches its prompt. The same result listed a second model beside `claude-opus-5-5`: 1,194 input tokens and 224 output tokens on `claude-haiku-5-5`, which the lab's code never names. That is one run; yours may differ.

## Go further

Add a `PreToolUse` hook that prints every tool call and blocks `check_stock` for SKUs that start with `HDLP`. A hook is an async function `(input_data, tool_use_id, context)`, and `input_data` holds `tool_name` and `tool_input`. It returns `{}` to let a call through, or a `hookSpecificOutput` with `"permissionDecision": "deny"` and a reason to block it. Import `HookMatcher` from `claude_agent_sdk`, pass `hooks={"PreToolUse": [HookMatcher(hooks=[your_hook])]}` in `build_options()`, then ask about the headlamp:

```
uv run python labs/05-agent-sdk/solution.py "Is the HDLP-300 headlamp in stock?"
```

The hook reference is at https://code.claude.com/docs/en/agent-sdk/python#hook-types. Optional, and only after a live run confirms it works: point the agent at a small local logging pass-through with `ANTHROPIC_BASE_URL` in `options.env`, so each `POST /v1/messages` prints.

This task needs a key, and it has not been run for this sheet.
