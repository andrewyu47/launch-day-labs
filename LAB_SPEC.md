# Launch-day labs: series specification

This is the build spec for six hands-on labs on the Claude Developer Platform, plus a setup check (lab 00). Lab builders work from this file and from `docs/research-notes.md`, which holds the verified function names, parameters, and sources. Where this spec and the installed packages disagree, the installed packages win; fix this file in the same change.

Status: first written 2026-11-25, revised 2026-11-27 after two review passes run in Claude Code, one through a technical trainer's lens and one checking platform accuracy (section 7 records what changed and what was declined). Revised again on 2026-11-28 after a read of the whole repository before publishing (section 8). Every time and cost below is an estimate until a pilot with three people from the target audience replaces it with a measured number.

**The labs were built from this spec on 2026-11-27.** The builders recorded small departures where the installed packages or the live docs required them (for example, a missing recording now ends with one line instead of an SDK error, and the doctor reports it as a warn). Where this file and the built labs differ, the lab sheets, `labkit/`, and the tests are the source of truth. The README's Verification status section says what has run live.

## 1. Who this is for and what it proves

* **Learners:** solutions architects, sales engineers, and developers who know some Python and HTTP but have not built on the Claude API, or built on it before the 2025 and 2026 changes.
* **Teachers:** the same people, a week later, running the labs for a customer or a room. Every quick reference is written so a seller can keep it open during a call and find an answer in ten seconds.
* **Each lab corrects one belief** people walk in with. The learner commits to a prediction before anything on the sheet hints at the answer, and checkpoint 1 is the reveal.

### 1.1 Two tracks in the same room

* **Build track:** the learner fills in the TODOs in `starter.py`.
* **Read-and-run track:** for anyone whose Python is rusty. The learner makes the prediction, runs `solution.py`, then does "Now break it" and "Say it to a customer". They skip the TODOs. Every sheet says, under "You will need", that this track exists and is a full way to do the lab.

In a room, pair one developer with one seller and put the seller at the keyboard. Stretch tasks ("Go further") are for people who finish early and are never on the clock.

## 2. Fixed rules for every lab

These are the fixed pedagogy, and no lab may drop them: one running scenario (section 3), one corrected belief per lab, predict first, the sheet parts in section 2.2 in that order, and something that runs at the end of every lab.

### 2.1 Folder layout

The series runs in two parts with a break between them. Part 1 uses only the plain Messages API in synchronous Python, starts no subprocess, and (per the Amazon Bedrock docs) needs nothing Bedrock lacks. Part 2 brings in async code, subprocesses, and Anthropic-only server features.

```
labs/
  00-setup/             setup check, before Part 1 (not one of the six)
  01-first-call/        Part 1
  02-first-tool/        Part 1
  03-memory/            Part 1
  04-mcp-server/        Part 2 (holds my_server.py and the finished shop_server.py)
  05-agent-sdk/         Part 2 (uses labs/04-mcp-server/shop_server.py)
  06-skills/            Part 2 (holds the little-pika-returns/ skill folder)
```

Each lab folder (01 to 06) contains:

| File | What it is |
| --- | --- |
| `README.md` | The lab sheet (section 2.2). |
| `starter.py` | Runnable file. Line 1 after the docstring is `PREDICTION = ""  # set to "a", "b" or "c" before you run check.py`. Numbered `# TODO n:` comments state intent only ("make one call that offers Claude the tools"), never the finished line. Each unfinished TODO raises `NotImplementedError("TODO n: <intent>")`, so a check names the open TODO. |
| `solution.py` | The finished file. Same functions and signatures as `starter.py`. `PREDICTION = ""`. In live mode it accepts a question on the command line (`solution.py "Do you have the tent in stock?"`), so a presenter can answer "ask it something else". With no argument it asks the lab's fixed question. In replay mode a custom question prints `Replay answers only the recorded question. Run without --replay to ask your own.` and asks the fixed one. |
| `check.py` | Imports the target (starter by default, `--solution` for the solution), runs the checkpoints with `labkit.Checks`, exits non-zero on any failure. Accepts `--only N` and `--replay`. |
| `quickref.md` | The seller's page (section 2.7). |
| `fixtures/` | Recorded API traffic for replay, one cassette per independently runnable step (section 5.4). Recorded by `make verify-live`, never hand-edited. Hand-written test data lives in `tests/fixtures/` only. |

Lab 00 holds only `README.md` and a `check.py` that runs `labkit.doctor` (section 4, lab 00).

Code style inside lab files:

* Readable top to bottom. `PREDICTION` first, then constants (`FIXTURE` or `FIXTURES`, `SYSTEM`, prompts), then the functions in the order the learner meets them, then `main()`, then `if __name__ == "__main__":`.
* Command-line parsing in lab files uses `argparse` with `parse_known_args()`, so labkit's `--replay` flag never trips it.
* Import only `make_client`, `make_async_client`, `agent_transport`, `run_async`, `model`, and `shop` from labkit. Everything that teaches the platform lives in the lab file.
* Each function that check.py calls returns plain data (strings, dicts, lists) so checks never parse printed output.
* No `temperature`, `top_p`, `top_k`: anthropic 2.x removed them from `messages.create` (passing one raises `TypeError` before any request is sent), and API version 2026-10-21 returns a 400 if they reach the API another way. No `thinking` parameter (thinking cannot be turned off on Opus 5.5; omitting it runs adaptive thinking). No forced `tool_choice` (400 on Opus 5.5).
* Read text with `"".join(b.text for b in response.content if b.type == "text")`, never `response.content[0].text`. Claude decides per request whether to think, so a response may or may not start with a thinking block.
* Append the assistant turn as `{"role": "assistant", "content": response.content}`, unchanged.
* `max_tokens=16000` in every lab, as one constant `MAX_TOKENS` at the top. Thinking counts toward `max_tokens`, and a cap costs nothing unless it is used, so one generous value removes a truncation case nobody needs to teach.
* Every loop handles `stop_reason` explicitly: `end_turn` finishes, `tool_use` continues, `pause_turn` resends (lab 06 only), and any other value (`refusal`, `max_tokens`, `model_context_window_exceeded`, `stop_sequence`) raises with the value in the message, through the provided helper `stop_unless_expected(response)`.
* Tool errors go back to Claude as `tool_result` blocks with `"is_error": True`, never up the stack. An error result says what to try next (the shop's errors do: `check_stock` lists the valid SKUs).

### 2.2 Lab sheet sections, in this order

1. **Predict.** Before anything else on the page. One question with three options, `(a)`, `(b)`, `(c)`, worded so it also works as a show of hands or a poll in a room of 100. Then: "Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do." Nothing above or near this block hints at the answer: no objective that states the result, no "belief it corrects" label.
2. **The question this lab settles.** One line, phrased as a question ("Who holds the conversation?"). Never the answer.
3. **Time.** Two numbers: solo, and in a room. Estimates until the pilot.
4. **You will need.** Includes one line on the read-and-run track.
5. **From the last lab.** One sentence naming what carries over (lab 01 says "From lab 00: a machine that passes `labkit.doctor`").
6. **Steps.** Numbered. Each step names the file and the TODO, then the command to run, in bash and PowerShell where they differ (they differ only for environment variables; every command also works with `--replay`). Each step that has a TODO has two collapsed hints in `<details>` blocks: **Hint 1** names the method and the shape of its arguments; **Hint 2** is the code. The facilitator calls "open hint 2" at a fixed minute (FACILITATOR.md).
7. **Checkpoints.** Neutral titles ("Prediction check", "Requests carry the history"). The command to run, then the expected output inside a collapsed `<details>` block, so the reveal is not printed above the run.
8. **Now break it.** Two minutes. One edit, a one-line prediction of what will happen, then the run.
9. **Say it to a customer.** Two minutes, in pairs. One customer question, answered aloud by one partner, then compared with the matching line in `quickref.md`.
10. **If it fails.** The lab's own rows, then a link to the shared rows in section 2.6 of this spec, which each sheet reproduces under a "Setup, keys, and network" heading.
11. **What you can do now.** Two or three sentences in second person. This is where the belief is named and corrected in plain words.
12. **Precisely speaking.** A boxed note (a blockquote is fine in the sheet's Markdown) for the expert in the room: the nuance that would blur the main point for a newcomer (message threads, Managed Agents, the MCP connector). After the reveal, never before it.
13. **Go further.** One stretch task.

Every lab ends with something that runs: `uv run python labs/NN-*/solution.py` prints the shop assistant's answer, and in live mode accepts a question of the learner's own.

### 2.3 Commands learners type

bash, zsh, Git Bash:

```
uv sync                                                # once (the Agent SDK lab adds: uv sync --extra agent)
uv run python -m labkit.doctor                         # lab 00: check this machine
uv run python labs/01-first-call/starter.py            # run your work
uv run python labs/01-first-call/check.py              # check your work
uv run python labs/01-first-call/check.py --only 1     # one checkpoint
uv run python labs/01-first-call/check.py --solution   # check the reference
uv run python labs/01-first-call/check.py --replay     # no key: use the recording
```

PowerShell and cmd: the same commands. Only environment variables differ:

| | bash | PowerShell |
| --- | --- | --- |
| Turn replay on for this shell | `export LAB_REPLAY=1` | `$env:LAB_REPLAY=1` |
| Turn it off | `unset LAB_REPLAY` | `Remove-Item Env:LAB_REPLAY` |
| Set a key for this shell | `export ANTHROPIC_API_KEY=...` | `$env:ANTHROPIC_API_KEY="..."` |

Sheets prefer the `--replay` flag over the variable, because a flag cannot be left on by accident. There is no `make` on most Windows machines; section 5.5 lists the Python command behind every make target.

What replay covers: `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05. Use this sentence, word for word, wherever replay is described (README, FACILITATOR, sheets).

Every replay run prints `REPLAY: replies were recorded on <date>; your requests are real and are checked.` once per fixture, on stderr.

### 2.4 Checkpoint rules

The labkit side of these rules exists and is tested (`tests/test_labkit_behaviors.py`).

* **Order by TODO.** Checkpoint numbers follow the order the learner meets the TODOs. Offline checkpoints (no API call) are marked `offline=True` and are never skipped, so when the key or the network is the problem, they still prove the code is fine.
* **Skip only on a real dependency.** `checks.checkpoint(n, title, needs=(...))` is skipped only when a checkpoint listed in `needs` did not pass. A skipped body never runs (no paid call, no cassette consumed). The body form is always:

  ```python
  with checks.checkpoint(2, "Prediction check", needs=(1,)) as run:
      if run:
          ...
  ```

* **The prediction gate.** Every check.py calls `predicted = checks.prediction(module)` right after `checks.load()`. With an empty `PREDICTION` in a starter it prints `Write your prediction in starter.py first: set PREDICTION to a, b or c, then run this again.` and exits 2. The solution has no prediction and is not gated.
* **The reveal.** The prediction checkpoint is titled "Prediction check" in every lab. Its last line, after every `expect` passed, is `checks.reveal(predicted, "<letter>", "<one line of evidence from the captured request or response>")`, which prints `You predicted b. What happened: b.` and `Evidence: ...`. Nothing about the answer prints when it does not pass.
* **Reach the reveal early.** Design each lab so the prediction checkpoint is reachable after the first TODO where the mechanism allows it. Labs 03 and 04 need two or three short TODOs first; their sections say why.
* **Three outcomes.** `CHECKPOINT PASSED`, `NOT YET` (a TODO is still open: the reason line names the TODO and asks "did you save the file?"), and `CHECKPOINT FAILED` (wrong result). The reason is on its own indented line. A prose check on the model's wording uses `checks.wording(condition, note)`, which never fails a checkpoint and prints `PASSED (wording differs: ...)`.
* **Assert on mechanism.** Wherever a fact is available in a tool result your code produced or in a captured request, assert there, not on the model's prose. Hard assertions on prose are allowed only for facts the model cannot phrase two ways (an order id, a day of the month such as `28`).
* **Lint separately.** Request hygiene (model id, no sampling parameters) is its own checkpoint, titled "Request hygiene".
* **Every API 400 in a lab's table has a matching assertion** on the captured request, so a replay learner gets the same correction a live learner gets from the API.
* **Async errors.** labkit unwraps single-member exception groups before reporting, so an open TODO inside `async with Client(...)` reads as the TODO, not as `ExceptionGroup: unhandled errors in a TaskGroup`. Lab mains that run async code call `labkit.run_async(main)` for the same reason.

### 2.5 Failure table rules

* Quote only text that was captured. A row whose symptom has not been triggered and saved is marked *expected, not yet observed* and describes the symptom in words.
* `make verify-failures` (`scripts/verify_failures.py`, built with the labs) triggers each listed failure on purpose and saves the exact message to `docs/captured-failures.md`. Offline rows can be captured with no key today: every open TODO, a server with a syntax error, a `print()` at import in the MCP server, a wrong server path, a `.env` saved as UTF-16, every replay error. Rows that need the API are listed and never run, with or without a key.
* Every bash command in a fix has its PowerShell form beside it.

### 2.6 Shared failure rows (every sheet reproduces these)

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

### 2.7 The quick reference (`quickref.md`)

This is the main deliverable for the seller audience. Each lab's section in part 4 gives its content. Every quickref has these parts in this order, so the first screen answers a call:

1. **The answer, in customer words.** One sentence.
2. **Three customer questions,** each with a short answer and the caveat that keeps it true.
3. **Who sends what to whom,** in one line (for example: `your code -> Claude API: tools + messages; Claude API -> your code: tool_use; your code -> your database; your code -> Claude API: tool_result`).
4. **Status and availability.** A table with rows Claude API, Amazon Bedrock, Google Cloud, Microsoft Foundry, and columns available, GA or beta, beta header. Fill it on the build date from the "Cloud platforms" box on each feature's docs page (the per-lab notes below give what was known on 2026-11-27, and say where it is not yet checked). Then the footer line `Verified on <YYYY-MM-DD> against <URL>` (one line per URL). `scripts/check_quickrefs.py` fails the nightly job when any of these dates is older than 30 days.
5. **Do not say.** Two to four phrases a seller should avoid, each with what to say instead.
6. **The request shape.** Last, as a short code block.

At most about 60 lines. Acceptance test, run in the pilot: a colleague who has not done the lab finds the answer to a spoken customer question in ten seconds.

### 2.8 Writing rules

Second person, sentence case, plain verbs. No em dashes or en dashes. No rule-of-three cadences. None of these words: leverage, seamless, unlock, elevate, delve, empower, cutting-edge, passionate, journey, supercharge, robust. Never claim something was tested unless it was. Every page that mentions Bedrock says it was written from the documentation and has not been run against a live account.

## 3. The shared scenario: Little Pika Gear Co.

A support assistant for **Little Pika Gear Co.**, a small, fictional outdoor-gear shop. Every lab sheet says once, near the top (after Predict), that the shop and its data are invented.

The data ships in `labkit/data/` and is read through `labkit.shop`. The shop clock is fixed at **2026-11-20** (`shop.shop_today()`) so answers never drift. One customer, Sam Okafor (C-200), runs through the demo (section 5.6).

### 3.1 Products (`labkit/data/products.json`)

| SKU | Name | Price | In stock | Restock | Final sale |
| --- | --- | --- | --- | --- | --- |
| TENT-2P-FERN | Fernbrook 2-person tent | 289.00 | 4 | | no |
| BAG-20F-SLATE | Slate 20F down sleeping bag | 219.00 | 0 | 2026-12-04 | no |
| PAD-INS-R4 | Talus insulated sleeping pad (R 4.2) | 129.00 | 11 | | no |
| STOVE-CAN-MINI | Ember mini canister stove | 49.00 | 23 | | no |
| JKT-RAIN-M-BLU | Drizzle rain jacket, men's M, blue | 159.00 | 2 | | no |
| BOOT-HIKE-10 | Scree mid hiking boot, US 10 | 179.00 | 0 | 2026-11-28 | no |
| BOOT-HIKE-10W | Scree mid hiking boot, US 10 wide | 179.00 | 3 | | no |
| HDLP-300 | Glowworm 300-lumen headlamp | 39.00 | 0 | | yes |

### 3.2 Customers and orders (`labkit/data/orders.json`)

Customers: C-100 Rosa Delgado, C-200 Sam Okafor, C-300 Mei Tanaka (emails at example.com). Return window: 30 days from delivery.

| Order | Customer | Status | Ordered | Delivered | Items (condition) |
| --- | --- | --- | --- | --- | --- |
| PK-1001 | C-100 | delivered | 2026-11-02 | 2026-11-06 | TENT-2P-FERN (unused), STOVE-CAN-MINI (used) |
| PK-1002 | C-100 | shipped (UPS, ETA 2026-11-22) | 2026-11-17 | | PAD-INS-R4 x2 (unused) |
| PK-1003 | C-200 | delivered | 2026-09-28 | 2026-10-03 | JKT-RAIN-M-BLU (unused) |
| PK-1004 | C-200 | processing | 2026-11-19 | | BOOT-HIKE-10 (unused) |
| PK-1005 | C-300 | delivered | 2026-11-08 | 2026-11-12 | HDLP-300 (unused), BOOT-HIKE-10W (unused) |
| PK-1006 | C-300 | cancelled | 2026-10-30 | | BAG-20F-SLATE (unused) |

**Sam's open order is the regular width on purpose.** Sam tells the assistant in lab 03 that he wears US 10 wide, while PK-1004 holds BOOT-HIKE-10 (regular). In session 2 the assistant can notice that the open order has the regular width while the wide is in stock. That is a good payoff for memory, so lab 03 has an optional soft check for it, and the facilitator mentions it at the reveal. Learners who ask "is that a mistake?" get "no, watch what the assistant does with it".

Return ground truth (`shop.return_eligibility(order_id, sku)`), used by lab 06's checks:

| Order, SKU | Eligible | Reason |
| --- | --- | --- |
| PK-1001, TENT-2P-FERN | yes | |
| PK-1001, STOVE-CAN-MINI | no | item condition is used |
| PK-1003, JKT-RAIN-M-BLU | no | delivered 48 days ago, past the 30-day window |
| PK-1005, HDLP-300 | no | item is final sale |
| PK-1005, BOOT-HIKE-10W | yes | |
| PK-1002, PAD-INS-R4 | no | order status is shipped, not delivered |

### 3.3 The tools

Labs 02 and 03 define these as JSON Schema with `strict: True`. Lab 04's MCP server defines the same two tools from type hints (see the note after the block). The example SKU in `check_stock` is one no lab asks about, so the model cannot copy the answer's SKU from the schema and skip the order lookup.

```python
TOOLS = [
    {
        "name": "lookup_order",
        "description": "Look up one Little Pika Gear Co. order by its id, such as PK-1001. "
                       "Call this whenever the customer mentions an order id or asks about an order's status, items, or delivery.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "Order id, such as PK-1001"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "check_stock",
        "description": "Check how many units of one product SKU are in stock and, when none are, the restock date. "
                       "Call this when the customer asks whether something is available. SKUs appear in order lookups.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"sku": {"type": "string", "description": "Product SKU, such as TENT-2P-FERN"}},
            "required": ["sku"],
            "additionalProperties": False,
        },
    },
]

# Lab 03 only: a third tool, so Claude can get from "Scree boots in US 10 wide" to a SKU without guessing.
FIND_PRODUCTS = {
    "name": "find_products",
    "description": "Search the Little Pika Gear Co. catalog by words in the product name or SKU, such as 'Scree wide'. "
                   "Call this when the customer names a product but you do not have its SKU.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string", "description": "Words from the product name, such as Scree wide"}},
        "required": ["query"],
        "additionalProperties": False,
    },
}
```

Tool results are `json.dumps(shop.lookup_order(...))`, `json.dumps(shop.check_stock(...))`, and `json.dumps(shop.find_products(...))`. A result dict with an `"error"` key is sent with `"is_error": True`. `check_stock`'s error lists every valid SKU and name (about 120 tokens), so Claude can recover from a wrong guess.

**MCP schemas (lab 04).** The server generates its schemas from type hints. Observed with mcp 2.3.0, they add `title` keys and have no `additionalProperties`, so the converted tools are not strict. Do not add `strict: True` in `to_claude_tool`. Keep parameter descriptions with `Annotated[str, Field(description="Order id, such as PK-1001")]`, and put the full "Call this when" sentence in each docstring. Checks never compare schemas byte for byte. Docstrings and parameter descriptions must not contain the string `mcp` in any case (lab 04's prediction counts it).

### 3.4 The shared system prompt

```
You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.
Answer in two or three short sentences. Use the tools to look things up instead of guessing.
If you cannot find something, say so and ask for the order id.
```

Lab 01 has no tools, so it drops the second sentence. The prompt never contains the string `mcp`.

## 4. The labs

Each lab lists: the belief (for FACILITATOR.md and "What you can do now", never shown above the prediction), the question it settles, time, platform features with documentation URLs, the prediction with its answer and a spoken follow-up, what carries over, the functions, steps with hints, checkpoints with what `check.py` asserts, sample output, Now break it, Say it to a customer, failure rows, What you can do now, Precisely speaking, Go further, replay behavior, estimated cost, and the quickref's content.

Costs are **estimates** from expected token counts at Claude Opus 5.5 list prices ($4 per million input tokens, $20 per million output tokens; https://platform.claude.com/docs/en/about-claude/pricing). Output counts include thinking tokens when Claude thinks. Thinking is billed as output, and at the default effort (`medium`) Opus 5.5 can skip it on a simple request. Learners run each lab four to six times while debugging, so section 5.8 multiplies by five. Section 5.8 also sets beside these estimates the token counts the API reported in the one live run of 2026-11-27.

---

### Lab 00: Check your setup (pre-work)

Lab 00 is not one of the six: it corrects no belief and has no prediction. It is a setup check with its own failure table (section 2.6 is that table), and it ends with something that runs.

* **Time:** 10 minutes solo, 20 in a room. Assign it as pre-work the day before.
* **The question it settles:** "Will the labs run on this machine?"
* **Steps:**
  1. Install uv (https://docs.astral.sh/uv/). Open a new terminal.
  2. Clone the repo and run `uv sync`. For Part 2, also `uv sync --extra agent` (about 370 MB).
  3. Copy `.env.example` to `.env` in your editor and paste your key. Or skip the key and plan to use `--replay`.
  4. Run `uv run python -m labkit.doctor`. With a key, also `uv run python -m labkit.doctor --live` (one call to `client.models.retrieve`, which the docs list as a Models API call; it produces no tokens).
  5. Paste the doctor's last line where the facilitator asked (chat, a form) as proof of pre-work.
* **What the doctor checks** (exists today, `labkit/doctor.py`): uv on PATH and its version; the Python version and whether it is the repo's `.venv`; imports of `anthropic`, `httpx2`, `anyio`, `mcp`, and (optional) `claude_agent_sdk`; `.env` at the repo root, readable as UTF-8, and stray `.env*` files; the key's shape (prefix `sk-ant-`, no spaces, quote marks, line breaks, or placeholder text) and whether the shell or `.env` supplies it; whether `LAB_REPLAY` or `LAB_RECORD` holds a value labkit reads as neither on nor off, which is a `FAIL` because labkit would read it as off and say nothing (for example a description left after the value on the same line of `.env`); whether `ANTHROPIC_BASE_URL`, `HTTPS_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, or `REQUESTS_CA_BUNDLE` is set, and whether `SSL_CERT_FILE` points at a real file; a replay run of lab 01's solution from its recording; a local MCP stdio round trip with a one-tool server (`labkit/_doctor_server.py`); and the bundled Claude Code binary. With `--live`, it reports 401, 403, 404, 429, and connection errors separately. It never prints more than the key's first seven characters.
* **check.py** runs the doctor and passes when it reports no `FAIL` line.
* **Observed (offline, macOS, no key):** on 2026-11-27, before lab 01 was built, `labkit doctor 2026-11-27: 9 ok, 3 warn, 0 failed | python 3.12.12 | anthropic 2.14.0 | Darwin | live call not checked`. The warnings were the missing `.env`, the missing key, and lab 01 not built yet. Later the same day, with the recordings in place, `uv run python -m labkit.doctor --replay` printed `11 ok, 1 warn, 0 failed`: the warning is the missing `.env`, and the `replay lab 01` line passes from the recording.
* **Codespace fallback:** `.devcontainer/devcontainer.json` installs uv 0.9.29, syncs with the agent extra, and runs the doctor. Written, not yet tested in a Codespace. The key goes in a Codespaces secret, never in a file.
* **Time the quick start** on a clean machine (no uv, no Python cache) before any number for it is printed in the README.

---

## Part 1: the Messages API

### Lab 01: Your first Messages API call

* **Belief (facilitator only):** "The API remembers my conversation."
* **Correction:** A plain Messages API call carries no conversation state from one request to the next. Your code holds the conversation as a list and sends the whole list every time. Server-side state exists where you ask for it: a message thread (beta) keeps the conversation until five minutes after its last request, and a Managed Agents session is stateful. One SDK helper asks for you: the beta tool runner uses a thread unless you pass `thread=False`. Even with a thread, the docs tell you to keep your own copy.
* **The question it settles:** "Who holds the conversation?"
* **Time:** 20 minutes solo, 25 in a room.

**Platform features**

| Feature | Where | Docs |
| --- | --- | --- |
| `anthropic.Anthropic()` client, credential resolution | `labkit.make_client` builds it | https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python |
| `client.messages.create(model, max_tokens, system, messages)` | lab code | https://platform.claude.com/docs/en/api/messages/create |
| Content blocks (`thinking`, `text`), `stop_reason`, `usage.input_tokens` | lab code | https://platform.claude.com/docs/en/build-with-claude/working-with-messages |
| Statelessness; message threads (Precisely speaking) | lab sheet | https://platform.claude.com/docs/en/build-with-claude/working-with-messages#multiple-conversational-turns and https://platform.claude.com/docs/en/build-with-claude/message-threads |
| Adaptive thinking: cannot be turned off on Opus 5.5, and Claude decides per request whether to think | lab sheet note | https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking |

**Predict.** "Same client object, same key, two seconds later. Call 2 sends one message: 'What was my order number?' Claude answers: (a) PK-1002 (b) that it does not know (c) the API returns an error."
Answer: **(b)**. Call 1 told Claude the number, and nothing from call 1 is in call 2's request. Spoken follow-up after the reveal: "What would make it answer (a)?" (Send the history, which is TODO 2.)

**From lab 00:** a machine that passes `labkit.doctor`, or the `--replay` flag.

**Functions in `starter.py`**

```python
PREDICTION = ""
FIXTURE = Path(__file__).parent / "fixtures" / "lab01.json"
MAX_TOKENS = 16000
SYSTEM = "..."   # section 3.4 without the tools sentence
FIRST = "Hi, my order number is PK-1002. Please keep it in mind."
FOLLOW_UP = "What was my order number?"

def reply_text(response) -> str                        # provided: joins text blocks
def block_types(response) -> list[str]                 # provided: [b.type for b in response.content]
def ask(client, messages: list) -> tuple[str, object]  # TODO 1: one call; return (text, response)
def forgetful(client) -> dict                          # provided: call 1 with [FIRST]; call 2 with [FOLLOW_UP] only
def remembering(client) -> dict                        # TODO 2: call 1, append response.content as the assistant turn, append FOLLOW_UP, call 2
def main(argv) -> dict                                 # runs forgetful() then remembering(); prints both answers, block types, and input tokens
```

`forgetful()` returns `{"answer": str, "messages_sent": int, "block_types": list[str]}`. `remembering()` returns `{"answer": str, "messages": list, "input_tokens": [int, int]}`. API calls, in order (one fixture, `lab01.json`, holds four, because the whole lab runs in one process): forgetful call 1, forgetful call 2, remembering call 1, remembering call 2.

**Steps**

1. Set `PREDICTION`. Run `uv run python labs/01-first-call/starter.py`. It stops at TODO 1 and names it.
2. TODO 1 in `ask()`: make one call with the model, the token cap, the system prompt, and the messages, and return the text and the response. Hint 1: `client.messages.create(model=..., max_tokens=..., system=..., messages=...)`; read the text with `reply_text()`. Hint 2: the code.
3. Run the starter. It prints the forgetful answer and the content block types, for example `content blocks: thinking, text` or `content blocks: text`. The sheet explains here, while the learner is looking at it, that Claude decides per request whether to think, so `response.content[0].text` works on some responses and fails on others. That is why `reply_text()` selects by type.
4. Run `check.py --only 1`, the reveal.
5. TODO 2 in `remembering()`. Hint 1 shows the three-message list shape. Hint 2: the code.
6. Run `check.py`.

**Checkpoints (`check.py`)**

1. **Prediction check** (needs TODO 1). Runs `forgetful()`. Asserts: `messages_sent == 1`; the captured request for forgetful call 2 has exactly one message and its body does not contain `PK-1002`; the answer does not contain `PK-1002`. Reveal: `b`, evidence `call 2's request held 1 message and no order number`.
2. **Requests carry the history** (`needs=(1,)`). Runs `remembering()`. Asserts: the last captured request has 3 messages with roles `user, assistant, user`; `messages[1]["content"]` is a list (the unchanged `response.content`, not a string); the answer contains `PK-1002`.
3. **You paid for the history** (`needs=(2,)`). Asserts `input_tokens[1] > input_tokens[0]` and prints both numbers.
4. **Request hygiene** (`needs=(1,)`). Every captured request has `model == labkit.model()` and no `temperature`, `top_p`, or `top_k` key.

**Sample output (`solution.py`)** (placeholders written before the live run; the lab sheet shows what the run recorded on 2026-11-27 printed)

```
Without history: I don't have your order number from earlier in our chat. Could you share it again?
content blocks: text
With history:    Your order number is PK-1002.
Input tokens: call 1 = 61, call 2 = 103
```

**Now break it.** Before you resend, change the order number inside the first user message in your list to PK-9999. Predict what Claude says. Run. It "remembers" PK-9999, because it only knows what your list says.

**Say it to a customer.** "Does Anthropic keep my users' chat history?" Compare with the quickref.

**If it fails** (lab rows, then section 2.6)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `TypeError: "Could not resolve authentication method. Expected one of api_key, auth_token, or credentials to be set...` (observed offline, anthropic 2.14.0) | No key in this shell or `.env` | Put it in `.env` (labkit loads it), or `export ANTHROPIC_API_KEY=...` / `$env:ANTHROPIC_API_KEY="..."`; or use `--replay` |
| `anthropic.AuthenticationError` (HTTP 401) *(message text expected, not yet observed)* | The key is wrong, revoked, or expired | Create a new key in the Console; `uv run python -m labkit.doctor` checks its shape |
| `TypeError: Messages.create() got an unexpected keyword argument 'temperature'` (observed offline) | Code from an older tutorial. anthropic 2.x removed the sampling parameters, and API version 2026-10-21 returns a 400 if they reach the API another way | Delete `temperature`, `top_p`, and `top_k` |
| `AttributeError: 'ThinkingBlock' object has no attribute 'text'`, on some runs only *(expected, not yet observed)* | Older samples read `response.content[0].text`. Opus 5.5 can put a thinking block first, though not on every response, so the bug comes and goes | Select text blocks by type, as `reply_text()` does |
| `anthropic.NotFoundError` about the model *(expected, not yet observed)* | Typo in `LAB_MODEL`, or a date suffix added to the id | Unset `LAB_MODEL`, or use `claude-opus-5-5` exactly |
| Old SDK behavior | An older `anthropic` installed globally | Always run through `uv run`, which uses the locked 2.x |

**What you can do now.** You can make a Messages API call and read its content blocks safely. "The API remembers my conversation" is not how a plain call works: your code holds the conversation and resends it, so you can explain to a customer why their chat app stores and sends history.

**Precisely speaking.** Message threads (beta, `message-threads-2026-08-12`) let the API keep a conversation: a thread expires five minutes after its last request and is deleted no more than an hour after its last use, each stored response restarts the five minutes, and the docs tell you to keep your own copy. The SDK's beta tool runner uses a thread by default. Threads are not on Amazon Bedrock and are not ZDR eligible. Managed Agents sessions are stateful. None of this changes what a plain call does.

**Go further.** Before call 2 in `remembering()`, call `client.messages.count_tokens(model=..., system=..., messages=...)` and print it next to the actual `usage.input_tokens`. (https://platform.claude.com/docs/en/build-with-claude/token-counting)

**Replay.** Clean. Four interactions in one cassette. Forgetful call 2's body is asserted on the captured request, which is real in both modes.

**Estimated cost:** about 300 input and 400 output tokens across four calls: roughly $0.01.

**Quickref content**

1. Answer: "A plain API call keeps nothing between requests: your app stores the conversation and sends it each time."
2. Questions:
   * "Does Anthropic keep my users' chat history?" Not as conversation state from a plain call; your app holds it. Caveat: that is about conversation state, not data retention; for how long API inputs and outputs are retained, point to https://platform.claude.com/docs/en/manage-claude/api-and-data-retention. Message threads (beta) do keep a conversation for minutes.
   * "Doesn't resending everything cost more?" Yes, input grows each turn, at the full input price unless you cache the prefix (prompt caching).
   * "Can the API keep it for us?" Message threads (beta) for short gaps; Managed Agents sessions for a hosted, stateful agent.
3. Who sends what: `your code -> Claude API: system + the whole message list; Claude API -> your code: content blocks + usage`.
4. Status table: Messages API on all four platforms (GA); message threads beta (verified 2026-11-27 on the message threads page) on Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Microsoft Foundry, not Bedrock.
5. Do not say: "The API keeps nothing" (sounds like a retention promise; say "a plain call carries no conversation state"). "Claude remembers you" (say "your app sends the history").
6. Request shape: `client.messages.create(model=..., max_tokens=..., system=..., messages=[...])`.

---

### Lab 02: Give Claude a tool

* **Belief (facilitator only):** "The model runs the tool."
* **Correction:** For tools you define, Claude only asks: it returns a `tool_use` block with a name and arguments, and stops. Your code runs the function and sends back a `tool_result`. The model never touches your database. (Server tools such as web search and code execution do run without your code, on Anthropic's servers; lab 06 uses one. That is still not the model running code.)
* **The question it settles:** "Where does a tool run?"
* **Time:** 30 minutes solo, 35 in a room. This is the lab where most people stall, so TODO 2 is split in three and the reveal lands after TODO 2a, about five minutes in.

**Platform features**

| Feature | Docs |
| --- | --- |
| Tool definitions, `strict: true` | https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools |
| `tool_use` blocks, `stop_reason == "tool_use"`, `tool_result` with `tool_use_id` and `is_error` | https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls |
| Parallel tool use (all results in one user message) | https://platform.claude.com/docs/en/agents-and-tools/tool-use/parallel-tool-use |
| Forced `tool_choice` is rejected on Opus 5.5 | https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use |
| Stop reasons, including `model_context_window_exceeded` | https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons |
| Tool use token overhead (286 tokens on Opus 5.5) | https://platform.claude.com/docs/en/about-claude/pricing |

**Predict.** "You send the question and both tool definitions in one call. What comes back from that one call: (a) the finished answer with the order status (b) a request naming a tool and its arguments, and no answer (c) an error, because nothing ran the tool."
Answer: **(b)**. Spoken follow-up after the reveal: "How many calls will the whole answer take?" Answer: at least two. The one live run of 2026-11-27 took three, and the sheet quotes that run; the count over 20 runs is still open (section 6, question 5).

**From lab 01:** the message list you build and resend, and appending `response.content` unchanged.

**Functions in `starter.py`**

```python
PREDICTION, FIXTURE, MAX_TOKENS, SYSTEM, TOOLS (section 3.3)
QUESTION = "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"
CALLS = []                                   # provided: every local tool call is appended here
def lookup_order(order_id) -> str            # provided: prints "[your code] lookup_order('PK-1004')", appends to CALLS, returns json
def check_stock(sku) -> str                  # provided: same pattern
def stop_unless_expected(response) -> None   # provided: raises on refusal, max_tokens, model_context_window_exceeded, or any other unexpected stop_reason
def run_tool(name, tool_input) -> dict       # TODO 1: dispatch by name; return a tool_result dict (is_error when the result has "error" or the name is unknown)
def first_call(client, question) -> dict     # TODO 2a: one call with tools=TOOLS; return {"response", "stop_reason", "block_types", "tool_uses": [(name, input)]}
def next_messages(messages, response) -> list   # TODO 2b: run every requested tool; return messages + [assistant turn (response.content), one user message holding all results]
def answer(client, question, max_turns=6) -> dict   # TODO 2c: the loop, in five plain-English lines on the sheet
def main(argv) -> dict
```

`answer()` contract: call `messages.create(..., tools=TOOLS)`; call `stop_unless_expected(response)`; stop on `end_turn`; on `tool_use` use `next_messages()`; give up after `max_turns`. Returns `{"answer": str, "api_calls": int, "tool_calls": list[tuple[str, dict]], "messages": list}`. The sheet's five lines: "Ask Claude. If it is done, return the text. If it asked for tools, run them and add the results. Ask again. Stop after six tries."

API calls: `check.py` runs `first_call()` (one call, its own cassette `lab02-first.json`) and then `answer()` (its own cassette `lab02-answer.json`), each with a fresh client, so replay never depends on how far the learner got.

**Steps**

1. Read `TOOLS`. Find the sentence in each description that says when to call it.
2. TODO 1: `run_tool()`. Run `check.py --only 1` (offline, no key).
3. TODO 2a: `first_call()`. Run `starter.py`; it prints `stop_reason` and the block types. Run `check.py --only 2`, the reveal.
4. TODO 2b: `next_messages()`. Run `check.py --only 3` (offline: it feeds a recorded first response through your function).
5. TODO 2c: `answer()`. Run the starter and watch for `[your code]` lines between calls.
6. Run `check.py`.

**Checkpoints**

1. **Errors go back to Claude, not up your stack** (offline). `run_tool("lookup_order", {"order_id": "PK-9999"})["is_error"] is True`; `run_tool("refund_everything", {})["is_error"] is True`; a valid call returns `type == "tool_result"` with string `content`.
2. **Prediction check** (needs TODO 2a). Runs `first_call()`. Asserts: `stop_reason == "tool_use"`; a `tool_use` block named `lookup_order` with `input == {"order_id": "PK-1004"}`; **`CALLS` is still empty**, which is the proof that nothing was looked up; no text block in the response contains `processing` or `shipped`. Reveal: `b`, evidence `call 1 stopped at tool_use asking for lookup_order('PK-1004'), and your code had run no tool yet`.
3. **One message holds every result** (offline, needs TODO 2b). check.py builds a response with `anthropic.types.Message.model_validate({...})` holding a thinking block and two `tool_use` blocks (`lookup_order` for PK-1001, `check_stock` for TENT-2P-FERN), passes it to `next_messages([{"role": "user", "content": QUESTION}], response)`, and asserts: the assistant turn's content is the response's content list unchanged; exactly one user message follows; its `tool_result` ids equal the set of `tool_use` ids; each `content` is a string. These are the request shapes behind the API's 400s in the table below, asserted locally so replay learners get the same correction.
4. **The answer uses what your code returned** (`needs=(2, 3)`). Runs `answer()`. Asserts: final `stop_reason == "end_turn"`; the captured `tool_result` for `lookup_order` contains `"status": "processing"`; the answer contains `28` (the restock day); `api_calls <= 6`. Soft: `checks.wording("processing" in answer or "not shipped" in answer or "hasn't shipped" in answer, ...)`. Prints the actual `api_calls` for the spoken follow-up.
5. **Request hygiene** (`needs=(2,)`). No request carries `tool_choice` of type `any` or `tool`; every assistant turn in every request is a list.

**Sample output**

```
[api] call 1 -> stop_reason=tool_use
[your code] lookup_order('PK-1004')
[api] call 2 -> stop_reason=tool_use
[your code] check_stock('BOOT-HIKE-10')
[api] call 3 -> stop_reason=end_turn
Order PK-1004 is still processing, so it hasn't shipped yet. The Scree mid boots in US 10 are out of stock and due back on November 28.
API calls: 3
```

**Now break it.** Make `lookup_order` return `"status": "delivered"` for PK-1004 (one edit in the provided function). Predict. Run. Claude reports it delivered, because it only knows what your code returned.

**Say it to a customer.** "Can Claude get into our order database?"

**If it fails** (lab rows, then section 2.6). The 400 rows carry the API's wording only after a live run captures it. The live run of 2026-11-27 triggered none of them.

| Symptom | Cause | Fix |
| --- | --- | --- |
| 400 that names `tool_use` ids without `tool_result` blocks after them *(expected, not yet observed; checkpoint 3 catches the cause offline)* | Results sent in separate messages, one missing, or text placed before them | One user message, one `tool_result` per `tool_use`, results first |
| 400 that a `tool_use` id is unknown *(expected, not yet observed)* | Assistant turn appended as text, so the `tool_use` block was dropped | Append `response.content` unchanged |
| 400 `tool_choice: type "tool" and "any" are not supported for this model.` (quoted from the claude-api skill and the docs; not yet captured) | Forced tool choice | Remove `tool_choice`; name the tool in the prompt |
| 400 about the schema *(expected, not yet observed)* | `strict: True` with a schema missing `additionalProperties: False` | Use the schema in section 3.3 |
| `TypeError` or 400 on `tool_result` content *(expected, not yet observed)* | Passing a dict as `content` | `json.dumps()` it to a string |
| Loop never ends | No `max_turns` guard | Keep the guard; print each `stop_reason` |
| Claude answers without calling a tool | The description does not say when to call it, or the question has no order id | Keep the "Call this when..." sentence |

**What you can do now.** You can define a tool and run the loop. "The model runs the tool" is not what happens for tools you define: Claude asks, your code runs the lookup, and the model sees only what your code returns. That is the answer a customer's security team wants.

**Precisely speaking.** Server tools (web search, web fetch, code execution) run on Anthropic's infrastructure without your code. Lab 06 uses code execution.

**Go further.** Rewrite `answer()` with the SDK's tool runner: decorate the two functions with `@beta_tool` and call `client.beta.messages.tool_runner(...).until_done()`. Compare the line count. The runner keeps the conversation in a message thread by default, so its later requests carry only the new messages. Pass `thread=False` to see the same full-history requests your loop sends. Threads are in beta, are not on Amazon Bedrock, and are not ZDR eligible. (https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner)

**Replay.** Clean. The tools run for real against local data; only API responses are replayed.

**Estimated cost:** about three calls of 900 input tokens each (system, two tool definitions, 286-token tool overhead, growing history) and about 600 output tokens in total, plus the one-call `first_call()`: roughly $0.02.

**Quickref content**

1. Answer: "Claude asks for a lookup; your code does it and decides what Claude sees."
2. Questions: "Can Claude get into our order database?" (No; it can only ask your code, and sees only what your code returns. Caveat: server tools such as web search do run on Anthropic's side.) "What stops it calling something dangerous?" (You only define the tools you want; your code can refuse any call.) "How many calls does an answer take?" (One per round of tool requests, plus the final answer; quote the measured count.)
3. Who sends what: `your code -> Claude API: tools + messages; Claude API -> your code: tool_use; your code -> your database; your code -> Claude API: tool_result`.
4. Status table: client tools are part of the Messages API (fill each platform from the tool use page's availability box; not yet checked per platform). Tool runner (SDK helper) beta.
5. Do not say: "Claude connects to your database" (say "Claude asks your code"). "Claude executes your functions" (say "your code executes them").
6. Request shape: `tools=[{"name", "description", "input_schema", "strict"}]`, then `{"type": "tool_result", "tool_use_id": ..., "content": "...", "is_error": bool}`.

---

### Lab 03: Give your assistant memory

* **Belief (facilitator only):** "Memory lives inside the model."
* **Correction:** With the memory tool, Claude asks to `view` or `create` files under `/memories`, and your code decides where those live (here, a folder on your disk, one per customer) and hands their contents back as tool results. Nothing is stored in the model or kept by the API between requests. (Managed Agents memory stores are hosted by Anthropic instead of by your code; they are still files the agent reads through tools, not something inside the model.)
* **The question it settles:** "Where does an assistant's memory come from?"
* **Time:** 25 minutes solo, 30 in a room.

**Platform features**

| Feature | Docs |
| --- | --- |
| Memory tool `{"type": "memory_20250818", "name": "memory"}`, no beta header | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool |
| Commands `view`, `create`, `str_replace`, `insert`, `delete`, `rename`; `/memories` prefix | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool#tool-commands |
| `from anthropic.tools import BetaLocalFilesystemMemoryTool` | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool#implement-the-memory-handler |
| `memory.call(input)`: one command, returns the result string | SDK source, `anthropic/lib/tools/_beta_builtin_memory_tool.py` (`BetaAbstractMemoryTool.call`); the docs page shows only the tool runner |
| Path traversal protection | https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool#path-traversal-protection |
| Lab 02's tools and loop | section 3.3 |

**Predict.** "Session 1 ends. Session 2 is a new process and sends one message. By what route does '10 wide' reach Claude: (a) the model kept it (b) Anthropic's API attached it (c) Claude asked your code for a file and your code sent it back."
Answer: **(c)**. Spoken follow-up: "Where is that file?" (`labs/03-memory/memories/C-200/memories/`.)

**From lab 02:** the loop and the tools. Memory is lab 02 plus one tool whose handler is a folder, and it finishes the story lab 01 started: the API keeps nothing, so here is how assistants remember.

**Functions in `starter.py`**

```python
PREDICTION, MAX_TOKENS
FIXTURES = {"session1": Path(__file__).parent / "fixtures" / "lab03-session1.json",
            "session2": Path(__file__).parent / "fixtures" / "lab03-session2.json"}
SYSTEM = section 3.4 + "Use your memory tool to keep and recall each customer's preferences."
TOOLS = section 3.3 TOOLS + [FIND_PRODUCTS] + [{"type": "memory_20250818", "name": "memory"}]
MEMORY_ROOT = Path(__file__).parent / "memories"
SESSION_1 = "Hi, I'm Sam, customer C-200. Please remember for next time: I wear US 10 wide in boots, and I want updates by text, not email."
SESSION_2 = "Hi, it's Sam again (C-200). Are the Scree boots in my size in stock?"

def memory_for(customer_id) -> BetaLocalFilesystemMemoryTool  # TODO 1: one folder per customer
def run_tool(name, tool_input, memory) -> dict                 # TODO 2: "memory" -> memory.call(tool_input), any Exception -> is_error result; else the shop tools (provided branch)
def session(name, customer_id, text, max_turns=8) -> dict      # provided: make_client(FIXTURES[name]); lab 02's loop with TOOLS and a NEW message list.
                                                               #   Returns {"answer", "api_calls", "tool_calls", "first_request_messages", "tool_results"}
def main(argv) -> dict          # `starter.py session1`, `starter.py session2`, `starter.py --reset`; no argument runs both
```

`memory_for()` uses `BetaLocalFilesystemMemoryTool(base_path=str(MEMORY_ROOT / customer_id))` (the parameter is typed `str`; observed in anthropic 2.14.0). It stores `/memories/x` at `<base_path>/memories/x`. `memory.call()` builds the command without validation, so a malformed input can raise `AttributeError` or `NotImplementedError` rather than `ToolError`; that is why TODO 2 catches `Exception`.

Why the reveal needs two TODOs here: the mechanism under test is "your code hands the file back", which needs both the folder (TODO 1, one line) and the handler (TODO 2, about four lines). Both are offline-checked first, so the reveal arrives about ten minutes in.

**Steps**

1. Set `PREDICTION`. Run `starter.py --reset` to start clean.
2. TODO 1. Run `check.py --only 1` (offline).
3. TODO 2. Run `check.py --only 2` (offline).
4. Run `uv run python labs/03-memory/starter.py session1`. Open the file it created under `memories/C-200/memories/` in your editor.
5. Run `uv run python labs/03-memory/starter.py session2` (a new process, so nothing survives in Python either).
6. Run `check.py`.

**Checkpoints** (`check.py` deletes `MEMORY_ROOT` before it starts, so every run, live or replay, starts clean. `check.py` and `--reset` delete only a folder named `memories` inside the lab's own folder; with `MEMORY_ROOT` pointed anywhere else they stop with a message and delete nothing)

1. **One folder per customer** (offline). `memory_for("C-100")` and `memory_for("C-200")` use different folders, each ending in the customer id.
2. **Your handler refuses paths outside /memories** (offline). `run_tool("memory", {"command": "view", "path": "/memories/../../../etc"}, memory_for("C-200"))["is_error"] is True`, and a malformed input (`{"command": "view"}`) also returns `is_error` instead of raising.
3. **Prediction check** (`needs=(1, 2)`). Runs session 1, then session 2, in one process with separate clients and cassettes. Asserts: session 1's captured requests include a `tool_use` named `memory` whose `input.command` is `create` or `str_replace` with a path under `/memories`; at least one non-empty file exists under `MEMORY_ROOT/C-200/memories/`; session 2's first captured request holds exactly one message; a later session-2 request holds a `tool_result` for a memory `view` whose content includes the first non-empty line of that file. Reveal: `c`, evidence `session 2 began with 1 message; the file's text reached Claude in the tool_result your code sent`.
4. **It used the memory to answer** (`needs=(3,)`). In session 2, your code ran `check_stock` for `BOOT-HIKE-10W` and its `tool_result` holds `"in_stock": 3`. Soft: the memory file mentions `wide` or `10w`, and `text` or `sms`; the answer mentions `3`; the answer mentions that open order PK-1004 holds the regular width (optional payoff, section 3.2).

**Pass-rate requirement.** Session 2's path (memory, then `find_products("Scree ...")`, then `check_stock("BOOT-HIKE-10W")`) depends on model behavior. Run the solution 20 times live before the first room and write the pass rate here: *not yet measured*. The one live run of 2026-11-27 took this path and passed; one run is not a rate.

**Sample output**

```
--- session 1 (C-200) ---
[memory] view /memories
[memory] create /memories/preferences.md
Got it, Sam. I'll remember US 10 wide for boots and text updates.
Memory files: labs/03-memory/memories/C-200/memories/preferences.md
--- session 2 (C-200), new message list ---
[memory] view /memories
[memory] view /memories/preferences.md
[your code] find_products('Scree wide')
[your code] check_stock('BOOT-HIKE-10W')
Good news, Sam: the Scree mid boot in US 10 wide is in stock, with 3 left. Your open order PK-1004 is for the regular width, if you'd like to switch.
```

**Now break it.** Edit the memory file to say `US 9 narrow`. Predict. Run `starter.py session2` again. Claude now looks for a size 9, because the file is the memory.

**Say it to a customer.** "Where does the assistant's memory of my customers live?"

**If it fails** (lab rows, then section 2.6)

| Symptom | Cause | Fix |
| --- | --- | --- |
| Session 2 does not know the size | Memory tool left out of session 2's `tools`, or a different `base_path` | Same `TOOLS` and the same per-customer folder in both sessions |
| Another customer's preferences show up | One shared `base_path` | `MEMORY_ROOT / customer_id` |
| `ToolError: Path must start with /memories` crashes the loop | Exception not caught | Return it as `is_error: True` so Claude can retry |
| Old preferences from yesterday's run | Memory persisted, as designed | `starter.py --reset` |
| Learners paste real personal data | It is written to disk in plain text | Use the fictional customers; the sheet repeats the docs' warning about secrets and personal data |
| Claude writes several cluttered files | Model behavior | The docs' optional prompt line about keeping memory organized |

**What you can do now.** You can give an assistant memory that survives a new session and choose where it is stored. "Memory lives inside the model" is not how this works: Claude asks your code for files and your code decides where they live. You can answer a customer's first question about it: "where does my data live?"

**Precisely speaking.** The API adds memory instructions to the prompt when the memory tool is present, which is how Claude knows to look; the contents still come only from your code. Managed Agents memory stores are hosted by Anthropic and mounted as files for the agent.

**Go further.** Replace `BetaLocalFilesystemMemoryTool` with your own subclass of `BetaAbstractMemoryTool` that stores each customer's memory as rows in a SQLite file. Define all six methods (`view`, `create`, `str_replace`, `insert`, `delete`, `rename`; all six are abstract, so a subclass with fewer cannot be created). Write `view`, `create`, and `str_replace` for real, and let the other three return an error string until you need them.

**Replay.** Clean, one cassette per session. In replay the recorded `create` command is executed by your real handler, so the memory file is written to disk and session 2 reads it back through your code. The handler's folder listings hold each entry's size on disk, and a folder's size depends on the file system, so replay compares requests with that size column blanked (section 5.3).

**Estimated cost:** two sessions, about seven calls, roughly 1,600 input tokens each (four tools, memory instructions, history) and 1,500 output tokens in total: roughly $0.08. Re-checked against the live run of 2026-11-27 (one run): nine calls, 23,569 input tokens and 830 output tokens, so this estimate was low. Section 5.8 has the table.

**Quickref content**

1. Answer: "The assistant's memory is files your code stores and hands back when Claude asks."
2. Questions: "Where does the memory of my customers live?" (In storage your code chooses. At rest it is your storage; when Claude reads it, the text is sent to the API like any other prompt content.) "Can one customer see another's memory?" (Only if your code points them at the same folder; use one folder per customer.) "Can we delete it?" (Yes, it is your file or row; delete it.)
3. Who sends what: `Claude API -> your code: tool_use memory view /memories/x; your code -> your storage; your code -> Claude API: tool_result with the file's text`.
4. Status table: memory tool GA on the Claude API with no beta header; available on Amazon Bedrock per the claude-api skill's platform table (not run); fill Google Cloud and Foundry from the memory tool page's availability box (not yet checked).
5. Do not say: "Claude remembers your customers" (say "your app stores what Claude asks it to keep"). "The data never leaves your systems" (it is sent to the API when Claude reads it).
6. Request shape: `tools=[..., {"type": "memory_20250818", "name": "memory"}]`; handler `BetaLocalFilesystemMemoryTool(base_path=...).call(block.input)`.

---

## Break (15 minutes in a room). Part 2 starts with async code and subprocesses.

### Lab 04: Serve tools over MCP

* **Belief (facilitator only):** "MCP is a feature of the model."
* **Correction:** MCP is a protocol between an MCP client and an MCP server, which can offer tools, resources, and prompts. Here the client is your program. The model never speaks MCP: it sees the same tool definitions and `tool_use` blocks as in lab 02. (With the MCP connector, Anthropic's API can be the client for a remote server. That moves the client, not the protocol, and still keeps the model out of it. The connector supports tool calls only and needs a publicly reachable server, so this lab runs the client locally.)
* **The question it settles:** "What does the model see of MCP?"
* **Time:** 30 minutes solo, 35 in a room. The sheet says in one line: "The async code is provided. You will not write any."

**Platform features**

| Feature | Docs |
| --- | --- |
| `from mcp.server import MCPServer`, `@mcp.tool()`, `mcp.run()` (stdio) | https://py.sdk.modelcontextprotocol.io/servers/tools/ and https://py.sdk.modelcontextprotocol.io/run/ |
| `from mcp import Client, StdioServerParameters`, `list_tools()`, `call_tool()`; the child gets an allow-listed environment, and `env=` adds to it | https://py.sdk.modelcontextprotocol.io/client/ and https://py.sdk.modelcontextprotocol.io/client/transports/ |
| In-memory `Client(server)` for tests | https://py.sdk.modelcontextprotocol.io/get-started/testing/ |
| MCP architecture (host, client, server) | https://modelcontextprotocol.io/docs/2026-07-28/learn/architecture |
| `anthropic.AsyncAnthropic` (through `labkit.make_async_client`) | https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python |
| MCP connector (Precisely speaking only) | https://platform.claude.com/docs/en/agents-and-tools/mcp-connector |

**Predict.** "Count the string `mcp` in the request bodies your program sends to the Claude API in this lab: (a) zero (b) once per tool (c) in every request."
Answer: **(a)**, by construction (section 3.3: no `mcp` in docstrings, parameter descriptions, server-generated titles, or the system prompt; `check.py` asserts it). Spoken follow-up: "In this setup, who sends `tools/call` to the server?" (Your program.)

**From lab 02:** the same question, the same two tools, and the same loop. Only the place the tools live changes.

**Files**

* `my_server.py`: the learner's server. `mcp = MCPServer("little-pika-shop")`; `lookup_order(order_id)` provided; `check_stock(sku)` is TODO 1. Both return `json.dumps(...)` of `labkit.shop` results and raise `ToolError` for an `"error"` result. Logs with `logging`, never `print`. `if __name__ == "__main__": mcp.run()`.
* `shop_server.py`: the finished reference server, the same file with TODO 1 done. Lab 05 starts this file, so the sheet says: "Lab 05 uses the finished server, so you cannot break the next lab."
* `peek_server.py`: provided. Lists the server's tools and calls `check_stock("TENT-2P-FERN")` through the in-memory client with `ANTHROPIC_API_KEY` removed from its environment, and prints `[mcp] no model and no API key were involved`.
* `starter.py`:

```python
PREDICTION, FIXTURE, MAX_TOKENS, SYSTEM, QUESTION (lab 02's)
SERVER = Path(__file__).parent / "my_server.py"        # solution.py uses shop_server.py
MCP_CALLS = []                                         # provided code appends every MCP call here
def to_claude_tool(mcp_tool) -> dict                   # TODO 2: {"name", "description", "input_schema"} from the MCP tool (snake_case fields)
async def call_over_mcp(mcp_client, name, tool_input) -> dict   # TODO 3: call the tool; return a tool_result dict (text of .content, is_error from .is_error)
async def recorded_call(mcp_client, block) -> dict     # provided: appends (name, input) to MCP_CALLS, prints [mcp], awaits call_over_mcp
async def answer(question, max_turns=6) -> dict        # provided: lab 02's loop, async
def main(argv) -> dict                                 # labkit.run_async(answer, ...)
```

`answer()` opens `Client(StdioServerParameters(command=sys.executable, args=[str(SERVER)], env={"LAB_REPLAY": os.environ.get("LAB_REPLAY", "")}))`. The `env` entry matters: the MCP child does not inherit your environment (observed: the child saw no `LAB_REPLAY`), and without it labkit in the child would load `.env` during replay. It lists tools once, converts them, then runs the loop with `labkit.make_async_client(FIXTURE)`. It returns `{"answer", "api_calls", "mcp_calls", "tool_names", "tool_results"}`.

Why the reveal comes after three TODOs: the count is taken on requests that only exist once the client converts tools and answers calls. Each TODO is one to three lines, and offline checkpoints confirm each one first, so the reveal arrives about fifteen minutes in.

**Steps**

1. Set `PREDICTION`. Run `uv run python labs/04-mcp-server/peek_server.py`. It lists the finished server's tools and calls one with no model and no key.
2. TODO 1: add `check_stock` to `my_server.py`. Run `check.py --only 1`.
3. TODO 2 in `starter.py`. Run `check.py --only 2`.
4. TODO 3. Run `check.py --only 3`.
5. Run the starter. The `[mcp]` lines come from your client; `[server]` lines on stderr come from the server process.
6. Run `check.py`.

**Checkpoints**

1. **Your server answers without any model** (offline). Opens `Client(my_server.mcp)` in memory. If `check_stock` is missing from `list_tools()`, or `call_tool("check_stock", {"sku": "BOOT-HIKE-10"})` comes back `is_error` with a "not implemented" message, the reason line says `TODO 1 is still open in my_server.py` (a server-side `NotImplementedError` reaches the client as `is_error` with `Error executing tool check_stock`, so check.py translates it). Asserts the text parses to `in_stock == 0` and `restock_date == "2026-11-28"`, and `lookup_order("PK-9999")` is `is_error`.
2. **Tools convert to plain definitions** (offline). `to_claude_tool()` on each listed tool returns exactly the keys `name`, `description`, `input_schema`, with no `strict` key.
3. **MCP results become tool_result blocks** (offline). `call_over_mcp()` against the in-memory server returns `type == "tool_result"`, string `content`, and `is_error` True for PK-9999.
4. **Prediction check** (`needs=(1, 2, 3)`). Runs `answer()`. Asserts: the string `mcp` (any case) appears zero times in every captured Claude API request body (`json.dumps(body).lower().count("mcp") == 0`); no body has the keys `mcp_servers` or `mcp_toolset`; the tool names in request bodies are exactly `{"lookup_order", "check_stock"}`; `len(MCP_CALLS)` equals the number of `tool_use` blocks across all responses and is above zero. Reveal: `a`, evidence `0 occurrences of "mcp" in N requests to the Claude API; your program made M MCP calls`.
5. **Same answer as lab 02, different plumbing** (`needs=(4,)`). The captured `tool_result` for `lookup_order` contains `"status": "processing"`; the answer contains `28`; `api_calls <= 6`.

**Sample output**

```
[mcp] connected to little-pika-shop over stdio (protocol 2026-07-28)
[mcp] tools: lookup_order, check_stock
[api] call 1 -> stop_reason=tool_use
[mcp] call_tool lookup_order {'order_id': 'PK-1004'}
[api] call 2 -> stop_reason=tool_use
[mcp] call_tool check_stock {'sku': 'BOOT-HIKE-10'}
[api] call 3 -> stop_reason=end_turn
Order PK-1004 is still processing. The US 10 boots are out of stock until November 28.
```

**Now break it.** Rename `check_stock` to `stock_level` in `my_server.py` (function name only). Predict what Claude's request carries now. Run. The request lists `stock_level`: the tool list comes from the server at run time, and the model just sees names.

**Say it to a customer.** "Do we need MCP to use tools?"

**If it fails** (lab rows, then section 2.6)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: mcp.server.fastmcp` | Tutorial written for mcp 1.x | `from mcp.server import MCPServer` |
| `AttributeError: 'Tool' object has no attribute 'inputSchema'` (observed offline, mcp 2.3.0) | v1 camelCase | `input_schema` (and `is_error`, `structured_content`) |
| `ImportError: cannot import name 'streamablehttp_client'` or `cannot import name 'McpError' from 'mcp'` *(expected, not yet observed; from the mcp v2 migration guide)* | v1 names | Use `Client("http://.../mcp")`; see the migration guide for the new error class |
| `ExceptionGroup: unhandled errors in a TaskGroup` | An error inside `async with Client(...)`, wrapped by anyio | The real error is the innermost one: read the last block of the traceback. labkit's `run_async` and check.py already unwrap it |
| Client hangs, then times out, or JSON decode errors *(capture with make verify-failures)* | Something printed to stdout in the server at import time | Use `logging` (stderr); remove `print` from the server |
| Server exits at once with `SyntaxError` on stderr *(capture with make verify-failures)* | A typo in `my_server.py` | Run `uv run python labs/04-mcp-server/my_server.py` alone to see the error |
| `FileNotFoundError` or server exits at once | Relative server path, run from another folder | Build the path from `Path(__file__).parent`; use `sys.executable` as the command |
| The server cannot see an environment variable you set | MCP passes the child only an allow-list (`HOME`, `PATH`, and a few more) | Pass `env=` in `StdioServerParameters` |
| `RuntimeError: Client must be used within an async context manager` (observed offline) | Calling the client outside `async with` | Keep calls inside the block |
| Ctrl-C does not stop a stdio server on Windows *(expected, not yet observed)* | Console signal handling | Close the terminal window, or end the `python` process in Task Manager |
| Tool call `is_error` with a validation message | Claude or your code sent the wrong argument name | Check `tool_input` keys against `input_schema` |

**What you can do now.** You can put tools behind an MCP server once and reach them from your own code, from Claude Code, or from any MCP host. "MCP is a feature of the model" is not how it works: your program spoke MCP, and the model saw two plain tools.

**Precisely speaking.** With the MCP connector, the Messages API itself acts as the MCP client for a remote server (beta header `mcp-client-2026-09-15` on the Claude API). It supports tool calls only, and the server must be reachable over HTTP from Anthropic's infrastructure. The model still never speaks MCP.

**Go further.** Serve the same file over Streamable HTTP (`mcp.run(transport="streamable-http", port=8765)`) and change one line in your client to `Client("http://127.0.0.1:8765/mcp")`. Then read the MCP connector page and write down what you would need to let Anthropic's API be the client instead.

**Replay.** Clean for the API calls. The MCP server runs for real in every mode, as a local subprocess, so replay still exercises the newest `mcp` package end to end.

**Estimated cost:** like lab 02, about $0.02. The MCP-generated schemas are slightly longer (they include titles).

**Quickref content**

1. Answer: "MCP is how your app reaches tool servers; the model only ever sees plain tool definitions."
2. Questions: "Do we need MCP to use tools?" (No. Tools work as plain definitions in the request. MCP is worth it when the same tools should serve several apps or hosts.) "Does MCP give the model access to our systems?" (No more than any tool: your MCP client calls the server and decides what to send back.) "Can Anthropic's API call our MCP server?" (Yes, with the MCP connector, for a server reachable over HTTP; tool calls only; beta.)
3. Who sends what: `your code -> MCP server: tools/list, tools/call; your code -> Claude API: plain tools + tool_result`.
4. Status table: MCP connector beta on Claude API (`mcp-client-2026-09-15`), Google Cloud (Anthropic managed); Claude Platform on AWS and Foundry take `mcp-client-2025-11-20`; not on Bedrock or Vertex. Local MCP clients work with every platform.
5. Do not say: "Claude speaks MCP" (say "your app speaks MCP"). "MCP is a model feature" (say "a protocol between apps and tool servers").
6. Request shape: `async with Client(StdioServerParameters(...)) as c: tools = (await c.list_tools()).tools`.

---

### Lab 05: Build an agent with the Agent SDK

* **Belief (facilitator only):** "An agent needs a different kind of model call."
* **Correction:** The Agent SDK runs Claude Code's agent loop on your machine. That loop is the one you wrote in labs 02 and 04: a Messages API request, `tool_use`, run the tool, `tool_result`, repeat. The SDK supplies the parts you wrote by hand (the loop, the MCP client, permissions, retries, context management) plus built-in tools you can switch off. The platform does have a separate agent API, Managed Agents (beta), where Anthropic hosts the loop and a sandbox; the sheet names it so the claim stays true.
* **The question it settles:** "What is an agent calling while it works?"
* **Time:** 25 minutes solo, 30 in a room.
* **Needs:** `uv sync --extra agent`.

**Platform features**

| Feature | Docs |
| --- | --- |
| `query(prompt, options, transport)` | https://code.claude.com/docs/en/agent-sdk/python#query |
| `ClaudeAgentOptions`: `model`, `system_prompt`, `mcp_servers` (stdio), `tools=[]`, `allowed_tools`, `strict_mcp_config`, `permission_mode="dontAsk"`, `setting_sources=[]`, `env`, `max_turns`, `max_budget_usd` | https://code.claude.com/docs/en/agent-sdk/python#claudeagentoptions |
| What `setting_sources` does not control (`~/.claude.json`, auto memory, claude.ai connectors, managed policy) | https://code.claude.com/docs/en/agent-sdk/claude-code-features#what-settingsources-does-not-control |
| A string `system_prompt`: "The SDK sends only what you provide" | https://code.claude.com/docs/en/agent-sdk/modifying-system-prompts |
| MCP tool naming `mcp__<server>__<tool>`, first-turn connection wait; tool search | https://code.claude.com/docs/en/agent-sdk/mcp and https://code.claude.com/docs/en/mcp |
| Permission evaluation, `dontAsk` | https://code.claude.com/docs/en/agent-sdk/permissions |
| Message types and `ResultMessage` fields (`usage`, `model_usage`, `permission_denials`) | https://code.claude.com/docs/en/agent-sdk/python#message-types |
| Managed Agents (one sentence) | https://platform.claude.com/docs/en/managed-agents/overview |

**Predict.** "While the agent runs, what is it calling: (a) the Messages API, with the `tool_use` and `tool_result` blocks from lab 02 (b) a separate agent API with its own step types (c) a model on your machine."
Answer: **(a)**. Spoken follow-up: "So what did the SDK save you from writing?" (The loop, the MCP client, permissions, retries.)

**From lab 04:** the finished `shop_server.py`, started by the agent instead of by your client.

**Functions in `starter.py`**

```python
PREDICTION, FIXTURE = Path(__file__).parent / "fixtures" / "lab05.json"
SHOP_SERVER = Path(__file__).parents[1] / "04-mcp-server" / "shop_server.py"
PROMPT = lab 02's QUESTION; SYSTEM = section 3.4

def build_options() -> ClaudeAgentOptions
    # TODO 1: mcp_servers={"shop": {"type": "stdio", "command": sys.executable, "args": [str(SHOP_SERVER)]}}
    # TODO 2: allowed_tools=["mcp__shop__lookup_order", "mcp__shop__check_stock"]
    # provided, each with its comment:
    #   model=model(), system_prompt=SYSTEM,
    #   tools=[],                  # no built-in tools; also turns tool search off, so your two MCP tools load up front
    #   strict_mcp_config=True,    # only the servers passed here: skips ~/.claude.json, .mcp.json, plugin and claude.ai servers
    #   permission_mode="dontAsk", # anything not in allowed_tools is denied
    #   setting_sources=[],        # no user, project, or local settings, CLAUDE.md, or .claude/ skills
    #   env={"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"},   # auto memory loads regardless of setting_sources
    #   max_turns=8, max_budget_usd=0.50   # the budget is a client-side estimate; the run stops soon after it
async def run_agent(prompt=PROMPT) -> list    # provided: collects every message from
    #   query(prompt=prompt, options=options, transport=agent_transport(FIXTURE, prompt, options))
    #   # transport is None when live; only replay and record use it
def tool_uses(messages: list) -> list[str]    # TODO 3: the names of every ToolUseBlock in every AssistantMessage, in order
def summarize(messages: list) -> dict         # provided: {"tool_uses": tool_uses(messages), "tool_results": int, "answer", "num_turns",
    #   "cost_usd", "subtype", "is_error", "usage", "model_usage", "permission_denials"}; skips message types it does not handle
    #   (StreamEvent, RateLimitEvent, ConversationResetMessage)
def main(argv) -> dict                        # labkit.run_async; prints ResultMessage.usage beside lab 01's usage line
```

**Steps**

1. Set `PREDICTION`. Read `build_options()` and the comment on each provided field. The sheet says: "`setting_sources=[]` keeps your settings files and CLAUDE.md out. `strict_mcp_config=True` keeps your other MCP servers out."
2. TODO 1 and TODO 2. Run `check.py --only 1` (offline).
3. Run the starter. Watch the `tool_use` lines appear, and the usage line at the end: the same input and output token meter as lab 01.
4. TODO 3. Run `check.py`.

**Checkpoints**

1. **It can only touch your tools** (offline). On `build_options()`: `tools == []`, `strict_mcp_config is True`, `setting_sources == []`, `permission_mode == "dontAsk"`, `env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"`, `set(allowed_tools) == {"mcp__shop__lookup_order", "mcp__shop__check_stock"}`, and `mcp_servers["shop"]["args"][0]` points at an existing `shop_server.py`.
2. **Prediction check** (`needs=(1,)`). Runs the agent. Asserts: the stream contains an `AssistantMessage` with a `ToolUseBlock` named `mcp__shop__lookup_order`, followed later by a `UserMessage` whose content includes a `ToolResultBlock` (or `tool_result` dict) for that id; `ResultMessage.model_usage` has an entry for the model with input and output token counts. Reveal: `a`, evidence `the agent's turns were tool_use and tool_result blocks, billed as input and output tokens on <model>`. Prints `num_turns`.
3. **The agent finished and answered** (`needs=(2,)`). The last message is a `ResultMessage` with `subtype == "success"` and `is_error is False`; `result` contains `28`; `num_turns <= 8`; `tool_uses()` returns the two `mcp__shop__` names in order of use. Live and record mode only: the `SystemMessage` with `subtype == "init"` lists both `mcp__shop__` tools (a subset check: the list can hold another name such as `EndConversation`) and `ResultMessage.permission_denials` is empty. In replay this half prints `skipped in replay: needs the live Claude Code runtime`.

There is no check on the learner file's source text.

**Sample output**

```
[agent] session started, tools: mcp__shop__lookup_order, mcp__shop__check_stock
[agent] tool_use mcp__shop__lookup_order {'order_id': 'PK-1004'}
[agent] tool_result (from your MCP server)
[agent] tool_use mcp__shop__check_stock {'sku': 'BOOT-HIKE-10'}
[agent] tool_result (from your MCP server)
[agent] done: success in 3 turns, about $0.04
[agent] usage: input_tokens=..., output_tokens=...   (lab 01 printed the same meter)
Order PK-1004 is still processing. The US 10 boots are out of stock until November 28.
```

**Now break it.** Remove `mcp__shop__check_stock` from `allowed_tools`. Predict. Run. Read `permission_denials` in the result: the agent asked, and `dontAsk` denied it.

**Say it to a customer.** "Is the Agent SDK a different API?"

**If it fails** (lab rows, then section 2.6)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'claude_agent_sdk'` | The `agent` extra is not installed | `uv sync --extra agent` |
| `CLINotFoundError` | The source distribution was installed (for example on ARM64 Windows), so there is no bundled Claude Code binary | Install Claude Code natively, or set `cli_path` |
| The first run hangs, or the binary is blocked or quarantined *(expected, not yet observed)* | Endpoint security scanning the bundled Claude Code binary on first launch | Wait and rerun; ask IT to allow it; or follow along in `--replay` |
| `Not logged in` or `Invalid API key` *(expected, not yet observed)* | `ANTHROPIC_API_KEY` not in this process's environment; the SDK does not read `.env` | labkit loads `.env` into the environment on import; otherwise set it in the shell |
| The agent runs with no key set, or bills somewhere you did not expect | If you are signed in to Claude Code, the agent can run on that login when no key is set | Set `ANTHROPIC_API_KEY` so the lab bills where you expect. With both present in the live run of 2026-11-27, Claude Code printed that `ANTHROPIC_API_KEY or another auth source is set and takes precedence over your claude.ai login` (one machine, one run; section 6) |
| Connection or certificate errors from the agent while labs 01 to 04 work | Claude Code is a separate program: it reads `HTTPS_PROXY`, and takes extra certificates from `NODE_EXTRA_CA_CERTS`, not `SSL_CERT_FILE` (Claude Code network configuration docs) | Set `HTTPS_PROXY` and, behind TLS inspection, `NODE_EXTRA_CA_CERTS` to your company bundle |
| No `mcp__shop__` tools in the init message | Wrong server path, or the server crashed on start | Run `shop_server.py` by itself; check the path; read the init message's `mcp_servers` status |
| `permission_denials` not empty, Claude says it cannot look things up | Tool names in `allowed_tools` do not match `mcp__shop__<tool>` (`dontAsk` denies the rest) | Copy the names from the init message |
| A `ToolSearch` call appears before your tools | `tools=[]` was removed, so tool search defers your MCP tools | Put `tools=[]` back |
| Other MCP servers or rules you did not write show up | `strict_mcp_config` or `setting_sources=[]` removed, or auto memory on | Keep both, and the `env` line |
| `ResultMessage.subtype == "error_max_turns"` or `"error_max_budget_usd"` | Guards tripped | Raise `max_turns`; the budget is an estimate, so leave headroom |
| First run is slow | MCP first-turn connection wait, plus Claude Code start-up | Expected; later runs are faster |

**What you can do now.** You can turn a tool server into a working agent in about 20 lines and explain what the Agent SDK supplies. "An agent needs a different kind of model call" is not true of the Agent SDK: it runs the same Messages API loop you wrote, and you can tell a customer when they would pick it over writing the loop or over Managed Agents.

**Precisely speaking.** Managed Agents (beta) is a separate API where Anthropic hosts the loop and a sandbox. With a string `system_prompt`, the SDK sends only your prompt, not Claude Code's.

**Go further.** Add a `PreToolUse` hook that prints every tool call and blocks `check_stock` for SKUs that start with `HDLP`. (https://code.claude.com/docs/en/agent-sdk/python#hook-types) Optional, only after a live run confirms it works (the run of 2026-11-27 did not try it): point the agent at a small local logging pass-through with `ANTHROPIC_BASE_URL` in `options.env`, so each `POST /v1/messages` prints.

**Replay.** Partial. The Agent SDK talks to a Claude Code subprocess, not to HTTP, so `labkit.agent` replays that subprocess's JSON-line stream through a custom `Transport`: the SDK's real initialize handshake runs, and its real message parser turns the recording into typed messages, so a release that changes message types still fails in replay. Not covered in replay: Claude Code itself, the MCP connection, permission handling, and tool execution. Checkpoints 1, 2, and the replay half of 3 run in replay. The recorder keeps only the init-message fields the checks read (`type`, `subtype`, `session_id`, `model`, `permissionMode`, `claude_code_version`, `tools`, `mcp_servers`), so no local path or personal server name is committed, and it saves only a run that ended in `success`. A test asserts no committed fixture contains `/Users/`, `/home/`, or a `cwd` key. The custom `Transport` interface is documented as low level; if a release changes it, the nightly issue will say so.

**Estimated cost:** close to lab 04, about $0.02 to $0.06. In the one live run of 2026-11-27, Claude Code's own estimate for the run (`total_cost_usd`) was about $0.015; section 5.8 has the token counts. With a string `system_prompt` the SDK sends only your prompt, and `tools=[]` means only two tool definitions. `max_budget_usd=0.50` stops a runaway run soon after an estimated $0.50.

**Quickref content**

1. Answer: "The Agent SDK runs the same Messages API tool loop for you, on your machine."
2. Questions: "Is the Agent SDK a different API?" (No; underneath are Messages API calls with tool_use and tool_result. Caveat: Managed Agents is a separate, hosted API.) "Where does it run?" (On your machine or server, as a Claude Code process.) "How do we stop it doing too much?" (`allowed_tools`, `permission_mode="dontAsk"`, `max_turns`, `max_budget_usd`.)
3. Who sends what: `your code -> Claude Code (local) -> Claude API: messages + tools; Claude Code -> your MCP server: tools/call`.
4. Status table: Agent SDK on Claude API; Bedrock and Google Cloud through Claude Code's provider settings (written from the docs, not run).
5. Do not say: "the agent API" for the Agent SDK (say "the Agent SDK, which runs Claude Code's loop"). "No code" (say "no loop code").
6. Request shape: `async for m in query(prompt=..., options=ClaudeAgentOptions(mcp_servers=..., allowed_tools=[...]))`.

---

### Lab 06: Package know-how as a skill

* **Belief (facilitator only):** "A skill is a long prompt."
* **Correction:** On the Claude API, a skill is a folder you upload once: a `SKILL.md` with a `name` and `description`, plus any files it needs, such as scripts and reference documents. After that, your Messages request carries only the skill id, and the model sees about 100 tokens of name and description until it decides to open the rest. When a request matches, Claude reads `SKILL.md` with bash inside the code execution container, and runs bundled scripts whose code never enters its context; only their output does. (In Claude Code and the Agent SDK a skill is a folder on disk instead of an upload.)
* **The question it settles:** "How much of a skill does Claude see, and when?"
* **Time:** 30 minutes solo, 35 in a room.

**Platform features**

| Feature | Docs |
| --- | --- |
| Skill folder structure, `SKILL.md` frontmatter rules, progressive disclosure levels | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview |
| `client.skills.create(files=..., display_name=...)`, `client.skills.versions.create`, `client.skills.delete`; `from anthropic.lib import files_from_dir` | https://platform.claude.com/docs/en/build-with-claude/skills-guide#managing-custom-skills |
| `container={"skills": [{"type": "custom", "skill_id": ..., "version": "latest"}]}`; at most 20 skills per request | https://platform.claude.com/docs/en/build-with-claude/skills-guide#using-skills-in-messages |
| Code execution tool `code_execution_20250825` (the Skills guide's examples use it; no beta header), `server_tool_use`, `bash_code_execution_tool_result`, `text_editor_code_execution_tool_result`, `pause_turn` with the container id | https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool |
| Authoring guidance | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices |

**The skill folder (`labs/06-skills/little-pika-returns/`)**

```
little-pika-returns/
  SKILL.md                  frontmatter + the procedure (contains the marker phrase "Pika return procedure v1"); description is TODO 1
  POLICY.md                 the full return policy text, referenced from SKILL.md
  scripts/check_return.py   deterministic eligibility: python3 scripts/check_return.py PK-1001 TENT-2P-FERN
  data/orders.json          snapshot of labkit/data/orders.json (a lab shortcut: the container has no network)
  data/products.json        snapshot of labkit/data/products.json
```

`SKILL.md` frontmatter as shipped in the starter (the solution's description is the line below it):

```yaml
---
name: little-pika-returns
description: ""   # TODO 1: what this skill does and when Claude should use it
---
```

Solution description: `Decide whether a Little Pika Gear Co. order item can be returned, and draft the reply to the customer. Use when a customer asks to return, refund, or exchange something they bought.`

Body (short): "Pika return procedure v1. 1. For each item the customer names, run `python3 scripts/check_return.py <order_id> <sku>` from this folder. 2. Do not decide eligibility yourself; use the script's output. 3. Reply in two or three sentences: what can be returned, what cannot and why, and the next step (a prepaid label by email within one business day). For the policy wording, see POLICY.md." `check_return.py` reimplements `labkit.shop.return_eligibility` with only the standard library, prints one JSON line per item, reads the data snapshot relative to its own path, and reads `shop_today` from the snapshot, never `date.today()`.

The sheet and the quickref both say: bundling a data snapshot is a lab shortcut. In production the order data comes from a tool call and is handed to the script.

**Predict.** "Before Claude decides your skill is relevant to a question, how much of the skill folder is in front of the model: (a) all of it (b) `SKILL.md` only (c) the name and description."
Answer: **(c)**. Spoken follow-up: "And for a question that is not about returns?" (Still only the name and description; the off-topic question in the core flow shows it.)

**From lab 05:** the idea that the platform runs work for you; here it runs in a container on Anthropic's side.

**Functions in `starter.py`**

```python
PREDICTION, MAX_TOKENS
FIXTURES = {"upload": .../"lab06-upload.json", "returns": .../"lab06-returns.json", "offtopic": .../"lab06-offtopic.json"}
SKILL_DIR = Path(__file__).parent / "little-pika-returns"; SKILL_ID_FILE = Path(__file__).parent / ".skill_id"
QUESTION = "Hi, this is Rosa. On order PK-1001 I'd like to return the tent and the stove. Can I?"
OFF_TOPIC = "Do you sell gift cards?"
CODE_EXECUTION = {"type": "code_execution_20250825", "name": "code_execution"}

def refresh_snapshot() -> None              # provided: copies labkit/data/*.json into SKILL_DIR/data/
def skill_files() -> list                   # provided: files_from_dir(SKILL_DIR) minus any path part that starts with "." or is "__pycache__"
def upload_skill(client) -> str             # provided (bookkeeping), see below
def ask_with_skill(client, skill_id, question=QUESTION, max_continuations=5) -> dict
    # TODO 2: the messages.create call that attaches the skill in container= and offers CODE_EXECUTION
    # provided around it: the pause_turn continuation (below); collectors for commands and stdout
    # returns {"answer", "commands": [str], "stdout": [str], "api_calls", "container_id", "stop_reason"}
def delete_skill(client) -> None            # provided: client.skills.delete(id) (deletes every version); removes .skill_id
def main(argv) -> dict                      # prints the "Server-side steps take time." line of the sample output before each request;
                                            #   `--question "..."` asks one question of your own (live); `--delete` cleans up
```

`upload_skill` (provided):

```python
saved = SKILL_ID_FILE.read_text().strip() if labkit.mode() == "live" and SKILL_ID_FILE.exists() else ""
if saved:
    client.skills.versions.create(saved, files=skill_files())
    return saved
if labkit.mode() == "record" and SKILL_ID_FILE.exists():
    delete_skill(client)            # recordings never pile up skills
learner = os.environ.get("LAB_LEARNER", "").strip()
skill = client.skills.create(files=skill_files(), **({"display_name": f"little-pika-returns {learner}"} if learner else {}))
if labkit.mode() == "live":
    SKILL_ID_FILE.write_text(skill.id)
return skill.id
```

Record and replay always take the create branch, so a cassette never depends on local state. Replay never writes `.skill_id`.

The pause_turn continuation (provided):

```python
skills = [{"type": "custom", "skill_id": skill_id, "version": "latest"}]
container = {"skills": skills}
for _ in range(max_continuations + 1):
    response = client.messages.create(model=model(), max_tokens=MAX_TOKENS, container=container,
                                      tools=[CODE_EXECUTION], messages=messages)   # TODO 2 is this call
    if response.stop_reason != "pause_turn":
        break
    messages.append({"role": "assistant", "content": response.content})
    container = {"id": response.container.id, "skills": skills}   # without the id, the next request runs in a new container
```

(`ContainerParams` in anthropic 2.14.0 has exactly the keys `id` and `skills`, and `Message` has a `container` field; observed.) Collectors: `commands` takes `input["command"]` from `server_tool_use` blocks (bash) and `input["path"]` for text-editor views, and also `input["code"]` from `server_tool_use` blocks named `code_execution` in case a newer tool version is swapped in; `stdout` takes `content.stdout` from `bash_code_execution_tool_result` blocks and from `code_execution_tool_result` blocks.

When `LAB_CLEANUP=1`, `main()` runs `delete_skill` in a `finally` block.

**Steps**

1. Set `PREDICTION`. Open the skill folder. Read `SKILL.md`, then notice how short it is next to `POLICY.md`.
2. TODO 1: write the description in `SKILL.md`: what the skill does and when to use it. It is the only part always in front of the model. Run `check.py --only 1` (offline).
3. TODO 2: the call. Run `starter.py`; it uploads, asks, and prints the `commands`.
4. Run `check.py`.
5. Clean up: `starter.py --delete` (deleting a skill deletes all its versions).

**Checkpoints**

1. **The folder is a valid skill** (offline, your TODO 1). `SKILL.md` frontmatter parses; `name` matches `^[a-z0-9-]{1,64}$` and contains neither `anthropic` nor `claude`; `description` is 1 to 1,024 characters with no `<` or `>`; the description says when to use the skill (contains `use when` or `when a customer`, case-insensitive; a miss is a wording note); total folder size under 30 MB; `skill_files()` holds no dotfile or `__pycache__`; `check_return.py` agrees with `labkit.shop.return_eligibility` on all six ground-truth rows, run with the local Python.
2. **Prediction check** (`needs=(1,)`). Uploads and asks `QUESTION`. Asserts: one entry in `commands` contains `SKILL.md` and one contains `little-pika-returns` (they may be the same entry, and the path may be relative); one entry runs `check_return.py`; no captured Messages request body contains the marker `Pika return procedure v1` (the upload request does contain it; it is excluded and the sheet says so). Reveal: `c`, evidence `your Messages requests carried the skill id and never the SKILL.md text; Claude opened SKILL.md with: <command>`.
3. **The script decided, not the prompt** (`needs=(2,)`). Parse every line of every `stdout` entry as JSON where possible. Some line has `"order_id": "PK-1001"`, `"sku": "TENT-2P-FERN"`, `"eligible": true`, and some line has `"sku": "STOVE-CAN-MINI"`, `"eligible": false`.
4. **The answer matches the shop's rules** (`needs=(3,)`). Final `stop_reason == "end_turn"`. Soft: the answer mentions `tent` and `stove`, and `used` as a whole word (`re.search(r"\bused\b", ...)`, so `unused` does not count).
5. **Closed when not needed** (`needs=(2,)`, soft). Asks `OFF_TOPIC` with the same skill attached. Wording note, never a failure: no entry in `commands` touches `SKILL.md`.

**Sample output**

```
[skills] uploaded little-pika-returns as skill_01... (version skver_01...)
Server-side steps take time. In the run recorded on 2026-11-27 each question came back within about 12 seconds. Allow a minute or more (an estimate).
[container] cat /skills/little-pika-returns/SKILL.md
[container] cd /skills/little-pika-returns && python3 scripts/check_return.py PK-1001 TENT-2P-FERN
[container] cd /skills/little-pika-returns && python3 scripts/check_return.py PK-1001 STOVE-CAN-MINI
Rosa, the Fernbrook tent can come back: it's unused and within 30 days. The Ember stove can't, because it has been used. I'll email a prepaid label within one business day.
--- off-topic question ---
[container] (no commands)
We don't sell gift cards at the moment.
```

The 12 seconds in the second line come from the timestamps in the recordings of 2026-11-27, not from a stopwatch: the reply to the return question was saved less than 12.5 seconds after the skill's `created_at`, the reply to the off-topic question about 3 seconds after that, and the demo's step 6 took less. The minute is an estimate. An earlier version of the line said 30 to 90 seconds, which that run did not bear out. `tests/test_lab06.py` reads the same timestamps, so a new recording has to bring a new line with it.

**Now break it.** Ask the off-topic question on its own (`starter.py --question "Do you sell gift cards?"`). Predict whether Claude opens `SKILL.md`. Run, and read `commands`.

**Say it to a customer.** "We have fifty procedures. Do we pay for fifty prompts on every request?"

**If it fails** (lab rows, then section 2.6)

| Symptom | Cause | Fix |
| --- | --- | --- |
| Checkpoint 1: the description is empty | TODO 1 | Write what the skill does and when to use it |
| 400 on upload about `name` *(expected, not yet observed)* | Uppercase, spaces, or the words `claude` or `anthropic` in `name` | Follow the frontmatter rules |
| 400 on upload: no `SKILL.md` *(expected, not yet observed)* | Uploaded the parent folder | `files_from_dir(SKILL_DIR)` where `SKILL_DIR` holds `SKILL.md` |
| Claude answers without opening the skill | Missing code execution tool, or a description that does not say when to use it | Add the tool; say "Use when..." in the description |
| `AttributeError` on `display_title` or `latest_version` | Code from the skills beta (`skills-2025-10-02`) | Use `display_name` and `latest_version_id`, on `client.skills` |
| A new skill appears every run | Calling `skills.create` each time | The provided `upload_skill` reuses `.skill_id` |
| Script fails in the container with a network or import error | The container has no network and no package installs | Bundle the data; standard library only |
| Files from earlier in the turn are gone after a `pause_turn` | The continuation was sent without the container id | The provided loop sends `container={"id": ..., "skills": ...}` |
| A quiet terminal for a minute | Server-side steps take time | Expected; the starter says so before each request |
| `AttributeError: ... has no attribute 'skills'` with `LAB_PROVIDER=bedrock` | Skills and code execution are not available on Amazon Bedrock | lab 06 refuses under bedrock with a message before it touches `client.skills`; run it on the Claude API |
| Upload or request refused in a locked-down organization *(expected, not yet observed)* | Code execution turned off, or a zero data retention arrangement (Skills and code execution are not ZDR eligible) | Ask the admin, or use `--replay` |

**What you can do now.** You can write the one line of a skill that is always in front of the model, upload the folder, and show where its code runs. "A skill is a long prompt" is not how it works on the API: you upload it once, the request carries an id, and Claude opens the rest only when the question needs it. You can explain why twenty skills cost about 2,000 tokens of metadata, not twenty long prompts.

**Precisely speaking.** At most 20 skills attach to one request. Custom skills are visible to the whole workspace. Container data is retained up to 30 days. In Claude Code and the Agent SDK, skills are folders on disk, and API uploads do not sync there.

**Go further.** Add `EXCHANGES.md` with an exchange procedure and one line in `SKILL.md` pointing to it. Ask one return question and one exchange question, and check in `commands` that Claude opened `EXCHANGES.md` only for the exchange.

**Replay.** Clean, three cassettes (upload, returns question, off-topic question). The upload is multipart; labkit reads the stream before capturing it (the platform review reproduced the bug: without `request.read()` the upload failed in every mode with `APIConnectionError`; `tests/test_labkit_behaviors.py` now replays an upload), and replay matches it by method and path without comparing the body. Container commands and outputs come from the recording; checkpoint 1 runs `check_return.py` locally against the newest everything.

**Estimated cost:** two Messages requests with server-side code execution steps: roughly 12,000 to 24,000 input tokens accumulated and 1,500 to 3,000 output tokens, so roughly $0.10 to $0.16. Container time has a 5-minute minimum and falls inside the 1,550 free hours per organization per month; after that, $0.05 per container hour. Uploading a skill is free.

**Facilitator cleanup script (`scripts/cleanup_skills.py`, not built yet).** Until it exists, FACILITATOR.md gives the two SDK calls that do the same by hand. When built, it lists the workspace's skills whose name is `little-pika-returns`, prints them, and deletes them only with `--yes` (dry run by default). Before the first room, upload the same folder twice from one key and record here what happens: *not yet tried*.

**Quickref content**

1. Answer: "A skill is a folder Claude opens only when a request needs it; until then it costs about 100 tokens."
2. Questions: "Fifty procedures: do we pay for fifty prompts on every request?" (No. Each attached skill adds about 100 tokens of name and description; at most 20 attach to a request.) "Where does the skill's code run?" (In the code execution container on Anthropic's side; the code never enters Claude's context, only its output.) "Who can see our skills, and how long is data kept?" (Custom skills are visible to the whole workspace; container data is retained up to 30 days; Skills and code execution are not ZDR eligible.)
3. Who sends what: `your code -> Claude API: upload (once); then messages + skill id + code execution tool; Claude API container: reads SKILL.md, runs the script; Claude API -> your code: commands, output, answer`.
4. Status table: Skills on Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Foundry hosted on Anthropic; not on Amazon Bedrock. No beta header.
5. Do not say: "the skill is in the prompt" (say "the name and description are; the rest loads on demand"). "Bundle your data in the skill" (a lab shortcut; in production a tool call supplies it).
6. Request shape: `client.messages.create(..., container={"skills": [{"type": "custom", "skill_id": ..., "version": "latest"}]}, tools=[{"type": "code_execution_20250825", "name": "code_execution"}])`.

---

## 5. Shared engineering

### 5.1 Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | none | Needed for live and record modes. labkit copies it from `.env` if present and not already set in the shell (never in replay). |
| `LAB_MODEL` | `claude-opus-5-5` | Model id. With `LAB_PROVIDER=bedrock`, labkit adds the `anthropic.` prefix. |
| `LAB_PROVIDER` | `anthropic` | `anthropic` or `bedrock`. Bedrock is written from the docs, not run. Lab 06 refuses with a clear message under bedrock, before it touches `client.skills` (`AnthropicBedrockMantle` has no `skills` attribute; observed): Agent Skills and code execution are not available on Amazon Bedrock. Labs 01 to 04 use only features Bedrock supports. Lab 02's Go further runs without a thread there, and lab 04's connector reading does not apply. Lab 05 under bedrock passes `env={"CLAUDE_CODE_USE_MANTLE": "1", "AWS_REGION": region}` in `ClaudeAgentOptions` (Mantle uses the `anthropic.` model ids labkit sends; also not run). |
| `LAB_AWS_REGION` / `AWS_REGION` | none | Required for bedrock. |
| `LAB_REPLAY` | unset | `1`: answer from fixtures, no key, no network. Same as `--replay`. |
| `LAB_RECORD` | unset | `1`: live calls, and save fixtures as `.json.new`. Claude API only. |
| `LAB_REPLAY_STRICT` | unset | `1`: a request body that differs from the recording fails instead of noting. `make verify-live` uses it after recording. |
| `LAB_MAX_RETRIES` | SDK default (2) | How many times the SDK retries 429, 5xx, and connection errors. A facilitator raises it for a room. |
| `LAB_LEARNER` | unset | Lab 06 only: a short label added to the skill's display name, so a room's uploads are told apart. |
| `LAB_RESULTS_FILE` | unset | Append each checkpoint result as a JSON line (used by `scripts/run_labs.py`). |
| `LAB_CLEANUP` | unset | `1`: lab 06 deletes the skill it created, in a `finally` block (the nightly live pass sets it). |
| `LAB_TRACEBACK` | unset | `1`: print full tracebacks for failed checkpoints. |

### 5.2 labkit API (what exists today)

```python
from labkit import make_client, make_async_client, model, mode, provider, shop, Checks, expect
from labkit import agent_transport, run_async, leaf_exception, captured_requests, captured_exchanges

make_client(fixture: Path | None = None, **kwargs) -> anthropic.Anthropic | anthropic.AnthropicBedrockMantle
make_async_client(fixture: Path | None = None, **kwargs) -> anthropic.AsyncAnthropic | anthropic.AsyncAnthropicBedrockMantle
model() -> str;  mode() -> "live" | "record" | "replay";  provider() -> "anthropic" | "bedrock"

shop.lookup_order(order_id) -> dict      shop.check_stock(sku) -> dict      shop.find_products(query) -> dict
shop.return_eligibility(order_id, sku) -> dict
shop.customer(customer_id) -> dict       shop.list_products() -> list[dict]
shop.shop_today() -> date                shop.shop_name() -> str

checks = Checks(lab="02")                # parses --solution, --target, --only N, --replay
module = checks.load()                   # imports starter.py or solution.py
predicted = checks.prediction(module)    # stops until PREDICTION is set (starter only)
with checks.checkpoint(1, "title", offline=True) as run:
    if run:
        expect(condition, "reason")
        checks.wording(condition, "note")         # soft: a note, never a failure
with checks.checkpoint(2, "Prediction check", needs=(1,)) as run:
    if run:
        ...
        checks.reveal(predicted, "b", "evidence")
raise SystemExit(checks.finish())

captured_requests() -> list[{"method", "path", "body", "anthropic_beta"?}]   # every request any labkit client sent, all modes
captured_exchanges() -> list[{"request", "response"}]
agent_transport(fixture, prompt, options) -> Transport | None    # lab 05: None in live mode
run_async(main, *args)                   # anyio.run, raising the innermost error of a task group
leaf_exception(exc) -> BaseException
```

Also: `python -m labkit.doctor [--live]` (lab 00). Every lab script accepts `--replay` because `labkit.config` reads it from `sys.argv` before loading `.env`. labkit reconfigures stdout and stderr to UTF-8 with `errors="replace"` when it loads, and reads `.env` as UTF-8 with an optional byte order mark, refusing a UTF-16 file with `recreate .env in your editor`. Both are tested offline on macOS; they are aimed at Windows and are *not yet tested on Windows*.

Behaviors builders rely on (each has an offline test in `tests/test_labkit_behaviors.py`):

* A checkpoint is skipped only when one of its `needs` did not pass; a skipped body does not run and cannot crash check.py.
* `NotImplementedError("TODO 2: ...")` inside a checkpoint prints `NOT YET` with the TODO's text, even when it arrives wrapped in exception groups.
* `captured_requests()` returns decoded JSON bodies; multipart uploads appear as `{"_multipart": True, "_bytes": n}`.
* Replay errors during a run (an extra call, a wrong path, a differing body under `LAB_REPLAY_STRICT=1`) come back from the SDK as `anthropic.BadRequestError` whose message starts with `[labkit replay]`. They are also printed to stderr, and they are worded for learners with no maintainer advice. A missing fixture is different: `make_client()` raises `labkit.ReplayError` before any request, and a lab script that does not catch it ends with the message alone, not a traceback.
* Replay never reports a difference in the size column of a memory folder listing (lab 03). Those sizes come from the local disk, so both bodies are compared with that column blanked. Every other difference is still a note, or a failure under `LAB_REPLAY_STRICT=1`.

### 5.3 Record and replay design

* **Anthropic SDK (labs 01, 02, 03, 04, 06):** `make_client()` builds a real `anthropic.Anthropic` with `http_client=anthropic.DefaultHttpxClient(transport=...)`. The transport is the only thing swapped. Every SDK code path above the socket runs for real: parameter validation, serialization, response parsing into typed models. That is why a nightly replay against the newest SDK catches breaking releases with no secret.
  * `LiveTransport` sends through an inner `httpx2.Client()`. A custom transport turns off proxy environment variables in httpx2 (`allow_env_proxies = trust_env and transport is None`, observed in `httpx2/_client.py`), so the inner client is what keeps `HTTPS_PROXY`, `NO_PROXY`, and `SSL_CERT_FILE` working. `tests/test_live_proxy.py` points `HTTPS_PROXY` at a local socket and asserts the live client sends `CONNECT api.anthropic.com:443` to it. Live responses keep every header except hop-by-hop ones, so the SDK's retry logic sees `retry-after-ms`, `retry-after`, and `x-should-retry`.
  * `RecordTransport` does the same and appends each exchange to the cassette, except 408, 409, 429, and 5xx responses (the SDK retries those; replay runs with `max_retries=0`, so a recorded 429 would fail forever). It writes `<name>.json.new`; `scripts/run_labs.py` renames it over `<name>.json` only when the lab's checks passed.
  * `ReplayTransport` answers from the cassette in order and checks method and path. It reads multipart request streams before capturing (Skills uploads).
  * A request body that differs from the recorded one is a note, or a failure under `LAB_REPLAY_STRICT=1`. One difference is left out of that comparison. Lab 03's memory handler answers a view of a folder with a listing that holds each entry's size on disk, and a folder's size depends on the file system (the recordings hold `64B` and `96B`, from the Mac that made them). So `labkit/replay.py` compares both bodies with the size column of those listings blanked: a line inside a `tool_result` that starts with a size and a tab, followed by a path under `/memories`. The paths and every other part of the body are still compared. `tests/test_lab03.py` and `tests/test_demo.py` run lab 03 and demo step 3 with every folder reported at 4096 bytes, in plain and strict replay. That emulates another disk on the machine that runs the tests. Nothing has run on Linux or Windows.
* **Agent SDK (lab 05, demo):** `labkit.agent` replays Claude Code's JSON-line stream through the SDK's `Transport` interface (lab 05, "Replay").
* **MCP (lab 04):** never replayed; the server is local and always real.
* **What replay cannot catch:** model behavior changes, API-side breaking changes (new 400s), and Claude Code runtime changes. The live pass covers those when a key is configured. Replay also cannot produce API 400s, which is why section 2.4 asks for a matching assertion on the captured request for every listed 400.

### 5.4 Cassette format

One cassette per independently runnable step, because every process starts at the first recording: `lab01.json`; `lab02-first.json`, `lab02-answer.json`; `lab03-session1.json`, `lab03-session2.json`; `lab04.json`; `lab05.json` (agent format); `lab06-upload.json`, `lab06-returns.json`, `lab06-offtopic.json`. Any step a sheet tells learners to run in its own process gets its own cassette.

```json
{
  "format": 1,
  "recorded_at": "2026-11-25T18:00:00Z",
  "recorded_with": {"anthropic": "2.14.0", "mcp": "2.3.0", "claude_agent_sdk": "0.2.189", "model": "default"},
  "interactions": [
    {"request": {"method": "POST", "path": "/v1/messages", "body": {"model": "claude-opus-5-5", "...": "..."}},
     "response": {"status": 200, "headers": {"content-type": "application/json", "request-id": "req_..."}, "body": {"id": "msg_...", "type": "message", "...": "..."}}}
  ]
}
```

`lab05.json`: `{"format": 1, "kind": "agent-sdk", "recorded_with": {...}, "messages": [ ...Claude Code stream-json messages, control frames removed, init message scrubbed... ]}`.

The block above is the format. The recordings of 2026-11-27 read `"mcp": "unknown"` in `recorded_with`: labkit then read each version from the module's `__version__` attribute, which mcp 2.3.0 does not have. `labkit/replay.py` now reads the versions from the package metadata, as the doctor does, so the next re-recording writes `"mcp": "2.3.0"` or whatever is installed. The recordings are never edited by hand, so their headers stay as they are until then. The run itself used mcp 2.3.0, as the README's Verification status says.

Only `content-type` and `request-id` response headers are stored. Of the request headers, only the `anthropic-beta` value is stored, as `anthropic_beta` in the request record, when a request sends one. No other request header is stored, so no key can leak into a fixture. Fixtures are committed. Re-record with `make verify-live`.

### 5.5 Make targets and the commands behind them

| Target | Command (works without make, on any shell) | Needs a key |
| --- | --- | --- |
| `make setup` | `uv sync --all-extras` | no |
| `make doctor` | `uv run python -m labkit.doctor` | no |
| `make test` | `uv run --all-extras pytest -q` | no |
| `make check` | `make test`, then `uv run python scripts/run_labs.py --solution --mode replay` | no |
| `make check-starters` | `uv run python scripts/run_labs.py --mode replay` | no |
| `make demo` | `uv run python demo/demo.py` | yes |
| `make demo-replay` | `uv run python demo/demo.py --replay` | no |
| `make verify-live` | `uv run python scripts/run_labs.py --solution --mode record`, then the replay pass with `LAB_REPLAY_STRICT=1`, then `uv run python demo/demo.py --record --no-pause` and its replay with `LAB_REPLAY_STRICT=1` | yes |
| `make verify-failures` | `uv run python scripts/verify_failures.py` (built with the labs, section 2.5) | no: it runs the offline rows, and lists the rows that need the API without running them |

`make test` and `make check` are for maintainers. Their tests read every starter file as shipped: no prediction set, every TODO open. In a copy where a lab has been started, `tests/conftest.py` skips that lab's tests and the end of the run says why (`tests/shipped.py` holds the rule). On CI, where the `CI` variable is set, nothing is skipped, so a starter committed with a prediction or a finished TODO fails there.

Acceptance test, built with the labs (`tests/test_lab_steps.py`): from a clean copy of the repo, in replay, perform each lab's Steps exactly as written, including the partial states after each TODO (each starter with every TODO open, then after each TODO in turn, using the solution's code for finished TODOs). Assert that each run either passes the checkpoints its step promises or prints `NOT YET` naming the next TODO, and never prints a bare traceback.

### 5.6 The demo (`demo/demo.py`, built after the labs)

One customer's story through all six steps: Sam Okafor (C-200). A Python entry point, no make needed: `uv run python demo/demo.py` (live) or `--replay`. It prints a presenter's script before each step and waits for Enter unless `--no-pause`. Every replayed step prints `recorded on <date>`. If a step fails, the demo prints the failure and continues.

1. **Stateless (lab 01).** Sam asks about his order number in a second call. Say: "A plain call carries no conversation state. Watch the request grow because we resend the history."
2. **Tools (lab 02).** Sam asks whether PK-1004 has shipped. Say: "Claude asks, our code looks it up. Here is our code running."
3. **Memory (lab 03).** A new session; Sam asks for boots in his size. Say: "New session, empty history. The preference comes back from a file we control."
4. **MCP (lab 04).** The same question through the MCP server. Say: "Same tools, now behind an MCP server any MCP host can use. The model sees plain tools."
5. **Agent (lab 05).** The same question through the Agent SDK. Say: "No loop code. The Agent SDK runs the same loop."
6. **Skill (lab 06).** Sam asks to return the rain jacket from PK-1003, which the data already makes ineligible (delivered 48 days ago). Say: "The return procedure is a folder. Claude opened it only when the question needed it."

Each step has a replay fixture under `demo/fixtures/` (step 5 uses `labkit.agent`).

### 5.7 The nightly freshness job (`.github/workflows/nightly.yml`)

Written, not yet run on GitHub Actions.

* Triggers: daily at 09:17 UTC and `workflow_dispatch`.
* Actions: `actions/checkout@v7.0.1` with `persist-credentials: false`, and `astral-sh/setup-uv@v10.4.0`. Both declare the Node 24 runtime (checked in their `action.yml` on 2026-11-27); GitHub removed Node 20 from hosted runners on 2026-09-23, and `actions/checkout@v4` declares `node20`. setup-uv publishes no major tags after v8, so a full version tag is used. Pinning both to commit SHAs is stricter and is open question 9.
* The key never sits in the job environment. Only `HAS_KEY` (true or false) does. The steps that run `uv lock --upgrade` and `uv sync`, which install releases nobody has reviewed, never see the key. The live step alone receives it.
* Steps: `uv sync --locked --all-extras`, record versions (`scripts/sdk_versions.py`: anthropic, mcp, claude-agent-sdk, httpx2, pydantic, anyio); `uv lock --upgrade` and `uv sync --all-extras`, record versions again; **labkit's offline tests** (`pytest`), so a break in the transports is reported as labkit, not as every lab; **replay pass**, no key; **live pass** when the secret exists, on Mondays and manual runs by default (set the repository variable `LIVE_DAILY` to `true` for every night), with `LAB_CLEANUP=1`; **quickref freshness** (`scripts/check_quickrefs.py`, 30 days).
* On any failure: `python3 scripts/nightly_report.py` (standard library only, run with the system Python, not the upgraded environment) writes the issue body. One fixed title, `Nightly freshness run is failing`, found by exact match (`gh issue list --json number,title` with a `jq` filter); the job comments on the open issue or opens one with label `nightly-freshness`, then fails. On a green run it closes the open issue with a comment. If a lab's check.py dies before its first checkpoint, `run_labs.py` writes a row `check.py did not reach a checkpoint` so the report is never empty.
* Forks: the replay pass needs no secret, so a fork can run it after turning Actions on (GitHub disables scheduled workflows in forks by default). `.github/workflows/ci.yml` runs the offline tests and the replay pass on pushes and pull requests.
* GitHub disables scheduled workflows in a public repository after 60 days without repository activity. If the nightly run stops appearing, check the Actions tab.
* The quick references are dated 2026-11-27. `scripts/check_quickrefs.py` fails once a date is more than 30 days old, so from 2026-12-28 this job opens its issue unless the quick references are verified again and dated by 2026-12-27.
* Cost of the live pass: about $0.25 a run at list prices, by the token counts of the one run measured on 2026-11-27 (section 5.8), so about $1 a month weekly or about $7.50 a month nightly. These are estimates, and the earlier estimate was $0.30 to $0.50 a run. Use a workspace-scoped key with a low spend limit for the secret.

### 5.8 Cost summary (estimates)

| Lab | Calls | Estimate per run |
| --- | --- | --- |
| 01 | 4 | about $0.01 |
| 02 | about 4 (one for `first_call`, about 3 for `answer`) | about $0.02 |
| 03 | about 7 | about $0.08 |
| 04 | about 3 | about $0.02 |
| 05 | 3 to 5 (Claude Code) | $0.02 to $0.06, stops soon after an estimated $0.50 |
| 06 | 2 to 4 (server-side steps) | $0.10 to $0.16, plus container time inside the free monthly hours |
| Whole series, once | | roughly $0.25 to $0.35 |

Learners run each lab four to six times while debugging, so plan on **five times** the per-run number until the pilot measures it: roughly $1.25 to $1.75 per learner for the series. For a room, set the workspace spend limit at **learners times $5**. A room of 30: about $40 to $55 expected, $150 limit. `make verify-live` runs each solution once. The table above holds the estimates written before anything ran.

**Measured on 2026-11-27, one run.** The live run (`make verify-live` on macOS, model `claude-opus-5-5`) ran each lab's `check.py --solution` once. The table below adds up the `usage` object of every response in the recordings that run saved in `labs/*/fixtures/`. For lab 05 the numbers come from the `usage` object of Claude Code's result message. Output tokens include thinking tokens. One run is one sample: Claude decides how many calls an answer takes and whether to think, so another run can differ.

| Lab | Earlier estimate (calls, cost per run) | Model requests, measured | Input tokens, measured | Output tokens, measured | Of those, thinking | Cache write, measured | Cache read, measured |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | 4, about $0.01 | 4 | 486 | 423 | 229 | 0 | 0 |
| 02 | about 4, about $0.02 | 4 | 3,309 | 317 | 57 | 0 | 0 |
| 03 | about 7, about $0.08 | 9 | 23,569 | 830 | 0 | 0 | 0 |
| 04 | about 3, about $0.02 | 3 | 2,672 | 230 | 46 | 0 | 0 |
| 05 | 3 to 5, $0.02 to $0.06 | 3 | 6 | 278 | 38 | 1,662 | 2,702 |
| 06 | 2 to 4, $0.10 to $0.16 | 2 | 16,336 | 650 | 269 | 0 | 0 |
| All six labs | roughly $0.25 to $0.35 | 25 | 46,378 | 2,728 | 639 | 1,662 | 2,702 |

Notes on the measured rows:

* Lab 02's four requests are one for `first_call()` and three for `answer()`. Lab 03's nine are three in session 1 and six in session 2.
* Lab 05's row counts the three requests on `claude-opus-5-5` (Claude Code's `num_turns`). Claude Code caches its prompt, which is why almost all of its input shows up as cache writes and reads. Its result message also reports 1,194 input tokens and 224 output tokens on `claude-haiku-5-5`, a model the lab's code never names. They are not in the table.
* Lab 06's two requests are the return question and the off-topic question. The skill upload and the delete report no tokens. Container time is billed separately and is not in these counts.

The demo was recorded in the same session (`uv run python demo/demo.py --record --no-pause`, 6 of 6 steps finished). Measured on 2026-11-27, one run, from the recordings in `demo/fixtures/`:

| Demo step | Model requests, measured | Input tokens, measured | Output tokens, measured | Of those, thinking | Cache write, measured | Cache read, measured |
| --- | --- | --- | --- | --- | --- | --- |
| 1 Stateless | 4 | 513 | 431 | 236 | 0 | 0 |
| 2 Tools | 3 | 2,603 | 195 | 15 | 0 | 0 |
| 3 Memory | 9 | 23,573 | 834 | 0 | 0 | 0 |
| 4 MCP | 3 | 2,672 | 235 | 54 | 0 | 0 |
| 5 Agent | 3 | 6 | 202 | 0 | 445 | 3,923 |
| 6 Skill | 1 | 12,690 | 380 | 74 | 0 | 0 |
| Whole demo | 23 | 42,057 | 2,277 | 379 | 445 | 3,923 |

Step 5's result message also reports 1,194 input tokens and 21 output tokens on `claude-haiku-5-5`.

**Dollars, still an estimate.** No bill was read. Multiplying the measured tokens by the Opus 5.5 list prices in `docs/research-notes.md` section 2 ($4 per million input tokens, $20 per million output tokens, $5 per million for a five-minute cache write, $0.20 per million for a cache read) gives about $0.01 for lab 01, $0.02 for lab 02, $0.11 for lab 03, $0.02 for lab 04, $0.01 for lab 05, and $0.08 for lab 06: about $0.25 for one run of all six, at the low end of the earlier range. Lab 03 came out above its estimate and lab 06 below. The same arithmetic gives about $0.22 for one run of the demo, against an earlier estimate of $0.20 to $0.30. For the two agent runs, Claude Code's own estimate (`total_cost_usd`, which includes its `claude-haiku-5-5` tokens) was $0.0147 for lab 05 and $0.0072 for demo step 5. Lab 06 and demo step 6 also use container time, which the token counts do not show. The times five rule for a learner and the spend limit above stay as they are until a pilot measures real sessions.

## 6. Open questions

1. **Refusal fallbacks.** The claude-api skill asks Opus 5.5 code to include server-side `fallbacks` (beta `server-side-fallback-2026-07-01`, `fallbacks="default"`) by default. The labs do not: it needs the beta client, it is unavailable on Bedrock, and a refusal on order lookups is very unlikely. Each lab stops with a clear message on `stop_reason == "refusal"` instead. No lab sheet or quick reference mentions fallbacks. Still to decide: whether the labs should opt in, and whether lab 01's quick reference should say a line about refusals and fallbacks.
2. **Effort.** Opus 5.5 defaults to `medium`. The labs send no `effort`, which keeps lab 01 minimal. `output_config={"effort": "low"}` would cut cost and latency on these simple questions; a live run should measure both before deciding. The run of 2026-11-27 sent no `effort`, so this is still open.
3. **Agent SDK replay** depends on an interface the docs call low level. Still to decide: lab 05 could drop replay and run only its offline checkpoint without a key.
4. **Bedrock.** Not run. Labs 01 to 04 should work on `AnthropicBedrockMantle` per the docs; lab 06 cannot. Lab 05 would use `CLAUDE_CODE_USE_MANTLE=1`. The Bedrock access page marks Opus 5.5 as "See Access", so an account may need to request access.
5. **Measured numbers.** The live run of 2026-11-27 was one run on one machine. It filled in the token usage of every lab and of the demo (section 5.8), and lab 02's call count for that run, which was three. For lab 05, on a machine with both a key and a Claude Code login, it also showed Claude Code's own line that the key takes precedence. Still open: lab 02's call count over 20 runs; lab 03's pass rate over 20 runs; every time (pilot); what a bill shows, since the dollar figures are computed from tokens; what happens when one key uploads the same skill folder twice.
6. **Captured error text.** Every row marked *expected, not yet observed* needs `make verify-failures` (offline rows can be captured now) or a live run that triggers it. The run of 2026-11-27 triggered no failure row.
7. **Windows.** The `.env` encoding handling, the UTF-8 console, Ctrl-C on stdio servers, and the PowerShell commands need a run on a Windows machine before the first room. So does lab 03 in replay. The SDK's memory handler opens its files without `os.O_BINARY` (read in the source of anthropic 2.14.0, not run), so on Windows a memory file may be stored with other line endings. Replay ignores the size column of a folder listing, but it would still report a file view whose text differs from the recording.
8. **Codespace.** `.devcontainer/devcontainer.json` is written and untested.
9. **Action pinning.** The workflows pin release tags (`actions/checkout@v7.0.1`, `astral-sh/setup-uv@v10.4.0`). Pinning to commit SHAs is stricter; it needs the SHAs looked up when the repo is published.
10. **Agent SDK traffic visibility.** Whether a local logging pass-through via `ANTHROPIC_BASE_URL` in `options.env` shows each `POST /v1/messages` from Claude Code is untested; lab 05 promises it only as an optional Go further task after a live run confirms it.

## 7. Review resolution (2026-11-27)

Two review passes (trainer lens, platform-accuracy lens) were resolved into this revision. Platform claims the reviews cited were re-checked against the docs and the installed packages before the spec changed. Every must-fix item was resolved. Should-fix items were resolved except where noted below. Where the reviews conflicted with the fixed pedagogy (section 2), the pedagogy was kept.

Declined or partly declined, with reasons:

* **Reveal after the first TODO in labs 03 and 04.** Kept the rule and applied it in labs 01, 02, 05, and 06. In lab 03 the mechanism needs the folder and the handler; in lab 04 the requests only exist once the client converts tools and answers calls. Both labs check each TODO offline first and state when the reveal arrives.
* **Lab 00 has no belief or prediction.** The fixed pedagogy applies to the six labs. A setup check has no belief to correct; it still ends with something that runs.
* **"Now break it" for lab 04.** The trainer's suggestion (call the server with no key) became step 1 (`peek_server.py`), as the trainer's own should-fix asked. "Now break it" renames a tool instead, so the two do not repeat each other.
* **Code execution tool version.** The platform reviewer offered two options; lab 06 uses `code_execution_20250825`, the version every Skills guide example uses, and its collectors also accept the REPL block types of newer versions.
* **Recorded MCP calls and 400 assertions** are specified for builders here and implemented when the labs are built; labkit already provides what they need.
* **Event hooks for live capture.** The trainer suggested event hooks or an inner transport with the proxy read from the environment; labkit sends through an inner `httpx2.Client`, which covers proxies and certificates with one change and is tested offline.

## 8. Pre-publish read (2026-11-28)

A read of the whole repository before publishing led to these changes. All of them were made offline. No recording changed.

* **Replay on another disk.** Replay compares requests with the size column of memory folder listings blanked (section 5.3), so a disk that reports other folder sizes gets no note and passes strict replay. The tests emulate such a disk. Linux and Windows are still not run.
* **Tests in a copy where a lab has been started.** The tests for that lab are skipped, and the run says why (section 5.5).
* **Settings.** `.env.example` keeps each setting on a line of its own, and the doctor fails a `LAB_REPLAY` or `LAB_RECORD` value labkit cannot read (lab 00).
* **Lab 06's waiting line.** It quotes the times in the recordings and calls the rest an estimate (lab 06, sample output).
* **Lab 03's memory folder.** `check.py` and `--reset` delete only a folder named `memories` inside the lab's own folder.
* **SDK versions.** labkit reads them from the package metadata (section 5.4).

Left for the next re-recording, because the recordings are never edited by hand:

* **The shop's dates.** The boots' restock date is 2026-11-28, the day after the recording. From 2026-11-29 that date is in the past, so expect a live answer to "when are they back?" to name a past date. Lab 05's recorded reply also says "tomorrow", though nothing the lab's code sent held the day's date (lab 05's sheet, "Precisely speaking"). Move the shop's dates well into the future, or give the shop's date in the system prompt. Both change the recorded requests and the checks that read them.
* **The recordings' headers,** which read `"mcp": "unknown"` (section 5.4).

Left to whoever publishes: the clone address in the README is not checked against a real repository, and the folder holds ignored run output (`.lab-results.jsonl`, `labs/03-memory/memories/`) that only a publish through git leaves out.
