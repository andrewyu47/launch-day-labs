# Facilitator guide

How to run the launch-day labs with a room. No room has run them yet, so every time and cost here is an estimate built from the one live run on 2026-11-27 (see the README's [Verification status](README.md#verification-status)). Pilot with three people from the target audience, then replace the numbers with yours.

## Before the day

* **Keys.** Plan on a key for every learner. Live runs show what the model does today, and some steps need a key. Anyone without a key or a network can add `--replay` to a command. The README explains what replay covers.
* **Workspace and limits.** Rate limits belong to the organization and workspace, not the key, so thirty keys in one workspace share one limit. Create a workspace for the room, check its limits in the Console, and compare them with learners times the tokens per run (LAB_SPEC.md section 5.8 lists them per lab). Labs 03 and 06 use the most input tokens. Ask for an increase or stagger starts by row. A new organization on the lowest tier may not carry thirty people through Part 2 at once.
* **One key per learner** in that workspace, so you can revoke them one at a time. Hand them out on printed slips or a password-manager share link, never on the projector. Learners paste the key into `.env` in their editor.
* **Spend.** Set the workspace spend limit at learners times $5 (a room of 30: $150). One learner running all six labs once costs about $0.25 at list prices, but people rerun labs while debugging, so plan on five times that.
* **Retries.** For a large room, put `LAB_MAX_RETRIES=4` in the `.env` you hand out, so short 429 bursts are retried.
* **Pre-work: lab 00.** Send it two days ahead. Everyone runs `uv sync`, `uv sync --extra agent` (about 370 MB, so not on hotel Wi-Fi on the day), and `uv run python -m labkit.doctor`, then pastes the doctor's last line into the event chat or a form. Chase anyone with a `FAIL` line before the day. The `replay lab 01` line should say `ok`.
* **Fallbacks.** The Codespace (`.devcontainer/`, untested) for anyone whose laptop won't install. `--replay` for anyone without a key or a network.
* **ARM64 Windows.** The Agent SDK has no bundled binary there. Those learners install Claude Code natively before lab 05.
* **Your own run.** Do every lab live the week before and note your real times, `num_turns`, and costs. Quote those, not the estimates. Run lab 03's `check.py --solution` several times and note how often checkpoints 3 and 4 pass, because they depend on which tools Claude chooses.

## Say this at the start of the day

Use it as is or in your own words.

"Today you'll build a support assistant for a made-up outdoor shop, Little Pika Gear Co., one piece at a time. Every lab starts with a prediction. I'll put a question with three options on the screen, you pick a letter and write it at the top of your starter file. Then you build a small piece and run check.py, and the prediction checkpoint tells you what really happened. If your Python is rusty, run `solution.py` instead of filling in the TODOs, and do the rest with everyone else. Stuck? Put up your red note and a helper will come over. One warning: your editor's AI completion will suggest older shapes, such as `FastMCP`, `content[0].text`, `temperature`, or `inputSchema`. These labs correct exactly those, so follow the sheet. You can use a coding agent for the TODOs after you've made your prediction, but read what it wrote. The point is to see how it works."

Then add: "If you have no key, or the Wi-Fi drops, add `--replay` to any command. You'll get replies recorded on 2026-11-27, and your requests are still checked."

## Run of show

Room times per lab: 00 setup check 20, 01 25, 02 35, 03 30, 04 35, 05 30, 06 35. Labs 01 to 03 are Part 1; labs 04 to 06 are Part 2, after a 15 minute break.

**60 minutes** (lab 00 done as pre-work):

| Clock | What |
| --- | --- |
| 0:00 | Opening (shortened to 3 minutes) |
| 0:03 | Lab 01 |
| 0:28 | Lab 02. At 35 minutes this runs about 5 minutes over. To fit, have one pair report back on "Say it to a customer" and fold the close into the last two minutes |
| 1:03 | Close: the two customer questions as a rapid recap. Point at the demo for the rest: `uv run python demo/demo.py`, live with a key, or with `--replay` and no key |

**2 hours** (lab 00 as pre-work, with a 10 minute check at the start):

| Clock | What |
| --- | --- |
| 0:00 | Opening (5 minutes), then a setup check: everyone runs the doctor; anyone with a `FAIL` line pairs with a neighbor or moves to the Codespace |
| 0:15 | Lab 01 |
| 0:40 | Lab 02 |
| 1:15 | Lab 03 |
| 1:45 | Part 2 as a demo, on the projector: `uv run python demo/demo.py --steps 4 5 6` |
| 1:55 | Close |

**Half day** (all six, about 4 hours):

| Clock | What |
| --- | --- |
| 0:00 | Opening (10 minutes) |
| 0:10 | Lab 00 setup check (20 minutes) |
| 0:30 | Lab 01 |
| 0:55 | Lab 02 |
| 1:30 | Lab 03 |
| 2:00 | Break (15 minutes). Part 2 starts with async code and subprocesses |
| 2:15 | Lab 04 |
| 2:50 | Lab 05 |
| 3:20 | Lab 06 |
| 3:55 | Close (10 minutes) |

## Running any lab

Every lab runs the same way. Only the minutes change, because the prediction checkpoint comes after a different number of TODOs in each one.

1. **Poll** (minute 0). Show the prediction and its options. Count hands, or run a poll in a large or remote room. Write the tally on the board and say nothing about the answer yet.
2. **Build starts** (minute 2). "Set PREDICTION, then start at step 1. Red note up if you're stuck, green note when the prediction check has run." In chat: "type done when the prediction check has run".
3. **"Open hint 2"**, out loud, at the minute in the table, for anyone still on that TODO. Never later.
4. **Stop**, at the minute in the table: "Wherever you are, run the prediction check now." Anyone not there yet runs it with `--solution`.
5. **Reveal**, a minute later. Read the tally again. Ask someone who guessed wrong why it felt right, and give that one minute. Then give the lab's reveal line, below.
6. **The rest of the steps**, then **Now break it** (2 minutes, everyone makes the edit and predicts before running) and **Say it to a customer** (2 minutes in pairs, one partner answers aloud and both compare with the quickref).
7. **Bridge** to the next lab in one sentence (below), then the catch-up line.

| Lab | Room time | "Open hint 2" at | For | Prediction check at | Command |
| --- | --- | --- | --- | --- | --- |
| 01 | 25 | minute 7 | TODO 1, `ask()` | minute 10 | `check.py --only 1` |
| 02 | 35 | minute 9 | TODO 2a, `first_call()` | minute 12 | `check.py --only 2` |
| 03 | 30 | minute 9 | TODO 2, `run_tool()` | minute 16, after both sessions ran | `check.py --only 3` |
| 04 | 35 | minute 13 | TODO 3, `call_over_mcp()` | minute 18 | `check.py --only 4` |
| 05 | 30 | minute 8 | TODOs 1 and 2, `build_options()` | minute 13 | `check.py --only 2` |
| 06 | 35 | minute 11 | TODO 2, `ask_with_skill()` | minute 16 | `check.py --only 2` |

Each command is `uv run python labs/NN-name/check.py ...` from the repository root.

**The catch-up line, at every transition:** "Every lab starts from a working file. If you didn't finish, run `check.py --solution` to see the reference pass, and start the next one."

Save "Go further" for people who finish early, and never make the room wait for it. It always needs a key.

## Lab by lab

### 01 Your first Messages API call

* **Files:** `labs/01-first-call/starter.py`. TODO 1 in `ask()`, TODO 2 in `remembering()`.
* **Poll:** the sheet's Predict question.
* **Where people get stuck:** the key (wrong shell, empty `.env`, or an old key exported in a shell profile, which wins over `.env`; the doctor tells you which). Also `response.content[0].text` copied from an older tutorial. It fails on some replies and not others, because Claude decides per request whether to think. Explain it at the `content blocks:` line in step 3.
* **Reveal line:** "Nothing was kept between calls. Your code holds the conversation and pays to resend it every turn, at the full input price unless you cache the prefix. So history management is an engineering decision, not a setting." For experts: message threads, in beta, keep a conversation server-side for minutes, and the docs still say to keep your own copy.
* **Now break it** needs a key. Replay returns the recorded reply whatever the list says.
* **Expected questions:** "Is that true for the Claude app too?" (The app is a product built on the API; it stores history for you.) "Doesn't this get expensive?" (Yes, linearly; prompt caching makes the resent prefix cheap.) "What about threads?" (Beta, minutes long, keep your own copy.) Anything about retention: park it, and point to the data retention page linked in the quickref.
* **Bridge:** "Claude has only ever seen what you sent. Next: what happens when it needs something you did not send?"

### 02 Give Claude a tool

* **Files:** `labs/02-first-tool/starter.py`. TODO 1 `run_tool()`, TODO 2a `first_call()`, TODO 2b `next_messages()`, TODO 2c `answer()`. Checkpoints 1 and 3 run with no key.
* **Poll:** the sheet's Predict question. After the reveal, ask the follow-up out loud: "How many calls will the whole answer take?" Checkpoint 4 prints the count.
* **Where people get stuck:** TODO 2b, sending tool results in separate messages or appending the assistant turn as text. Checkpoint 3 catches both offline. Also forcing a tool with `tool_choice`, which this model rejects. Checkpoint 5 catches that.
* **Reveal line:** point at where the first call came back with `CALLS` still empty. "Claude only asked. Your code hadn't run anything yet. You decide what it may ask for, and the model only sees what your code returns." Customers' security teams want to hear this.
* **Expected questions:** "Can it call tools in parallel?" (Yes; all results go back in one message.) "What if my tool fails?" (Send an error result; Claude can retry or explain.) "Can I force a tool call?" (Not on this model; name the tool in the prompt.)
* **Bridge:** "Your code decides what Claude sees. Next: what if your code also keeps what Claude should remember?"

### 03 Give your assistant memory

* **Files:** `labs/03-memory/starter.py`. TODO 1 `memory_for()`, TODO 2 `run_tool()`. Both are checked offline before the reveal. The memory files land in `labs/03-memory/memories/C-200/memories/`.
* **Poll:** the sheet's Predict question.
* **Where people get stuck:** one memory folder shared by every customer, the memory tool left out of session 2, and memory left over from an earlier run (`starter.py --reset`). Running session 1 a second time in replay prints `your code sent back an error: ToolError: File /memories/customers/C-200.md already exists`, because the recorded reply creates the file again. Nothing is broken. The memory persisted. On a live run, Claude picks the file name and can read or edit the file it finds.
* **Reveal line:** have someone open the memory file in their editor on the projector. "That's the memory. Your code chose where it lives and handed it back. At rest it's your storage. When Claude reads it, the text goes to the API like any other prompt content. You can delete it."
* **If someone asks** why Sam's open order PK-1004 is regular width when he wears wide: that's deliberate in the shop's data. But neither session names that order and no tool lists a customer's orders, so don't promise the assistant will notice. `check.py` prints a Bonus line if it does.
* **Expected questions:** "How did Claude know to look in memory?" (The API adds memory instructions when the tool is present; the contents still come only from your code.) "Is this the same as ChatGPT-style memory?" (Park it; this is the API mechanism, which products build on.) "Can it store secrets?" (Don't. The memory tool docs say Claude usually refuses to write sensitive information to memory files, and to add validation for stronger guarantees.)
* **Bridge, into the break:** "Everything so far was one Python process talking to one API. After the break, the tools move out into their own process."

### 04 Serve tools over MCP

* **Files:** step 1 runs `peek_server.py`. TODO 1 is in `my_server.py`; TODO 2 `to_claude_tool()` and TODO 3 `call_over_mcp()` are in `starter.py`. Checkpoints 1 to 3 run with no key. Lab 05 starts the finished `shop_server.py`, so nobody can break the next lab.
* **Poll:** the sheet's Predict question. Don't open with "Is MCP something the model does?" The poll asks that for you.
* **Where people get stuck:** tutorials written for MCP SDK 1.x (`FastMCP`, `inputSchema`, `McpError`), relative paths to the server, `print()` in the server breaking the stdio stream, and the `ExceptionGroup` traceback (the real error is the last block).
* **Reveal line:** "Look at the requests you sent to Claude. No mention of MCP, just two tools, same as lab 02. MCP is how your client reached the server. Swap the client and the server stays the same. That's why it matters to a customer with ten tools and three hosts."
* **Expected questions:** "Can Anthropic's API call my MCP server?" (Yes, with the MCP connector, if the server is reachable over HTTP; beta; tool calls only.) "Is MCP secure?" (As secure as the server you run; it is your code.) "Why not just use tools?" (You can; MCP pays off with many tools and hosts.)
* **Bridge:** "You wrote the loop twice now. Next: who else could write it for you?"

### 05 Build an agent with the Agent SDK

* **Files:** `labs/05-agent-sdk/starter.py`. TODO 1 and TODO 2 are two settings in `build_options()`; TODO 3 is `tool_uses()`. The reveal needs only TODOs 1 and 2.
* **Poll:** the sheet's Predict question.
* **Where people get stuck:** tool names in `allowed_tools` (they must be `mcp__shop__lookup_order` and `mcp__shop__check_stock`, matching the server name). The first run is slow while Claude Code starts and connects to the MCP server. Endpoint security can hold up the bundled binary. And a proxy that worked for labs 01 to 04 may not reach Claude Code, which reads `HTTPS_PROXY` and takes extra certificates from `NODE_EXTRA_CA_CERTS`.
* **Reveal line:** "Same tool_use, same tool_result, same loop, and the same token meter you saw in lab 01. The SDK wrote it for you, with permissions and retries. If the customer wants Anthropic to host the loop too, that's Managed Agents, a separate API."
* **Expected questions:** "Is this Claude Code?" (Yes, its loop as a library.) "Does it need my Claude Code login?" (It can use one; set the API key so billing goes where you expect.) "When would I write the loop myself?" (When you want to own every step, or need no subprocess.)
* Lab 05 also runs in replay. Tell the room it's a recording of Claude Code's output. Replay starts neither Claude Code nor the MCP server, so the half of checkpoint 3 that needs them is skipped. Checkpoint 1 needs no key and no recording.
* **From the recorded run:** the usage line reads `input_tokens=6, output_tokens=278, cache_creation_input_tokens=1662, cache_read_input_tokens=2702`. Claude Code caches its prompt, so most of the input sits in the two cache fields. That's the answer when someone asks why the first number is so small. The result also lists 1,194 input and 224 output tokens on `claude-haiku-5-5`, a model the lab never names, so "which models did it call?" has two answers. On a machine that was also signed in to Claude Code, Claude Code printed that the key takes precedence over the login.
* **Bridge:** "So far, Claude got everything through tools. Next: know-how it can open only when it needs it."

### 06 Package know-how as a skill

* **Files:** TODO 1 is the description in `labs/06-skills/little-pika-returns/SKILL.md`; TODO 2 is the request in `ask_with_skill()` in `starter.py`. Checkpoint 1 runs with no key. Lab 06 doesn't run on Amazon Bedrock, which has neither Skills nor code execution, according to its documentation.
* **Poll:** the sheet's Predict question. Don't open with "do they paste fifty procedures into every prompt?" That's the customer question at the end.
* **Labels.** In a room, have everyone set `LAB_LEARNER` to a short name before they upload (the sheet shows how), so you can tell the room's skills apart.
* **Where people get stuck:** writing the description (TODO 1: say what and when, in double quotes), uploading the wrong folder, old blog posts using the skills beta (`display_title`), and a quiet terminal while a server-side step runs. In the recorded run each question came back within about 12 seconds. Tell the room to allow a minute or more.
* **Reveal line:** show the `[container]` lines. "Claude read `SKILL.md` only after it decided the question was about returns, and it ran the script without reading its code. You uploaded the folder once. After that, your request carried only the skill id, and the model saw about 100 tokens of name and description until it opened the rest." Then show the off-topic question, where nothing opened.
* **Expected questions:** "Who can see our skills?" (The whole workspace.) "Is the data kept?" (Container data up to 30 days; not ZDR eligible.) "Why is the data inside the skill?" (A lab shortcut; in production a tool call supplies it.)
* **Clean up:** everyone runs `uv run python labs/06-skills/starter.py --delete` (or `solution.py --delete` on the read-and-run track). The spec's cleanup script, `scripts/cleanup_skills.py`, isn't built yet, so delete what's left with the room's key. List the skills with `client.skills.list(source="custom")` and delete each one whose `display_name` starts with `little-pika-returns`, with `client.skills.delete(skill_id)`.

## Say this at the end

"Six questions, one answer each, fast: Who holds the conversation? Where does a tool run? Where does memory come from? What does the model see of MCP? What is an agent calling? How much of a skill does Claude see? (Take answers from the room.) Here is the whole assistant end to end." Run `uv run python demo/demo.py`. Before each step it prints a line for you to say and waits for Enter. If a step fails, it says why and moves on. Add `--replay` if you have no key or network. "The quickrefs are in each lab folder. To rerun a lab for a customer, run `solution.py` with a question of their own."

## Staffing and room size

| Room | Staffing | Mode |
| --- | --- | --- |
| Up to 12 | You alone | Hands for the polls; walk the room |
| About 30 | You and two helpers | Hands or a poll; colored notes; helpers take the red notes |
| About 100 | One helper per 12 to 15 people | A poll tool for predictions; chat for "done"; rows start Part 2 labs a few minutes apart to spread load |
| Remote | You and a helper per breakout room | Poll tool; breakout rooms of four to six for "Say it to a customer"; "done" in chat |

Pair one developer with one seller, seller at the keyboard.

## When things go wrong in the room

| Situation | Move |
| --- | --- |
| Someone's correct-looking code fails | First question, every time: "Did you save the file?" |
| Wi-Fi drops | Everyone adds `--replay` to their commands, or sets it for the shell: bash `export LAB_REPLAY=1` (undo with `unset LAB_REPLAY`), PowerShell `$env:LAB_REPLAY=1` (undo with `Remove-Item Env:LAB_REPLAY`). Have people undo it when the network is back, or they stay in replay. Steps that replay doesn't cover wait for the network |
| Rate limits (429), or the room's limit is exhausted | Rows take turns: half the rows run live for this lab while the others use `--replay`, and they swap for the next |
| One person's machine won't install | Pair them with a neighbor, or send them to the Codespace. Don't debug it in front of the room |
| A checkpoint fails for someone with correct-looking code | Run `check.py --solution` on their machine. If the solution passes, compare the two files: `git diff --no-index labs/NN-name/solution.py labs/NN-name/starter.py`. If it fails too, it's the environment (key, path, versions), so run the doctor |
| A failure that is only about the model's wording | Rerun once, then move on. Prose checks are notes, not failures. If one keeps failing, tell the maintainer |
| Endpoint security blocks the Agent SDK binary | That learner pairs with a neighbor for lab 05, or uses the Codespace. `--replay` works too, because it never starts the binary |
| Live output differs from the sheet's sample | That's normal. The samples come from one recorded run, and the checks test facts from your code's tool results and requests, not wording |

## After the session

* Revoke the room's keys in the Console.
* Delete the room's leftover skills (lab 06, "Clean up").
* Note where people got stuck and how long each lab took, then update this file and the "If it fails" tables.
* If the nightly run has an open issue, read it before the next session.
