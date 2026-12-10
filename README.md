# Launch-day labs

This repository contains six hands-on labs for the Claude Developer Platform, along with a setup check and a demo. In each lab you write down a prediction first, and then you build and run one piece of a shop assistant. The demo follows a single customer across all six labs. Working on your own, the full set takes about 2 hours 40 minutes.

I wrote them as the kind of training labs you want ready to hand out on the day a platform feature ships.

This is an independent project rather than an Anthropic product, and nobody at Anthropic has reviewed it. Where one of my quick references disagrees with the linked documentation, go with the documentation.

All six labs share the same scenario, a support assistant for **Little Pika Gear Co.**, an invented small outdoor-gear shop. Its data is made up too and sits in two JSON files under `labkit/data/`.

**The labs passed their first live run on 2026-11-27.** That pass recorded the API traffic, which lets you run every lab and the demo with `--replay` when you have no API key or network connection. Keep in mind that was a single run on one Mac, and the time and dollar numbers in this file are estimates; see [Verification status](#verification-status) for the full record.

## Who this is for

* **Solutions architects and sales engineers** who demo the platform to customers and answer their questions. Every lab includes a one-page `quickref.md` you can leave open during a call. If your Python is rusty, you can write down your prediction and run `solution.py` without filling in the TODOs.
* **Developers** who are new to the Claude API or coming back to it after the 2025 and 2026 updates (API version `2026-10-21`, the v2 Python SDK, MCP SDK v2, and Skills out of beta).

If you are teaching these labs to a room, read [FACILITATOR.md](FACILITATOR.md) first.

## What you need

* [uv](https://docs.astral.sh/uv/) 0.9 or later, which installs Python 3.12 for you from the repo's `.python-version`.
* A Claude API key if you want to run live. Without one, pass `--replay` to any command; the replies come from the 2026-11-27 recordings while your requests are still built and checked for real.
* The Agent SDK (`uv sync --extra agent`) for lab 05. Including its bundled Claude Code binary, that download comes to about 370 MB.
* For lab 06, an organization where Skills and code execution are turned on.
* Roughly $0.25 at list prices for one live pass through all six labs, or about five times that amount if you rerun labs while debugging (see [Measured token usage](#measured-token-usage)). Replay costs nothing.

## Start here: lab 00

In bash or zsh, without an API key:

```bash
git clone https://github.com/andrewyu47/launch-day-labs
cd launch-day-labs
uv sync
uv run python -m labkit.doctor                          # checks this machine, needs no key
uv run python labs/01-first-call/solution.py --replay   # the replies come from the recording
```

If you have a key and want live runs:

```bash
cp .env.example .env                                    # then paste your key into .env in your editor
uv run python labs/01-first-call/solution.py            # live, with your key
```

If `.env` has no key in it, that final command will stop with an authentication error.

In PowerShell, replace `cp` with `Copy-Item .env.example .env`, and save `.env` as UTF-8 from your editor rather than using a `>` redirect.

Once the doctor prints `ok` on its `replay lab 01` line, replay works on your machine.

Setting `LAB_REPLAY=1` (or passing `--replay`) covers `check.py` as well as standard runs of `starter.py` or `solution.py` in every lab. You will still need a live key for lab 05's live-only checks and any Go further task, along with the "Now break it" runs in labs 01 and 05.

Recordings live inside each lab's `fixtures/` folder. Whenever a replay run opens a recording, it prints `REPLAY: replies were recorded on 2026-11-27; your requests are real and are checked.` Live runs will naturally look different, because Claude words its answers anew each time and may make a different number of calls.

From here, open [labs/01-first-call/README.md](labs/01-first-call/README.md) and set `PREDICTION` near the top of `starter.py` before working through the TODOs. Check your work by running:

```bash
uv run python labs/01-first-call/check.py
```

If your laptop fights the local install, try opening the repo in a GitHub Codespace. There is a `.devcontainer/` setup in place, though nobody has tested it yet.

## The labs

| # | Lab | Time (solo, estimate) | The question it settles | What you leave with |
| --- | --- | --- | --- | --- |
| 00 | [Check your setup](labs/00-setup/) | 10 min | Will the labs run on this machine? | A doctor report with no `FAIL` line |
| 01 | [Your first Messages API call](labs/01-first-call/) | 20 min | Who holds the conversation? | A two-turn chat that resends its own history |
| 02 | [Give Claude a tool](labs/02-first-tool/) | 30 min | Where does a tool run? | An assistant that looks up orders and stock with your code |
| 03 | [Give your assistant memory](labs/03-memory/) | 25 min | Where does an assistant's memory come from? | Customer preferences that survive a new session, in files you control |
| 04 | [Serve tools over MCP](labs/04-mcp-server/) | 30 min | What does the model see of MCP? | An MCP server for the shop, and a client that uses it |
| 05 | [Build an agent with the Agent SDK](labs/05-agent-sdk/) | 25 min | What is an agent calling while it works? | An agent on the same MCP server, with no loop code |
| 06 | [Package know-how as a skill](labs/06-skills/) | 30 min | How much of a skill does Claude see, and when? | The shop's return procedure as an uploaded skill with a bundled script |

Part 1 (labs 01 to 03) sticks to the plain Messages API. Part 2 (labs 04 to 06) brings in async code and subprocesses, with lab 06 using a feature that executes on Anthropic's side.

In labs 01 to 06 you will find `README.md` (the lab sheet), `starter.py` (with numbered TODOs), `solution.py`, `check.py`, `quickref.md`, and a `fixtures/` directory holding the replay recordings. Lab 00 only needs its sheet and `check.py`. Lab 04 adds two servers plus `peek_server.py`, while lab 06 adds the `little-pika-returns/` skill folder. Every one of the six sheets follows the same thirteen parts in the same order (see [LAB_SPEC.md section 2.2](LAB_SPEC.md#22-lab-sheet-sections-in-this-order)).

**Have one hour?** Finish lab 00 ahead of time, work through labs 01 and 02, and wrap up by running the demo.

## The demo

The script at `demo/demo.py` follows one customer, Sam Okafor (C-200), across all six labs. His order number carries over into a second turn because your code resends the conversation; from there Claude checks the order status, pulls his boot size from memory in a fresh session, handles that same question over MCP and again through an agent, and turns down a return that breaks the shop's rules. Under the hood, each step invokes that lab's `solution.py`, pausing beforehand to print a presenter line and wait for Enter.

```bash
uv run python demo/demo.py --replay         # no key and no network: the replies were recorded on 2026-11-27
uv run python demo/demo.py                  # live; about $0.22 a run at list prices
uv run python demo/demo.py --no-pause       # without waiting for Enter
uv run python demo/demo.py --steps 4 5 6    # only some steps
```

Every step prints whether its output came from the live API or a recording, and if a step errors out, it prints the reason and moves on to the next one. The step recordings from 2026-11-27 sit in `demo/fixtures/`, one file per step.

## How it runs

* **Python and uv.** Everything shares a single `pyproject.toml` and `uv.lock`, pinned to Python 3.12 via `.python-version`. Run every command through `uv run`.
* **Model.** Defaults to `claude-opus-5-5` unless you override it with `LAB_MODEL`.
* **Providers.** Set `LAB_PROVIDER=anthropic` (the default) or `bedrock`. The Bedrock support uses `AnthropicBedrockMantle` and was written from the Amazon Bedrock docs without being tested against a live AWS account. Lab 06 relies on Skills and code execution, which Amazon Bedrock does not offer.
* **Three modes.** Live mode is the default and calls the API directly, honoring `HTTPS_PROXY` if you have one set. Passing `--replay` (or `LAB_REPLAY=1`) serves responses out of `fixtures/` with no API key or network needed, while `LAB_RECORD=1` calls the live API and writes what came back to disk.
* **labkit.** A small shared package holding common plumbing like the client factory, checkpoint helper, setup doctor, and record-and-replay support so each lab doesn't have to repeat it. You never need to open `labkit` to work through a lab.

Calling `labkit.make_client()` gives you a real `anthropic.Anthropic` client. During replay, it uses a custom HTTP transport that answers each request from a recording instead of going over the network, while the SDK still checks your parameters and handles request serialization and response parsing as usual. Because the checks inspect the actual requests your code produced, replay still tests your work honestly, and an SDK update that breaks a lab will fail in replay too. Lab 05 is different because the Agent SDK spawns a Claude Code subprocess; there, replay feeds a saved message stream into the SDK's `Transport` interface, exercising the SDK parser without running Claude Code itself. Details are in [LAB_SPEC.md section 5.3](LAB_SPEC.md#53-record-and-replay-design).

For the repository's internal test suite, most tests replay hand-written cassettes under `tests/fixtures/` so each test controls the replies it gets, and those runs note that their replies were written by hand. By contrast, a lab's own `fixtures/` folder holds only unedited recordings from real API calls.

## Make targets and the commands behind them

Since most Windows setups don't come with `make`, here is the plain command behind each target.

| Target | Command | Needs a key |
| --- | --- | --- |
| `make setup` | `uv sync --all-extras` | no |
| `make doctor` | `uv run python -m labkit.doctor` | no |
| `make test` | `uv run --all-extras pytest -q` (if you ran a plain `uv sync` earlier, `--all-extras` also installs the Agent SDK, which is about 370 MB) | no |
| `make check` | `make test`, then `uv run python scripts/run_labs.py --solution --mode replay` | no |
| `make check-starters` | `uv run python scripts/run_labs.py --mode replay` | no |
| `make demo` | `uv run python demo/demo.py` | yes |
| `make demo-replay` | `uv run python demo/demo.py --replay` | no |
| `make verify-live` | `uv run python scripts/run_labs.py --solution --mode record`, followed by the same command with `--mode replay` and `LAB_REPLAY_STRICT=1`, and then `uv run python demo/demo.py --record --no-pause` and `uv run python demo/demo.py --replay --no-pause` with `LAB_REPLAY_STRICT=1` | yes |
| `make verify-failures` | `uv run python scripts/verify_failures.py` | no |

When `make check` runs its replay pass, it reads from `labs/*/fixtures/` and fails any lab that lacks a recording. Running `make check-starters` grades your `starter.py` files the same way, so it only passes once you have filled in every prediction and completed all the TODOs. For the repo's own tests when a recording is absent, `scripts/run_labs.py --hand-written` falls back to the hand-written cassettes in `tests/fixtures/labs` and prints a note saying so.

Both `make test` and `make check` are meant for maintainers. Because their tests expect each `starter.py` in its untouched shipping state, editing a lab's starter causes its maintainer tests to be skipped with an explanation. Use the lab's `check.py` or `make check-starters` to check your own work.

Running `make verify-failures` reproduces every offline failure listed in the sheets' "If it fails" tables to confirm the sheet quotes the actual message, writing the output to `docs/captured-failures.md`. Rows that require the live API are listed without being run.

## Verification status

<!-- Update this section after every re-recording. Mark nothing as run until it has run, and say where a number is an estimate. -->

So far I have run these labs live once, on a single machine. The two tables below cover what that live pass and the offline checks actually verified, along with everything that remains untested.

What has run:

| What | Result |
| --- | --- |
| Every lab, live (`make verify-live`, the record pass) | Ran on 2026-11-27 on macOS with Python 3.12.12, anthropic 2.14.0, mcp 2.3.0, claude-agent-sdk 0.2.189, and the default `claude-opus-5-5` model; lab 00 and labs 01 to 06 all passed against the live Claude API. Passing checkpoints were 4 of 4 in lab 01, 5 of 5 in lab 02, 4 of 4 in lab 03, 5 of 5 in lab 04, 3 of 3 in lab 05, and 6 of 6 in lab 06. Each lab ran `check.py --solution` and saved its recordings under `labs/*/fixtures/`, ten files in total |
| Strict replay of those recordings | Ran that same day without an API key and with `LAB_REPLAY_STRICT=1`, passing lab 00 and labs 01 to 06. Strict replay fails any run whose request differs from the recorded one, though starting 2026-11-28 it excludes the folder sizes in lab 03's memory listings because those come from the local disk |
| The demo | Recorded live that same day, completing 6 of 6 steps and writing one recording per step to `demo/fixtures/`. Strict replay also completed 6 of 6 |
| The offline test suite (`make test`) | Reported `333 passed` on 2026-11-28 with the recordings present. Most tests that need replies use the hand-written cassettes in `tests/fixtures/` (written without a model), while a handful read from the recordings |
| The replay pass of `make check`, and the demo's replay | Ran on 2026-11-28 with no API key; every lab's solution passed from its recording both with and without `LAB_REPLAY_STRICT=1`, and `demo/demo.py --replay` completed 6 of 6 |
| The failure rows (`make verify-failures`) | Ran on 2026-11-28; 35 offline rows fired, and all 35 printed the exact text quoted on their sheets |
| `labkit.doctor --replay` | Reported `11 ok, 1 warn, 0 failed` on 2026-11-28, matching the day of the live run. The lone warning is the missing `.env`, while `replay lab 01` passes from the recording. The doctor has not been run with `--live` |
| GitHub Actions on Linux (`ci.yml`) | Ran on 2026-11-28 on `ubuntu-latest` with no key; the offline test suite passed alongside every lab solution's replay check |
| The nightly freshness run (`nightly.yml`) | Triggered once manually on 2026-11-28 on `ubuntu-latest`; after upgrading every dependency to its newest release, labkit's tests and replay pass succeeded along with the quick-reference check. Because the repository holds no API key, the live pass was skipped, and it has not yet run on its schedule |

What has not run:

| What | Status |
| --- | --- |
| A second live run, or a second machine | **Not run.** Model behavior shifts from run to run; Claude picks its tool calls and call count on the fly and rewords every reply. Neither lab 02's call count nor lab 03's pass rate across 20 runs has been measured |
| The starters, live | **Not run.** The live pass only ran each lab's `solution.py`. Starters are tested offline instead, checking intermediate states against hand-written replies and completed starters against each lab's recording |
| The "Now break it" and Go further steps | **Not run** live, aside from lab 06's "Now break it" step, whose off-topic question is included in the recorded pass |
| The doctor's `--live` check | **Not run** |
| The failure rows that need the API | **Not triggered.** Across the sheets' failure tables, 40 rows remain marked expected rather than observed, plus 3 more that require the API or network. None of them came up during the live pass |
| Windows (`.env` encoding, console encoding, PowerShell commands) | **Not run** |
| The Codespace (`.devcontainer/`) | **Not tested** |
| Amazon Bedrock | Written from the docs and **not run** against a live AWS account |
| Replay on Windows | **Not run.** Lab 03's recorded requests contain folder sizes from the recording machine's disk, and other file systems report different sizes, so replay ignores that column when comparing requests. Linux is covered by the GitHub Actions runs above |
| Times in this repository | **Estimates** until a pilot with learners measures them |
| Costs in dollars | **Estimates** computed from the measured tokens below at list prices; they don't come from an actual bill |

### Measured token usage

These counts come from the single live pass on 2026-11-27. I summed the `usage` fields across every response while `make verify-live` ran `check.py --solution` once per lab, reading from `labs/*/fixtures/` (and from `demo/fixtures/` for the demo). Thinking tokens are included inside output tokens, and another run can differ.

| Lab | Model requests, measured | Input tokens, measured | Output tokens, measured | Earlier estimate | Cost at list prices, from the measured tokens (an estimate) |
| --- | --- | --- | --- | --- | --- |
| 01 | 4 | 486 | 423 | about $0.01 | about $0.01 |
| 02 | 4 | 3,309 | 317 | about $0.02 | about $0.02 |
| 03 | 9 | 23,569 | 830 | about $0.08 | about $0.11 |
| 04 | 3 | 2,672 | 230 | about $0.02 | about $0.02 |
| 05 | 3 | 6, plus 1,662 written to the cache and 2,702 read from it | 278 | $0.02 to $0.06 | about $0.01 |
| 06 | 2 | 16,336 | 650 | $0.10 to $0.16 | about $0.08, plus container time |
| All six labs | 25 | 46,378, plus lab 05's cache tokens | 2,728 | $0.25 to $0.35 | about $0.25 |
| The demo, six steps | 23 | 42,057, plus 445 written to the cache and 3,923 read from it | 2,277 | $0.20 to $0.30 | about $0.22 |

For lab 05, the figures come from the `usage` object on Claude Code's result message, covering its three requests to `claude-opus-5-5`. That same message also reports 1,194 input tokens and 224 output tokens on `claude-haiku-5-5`, even though the lab's code never names that model; I left those out of the table.

The two requests listed for lab 06 correspond to its two questions. Uploading and deleting the skill report no token usage, and container time is billed separately.

To get the dollar column, I multiplied the measured tokens by the Opus 5.5 list prices recorded in section 2 of [docs/research-notes.md](docs/research-notes.md) ($4 per million input tokens, $20 per million output tokens, $5 per million for a five-minute cache write, and $0.20 per million for a cache read). If you want thinking and cache columns broken out alongside a step-by-step table for the demo, see [LAB_SPEC.md section 5.8](LAB_SPEC.md#58-cost-summary-estimates).

### Re-recording

This section is for maintainers. Every fixture file is raw API traffic with no hand-editing, so record fresh ones whenever you change a lab's code or prompts, or when a new model becomes the default.

1. Export an API key directly in your shell (`export ANTHROPIC_API_KEY=...` in bash, or `$env:ANTHROPIC_API_KEY="..."` in PowerShell); `.env` isn't enough here because `make verify-live` and `scripts/run_labs.py` read the shell environment. Point it at a workspace with a low spend limit if you can. Both lab 06 and the demo delete the skills they upload while recording so nothing is left behind, and on the 2026-11-27 pass I also set `LAB_CLEANUP=1` so regular live runs clean up too.
2. Run `make verify-live` (or run the underlying commands from the table above if you don't have `make`). It records every lab, keeping a new fixture only when that lab's checks pass, and immediately replays the set with `LAB_REPLAY_STRICT=1` before doing the same record-and-replay pass for the demo, keeping each step's recording only when the step finishes.
3. Run `make check` and `make verify-failures` against the new fixtures. Because Claude will phrase replies differently on a new pass and may pick another file name or call count, update any recorded snippets quoted in the sheets along with the dates and token table in this section.
4. Commit the updated `labs/*/fixtures/*.json` and `demo/fixtures/*.json` files.

A full re-recording pass runs about $0.47 at list prices (about $0.25 for the labs and $0.22 for the demo), and more if you need to rerun a lab.

## The nightly freshness run

The workflow in [`.github/workflows/nightly.yml`](.github/workflows/nightly.yml) runs nightly and on demand. After noting the locked versions, it upgrades every dependency to its latest release and runs labkit's offline tests before replaying each lab's solution from `labs/*/fixtures/` without any secrets. When the repository has an `ANTHROPIC_API_KEY` secret configured, Monday runs and manual runs add a live pass (about $0.25), and only that job step gets access to the key.

That workflow also checks whether every quick reference has been verified against the docs within the last 30 days. Because the quick references are currently dated 2026-11-27, verify and re-date them by 2026-12-27 or the check will start failing on 2026-12-28. When a run fails, it opens or comments on a single issue titled `Nightly freshness run is failing`, then closes that issue on the next passing run.

Pushes and pull requests run the offline checks through [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Keep in mind that GitHub disables scheduled workflows after 60 days without repository activity, so check the Actions tab if the nightly run stops showing up.

## How this was built

I (Andrew Yu) built these labs with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding tool. Working under my direction, Claude Code drafted the specification from current documentation and wrote both the code and the tests. I then ran two review passes in Claude Code, one reading as a technical trainer and the other checking platform accuracy against the installed packages and docs. Everything was built and tested offline before running once against the live API on 2026-11-27. On 2026-11-28 I did a full read-through before publishing, which led to the edits recorded in [LAB_SPEC.md section 8](LAB_SPEC.md#8-pre-publish-read-2026-11-28). You can find the sources the labs rely on in [docs/research-notes.md](docs/research-notes.md).

## License

MIT; see [LICENSE](LICENSE). The SDKs installed by the labs carry their own licenses from their authors.
