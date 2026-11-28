# Lab 06: Package know-how as a skill

## Predict

**Before Claude decides your skill is relevant to a question, how much of the skill folder is in front of the model?**

* **(a)** all of it
* **(b)** `SKILL.md` only
* **(c)** the name and description

Set `PREDICTION` at the top of `starter.py` to your letter and save. `check.py` will not run until you do.

## The question this lab settles

How much of a skill does Claude see, and when?

## Time

30 minutes solo, 35 in a room. Both are estimates until a pilot measures them.

## You will need

* A machine that passes lab 00: `uv run python -m labkit.doctor`.
* A Claude API key in `.env`, in an organization where Skills and code execution are allowed.
* About $0.08 at list prices for one pass, plus container time inside the free monthly hours. Uploading a skill is free. The dollar figure is an estimate, computed from the 16,336 input tokens and 650 output tokens that the lab's two questions used in the live run of 2026-11-27.
* **Read-and-run track.** If your Python is rusty, make the prediction, run `uv run python labs/06-skills/solution.py`, then do "Now break it" and "Say it to a customer". Skip the TODOs. This is a full way to do the lab.
* **Replay.** `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.
* **No key?** Add `--replay`. It answers from the three recordings in this lab's `fixtures/` folder, made on 2026-11-27: the upload and the lab's two questions. Replay uploads nothing, so it leaves nothing to delete.
* This lab does not run on Amazon Bedrock. Skills and code execution are not available there, so with `LAB_PROVIDER=bedrock` the lab stops with a message before it uploads anything. The Bedrock facts on this page come from the documentation; nothing here has been run against a live AWS account.

Little Pika Gear Co. is a fictional shop. The shop and all of its data are invented for these labs.

## From the last lab

From lab 05: the idea that the platform runs work for you; here it runs in a container on Anthropic's side.

## Steps

Run every command from the repository root. Each one also works with `--replay` added.

### 1. Read the skill

Set `PREDICTION` in `labs/06-skills/starter.py` and save. Then open the folder `labs/06-skills/little-pika-returns/`:

```
little-pika-returns/
  SKILL.md                  frontmatter, then the procedure
  POLICY.md                 the full return policy, referenced from SKILL.md
  scripts/check_return.py   decides whether one item can be returned
  data/orders.json          a copy of labkit/data/orders.json
  data/products.json        a copy of labkit/data/products.json
```

Read `SKILL.md`, then notice how short it is next to `POLICY.md`.

The `data/` folder is a lab shortcut. The container has no network, so the skill carries a snapshot of the shop's data, and the lab copies it fresh before each upload. In production the order data comes from a tool call and is handed to the script.

### 2. TODO 1: the description, in `little-pika-returns/SKILL.md`

Write the `description:` line: what the skill does and when Claude should use it. Save `SKILL.md`, then run:

```
uv run python labs/06-skills/check.py --only 1
```

Checkpoint 1 makes no API call, so it needs no key.

<details>
<summary>Hint 1</summary>

The description is one line of YAML between the two `---` lines: 1 to 1,024 characters, with no `<` or `>`. Write one sentence on what the skill does, then one that starts with "Use when". Wrap the value in double quotes, because a colon followed by a space would start a new YAML key.

</details>

<details>
<summary>Hint 2</summary>

```yaml
---
name: little-pika-returns
description: "Decide whether a Little Pika Gear Co. order item can be returned, and draft the reply to the customer. Use when a customer asks to return, refund, or exchange something they bought."
---
```

</details>

<details>
<summary>Expected output</summary>

```
Lab 06: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [06.1] The folder is a valid skill
Lab 06: 1 of 1 checkpoints passed.
```

</details>

### 3. TODO 2: the request, in `ask_with_skill()` in `starter.py`

Make the Messages request that attaches the skill and offers the code execution tool. The loop around it is written for you: it resends when Claude pauses a long server-side turn (`pause_turn`), and it collects what Claude ran in the container. Save, then run:

```
uv run python labs/06-skills/starter.py
```

It uploads the folder and asks Rosa's return question with the skill attached. Then it asks an off-topic question with the same skill attached. Each command Claude ran in the container prints as a `[container]` line. Server-side steps take time, so a quiet terminal is normal. The recordings of 2026-11-27 carry timestamps: in that run the reply to the return question was saved about 12 seconds after the skill was created, and the reply to the off-topic question about 3 seconds after that. Allow a minute or more on a run of your own. That allowance is an estimate, not a measurement.

In a room, add a label to your upload so the facilitator can tell the room's skills apart: bash `export LAB_LEARNER=yourname`, PowerShell `$env:LAB_LEARNER="yourname"`.

<details>
<summary>Hint 1</summary>

`client.messages.create(model=..., max_tokens=..., container=..., tools=[...], messages=...)`. Pass the `container` dict the function already built from the skill's id, and put `CODE_EXECUTION` in `tools`. Name the result `response`, because the provided lines below it read that name.

</details>

<details>
<summary>Hint 2</summary>

Replace the `raise NotImplementedError(...)` line, inside the `for` loop, with:

```python
        response = client.messages.create(
            model=model(),
            max_tokens=MAX_TOKENS,
            container=container,
            tools=[CODE_EXECUTION],
            messages=messages,
        )
```

</details>

<details>
<summary>Expected output</summary>

This is what `--replay` prints from the run recorded on 2026-11-27, with the ids shortened. The two `Server-side steps` lines come from your code, not from the recording, and their wording is newer than that run. On a live run your ids and Claude's wording will differ, and so can the commands it chooses.

```
[skills] uploaded little-pika-returns as skill_01... (version skver_01...)
Server-side steps take time. In the run recorded on 2026-11-27 each question came back within about 12 seconds. Allow a minute or more (an estimate).
[container] view /skills/little-pika-returns/SKILL.md
[container] cd /skills/little-pika-returns && python3 scripts/check_return.py PK-1001; cat POLICY.md
Hi Rosa, you can return the Fernbrook 2-person tent. You can't return the Ember mini canister stove, because our records show it has been used, and our policy only accepts unused items. We'll email you a prepaid return label for the tent within one business day.
--- off-topic question ---
Server-side steps take time. In the run recorded on 2026-11-27 each question came back within about 12 seconds. Allow a minute or more (an estimate).
[container] (no commands)
I can't confirm that. I don't have Little Pika Gear Co.'s product catalog or what's in stock, so I can't tell you whether gift cards are sold or what forms they come in (digital or physical). Please check the store's website or contact their customer service to find out.

If you have questions about returning, refunding or exchanging something you've bought, I can help with that.
```

In that run Claude opened `SKILL.md` with `view`, the container's file viewer. Then one command ran the script for the whole order and printed `POLICY.md`.

With a key, your first run saves the skill's id in `labs/06-skills/.skill_id`. Later runs upload a new version of the same skill instead of a new skill.

</details>

### 4. Check your work

```
uv run python labs/06-skills/check.py
```

### 5. Clean up

Delete the skill you uploaded. Deleting a skill deletes every version of it.

```
uv run python labs/06-skills/starter.py --delete
```

## Checkpoints

Run them all with `uv run python labs/06-skills/check.py`, or one with `--only N`.

**1. The folder is a valid skill.** No API call. It checks the folder against the upload rules, then runs `check_return.py` with your own Python against the shop's rules on six order items.

```
uv run python labs/06-skills/check.py --only 1
```

<details>
<summary>Expected output</summary>

```
CHECKPOINT PASSED  [06.1] The folder is a valid skill
```

A description that never says when to use the skill still passes, with a note: `(wording differs: the description does not say when to use the skill; try a sentence that starts with 'Use when')`.

</details>

**2. Prediction check.** It uploads the skill and asks Rosa's question.

```
uv run python labs/06-skills/check.py --only 2
```

<details>
<summary>Expected output</summary>

```
[skills] uploaded little-pika-returns as skill_01... (version skver_01...)
    You predicted <your letter>. What happened: c.
    Evidence: your Messages requests carried the skill id, and your code never sent the SKILL.md text; Claude opened SKILL.md with: view /skills/little-pika-returns/SKILL.md
CHECKPOINT PASSED  [06.2] Prediction check
```

The command after "opened SKILL.md with" is whatever Claude ran, so yours may differ. In the run recorded on 2026-11-27 it was `view`; on another run it can be `cat`. The check looks for the line `Pika return procedure v1`, which appears only in the body of `SKILL.md`, in every Messages request your code built. The upload request does hold it, because it carries the whole folder, but it goes to `/v1/skills`, not `/v1/messages`, so the check leaves it out. After a `pause_turn`, the resent assistant turn can hold it too, since that turn is Claude's own output, including what `cat SKILL.md` printed; the check leaves assistant turns out as well.

</details>

**3. The script decided, not the prompt.** Every line the container printed is read as JSON where it parses. One line must say the tent on PK-1001 can be returned, and one must say the stove cannot.

**4. The answer matches the shop's rules.** The last response ends with `end_turn`. A note, never a failure, if the answer leaves out either item or never says the stove was `used`.

**5. Closed when not needed.** It asks `Do you sell gift cards?` with the same skill attached. A note, never a failure, if Claude opens `SKILL.md` for it.

**6. Request hygiene.** Every Messages request uses `model()` and no sampling parameter. A request that continues a paused turn sends the assistant turn back unchanged, with the container id.

```
uv run python labs/06-skills/check.py
```

<details>
<summary>Expected output</summary>

```
Lab 06: checking starter.py in live mode (model claude-opus-5-5)
CHECKPOINT PASSED  [06.1] The folder is a valid skill
[skills] uploaded little-pika-returns as skill_01... (version skver_01...)
    You predicted <your letter>. What happened: c.
    Evidence: your Messages requests carried the skill id, and your code never sent the SKILL.md text; Claude opened SKILL.md with: view /skills/little-pika-returns/SKILL.md
CHECKPOINT PASSED  [06.2] Prediction check
CHECKPOINT PASSED  [06.3] The script decided, not the prompt
CHECKPOINT PASSED  [06.4] The answer matches the shop's rules
CHECKPOINT PASSED  [06.5] Closed when not needed
CHECKPOINT PASSED  [06.6] Request hygiene
Lab 06: 6 of 6 checkpoints passed.
```

With a key, `check.py` uploads a new version of the skill saved in `.skill_id`, as `starter.py` does, so step 5 still deletes everything you uploaded.

</details>

## Now break it

Two minutes. Ask the off-topic question on its own:

```
uv run python labs/06-skills/starter.py --question "Do you sell gift cards?"
```

Before you run it, write one line: will Claude open `SKILL.md` for this question? Then run it and read the `[container]` lines.

<details>
<summary>What to look for</summary>

`[container] (no commands)`, or at least no command that touches `SKILL.md`. The run recorded on 2026-11-27 printed `[container] (no commands)`. The skill was attached to this request too, and Claude still had the name and description in front of it. It left the rest closed because the question was not about returns.

</details>

## Say it to a customer

Two minutes, in pairs. The customer asks: "We have fifty procedures. Do we pay for fifty prompts on every request?" One partner answers aloud. Then compare the answer with the first question in [`quickref.md`](quickref.md).

## If it fails

| Symptom | Cause | Fix |
| --- | --- | --- |
| `NOT YET [06.1] The folder is a valid skill` with `TODO 1: write the description in little-pika-returns/SKILL.md` | TODO 1: the description is empty | Write what the skill does and when to use it, then save `SKILL.md` |
| `CHECKPOINT FAILED [06.1]` with `holds a colon followed by a space, which YAML reads as a new key` | The description is not in quotes and holds `: ` | Put the whole value in double quotes |
| 400 on upload about `name` *(expected, not yet observed)* | Uppercase, spaces, or the words `claude` or `anthropic` in `name` | Follow the frontmatter rules; checkpoint 1 checks them before any upload |
| 400 on upload: no `SKILL.md` *(expected, not yet observed)* | Uploaded the parent folder. Checkpoint 1 then says `skill_files() holds no SKILL.md at the top of the skill folder` | `files_from_dir(SKILL_DIR)`, where `SKILL_DIR` holds `SKILL.md` |
| Claude answers without opening the skill *(expected, not yet observed)* | Missing code execution tool, or a description that does not say when to use it | Add `tools=[CODE_EXECUTION]`; say "Use when..." in the description |
| `AttributeError: 'Skill' object has no attribute 'display_title'` (or `'latest_version'`) | Code from the skills beta (`skills-2025-10-02`) | Use `display_name` and `latest_version_id`, on `client.skills` |
| A new skill appears every run *(expected, not yet observed)* | Calling `skills.create` each time | The provided `upload_skill` reuses `.skill_id` |
| The script fails in the container with a network or import error *(expected, not yet observed)* | The container has no network and no package installs | Bundle the data; use the standard library only |
| Files from earlier in the turn are gone after a `pause_turn` *(expected, not yet observed)* | The continuation was sent without the container id | The provided loop sends `container={"id": ..., "skills": ...}`; checkpoint 6 checks it |
| A quiet terminal for a minute *(expected, not yet observed)* | Server-side steps take time | Normal; the starter says so before each question |
| `Lab 06 cannot run with LAB_PROVIDER=bedrock` | Skills and code execution are not available on Amazon Bedrock | Run it on the Claude API: remove `LAB_PROVIDER` from `.env` and from your shell (bash `unset LAB_PROVIDER`, PowerShell `Remove-Item Env:LAB_PROVIDER`) |
| Upload or request refused in a locked-down organization *(expected, not yet observed)* | Code execution turned off, or a zero data retention arrangement (Skills and code execution are not ZDR eligible) | Ask the admin |
| `There is no recording for this step yet (lab06-upload.json)` after checkpoint 1 | This lab's recordings are missing from your copy of the repository | Restore `labs/06-skills/fixtures/` from the repository (a fresh clone has it), or run without `--replay`, with a key |

The Bedrock row was written from the documentation and has not been run against a live AWS account.

### Setup, keys, and network

These rows are shared by every lab ([LAB_SPEC.md, section 2.6](../../LAB_SPEC.md#26-shared-failure-rows-every-sheet-reproduces-these)).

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

You can write the one line of a skill that is always in front of the model, its description, and you can show where the rest of it runs. A skill is not a long prompt on the API: after one upload, a request carries only the skill's id, and Claude sees about 100 tokens of name and description until a question needs the rest, which it opens in the code execution container. So you can explain why twenty attached skills cost about 2,000 tokens of metadata instead of twenty long prompts.

## Precisely speaking

> At most 20 skills attach to one request. Custom skills are visible to the whole workspace, not to one user or one conversation. Container data is retained up to 30 days, and neither Skills nor code execution is eligible for zero data retention. In Claude Code and the Agent SDK a skill is a folder on disk instead of an upload, and API uploads do not sync there. The figure of about 100 tokens per skill is the documentation's; this lab has not measured it. In the run recorded on 2026-11-27, the off-topic request, with the skill attached and nothing opened, reported 3,610 input tokens in all, and the return question reported 12,726. Those totals also cover the code execution tool and, for the return question, what Claude opened and ran, so they do not show the skill's share.

## Go further

Add `EXCHANGES.md` to the skill folder with an exchange procedure, and one line in `SKILL.md` that points to it. Ask one return question and one exchange question with `starter.py --question "..."`, and check in the `[container]` lines that Claude opened `EXCHANGES.md` only for the exchange. This task needs a key.
