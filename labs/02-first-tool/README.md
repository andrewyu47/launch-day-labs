# Lab 02: Give Claude a tool

## Predict

A customer writes to the shop: "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"

You send the question and both tool definitions in one call. What comes back from that one call?

* **(a)** the finished answer with the order status
* **(b)** a request naming a tool and its arguments, and no answer
* **(c)** an error, because nothing ran the tool

Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do.

Little Pika Gear Co. is a made-up shop, and all of its data is invented for these labs.

## The question this lab settles

Where does a tool run?

## Time

30 minutes solo, 35 in a room. Both are estimates until a pilot measures them.

## You will need

* A machine that passes `uv run python -m labkit.doctor` (lab 00).
* An API key in `.env`, or the `--replay` flag. In the live run of 2026-11-27, one pass of this lab's checks used 3,309 input tokens and 317 output tokens, which is about $0.02 at list prices. The token counts are that one run's, and the dollar figure is an estimate.
* `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.
* Replay answers from the two recordings in `labs/02-first-tool/fixtures/`, made on 2026-11-27, with no key and no network. Checkpoints 1 and 3 make no API call, so they need no key and no recording.
* Python rusty? Take the read-and-run track: make the prediction, run `uv run python labs/02-first-tool/solution.py`, then do "Now break it" and "Say it to a customer". Skip the TODOs. It is a full way to do this lab.

## From the last lab

From lab 01: the message list you build and resend, and appending `response.content` unchanged.

## Steps

Run every command from the repository root. The commands are the same in bash and PowerShell, and every one also takes `--replay`.

### Step 1: read the tools

Open `labs/02-first-tool/starter.py` and read `TOOLS`. In each description, find the sentence that says when to call the tool. This step has no command.

### Step 2: TODO 1 in `run_tool()`

Run one of your two tools by name, here in your code, and wrap what it returned in a result dict. A tool name you never defined becomes an error result, not an exception. Then run checkpoint 1. It makes no API call, so it needs no key:

```
uv run python labs/02-first-tool/check.py --only 1
```

<details>
<summary>Hint 1</summary>

Keep a dict from tool name to function, `{"lookup_order": lookup_order, "check_stock": check_stock}`, and call the function with `**tool_input` so each argument arrives by name. For a name that is not in the dict, set the content to `json.dumps({"error": "..."})` and say which tools exist. `json.loads(content)` turns the text back into a dict, so `"error" in json.loads(content)` gives you `is_error`. Return `{"type": "tool_result", "content": ..., "is_error": ...}`.

</details>

<details>
<summary>Hint 2</summary>

Replace the TODO comment and the `raise` line with:

```python
    tools = {"lookup_order": lookup_order, "check_stock": check_stock}
    if name in tools:
        content = tools[name](**tool_input)  # strict: True in TOOLS means the arguments match the schema
    else:
        # A tool you never defined. Say so in the result instead of raising: Claude reads it and can recover.
        content = json.dumps({"error": f"There is no tool named {name!r}. The tools are lookup_order and check_stock."})
    return {"type": "tool_result", "content": content, "is_error": "error" in json.loads(content)}
```

</details>

### Step 3: TODO 2a in `first_call()`

Make one call that sends the question and offers Claude both tools. Then run your file:

```
uv run python labs/02-first-tool/starter.py
```

Read the `stop_reason` line and the `content blocks` line it prints. Claude decides on each request whether to think first, so the block types may or may not start with `thinking`, as in lab 01. The run then stops at TODO 2b. Now run the prediction check:

```
uv run python labs/02-first-tool/check.py --only 2
```

<details>
<summary>Hint 1</summary>

`client.messages.create(model=..., max_tokens=..., system=..., tools=..., messages=[...])`: the call from lab 01, plus `tools=TOOLS`. The message list holds one user message whose content is `question`. Leave out `tool_choice`, because this model rejects a forced tool.

</details>

<details>
<summary>Hint 2</summary>

Replace the TODO comment and the `raise` line with this, and keep the `return` below it:

```python
    response = client.messages.create(
        model=model(),
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        tools=TOOLS,
        messages=[{"role": "user", "content": question}],
    )
```

</details>

### Step 4: TODO 2b in `next_messages()`

Run every tool Claude asked for, and build the message list for the next call. Then run checkpoint 3. It makes no API call: it feeds a ready-made response, with a thinking block and two tool requests, through your function.

```
uv run python labs/02-first-tool/check.py --only 3
```

<details>
<summary>Hint 1</summary>

Loop over `response.content` and keep the blocks whose `block.type` is `"tool_use"`. Each one has `block.id`, `block.name` and `block.input`. Call `run_tool(block.name, block.input)`, then add `"tool_use_id": block.id` to the dict it returns. Return `messages + [assistant_turn, user_turn]`. The assistant turn is `{"role": "assistant", "content": response.content}`, and the user turn's `content` is the list of results.

</details>

<details>
<summary>Hint 2</summary>

Replace the TODO comment and the `raise` line with:

```python
    results = []
    for block in response.content:
        if block.type == "tool_use":
            result = run_tool(block.name, block.input)  # your code runs the tool
            result["tool_use_id"] = block.id  # ties the result to the request it answers
            results.append(result)
    return messages + [
        {"role": "assistant", "content": response.content},  # Claude's turn, unchanged
        {"role": "user", "content": results},  # every result, in one message
    ]
```

</details>

### Step 5: TODO 2c in `answer()`

Write the loop. In plain words: Ask Claude. If it is done, return the text. If it asked for tools, run them and add the results. Ask again. Stop after six tries.

Then run your file and watch for `[your code]` lines between the `[api]` lines:

```
uv run python labs/02-first-tool/starter.py
```

<details>
<summary>Hint 1</summary>

`for call_number in range(1, max_turns + 1):`. In the loop, make the same `client.messages.create(...)` call as `first_call()`, with `messages=messages`. Print `f"[api] call {call_number} -> stop_reason={response.stop_reason}"`, then call `stop_unless_expected(response)`. When `response.stop_reason == "end_turn"`, return the dict from the docstring, with the text joined from the blocks whose type is `"text"`. Otherwise `messages = next_messages(messages, response)`. After the loop, raise an error that says Claude was still asking for tools.

</details>

<details>
<summary>Hint 2</summary>

Keep the two lines above the TODO comment. Replace the comment and the `raise` line with:

```python
    for call_number in range(1, max_turns + 1):
        response = client.messages.create(  # ask Claude
            model=model(),
            max_tokens=MAX_TOKENS,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
        )
        print(f"[api] call {call_number} -> stop_reason={response.stop_reason}")
        stop_unless_expected(response)
        if response.stop_reason == "end_turn":  # it is done: return the text
            return {
                "answer": "".join(block.text for block in response.content if block.type == "text"),
                "api_calls": call_number,
                "tool_calls": CALLS[tool_calls_before:],
                "messages": messages + [{"role": "assistant", "content": response.content}],
            }
        messages = next_messages(messages, response)  # it asked for tools: run them, add the results, ask again
    raise RuntimeError(f"No answer after {max_turns} API calls: Claude was still asking for tools.")  # stop after six tries
```

</details>

### Step 6: run every checkpoint

```
uv run python labs/02-first-tool/check.py
```

## Checkpoints

A checkpoint prints `CHECKPOINT PASSED`, `NOT YET` (a TODO is still open, and the next line names it), or `CHECKPOINT FAILED` (the next line says what is wrong). Run each one before you open its expected output.

### Checkpoint 1: Errors go back to Claude, not up your stack

No API call. It calls your `run_tool()` with an order that does not exist and with a tool nobody defined, then with a real order.

```
uv run python labs/02-first-tool/check.py --only 1
```

<details>
<summary>Expected output</summary>

```
CHECKPOINT PASSED  [02.1] Errors go back to Claude, not up your stack
Lab 02: 1 of 1 checkpoints passed.
```

</details>

### Checkpoint 2: Prediction check

It runs `first_call()` once, then compares your prediction with what came back and with what your code ran.

```
uv run python labs/02-first-tool/check.py --only 2
```

<details>
<summary>Expected output</summary>

```
CHECKPOINT PASSED  [02.2] Prediction check
    You predicted <your letter>. What happened: b.
    Evidence: call 1 stopped at tool_use asking for lookup_order('PK-1004'), and your code had run no tool yet
Lab 02: 1 of 1 checkpoints passed.
```

The first call came back with a request for `lookup_order` and stopped. `CALLS` was still empty: nothing had looked anything up. Before you go on, guess how many API calls the whole answer will take. Checkpoint 4 prints the count.

</details>

### Checkpoint 3: One message holds every result

No API call. It feeds a ready-made response with a thinking block and two tool requests through your `next_messages()` and reads the list you return: the assistant turn unchanged, then one user message with one `tool_result` per request, each carrying its request's id and string content.

```
uv run python labs/02-first-tool/check.py --only 3
```

<details>
<summary>Expected output</summary>

```
[your code] lookup_order('PK-1001')
[your code] check_stock('TENT-2P-FERN')
CHECKPOINT PASSED  [02.3] One message holds every result
Lab 02: 1 of 1 checkpoints passed.
```

</details>

### Checkpoint 4: The answer uses what your code returned

It runs `answer()` with a fresh client and reads the `tool_result` your code sent for `lookup_order`. The last call must end with `end_turn` within six calls, and the answer must give the restock day, 28. A note about the wording never fails it.

### Checkpoint 5: Request hygiene

It reads every request your code sent: the model id, no sampling parameters, no forced tool, the same tools in every request, and a `tool_result` for every `tool_use`, first thing in the next message.

Checkpoints 4 and 5 run with the rest:

```
uv run python labs/02-first-tool/check.py
```

<details>
<summary>Expected output</summary>

This is what the run recorded on 2026-11-27 printed, apart from the first line and the `You predicted` line, which are shown as your starter prints them. `--replay` prints the same, with `replay mode` in the first line. On a live run of your own, Claude's wording and the number of calls can differ; the checks assert on what your code sent and returned, not on wording.

```
Lab 02: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [02.1] Errors go back to Claude, not up your stack
CHECKPOINT PASSED  [02.2] Prediction check
    You predicted <your letter>. What happened: b.
    Evidence: call 1 stopped at tool_use asking for lookup_order('PK-1004'), and your code had run no tool yet
[your code] lookup_order('PK-1001')
[your code] check_stock('TENT-2P-FERN')
CHECKPOINT PASSED  [02.3] One message holds every result
[api] call 1 -> stop_reason=tool_use
[your code] lookup_order('PK-1004')
[api] call 2 -> stop_reason=tool_use
[your code] check_stock('BOOT-HIKE-10')
[api] call 3 -> stop_reason=end_turn
CHECKPOINT PASSED  [02.4] The answer uses what your code returned
    API calls for the whole answer: 3
CHECKPOINT PASSED  [02.5] Request hygiene
Lab 02: 5 of 5 checkpoints passed.
```

And the end of `starter.py` (or `solution.py`):

```
3. The whole loop, in a new conversation (answer)
[api] call 1 -> stop_reason=tool_use
[your code] lookup_order('PK-1004')
[api] call 2 -> stop_reason=tool_use
[your code] check_stock('BOOT-HIKE-10')
[api] call 3 -> stop_reason=end_turn

Order PK-1004 hasn't shipped yet. It's still processing. The Scree mid hiking boots (US 10) are out of stock right now, and they should be back on November 28, 2026. The order is probably waiting on that restock, but I can't confirm the exact ship date.
API calls: 3
```

</details>

## Now break it

Two minutes. In `lookup_order()` in your file (`starter.py`, or `solution.py` on the read-and-run track), add this line just before `return json.dumps(order)`:

```python
    order["status"] = "delivered"
```

Predict in one line what Claude will say about PK-1004 now. Then run your file (`solution.py` on the read-and-run track):

```
uv run python labs/02-first-tool/starter.py
```

With `--replay` the replies are the recorded ones, so the answer cannot change. Run `uv run python labs/02-first-tool/check.py --only 4 --replay` instead (add `--solution` on the read-and-run track) and read why checkpoint 4 fails.

<details>
<summary>What happened</summary>

On a live run, expect Claude to say PK-1004 was delivered: it knows only what your code returned. This edit has not been run live, so that is the expected result, not an observed one. In replay, checkpoint 4 fails with `the tool_result your code sent for lookup_order says status 'delivered'`, and a note says your requests differ from the recorded ones. Delete the line when you are done.

</details>

## Say it to a customer

Two minutes, in pairs. The customer asks: "Can Claude get into our order database?" One partner answers aloud. Then compare the answer with the first question in [`quickref.md`](quickref.md).

## If it fails

| Symptom | Cause | Fix |
| --- | --- | --- |
| `run_tool('lookup_order', {'order_id': 'PK-9999'}) raised AttributeError: 'dict' object has no attribute 'strip'` (observed offline, checkpoint 1) | `tool_input` was passed as one argument | Unpack it: `tools[name](**tool_input)` |
| `run_tool('refund_everything', {}) raised KeyError: 'refund_everything'` (observed offline, checkpoint 1) | No case for a tool name you never defined | Return an error result with `is_error` True that names the tools you have |
| `AttributeError: 'ThinkingBlock' object has no attribute 'text'` in checkpoint 4 (observed offline, from the hand-written test data. In the run recorded on 2026-11-27 the final reply also starts with a thinking block) | The loop reads `response.content[0].text`, and the final reply starts with a thinking block | Join the text blocks by type, as in Hint 2 of step 5 |
| 400 that names `tool_use` ids without `tool_result` blocks after them *(expected, not yet observed; checkpoint 3 catches the cause offline)* | Results sent in separate messages, one missing, or text placed before them | One user message, one `tool_result` per `tool_use`, results first |
| 400 that a `tool_use` id is unknown *(expected, not yet observed; checkpoint 3 catches the cause offline)* | Assistant turn appended as text, so the `tool_use` block was dropped | Append `response.content` unchanged |
| 400 `tool_choice: type "tool" and "any" are not supported for this model.` (quoted from the docs; not yet captured; checkpoint 5 catches the cause in replay) | Forced tool choice | Remove `tool_choice`; name the tool in the prompt |
| 400 about the schema *(expected, not yet observed; checkpoint 5 catches the cause in replay)* | `strict: True` with a schema missing `additionalProperties: False` | Use the schemas in `TOOLS` as given |
| `TypeError` or 400 on `tool_result` content *(expected, not yet observed; checkpoints 1 and 3 catch the cause offline)* | Passing a dict as `content` | `json.dumps()` it to a string |
| Loop never ends | No `max_turns` guard | Keep the guard; print each `stop_reason` |
| Claude answers without calling a tool | The description does not say when to call it, or the question has no order id | Keep the "Call this when..." sentence |

The rows below are the shared rows from section 2.6 of the series spec ([`LAB_SPEC.md`](../../LAB_SPEC.md#26-shared-failure-rows-every-sheet-reproduces-these)), reproduced here.

### Setup, keys, and network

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

You can define a tool and run the loop. "The model runs the tool" is not what happens for tools you define. Claude asks for a lookup and your code runs it, so the model sees only what your code returns. That is the answer a customer's security team wants.

## Precisely speaking

> **Precisely speaking.** Server tools, such as web search, web fetch and code execution, run on Anthropic's infrastructure without your code. That is still not the model running code: the tool runs on Anthropic's side, and Claude reads its result. Lab 06 uses code execution.

## Go further

Rewrite `answer()` with the SDK's tool runner: decorate the two functions with `@beta_tool` (`from anthropic import beta_tool`) and call `client.beta.messages.tool_runner(...).until_done()`. The decorator turns each docstring into the tool's description, so give each function a docstring that says when to call it. Compare the line count. The runner keeps the conversation in a message thread by default, so its later requests carry only the new messages. Pass `thread=False` to see the same full-history requests your loop sends. Message threads are a beta feature that is not ZDR eligible, and they are not on Amazon Bedrock or on Google Cloud when Google manages it; pass `thread=False` there. Go further tasks need a key. Docs: https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner

What this page says about Amazon Bedrock is written from the documentation and has not been run against a live account.
