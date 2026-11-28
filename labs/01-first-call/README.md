# Lab 01: Your first Messages API call

## Predict

Your code makes two calls to Claude. Call 1 sends one message: "Hi, my order number is PK-1002. Please keep it in mind." Claude replies.

Same client object, same key, two seconds later. Call 2 sends one message: "What was my order number?"

What does Claude answer?

* **(a)** PK-1002
* **(b)** that it does not know
* **(c)** the API returns an error

Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do.

The shop in this lab, Little Pika Gear Co., is invented, and so are its orders.

## The question this lab settles

Who holds the conversation?

## Time

20 minutes solo, 25 in a room. Both are estimates until a pilot measures them.

## You will need

* Lab 00 done: `uv sync` has run on this machine, and you have run the doctor. Its `replay lab 01` line ran this lab's finished file from the recording.
* An API key in `.env` at the repo root, or the `--replay` flag. One run of this lab makes four calls. In the live run of 2026-11-27 they used 486 input tokens and 423 output tokens, which is about $0.01 at list prices. The token counts are that one run's, and the dollar figure is an estimate.
* No key? Add `--replay` to any command below. It answers from this lab's recording, `fixtures/lab01.json`, with no key and no network. The replies were recorded on 2026-11-27, and your requests are still real and checked.
* What replay covers: `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.
* **Read-and-run track.** If your Python is rusty, make the prediction, run `solution.py`, then do "Now break it" and "Say it to a customer". Skip the TODOs. That is a full way to do this lab.

You work in `labs/01-first-call/starter.py`. `solution.py` beside it is the finished file.

## From the last lab

From lab 00: a machine that passes `labkit.doctor`.

## Steps

Every command below is the same in bash, zsh, and PowerShell. Each one also takes `--replay`. Expected outputs show Claude's replies as placeholders in parentheses, because its wording varies from run to run. With `--replay` you read the replies recorded on 2026-11-27.

**1. Run the starter.** With `PREDICTION` set, run:

```
uv run python labs/01-first-call/starter.py
```

It stops at TODO 1 and names it. No call has been made yet, so this works with or without a key.

<details>
<summary>Expected output</summary>

```
NOT YET: TODO 1: make one Messages API call in ask() and return the text and the response (in starter.py; did you save the file?)
```

</details>

**2. TODO 1, in `ask()` in `starter.py`.** Make one call with the model, the token cap, the system prompt, and the messages. Return the reply's text and the response, in that order. Your code replaces the `raise NotImplementedError(...)` line.

<details>
<summary>Hint 1</summary>

`client.messages.create(model=..., max_tokens=..., system=..., messages=...)` makes the call and returns the response. The file already holds every value: `model()`, `MAX_TOKENS`, `SYSTEM`, and the `messages` argument. Read the text with `reply_text(response)`.

</details>

<details>
<summary>Hint 2: the code for TODO 1</summary>

```python
    response = client.messages.create(
        model=model(),
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        messages=messages,
    )
    return reply_text(response), response
```

</details>

**3. Run the starter again.**

```
uv run python labs/01-first-call/starter.py
```

It makes calls 1 and 2, prints Claude's answer to call 2 and the types of the content blocks in that reply, then stops at TODO 2.

Look at the `content blocks:` line. A reply is a list of content blocks, and Claude decides on each request whether to think before it answers. When it thinks, the list starts with a `thinking` block and you see `content blocks: thinking, text`. When it does not, you see `content blocks: text`. So code that reads `response.content[0].text` works on some replies and raises `AttributeError` on others, and the bug comes and goes. That is why `reply_text()` picks the text blocks by type.

<details>
<summary>Expected output</summary>

```
Without history: (Claude's answer to call 2, in its own words)
content blocks: text
NOT YET: TODO 2: in remembering(), add both turns to messages and ask again with the whole list (in starter.py; did you save the file?)
```

`content blocks: thinking, text` is just as correct, and it is what the run recorded on 2026-11-27 printed here. In that recording, three of this lab's four replies start with a thinking block and the fourth does not.

</details>

**4. Run the prediction check.**

```
uv run python labs/01-first-call/check.py --only 1
```

Compare what it prints with checkpoint 1 under [Checkpoints](#checkpoints).

**5. TODO 2, in `remembering()` in `starter.py`.** Ask with `messages` and keep the response as `first`. Add Claude's reply to `messages` as the assistant turn, with its content blocks unchanged. Add `follow_up` as a new user turn. Ask again with the whole list, and keep the results as `answer` and `second`: the `return` under the TODO reads those names. Your code replaces the `raise NotImplementedError(...)` line.

<details>
<summary>Hint 1</summary>

`ask()` returns `(text, response)`. This is the list call 2 sends, where `first` is the response from call 1:

```python
[
    {"role": "user", "content": FIRST},
    {"role": "assistant", "content": first.content},  # call 1's reply: its list of content blocks, unchanged
    {"role": "user", "content": follow_up},
]
```

</details>

<details>
<summary>Hint 2: the code for TODO 2</summary>

```python
    _, first = ask(client, messages)  # call 1
    messages.append({"role": "assistant", "content": first.content})  # Claude's reply, unchanged
    messages.append({"role": "user", "content": follow_up})
    answer, second = ask(client, messages)  # call 2 sends all three messages
```

</details>

**6. Run every checkpoint.**

```
uv run python labs/01-first-call/check.py
```

All four should pass. Each one is described under [Checkpoints](#checkpoints).

**7. Run the finished lab, with a question of your own.**

```
uv run python labs/01-first-call/starter.py
uv run python labs/01-first-call/solution.py "Which order did I mention?"
```

The first command runs your own file. The second asks your question as the follow-up, once without the history and once with it. That needs a key: with `--replay` it says so and asks the recorded question instead.

<details>
<summary>Expected output</summary>

```
Without history: (an answer that does not know your order number)
content blocks: text
With history:    (an answer that names PK-1002)
Input tokens: call 1 = (a number), call 2 = (a larger number)
```

In the run recorded on 2026-11-27, and so with `--replay`, the last line reads `Input tokens: call 1 = 95, call 2 = 218`.

</details>

## Checkpoints

Each checkpoint prints `CHECKPOINT PASSED`, `NOT YET` (a TODO is still open, so first ask yourself whether you saved the file), `CHECKPOINT FAILED` (the reason is on the next line), or `CHECKPOINT SKIPPED` (it needs an earlier checkpoint to pass first). Add `--solution` to check `solution.py` instead of your starter. A checkpoint run with `--only` makes every call it needs from the start, so `--only 3` makes all four.

### 1. Prediction check

```
uv run python labs/01-first-call/check.py --only 1
```

<details>
<summary>Expected output, and what it checks</summary>

```
Lab 01: checking starter.py in live mode (model claude-opus-5-5)
    You predicted a. What happened: b.
    Evidence: call 2's request held 1 message and no order number
CHECKPOINT PASSED  [01.1] Prediction check
Lab 01: 1 of 1 checkpoints passed.
```

The `You predicted` line shows your own letter. The answer is (b). Call 1 told Claude the number, but nothing from call 1 is in call 2's request, so Claude has no way to know it. Call 2 is a valid request on its own, so the API returns no error.

The check runs `forgetful()` and asserts on the request your code sent: call 2 held one message, and `PK-1002` appears nowhere in it. It also checks that the answer does not name `PK-1002`. With `--replay`, the first line says `replay mode` and a `REPLAY:` line says when the replies were recorded.

</details>

### 2. Requests carry the history

```
uv run python labs/01-first-call/check.py --only 2
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [01.2] Requests carry the history
```

It runs `remembering()` and reads the last request: three messages with the roles user, assistant, user. The first message is the one call 1 sent. The assistant turn is the list of content blocks call 1 returned, not a string, with the same block types. Claude's answer names `PK-1002`.

</details>

### 3. You paid for the history

```
uv run python labs/01-first-call/check.py --only 3
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [01.3] You paid for the history
    input tokens: call 1 = (a number), call 2 = (a larger number)
```

`usage.input_tokens` on call 2 is larger than on call 1, because call 2 resends your first message and Claude's reply. In the run recorded on 2026-11-27 the two numbers were 95 and 218. Every later turn grows the request again, billed at the full input price unless you cache the prefix (prompt caching).

</details>

### 4. Request hygiene

```
uv run python labs/01-first-call/check.py --only 4
```

<details>
<summary>Expected output, and what it checks</summary>

```
CHECKPOINT PASSED  [01.4] Request hygiene
```

Every request your code sent uses `model()` (`claude-opus-5-5` unless you set `LAB_MODEL`) and carries the system prompt. None of them holds a sampling parameter (`temperature`, `top_p`, `top_k`): anthropic 2.x refuses them before sending, and API version 2026-10-21 returns a 400 if they reach it another way.

</details>

## Now break it

Two minutes. This step needs a key: replay answers with the reply recorded for the original request, whatever your list says.

In `remembering()` (in `starter.py`, or in `solution.py` on the read-and-run track), add these two lines just before the second `ask(...)`:

```python
    messages[0] = {"role": "user", "content": "Hi, my order number is PK-9999. Please keep it in mind."}
    messages[1] = {"role": "assistant", "content": "Got it."}
```

Predict in one line: what will Claude say your order number is? Then run:

```
uv run python labs/01-first-call/starter.py
```

<details>
<summary>What happens</summary>

Expected, not yet run live: the `With history` line names PK-9999. Claude never saw call 1. It knows only what your list says, and the docs say earlier turns do not have to come from Claude at all. Whoever holds the list decides what Claude remembers.

You replaced Claude's reply as well, on purpose. A reply can hold a thinking block, and on Opus 5.5 the API can return a 400 when a message before a thinking block has changed. A reply you write yourself holds no thinking block. Checkpoint 2 fails while these lines are in, which is right. Delete them when you are done.

</details>

## Say it to a customer

Two minutes, in pairs. A customer asks: "Does Anthropic keep my users' chat history?" One partner answers aloud. Then compare the answer with the first question in [quickref.md](quickref.md).

## If it fails

| Symptom | Cause | Fix |
| --- | --- | --- |
| `TypeError: "Could not resolve authentication method. Expected one of api_key, auth_token, or credentials to be set...` (observed offline, anthropic 2.14.0) | No key in this shell or in `.env` | Put it in `.env` at the repo root (labkit loads it), or set it for this shell: bash `export ANTHROPIC_API_KEY=...`, PowerShell `$env:ANTHROPIC_API_KEY="..."`. Or use `--replay` |
| `anthropic.AuthenticationError` (HTTP 401) *(message text expected, not yet observed)* | The key is wrong, revoked, or expired | Create a new key in the Console; `uv run python -m labkit.doctor` checks its shape |
| `TypeError: Messages.create() got an unexpected keyword argument 'temperature'` (observed offline, anthropic 2.14.0) | Code from an older tutorial. anthropic 2.x removed the sampling parameters, and API version 2026-10-21 returns a 400 if they reach the API another way | Delete `temperature`, `top_p`, and `top_k` |
| `AttributeError: 'ThinkingBlock' object has no attribute 'text'`, on some runs only (message observed offline with hand-written test data. In the run recorded on 2026-11-27, three of this lab's four replies start with a thinking block and the fourth does not) | Code that reads `response.content[0].text`. Opus 5.5 can put a thinking block first, though not on every reply, so the bug comes and goes | Select text blocks by type, as `reply_text()` does |
| `anthropic.NotFoundError` about the model *(expected, not yet observed)* | A typo in `LAB_MODEL`, or a date suffix added to the id | Unset it (bash `unset LAB_MODEL`, PowerShell `Remove-Item Env:LAB_MODEL`), or use `claude-opus-5-5` exactly |
| `anthropic.BadRequestError` (HTTP 400) after you changed an earlier message *(expected, not yet observed)* | On Opus 5.5 the API checks that the messages before a thinking block are unchanged, and the docs say a change there can return a 400 | Send earlier turns and Claude's reply back unchanged. To rewrite history on purpose, replace Claude's reply with one you write, as "Now break it" does. Checkpoint 2 checks the first message offline |
| Old SDK behavior | An older `anthropic` installed globally | Always run through `uv run`, which uses the locked 2.x |

The rows below are the same in every lab ([LAB_SPEC.md, section 2.6](../../LAB_SPEC.md#26-shared-failure-rows-every-sheet-reproduces-these)).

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

You can make a Messages API call and read its content blocks safely, whether or not Claude thought first. "The API remembers my conversation" is not how a plain call works: your code holds the conversation and resends all of it on every call. So you can explain to a customer why their chat app stores the history and sends it each time.

## Precisely speaking

> **For the expert in the room.** The platform can keep a conversation where you ask it to. Message threads (beta, header `message-threads-2026-08-12`) let the API hold one between requests. A thread expires five minutes after its last request, and each stored response restarts the five minutes. The API deletes it no more than an hour after its last use, and the docs still tell you to keep your own copy. The SDK's beta tool runner uses a thread by default; pass `thread=False` to turn that off. Threads are not on Amazon Bedrock and are not ZDR eligible. Managed Agents sessions are stateful too. On Opus 5.5, thinking blocks you send back stay in context and count as input tokens. None of this changes what a plain call does. What this page says about Amazon Bedrock comes from the documentation and has not been run against a live account.

## Go further

Before call 2 in `remembering()`, count the tokens of the list you are about to send with `client.messages.count_tokens(model=model(), system=SYSTEM, messages=messages)`. After the call, print its `input_tokens` next to `second.usage.input_tokens`. Docs: https://platform.claude.com/docs/en/build-with-claude/token-counting. This needs a key: replay holds no recording of a token count.
