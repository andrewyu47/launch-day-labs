# Facilitator guide

How to run the launch-day labs with a room. No room has run them yet, so every time and cost here is an estimate built from the one live run on 2026-11-27 (see the README's [Verification status](README.md#verification-status)). Pilot with three people from the target audience, then replace the numbers with yours.

## Before the day

* Plan on a key for every learner. Live runs show what the model does today, and some steps need a key. Anyone without a key or network can add `--replay` to a command. The README explains what replay covers.
* Rate limits apply to the organization and workspace rather than individual keys, so thirty keys in one workspace share one limit. Create a workspace for the room and check its Console limits against learners times tokens per run (listed per lab in LAB_SPEC.md section 5.8). Labs 03 and 06 use the most input tokens. Ask for a limit increase or stagger starts by row, because a new organization on the lowest tier may not carry thirty people through Part 2 at once.
* Make one key per learner in that workspace so you can revoke them one at a time. Hand them out on printed slips or a password-manager share link, never on the projector. Learners paste the key into `.env` in their editor.
* Set the workspace spend limit at learners times $5 ($150 for a room of 30). One learner running all six labs once costs about $0.25 at list prices, and people rerun labs while debugging, so plan on five times that.
* For a large room, put `LAB_MAX_RETRIES=4` in the `.env` you hand out so short 429 bursts get retried.
* Send lab 00 as pre-work two days ahead. Everyone runs `uv sync`, `uv sync --extra agent` (about 370 MB, too big for hotel Wi-Fi that morning), and `uv run python -m labkit.doctor`, then pastes the doctor's last line into event chat or a form. Chase anyone with a `FAIL` line beforehand. The `replay lab 01` line should say `ok`.
* Use the Codespace (`.devcontainer/`, untested) if someone's laptop won't install, and `--replay` if someone has no key or network.
* The Agent SDK has no bundled binary for ARM64 Windows. Have those learners install Claude Code natively before lab 05.
* Run every lab live the week before and record your own times, `num_turns`, and costs so you can quote real numbers instead of estimates. Run lab 03's `check.py --solution` several times to see how often checkpoints 3 and 4 pass, since they depend on which tools Claude chooses.

## Say this at the start of the day

Use it as is or in your own words.

"Today you'll build a support assistant for a made-up outdoor shop, Little Pika Gear Co., one piece at a time. Every lab starts with a prediction. I'll put a question with three options on the screen, and you pick a letter and write it at the top of your starter file. Then you build a small piece and run check.py, and the prediction checkpoint tells you what really happened. If your Python is rusty, run `solution.py` instead of filling in the TODOs, and do the rest with everyone else. If you get stuck, put up your red note and a helper will come over. Watch out for your editor's AI completion suggesting older shapes like `FastMCP`, `content[0].text`, `temperature`, or `inputSchema`. These labs correct those, so follow the sheet. You can use a coding agent for the TODOs after making your prediction, just read what it wrote so you see how it works."

Then add, "If you have no key, or the Wi-Fi drops, add `--replay` to any command. You'll get replies recorded on 2026-11-27, and your requests are still checked."

## Run of show

Room times per lab: 00 setup check 20, 01 25, 02 35, 03 30, 04 35, 05 30, 06 35. Labs 01 to 03 are Part 1; labs 04 to 06 are Part 2, after a 15 minute break.

60 minutes (lab 00 done as pre-work)

| Clock | What |
| --- | --- |
| 0:00 | Opening (shortened to 3 minutes) |
| 0:03 | Lab 01 |
| 0:28 | Lab 02. At 35 minutes this runs about 5 minutes over. To fit, have one pair report back on "Say it to a customer" and fold the close into the last two minutes |
| 1:03 | Close with the two customer questions as a quick recap. Point to `uv run python demo/demo.py` for the rest, run live with a key or with `--replay` and no key |

2 hours (lab 00 as pre-work, with a 10 minute check at the start)

| Clock | What |
| --- | --- |
| 0:00 | Opening (5 minutes), then a setup check where everyone runs the doctor; anyone with a `FAIL` line pairs with a neighbor or moves to the Codespace |
| 0:15 | Lab 01 |
| 0:40 | Lab 02 |
| 1:15 | Lab 03 |
| 1:45 | Demo Part 2 on the projector with `uv run python demo/demo.py --steps 4 5 6` |
| 1:55 | Close |

Half day (all six, about 4 hours)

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

1. At minute 0, show the prediction and its options. Count hands, or run a poll in a large or remote room. Write the tally on the board without giving away the answer.
2. Start building at minute 2. Say, "Set PREDICTION, then start at step 1. Red note up if you're stuck, green note when the prediction check has run." In chat, say "type done when the prediction check has run".
3. Say "Open hint 2" out loud at the minute in the table for anyone still on that TODO, never later.
4. Stop at the minute in the table and say, "Wherever you are, run the prediction check now." Anyone not ready runs it with `--solution`.
5. Reveal the answer a minute later. Read the tally, spend one minute asking someone who guessed wrong why it felt right, then share the reveal line below.
6. Finish the remaining steps, then run "Now break it" (2 minutes, everyone makes the edit and predicts before running) and "Say it to a customer" (2 minutes in pairs, one partner answers aloud and both check the quickref).
7. Give the one-sentence bridge below, then say the catch-up line.

| Lab | Room time | "Open hint 2" at | For | Prediction check at | Command |
| --- | --- | --- | --- | --- | --- |
| 01 | 25 | minute 7 | TODO 1, `ask()` | minute 10 | `check.py --only 1` |
| 02 | 35 | minute 9 | TODO 2a, `first_call()` | minute 12 | `check.py --only 2` |
| 03 | 30 | minute 9 | TODO 2, `run_tool()` | minute 16, after both sessions ran | `check.py --only 3` |
| 04 | 35 | minute 13 | TODO 3, `call_over_mcp()` | minute 18 | `check.py --only 4` |
| 05 | 30 | minute 8 | TODOs 1 and 2, `build_options()` | minute 13 | `check.py --only 2` |
| 06 | 35 | minute 11 | TODO 2, `ask_with_skill()` | minute 16 | `check.py --only 2` |

Each command is `uv run python labs/NN-name/check.py ...` from the repository root.

At every transition, say, "Every lab starts from a working file. If you didn't finish, run `check.py --solution` to see the reference pass, and start the next one."

Save "Go further" for people who finish early, and never make the room wait for it. It always needs a key.

## Lab by lab

### 01 Your first Messages API call

* Open `labs/01-first-call/starter.py` for TODO 1 in `ask()` and TODO 2 in `remembering()`.
* Poll on the sheet's Predict question.
* People usually get stuck on the key (wrong shell, empty `.env`, or an old key exported in a shell profile overriding `.env`, which the doctor flags) or on `response.content[0].text` copied from an older tutorial. That index fails intermittently because Claude decides per request whether to think. Explain this at the `content blocks:` line in step 3.
* For the reveal, say, "Nothing was kept between calls. Your code holds the conversation and pays to resend it every turn at full input price unless you cache the prefix, which makes history management an engineering decision." If experts ask, message threads (in beta) keep a conversation server-side for minutes, though the docs still say to keep your own copy.
* "Now break it" needs a key. Replay returns the recorded reply whatever the list says.
* Expect questions like "Is that true for the Claude app too?" (the app is a product built on the API and stores history for you), "Doesn't this get expensive?" (yes, linearly, though prompt caching makes the resent prefix cheap), and "What about threads?" (beta, minutes long, keep your own copy). Park any retention questions and point to the data retention page in the quickref.
* Bridge with, "Claude has only ever seen what you sent, so what happens when it needs something you didn't send?"

### 02 Give Claude a tool

* Open `labs/02-first-tool/starter.py` for TODO 1 `run_tool()`, TODO 2a `first_call()`, TODO 2b `next_messages()`, and TODO 2c `answer()`. Checkpoints 1 and 3 need no key.
* Poll on the sheet's Predict question. After the reveal, ask the room, "How many calls will the whole answer take?" Checkpoint 4 prints the count.
* People get stuck on TODO 2b by sending tool results in separate messages or appending the assistant turn as text, both of which checkpoint 3 catches offline. Some also force a tool with `tool_choice`; this model rejects it and checkpoint 5 catches that.
* Point to the first call returning with `CALLS` still empty and say, "Claude only asked, and your code hadn't run anything yet. You decide what it may ask for, and the model only sees what your code returns." Security teams care about this.
* Expect "Can it call tools in parallel?" (yes, put all results back in one message), "What if my tool fails?" (send an error result so Claude can retry or explain), and "Can I force a tool call?" (not on this model; name the tool in the prompt).
* Bridge with, "Your code decides what Claude sees, so what if your code also keeps what Claude should remember?"

### 03 Give your assistant memory

* Open `labs/03-memory/starter.py` for TODO 1 `memory_for()` and TODO 2 `run_tool()`, both checked offline before the reveal. Memory files land in `labs/03-memory/memories/C-200/memories/`.
* Poll on the sheet's Predict question.
* Common snags include sharing one memory folder across all customers, leaving the memory tool out of session 2, and leftover memory from an earlier run (clear it with `starter.py --reset`). Rerunning session 1 in replay prints `your code sent back an error: ToolError: File /memories/customers/C-200.md already exists` because the recorded reply tries to create the file again, which just means the memory persisted. On a live run, Claude picks the file name and reads or edits existing files.
* Have someone open the memory file on the projector and say, "There's the memory. Your code chose where to store it, handed it back, and can delete it anytime. It sits in your storage at rest, and when Claude reads it, the text goes to the API like any other prompt content."
* If someone asks why Sam's open order PK-1004 is regular width when he wears wide, that's deliberate in the shop's data. Neither session names that order and no tool lists a customer's orders, so don't promise the assistant will catch it. `check.py` prints a Bonus line if it does.
* Expect "How did Claude know to look in memory?" (the API adds memory instructions when the tool is present, while the contents still come from your code), "Is this the same as ChatGPT-style memory?" (park it; this is the API mechanism that products build on), and "Can it store secrets?" (don't; the memory tool docs say Claude usually refuses to write sensitive information to memory files and recommend adding validation for stronger guarantees).
* Heading into the break, say, "Everything so far was one Python process talking to one API. After the break, the tools move into their own process."

### 04 Serve tools over MCP

* Step 1 runs `peek_server.py`, TODO 1 is in `my_server.py`, and TODO 2 `to_claude_tool()` plus TODO 3 `call_over_mcp()` are in `starter.py`. Checkpoints 1 to 3 need no key. Lab 05 uses the finished `shop_server.py`, so nobody can break the next lab.
* Poll on the sheet's Predict question. Don't open with "Is MCP something the model does?" since the poll asks that.
* Watch for MCP SDK 1.x habits from older tutorials (`FastMCP`, `inputSchema`, `McpError`), relative server paths, `print()` calls in the server breaking the stdio stream, and `ExceptionGroup` tracebacks where the real error sits in the last block.
* Reveal with, "Look at the requests you sent to Claude. Nothing mentions MCP; it's the same two tools from lab 02. MCP is how your client reached the server, so a customer with ten tools and three hosts can swap clients without changing the server."
* Expect "Can Anthropic's API call my MCP server?" (yes, via the beta MCP connector for tool calls if the server is reachable over HTTP), "Is MCP secure?" (as secure as the server you run, since it's your code), and "Why not just use tools?" (you can; MCP pays off across many tools and hosts).
* Bridge with, "You wrote the loop twice now, so who else could write it for you?"

### 05 Build an agent with the Agent SDK

* Open `labs/05-agent-sdk/starter.py`, where TODOs 1 and 2 are settings in `build_options()` and TODO 3 is `tool_uses()`. The reveal needs only TODOs 1 and 2.
* Poll on the sheet's Predict question.
* People trip over tool names in `allowed_tools`, which must be `mcp__shop__lookup_order` and `mcp__shop__check_stock` to match the server name. The first run is slow while Claude Code starts and connects to the MCP server, and endpoint security can stall the bundled binary. A proxy that worked in labs 01 to 04 may also miss Claude Code, which reads `HTTPS_PROXY` and takes extra certificates from `NODE_EXTRA_CA_CERTS`.
* Reveal with, "It's the tool_use, tool_result, loop, and token meter from lab 01, except the SDK wrote the loop with permissions and retries. If a customer wants Anthropic to host the loop too, that's Managed Agents, a separate API."
* Expect "Is this Claude Code?" (yes, its loop as a library), "Does it need my Claude Code login?" (it can use one, so set the API key to route billing properly), and "When would I write the loop myself?" (when you want to own every step or avoid a subprocess).
* Lab 05 also runs in replay. Tell the room it's a recording of Claude Code's output. Replay starts neither Claude Code nor the MCP server, so the half of checkpoint 3 that needs them is skipped. Checkpoint 1 needs no key and no recording.
* In the recorded run, the usage line reads `input_tokens=6, output_tokens=278, cache_creation_input_tokens=1662, cache_read_input_tokens=2702`. Claude Code caches its prompt, putting most of the input in the two cache fields, which explains why `input_tokens` looks so small. The result also lists 1,194 input and 224 output tokens on `claude-haiku-5-5`, a model the lab never names, giving "which models did it call?" two answers. On a machine signed in to Claude Code, it printed that the key takes precedence over the login.
* Bridge with, "So far Claude got everything through tools, so next is know-how it opens only when needed."

### 06 Package know-how as a skill

* TODO 1 is the description in `labs/06-skills/little-pika-returns/SKILL.md`, and TODO 2 is the request in `ask_with_skill()` in `starter.py`. Checkpoint 1 runs with no key. Lab 06 doesn't work on Amazon Bedrock, whose documentation lists neither Skills nor code execution.
* Poll on the sheet's Predict question. Save "do they paste fifty procedures into every prompt?" for the customer question at the end.
* Have everyone set `LAB_LEARNER` to a short name before uploading (the sheet shows how) so you can tell the room's skills apart.
* Watch for unquoted or vague TODO 1 descriptions (say what and when, in double quotes), uploading the wrong folder, `display_title` from old skills-beta posts, and a quiet terminal while server-side steps run. Replies took about 12 seconds in the recorded run; tell the room to allow a minute or more.
* Show the `[container]` lines and say, "Claude read `SKILL.md` only after deciding the question was about returns, and ran the script without reading its code. You uploaded the folder once; after that, your request sent only the skill id, and the model saw about 100 tokens of name and description until it opened the rest." Then point out the off-topic question, where nothing opened.
* Expect "Who can see our skills?" (the whole workspace), "Is the data kept?" (container data stays up to 30 days and isn't ZDR eligible), and "Why is the data inside the skill?" (a lab shortcut; in production a tool call supplies it).
* For cleanup, everyone runs `uv run python labs/06-skills/starter.py --delete` (or `solution.py --delete` on the read-and-run track). Since `scripts/cleanup_skills.py` from the spec isn't built yet, clear leftovers with the room's key by listing skills via `client.skills.list(source="custom")` and passing any `skill_id` whose `display_name` starts with `little-pika-returns` to `client.skills.delete(skill_id)`.

## Say this at the end

"Six quick questions, one answer each. Who holds the conversation? Where does a tool run? Where does memory come from? What does the model see of MCP? What is an agent calling? How much of a skill does Claude see? (Take answers from the room.) Now here's the whole assistant end to end." Run `uv run python demo/demo.py` (add `--replay` with no key or network). Before each step it prints a line to say and waits for Enter; if a step fails, it says why and moves on. Close with, "The quickrefs are in each lab folder. To rerun a lab for a customer, run `solution.py` with their own question."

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
| Someone's correct-looking code fails | Always ask "Did you save the file?" first |
| Wi-Fi drops | Everyone adds `--replay` to commands, or sets `export LAB_REPLAY=1` in bash (`unset LAB_REPLAY` to undo) or `$env:LAB_REPLAY=1` in PowerShell (`Remove-Item Env:LAB_REPLAY` to undo). Have them unset it once Wi-Fi returns so they don't stay in replay. Steps outside replay wait for the network |
| Rate limits (429), or the room's limit is exhausted | Alternate by row so half the room runs live while the other half uses `--replay`, then swap on the next lab |
| One person's machine won't install | Pair them with a neighbor, or send them to the Codespace. Don't debug it in front of the room |
| A checkpoint fails for someone with correct-looking code | Run `check.py --solution` on their machine. If it passes, run `git diff --no-index labs/NN-name/solution.py labs/NN-name/starter.py`. If the solution fails too, check the environment (key, path, versions) with the doctor |
| A failure that is only about the model's wording | Rerun once and move on; prose checks are notes rather than failures. Tell the maintainer if it repeats |
| Endpoint security blocks the Agent SDK binary | That learner pairs with a neighbor for lab 05, or uses the Codespace. `--replay` works too, because it never starts the binary |
| Live output differs from the sheet's sample | That's normal. Samples come from one recorded run, and checks test tool results and requests rather than wording |

## After the session

* Revoke the room's keys in the Console.
* Delete the room's leftover skills (lab 06, "Clean up").
* Note where people got stuck and how long each lab took, then update this file and the "If it fails" tables.
* If the nightly run has an open issue, read it before the next session.
