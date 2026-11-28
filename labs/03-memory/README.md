# Lab 03: Give your assistant memory

## Predict

In session 1, Sam tells the shop's assistant: "I wear US 10 wide in boots." Session 1 ends. Session 2 is a new process and sends one message. By what route does "10 wide" reach Claude?

* **(a)** The model kept it.
* **(b)** Anthropic's API attached it.
* **(c)** Claude asked your code for a file, and your code sent it back.

Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do.

Little Pika Gear Co. and all of its data are invented for these labs.

## The question this lab settles

Where does an assistant's memory come from?

## Time

25 minutes solo, 30 in a room. Both are estimates until a pilot measures them.

## You will need

* A machine that passes lab 00 (`uv run python -m labkit.doctor`), with the repo synced (`uv sync`).
* An API key in `.env` at the repo root, or the `--replay` flag. In the live run of 2026-11-27, running both sessions took nine API calls. They used 23,569 input tokens and 830 output tokens, which is about $0.11 at list prices. The counts are that one run's, and the dollar figure is an estimate. `check.py` runs both sessions each time.
* Your editor, to open the memory file this lab creates.
* **Read-and-run track.** If your Python is rusty, make the prediction, run `solution.py` instead of filling in the TODOs, then do "Now break it" and "Say it to a customer" with everyone else. That is a full way to do this lab.
* **No key?** `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05. Replay answers from the two recordings in `labs/03-memory/fixtures/`, one for each session, made on 2026-11-27.

## From the last lab

From lab 02: the tool loop and the shop tools carry over unchanged, and this lab adds one more tool.

## Steps

Run every command from the repo root. The commands are the same in bash, zsh, Git Bash, PowerShell, and cmd, and each one also takes `--replay`.

1. **Start clean.** You set `PREDICTION` above. Delete any memory an earlier run left behind:

   ```
   uv run python labs/03-memory/starter.py --reset
   ```

   <details><summary>Expected output</summary>

   ```
   There is no memory folder yet (labs/03-memory/memories), so there is nothing to delete.
   ```

   If an earlier run left one, it says `Deleted the memory folder labs/03-memory/memories. The next session starts with no memory.` instead.

   </details>

2. **TODO 1, in `memory_for()` in `starter.py`.** Give each customer a folder of their own. Your code replaces the TODO comment and the `raise` line under it. Then run checkpoint 1. It makes no API call, so it needs no key:

   ```
   uv run python labs/03-memory/check.py --only 1
   ```

   <details><summary>Hint 1</summary>

   `BetaLocalFilesystemMemoryTool(base_path=...)` takes one folder, as a string. Build the folder with `MEMORY_ROOT / customer_id` and wrap it in `str()`. The handler keeps the file Claude calls `/memories/x` at `<that folder>/memories/x`.

   </details>

   <details><summary>Hint 2</summary>

   ```python
       return BetaLocalFilesystemMemoryTool(base_path=str(MEMORY_ROOT / customer_id))
   ```

   </details>

3. **TODO 2, in `run_tool()` in `starter.py`.** Hand Claude's memory commands to the customer's handler, and send every error back to Claude as a result instead of letting it end the run. Your code goes inside `if name == "memory":`, in place of the TODO comment and its `raise` line. Then run checkpoint 2, also offline:

   ```
   uv run python labs/03-memory/check.py --only 2
   ```

   <details><summary>Hint 1</summary>

   `memory.call(tool_input)` runs one command (`view`, `create`, `str_replace`, `insert`, `delete`, or `rename`) and returns a string. Put it inside `try:` and catch `Exception`. The handler raises `ToolError` for a path outside `/memories` or a file that is not there, and an input with a missing field can raise `AttributeError` or `NotImplementedError` instead, because `call()` builds the command without checking it. Return the same dict the shop tools below your TODO return: `{"type": "tool_result", "content": ..., "is_error": ...}`.

   </details>

   <details><summary>Hint 2</summary>

   ```python
           try:
               reply = memory.call(tool_input)  # one command: view, create, str_replace, insert, delete, or rename
           except Exception as error:  # a path outside /memories, a missing file, or an input it cannot read
               return {"type": "tool_result", "content": f"{type(error).__name__}: {error}", "is_error": True}
           return {"type": "tool_result", "content": reply, "is_error": False}
   ```

   </details>

4. **Run session 1.** Then open the file it lists, under `labs/03-memory/memories/C-200/memories/`, in your editor.

   ```
   uv run python labs/03-memory/starter.py session1
   ```

   <details><summary>Expected output</summary>

   ```
   --- session 1 (C-200) ---
   [memory] view /memories
   [memory] create /memories/customers/C-200.md
   I've saved your preferences, Sam: you wear US 10 wide in boots, and you want updates by text instead of email. I'll check these the next time you contact us under C-200. Is there anything else I can help with today?
   Memory files: labs/03-memory/memories/C-200/memories/customers/C-200.md
   ```

   These lines are from the run recorded on 2026-11-27, and `--replay` prints them again. On a live run Claude picks the file name and the words, so yours will differ.

   </details>

5. **Run session 2.** It is a new process, so nothing from session 1 is left in Python either.

   ```
   uv run python labs/03-memory/starter.py session2
   ```

   <details><summary>Expected output</summary>

   ```
   --- session 2 (C-200), new message list ---
   [memory] view /memories
   [memory] view /memories/customers/C-200.md
       your code sent back:
         (the file's first line: a heading that names customer C-200 and Sam)
         - Boot size: US 10 wide
         - Contact preference: updates by TEXT, not email
   [your code] find_products('Scree wide')
   [your code] check_stock('BOOT-HIKE-10W')
   [memory] str_replace /memories/customers/C-200.md
   Hi Sam! Yes, the Scree mid hiking boot in your size, US 10 wide (SKU BOOT-HIKE-10W, $179), is in stock, and we have 3 pairs left. If you order, we'll send your updates by text like you prefer.
   ```

   These lines are from the run recorded on 2026-11-27, with the file's heading described instead of quoted. In that run Claude also added a line to the memory file before it answered, which is the `str_replace` line. Claude may take a different path to the answer on your run. Checkpoint 4 says when that matters.

   </details>

6. **Run every checkpoint.** `check.py` deletes the memory folder first, so it runs both sessions from a clean start.

   ```
   uv run python labs/03-memory/check.py
   ```

## Checkpoints

Each expected output below shows what `check.py` prints for your starter. The file name in them, `customers/C-200.md`, is the one Claude chose in the run recorded on 2026-11-27, so it is what `--replay` shows. On a live run Claude picks its own.

### 1. One folder per customer

Offline. `memory_for("C-100")` and `memory_for("C-200")` must use different folders, each named after its customer id, directly inside `MEMORY_ROOT`.

```
uv run python labs/03-memory/check.py --only 1
```

<details><summary>Expected output</summary>

```
Lab 03: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [03.1] One folder per customer
Lab 03: 1 of 1 checkpoints passed.
```

</details>

### 2. Your handler refuses paths outside /memories

Offline. A view of `/memories/../../../etc` and a view with no path must both come back from `run_tool()` as results with `is_error` set to `True`, never as an exception. A view of `/memories` must come back with the folder's listing.

```
uv run python labs/03-memory/check.py --only 2
```

<details><summary>Expected output</summary>

```
Lab 03: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [03.2] Your handler refuses paths outside /memories
Lab 03: 1 of 1 checkpoints passed.
```

</details>

### 3. Prediction check

Runs session 1, then session 2, each with its own client and a new message list.

```
uv run python labs/03-memory/check.py --only 3
```

<details><summary>Expected output</summary>

```
Lab 03: checking starter.py in live mode (model claude-opus-5-5)
    You predicted <your letter>. What happened: c.
    Evidence: session 2 began with 1 message; the file's text reached Claude in the tool_result your code sent
CHECKPOINT PASSED  [03.3] Prediction check
    open the memory file in your editor: labs/03-memory/memories/C-200/memories/customers/C-200.md
Lab 03: 1 of 1 checkpoints passed.
```

What it checked, in the requests your code really sent: every request in both sessions offered the memory tool; in session 1, Claude asked to create or edit a file under `/memories`, and that file now has text in it on your disk; session 2's first request held exactly one message; and a `tool_result` your code sent in session 2, answering a memory `view`, holds the first line of that file.

</details>

### 4. It used the memory to answer

```
uv run python labs/03-memory/check.py --only 4
```

<details><summary>Expected output</summary>

```
Lab 03: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [03.4] It used the memory to answer
Lab 03: 1 of 1 checkpoints passed.
```

It checks that in session 2 your code ran `check_stock` for `BOOT-HIKE-10W`, the wide boot, and sent back `"in_stock": 3`. If the line ends with `(wording differs: ...)`, the checkpoint still passed: those notes are about wording Claude is free to vary. The path to that call (memory, then `find_products`, then `check_stock`) is Claude's choice, so a live run can miss it now and then; run `check.py` again. It passed in the one live run of 2026-11-27. How often it passes over many runs has not been measured yet.

The full run, `uv run python labs/03-memory/check.py`, prints all four:

```
Lab 03: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [03.1] One folder per customer
CHECKPOINT PASSED  [03.2] Your handler refuses paths outside /memories
    You predicted <your letter>. What happened: c.
    Evidence: session 2 began with 1 message; the file's text reached Claude in the tool_result your code sent
CHECKPOINT PASSED  [03.3] Prediction check
    open the memory file in your editor: labs/03-memory/memories/C-200/memories/customers/C-200.md
CHECKPOINT PASSED  [03.4] It used the memory to answer
Lab 03: 4 of 4 checkpoints passed.
```

</details>

## Now break it

Two minutes. Open the memory file, change `US 10 wide` to `US 9 narrow`, and save. Write one line: what will session 2 do now? Then run it:

```
uv run python labs/03-memory/starter.py session2
```

<details><summary>What happens</summary>

The lines under `your code sent back:` now say `US 9 narrow`, because the file is the memory and your code sends whatever it holds. In a live run, expect Claude to look for a size 9 narrow, which the shop does not carry. With `--replay` the replies are recorded, so Claude's answer cannot change; the lines your code sent back still show your edit. To undo it, change the file back, or run `starter.py --reset` and then session 1 again.

</details>

## Say it to a customer

Two minutes, in pairs. The customer asks: "Where does the assistant's memory of my customers live?" One partner answers aloud. Then compare the answer with the first question in [`quickref.md`](quickref.md).

## If it fails

| Symptom | Cause | Fix |
| --- | --- | --- |
| Session 2 does not know the size *(expected, not yet observed)* | The memory tool is missing from session 2's `tools`, or session 2 uses a different folder | Keep the same `TOOLS` and the same `memory_for(customer_id)` in both sessions. Checkpoint 3 checks both, in replay too |
| Another customer's preferences show up *(expected, not yet observed)* | Every customer shares one `base_path` | One folder per customer: `MEMORY_ROOT / customer_id`. Checkpoint 1 checks it |
| The run ends with a traceback whose last line starts `anthropic.lib.tools._beta_functions.ToolError:`, for example `File /memories/customers/C-200.md already exists` or `Path must start with /memories, got: ...` (both observed offline, anthropic 2.14.0; the file name is the recording's) | `run_tool()` lets the handler's exception escape | Catch `Exception` and return its message with `is_error` set to `True`, so Claude can read it and try again. Checkpoint 2 checks it |
| Session 1 prints `your code sent back an error: ToolError: File /memories/customers/C-200.md already exists` (observed offline, in replay of the recording; a live run has its own file name) | You ran session 1 before, and its file is still there. Memory persists, as designed | Nothing is broken: in a live run Claude can read or edit the file instead. To start clean, run `uv run python labs/03-memory/starter.py --reset` |
| Old preferences from yesterday's run | Memory persisted, as designed | `uv run python labs/03-memory/starter.py --reset` |
| Someone types real personal data into a prompt | Whatever Claude saves lands on your disk as plain text | Use the invented customers. The memory tool docs say: "Claude usually refuses to write sensitive information to memory files. For stronger guarantees, add validation that strips sensitive data before your handler writes the file." |
| Claude writes several cluttered files *(expected, not yet observed)* | Model behavior | Add the docs' optional line to `SYSTEM`: "Note: when editing your memory folder, always try to keep its content up-to-date, coherent and organized. You can rename or delete files that are no longer relevant. Do not create new files unless necessary." |
| `Memory files: none yet` after session 1, or checkpoint 3 says session 1 ended without a memory write *(expected, not yet observed)* | Claude chose not to save anything on this run | Run it again. If it repeats, compare `TOOLS` and `SYSTEM` with `solution.py` |

### Setup, keys, and network

These rows are the same on every lab sheet ([LAB_SPEC.md, section 2.6](../../LAB_SPEC.md#26-shared-failure-rows-every-sheet-reproduces-these)).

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

You can give an assistant memory that survives a new session and choose where it is stored. "Memory lives inside the model" is not how this works: Claude asks your code for files, and your code decides where they live. You can answer a customer's first question about it: "Where does my data live?"

## Precisely speaking

> The API adds memory instructions to the prompt when the memory tool is present, which is how Claude knows to look; the contents still come only from your code. In the docs' words, a later conversation continues from the same memory when it sends the same `tools` entry and your handler serves the same store. Managed Agents memory stores are hosted by Anthropic and mounted as files for the agent, so there the storage is not yours, though the agent still reads them as files through tools. The helper class has Beta in its name because it lives in the SDK's beta namespace; the memory tool itself needs no beta header.

## Go further

This needs a key, because replay does not cover Go further tasks. Replace `BetaLocalFilesystemMemoryTool` with your own subclass of `BetaAbstractMemoryTool` (from `anthropic.tools`) that keeps each customer's memory as rows in a SQLite file. Define all six methods, `view`, `create`, `str_replace`, `insert`, `delete`, and `rename`: all six are abstract, so a subclass with fewer cannot be created. Write `view`, `create`, and `str_replace` for real, and make the other three raise an error until you need them; your `run_tool()` already sends that error back to Claude as a result. Checkpoint 1 expects a `BetaLocalFilesystemMemoryTool`, so try this in a copy of `solution.py`.
