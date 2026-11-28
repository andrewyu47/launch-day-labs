# Lab 00: Check your setup

Pre-work: do this the day before. It is not one of the six labs. There is no prediction and nothing to build: you run one check, and it tells you whether the labs will run on this machine.

## The question this lab settles

Will the labs run on this machine?

## Time

10 minutes solo, 20 in a room. Both are estimates until a pilot measures them. The first `uv sync` downloads Python and the packages, which is why this is pre-work.

## You will need

* A terminal: bash, zsh, Git Bash, or PowerShell.
* A network that lets uv download Python and the packages. The Agent SDK for Part 2 adds about 370 MB, so do not leave it for hotel Wi-Fi on the day.
* An API key from the Claude Console, if you have one.
* No key? Add `--replay` to a command. It answers from the recordings in each lab's `fixtures/` folder, with no key and no network. The replies were recorded on 2026-11-27, in the labs' first live run.
* What replay covers: `LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.

## Steps

The commands are the same in bash, zsh, and PowerShell, except where a step shows both.

**1. Install uv** from https://docs.astral.sh/uv/. Then open a new terminal, so the shell finds `uv`.

**2. Clone the repository and install.** The clone command is in the main README. From the repository's folder, run:

```
uv sync
```

For Part 2 (labs 04 to 06), also run `uv sync --extra agent` (about 370 MB).

**3. Make your `.env` file.** Copy the example: bash `cp .env.example .env`, PowerShell `Copy-Item .env.example .env`. Open `.env` in your editor, put your key after `ANTHROPIC_API_KEY=`, and save it as UTF-8. Do not write it with a `>` redirect: in PowerShell that saves the file as UTF-16, which labkit refuses. No key yet? Skip this step.

**4. Run the doctor.**

```
uv run python -m labkit.doctor
```

With a key, also run `uv run python -m labkit.doctor --live`. That adds one call to `client.models.retrieve`, which the docs list as a Models API call; it produces no tokens.

Each line says `ok`, `warn`, or `FAIL`, with advice. A `warn` is advice, not a failure. The doctor never prints more of your key than its first seven characters.

<details>
<summary>Expected output (the shape; your versions and counts will differ)</summary>

```
labkit doctor, <your operating system>, repo <the folder you cloned>
ok    uv: 0.9.29
ok    python: 3.12.12 in the repo's .venv
ok    import anthropic: 2.14.0
...
ok    replay lab 01: the solution passes from the recording
ok    mcp stdio: started a local MCP server and called a tool
...

labkit doctor <today's date>: <n> ok, <n> warn, <n> failed | python 3.12.12 | anthropic 2.14.0 | <your operating system> | live call not checked
```

On the machine that made the recordings, a run with `--replay` and no `.env` printed `11 ok, 1 warn, 0 failed` on 2026-11-27. The `warn` was the missing `.env`.

</details>

**5. Send proof of pre-work.** Paste the doctor's last line, the one that starts with `labkit doctor`, where your facilitator asked: the event chat or a form.

## Checkpoint

```
uv run python labs/00-setup/check.py
```

It runs the same checks as the doctor and passes when no line says `FAIL`. Add `--live` here too, with a key.

<details>
<summary>Expected output (the end of it)</summary>

```
labkit doctor <today's date>: <n> ok, <n> warn, 0 failed | python 3.12.12 | anthropic 2.14.0 | <your operating system> | live call not checked

CHECKPOINT PASSED  [00.1] The doctor reports no FAIL line
    Paste the line above that starts with `labkit doctor` where your facilitator asked.
```

The `replay lab 01` line says `ok` when lab 01's finished file passes from its recording. If that recording is missing from your copy, the line is a `warn`, not a `FAIL`, so this checkpoint still passes. The first row under "If it fails" explains it.

</details>

## What the doctor checks

| Line | What it checks |
| --- | --- |
| `uv` | uv is on your PATH, version 0.9 or later |
| `python` | Python 3.11 or later, from the repo's `.venv` |
| `import anthropic`, `httpx2`, `anyio`, `mcp` | The locked packages import |
| `import claude_agent_sdk` | The Agent SDK, which only lab 05 needs (a `warn` when it is missing) |
| `.env` | A `.env` at the repo root that reads as UTF-8, and any stray `.env*` file, such as `.env.txt` |
| `api key`, `api key shape`, `api key source` | The key starts with `sk-ant-` and holds no space, quote mark, line break, or placeholder text, and whether your shell or `.env` supplies it |
| `LAB_REPLAY`, `LAB_RECORD` | Nothing is printed when these are unset or hold a value labkit can read, such as `1`. A value it cannot read is a `FAIL`: labkit would read it as off without saying so, and a run you meant for replay would be live |
| `ANTHROPIC_BASE_URL`, `HTTPS_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` | Which of these are set, and whether `SSL_CERT_FILE` points at a real file |
| `replay lab 01` | Lab 01's finished file passes its checks from lab 01's recording |
| `mcp stdio` | A local MCP server with one tool starts, and a call to it answers |
| `claude code binary` | The Claude Code binary that the Agent SDK bundles, or a `claude` on your PATH |
| `live call` (with `--live` only) | One `models.retrieve` call, with 401, 403, 404, 429, and connection errors reported separately |

## If it fails

| Symptom | Cause | Fix |
| --- | --- | --- |
| `warn  replay lab 01: lab 01's recording, lab01.json, is missing, so replay cannot run; get labs/01-first-call/fixtures/lab01.json back from the repository` (observed offline on macOS, with replay pointed at an empty folder) | The file `labs/01-first-call/fixtures/lab01.json` is not in your copy of the repository | Restore it from the repository (a fresh clone has it). The labs still run live with a key |
| `replay lab 01` fails with any other reason | Lab 01's finished file did not pass from its recording | Run `uv run python labs/01-first-call/check.py --solution --replay` to see the whole output, and show it to your facilitator |
| `import claude_agent_sdk` is a `warn` *(expected, not yet observed)* | The Agent SDK is an optional extra | `uv sync --extra agent` before lab 05 |
| `claude code binary` fails *(expected, not yet observed)* | The Agent SDK has no bundled binary for your platform (for example ARM64 Windows), and no `claude` is on your PATH | Install Claude Code natively before lab 05 |
| `SSL_CERT_FILE` fails because the file does not exist *(expected, not yet observed)* | The variable points at a bundle that is gone | Unset it: bash `unset SSL_CERT_FILE`, PowerShell `Remove-Item Env:SSL_CERT_FILE` |
| `ANTHROPIC_BASE_URL` is a `warn` *(expected, not yet observed)* | Every live call goes to that address instead of the Claude API | Unset it unless you meant it: bash `unset ANTHROPIC_BASE_URL`, PowerShell `Remove-Item Env:ANTHROPIC_BASE_URL` |
| `mcp stdio` fails *(expected, not yet observed)* | The local MCP server did not start or did not answer | Rerun once, then show the line to your facilitator. Labs 04 and 05 need it |
| `live call` fails *(expected, not yet observed)* | The line names the status: 401 (key), 403 (workspace or organization), 404 (model id), or a connection error | Follow the advice on the line. A 429 is a `warn`: wait, or use `--replay` |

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

## If your laptop will not install

Open the repository in a GitHub Codespace. `.devcontainer/devcontainer.json` installs uv, syncs with the agent extra, and runs the doctor. It is written but not yet tested in a Codespace. Put your key in a Codespaces secret, never in a file.

## Next

Open [lab 01](../01-first-call/README.md) and make its prediction before you read further.
