# Launch-day labs

Six hands-on labs for the Claude Developer Platform, with a setup check before them and a demo after. The demo runs one customer's story through all six. Each lab starts with a prediction. You build one piece of a shop assistant and end with something that runs. All six take about 2 hours 40 minutes solo by the sheets' estimates; a pilot will replace that number.

The name says what they are for: these are the labs you would want ready on the day a platform feature launches.

This is an independent project. It is not an Anthropic product, and Anthropic has not reviewed it. Where a quick reference and the linked documentation differ, the documentation is right.

The labs share one scenario: a support assistant for **Little Pika Gear Co.**, a small outdoor-gear shop. The shop and everything in its data are invented. The data is two JSON files in `labkit/data/`.

**The labs passed their first live run on 2026-11-27,** and that run made the recordings that replay answers from. With `--replay`, every lab and the demo run with no API key and no network. That was a single run on one Mac. [Verification status](#verification-status) says exactly what has run and what has not.

## Who this is for

* **Solutions architects and sales engineers** who show customers how the platform works and then field the follow-up questions. Each lab has a one-page `quickref.md` to keep open on a call. If your Python is rusty, take the read-and-run track: make the prediction, run `solution.py`, and skip the TODOs.
* **Developers** new to the Claude API, or coming back after the 2025 and 2026 changes (API version `2026-10-21`, the v2 Python SDK, MCP SDK v2, Skills out of beta).

Running the labs for a room? Start with [FACILITATOR.md](FACILITATOR.md).

## What you need

* [uv](https://docs.astral.sh/uv/) 0.9 or later. It installs Python 3.12 for you (the repo's `.python-version`).
* A Claude API key, for live runs. Without one, add `--replay` to any command: the replies come from the recordings made on 2026-11-27, and your requests are still real and checked.
* For lab 05 only, the Agent SDK: `uv sync --extra agent`, a large download (about 370 MB with its bundled Claude Code binary).
* For lab 06 only, an organization where Skills and code execution are allowed.
* About $0.25 at list prices for one live pass through all six labs, and about five times that if you rerun labs while debugging. Both are estimates. The first is computed from the token counts of the one run on 2026-11-27 ([Measured token usage](#measured-token-usage)); no bill was read. Replay costs nothing.

## Start here: lab 00

bash or zsh, with no key:

```bash
git clone https://github.com/andrewyu47/launch-day-labs
cd launch-day-labs
uv sync
uv run python -m labkit.doctor                          # checks this machine, needs no key
uv run python labs/01-first-call/solution.py --replay   # the replies come from the recording
```

With a key, for live runs:

```bash
cp .env.example .env                                    # then paste your key into .env in your editor
uv run python labs/01-first-call/solution.py            # live, with your key
```

Run the second block only once your key is in `.env`. Without a key, its last command stops with an authentication error.

PowerShell: the same commands, except `Copy-Item .env.example .env`. Save `.env` as UTF-8 in your editor; do not write it with a `>` redirect.

The doctor's `replay lab 01` line replays lab 01's finished file from its recording, so an `ok` there means replay works on your machine.

`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.

Every lab's recordings are in its `fixtures/` folder, dated 2026-11-27. A replay run prints `REPLAY: replies were recorded on 2026-11-27; your requests are real and are checked.` once for each recording it opens. The replies are that one run's: Claude words things differently on a live run, and it can take a different number of calls.

Then open [labs/01-first-call/README.md](labs/01-first-call/README.md), set `PREDICTION` at the top of `starter.py`, and work through the TODOs. Check your work with:

```bash
uv run python labs/01-first-call/check.py
```

If your laptop will not install the labs, open the repository in a GitHub Codespace: `.devcontainer/` sets it up. It is written and not yet tested in a Codespace.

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

Labs 01 to 03 (Part 1) use only the plain Messages API. Labs 04 to 06 (Part 2) bring in async code and subprocesses, and lab 06 a feature that runs on Anthropic's side.

Every lab folder from 01 to 06 holds `README.md` (the lab sheet), `starter.py` (with numbered TODOs), `solution.py`, `check.py`, `quickref.md`, and `fixtures/`, which holds the lab's recordings for replay. Lab 00 holds only its sheet and a `check.py`. Lab 04 adds its two servers and `peek_server.py`; lab 06 adds the skill folder, `little-pika-returns/`. Each of the six sheets has the same thirteen parts in the same order, from the prediction to one stretch task ([LAB_SPEC.md section 2.2](LAB_SPEC.md#22-lab-sheet-sections-in-this-order)).

**Have one hour?** Do lab 00 as pre-work, then labs 01 and 02, then run the demo.

## The demo

`demo/demo.py` follows one customer, Sam Okafor (C-200), through all six labs: his order number in a second call, his order's status, his boot size in a new session, the same question over MCP and through an agent, and a return the shop's rules refuse. Each step runs that lab's `solution.py`. Before each step it prints a line for the presenter to say and waits for Enter.

```bash
uv run python demo/demo.py --replay         # no key and no network: the replies were recorded on 2026-11-27
uv run python demo/demo.py                  # live; about $0.22 a run at list prices (an estimate)
uv run python demo/demo.py --no-pause       # without waiting for Enter
uv run python demo/demo.py --steps 4 5 6    # only some steps
```

Each step says where its replies came from: live, or recorded on a date. A step that fails prints why, and the demo goes on to the next one. `demo/fixtures/` holds one recording for each step, made on 2026-11-27.

## How it runs

* **Python and uv.** One `pyproject.toml`, one `uv.lock`, Python 3.12 from `.python-version`. Always run through `uv run`.
* **Model.** `claude-opus-5-5` unless you set `LAB_MODEL`.
* **Providers.** `LAB_PROVIDER=anthropic` (the default) or `bedrock`. The Bedrock path uses `AnthropicBedrockMantle` and was written from the Amazon Bedrock documentation. It has not been run against a live AWS account. Lab 06 needs Skills and code execution, which Amazon Bedrock does not offer.
* **Three modes.** Live (the default) calls the API, through your `HTTPS_PROXY` if you set one. `--replay` (or `LAB_REPLAY=1`) answers from `fixtures/` with no key and no network. `LAB_RECORD=1` calls the API and saves what came back.
* **labkit.** A small shared package holds only what every lab would otherwise repeat: the client factory, the checkpoint helper, the setup doctor, the shop's data, and record and replay support. You never need to open it to follow a lab.

`labkit.make_client()` returns a real `anthropic.Anthropic` client. In replay it gets a custom HTTP transport that answers each request from a recording instead of the network. Everything above the socket still runs: the SDK validates parameters, serializes the request, and parses the response into its typed objects. The checks read the requests your code really sent, so replay still tests your work, and an SDK release that breaks a lab fails in replay too. Lab 05's Agent SDK drives a Claude Code subprocess, so its replay feeds a recorded message stream through the SDK's `Transport` interface instead; that exercises the SDK's parser but not Claude Code. [LAB_SPEC.md section 5.3](LAB_SPEC.md#53-record-and-replay-design) has the details.

Where the repository's own tests need replies, most of them replay hand-written cassettes from `tests/fixtures/`, written in the documented response shapes, so each test controls the replies it reads. Every such run prints that its replies were written by hand and never recorded. A lab's own `fixtures/` folder holds only recordings, which are never edited by hand.

## Make targets and the commands behind them

There is no `make` on most Windows machines, so every target is one command you can type instead.

| Target | Command | Needs a key |
| --- | --- | --- |
| `make setup` | `uv sync --all-extras` | no |
| `make doctor` | `uv run python -m labkit.doctor` | no |
| `make test` | `uv run --all-extras pytest -q`. `--all-extras` installs the Agent SDK too, about 370 MB, if you ran a plain `uv sync` | no |
| `make check` | `make test`, then `uv run python scripts/run_labs.py --solution --mode replay` | no |
| `make check-starters` | `uv run python scripts/run_labs.py --mode replay` | no |
| `make demo` | `uv run python demo/demo.py` | yes |
| `make demo-replay` | `uv run python demo/demo.py --replay` | no |
| `make verify-live` | `uv run python scripts/run_labs.py --solution --mode record`, then the same with `--mode replay` and `LAB_REPLAY_STRICT=1`, then `uv run python demo/demo.py --record --no-pause` and `uv run python demo/demo.py --replay --no-pause` with `LAB_REPLAY_STRICT=1` | yes |
| `make verify-failures` | `uv run python scripts/verify_failures.py` | no |

The replay pass in `make check` answers from the recordings in `labs/*/fixtures/`, and a lab with no recording fails it. `make check-starters` checks your own `starter.py` files the same way, so it passes only once you have set every prediction and finished every TODO. `scripts/run_labs.py` keeps a `--hand-written` option for the repository's own tests: with it, a lab that has no recording replays the hand-written test cassettes in `tests/fixtures/labs`, and the run says so.

`make test` and `make check` are for maintainers. Their tests read every `starter.py` as shipped. Once you set a prediction or fill in a TODO, the tests for that lab are skipped, and the end of the run says why. To check your own work, run the lab's `check.py` or `make check-starters`.

`make verify-failures` causes each offline failure in the sheets' "If it fails" tables on purpose, checks that the sheet quotes what was printed, and writes `docs/captured-failures.md`. It lists the rows that need the live API and does not run them.

## Verification status

<!-- Update this section after every re-recording. Mark nothing as run until it has run, and say where a number is an estimate. -->

The labs have had one live run, on one machine. This section says what that run and the offline checks covered, with dates, and what nothing has covered yet.

What has run:

| What | Result |
| --- | --- |
| Every lab, live (`make verify-live`, the record pass) | On 2026-11-27, on macOS, with Python 3.12.12, anthropic 2.14.0, mcp 2.3.0, claude-agent-sdk 0.2.189, and the default model, `claude-opus-5-5`: lab 00 and labs 01 to 06 all passed against the live Claude API. Checkpoints passed: lab 01, 4 of 4; lab 02, 5 of 5; lab 03, 4 of 4; lab 04, 5 of 5; lab 05, 3 of 3; lab 06, 6 of 6. Each lab's run was `check.py --solution`, and it saved that lab's recordings in `labs/*/fixtures/`, ten in all |
| Strict replay of those recordings | The same day, with `LAB_REPLAY_STRICT=1` and no key: lab 00 and labs 01 to 06 all passed. Strict replay fails a run whose request differs from the recorded one. Since 2026-11-28 it leaves one thing out of that comparison: the folder sizes in lab 03's memory listings, which come from the disk |
| The demo | Recorded live the same day: 6 of 6 steps finished, and `demo/fixtures/` holds one recording for each step. Its strict replay finished 6 of 6 |
| The offline test suite (`make test`) | `333 passed` on 2026-11-28, with the recordings in place. Where these tests need replies, most replay the hand-written cassettes in `tests/fixtures/`, which no model wrote. A few replay the recordings instead |
| The replay pass of `make check`, and the demo's replay | On 2026-11-28, with no key: every lab's solution passed from its recording, with and without `LAB_REPLAY_STRICT=1`, and `demo/demo.py --replay` finished 6 of 6 |
| The failure rows (`make verify-failures`) | On 2026-11-28, 35 offline rows triggered, and all 35 printed what their sheet quotes |
| `labkit.doctor --replay` | `11 ok, 1 warn, 0 failed` on 2026-11-28, as on the day of the live run. The warning is the missing `.env`, and the `replay lab 01` line passes from the recording. The doctor has not been run with `--live` |
| GitHub Actions on Linux (`ci.yml`) | On 2026-11-28, on `ubuntu-latest`, with no key: the offline test suite passed, and every lab's solution passed from its recording |
| The nightly freshness run (`nightly.yml`) | Run once by hand on 2026-11-28, on `ubuntu-latest`: with every dependency upgraded to its newest release, labkit's tests, the replay pass, and the quick-reference check all passed. The live pass was skipped, because the repository holds no key. It has not yet run on its schedule |

What has not run:

| What | Status |
| --- | --- |
| A second live run, or a second machine | **Not run.** One run on one machine is one sample. Model behavior can change between runs: Claude chooses which tools to call and how many calls an answer takes, and it words every reply afresh. Lab 02's call count and lab 03's pass rate over 20 runs are not measured |
| The starters, live | **Not run.** The live run checked each lab's `solution.py`. The starters are tested offline: every partial state against hand-written replies, and each finished starter against its lab's recording |
| The "Now break it" and Go further steps | **Not run** live. Lab 06's "Now break it" is the one exception: its off-topic question is part of the recorded run |
| The doctor's `--live` check | **Not run** |
| The failure rows that need the API | **Not triggered.** In the sheets' failure tables, 40 rows are still marked expected, not yet observed, and 3 more need the API or the network. The live run triggered none of them |
| Windows (`.env` encoding, console encoding, PowerShell commands) | **Not run** |
| The Codespace (`.devcontainer/`) | **Not tested** |
| Amazon Bedrock | Written from the documentation. **Not run** against a live AWS account |
| Replay on Windows | **Not run.** Lab 03's recorded requests hold the sizes of the memory folders on the recording machine's disk, and another file system reports other sizes. Replay ignores that size column when it compares a request with the recorded one. Linux is covered by the GitHub Actions rows above. Windows itself is still not run |
| Times in this repository | **Estimates** until a pilot with learners measures them |
| Costs in dollars | **Estimates.** They are computed from the measured tokens below at list prices. No bill was read |

### Measured token usage

Measured on 2026-11-27, one run. These are the token counts the API reported in the `usage` object of each response while `make verify-live` ran each lab's `check.py --solution` once, added up from the recordings in `labs/*/fixtures/`. The demo's row comes from the recordings in `demo/fixtures/`. Output tokens include thinking tokens. Another run can differ, because Claude decides how many calls an answer takes and whether to think.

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

* Lab 05's numbers come from the `usage` object of Claude Code's result message and count its three requests on `claude-opus-5-5`. That message also reports 1,194 input tokens and 224 output tokens on `claude-haiku-5-5`, a model the lab's code never names. They are not in the table.
* Lab 06's two requests are its two questions. The skill upload and the delete report no tokens, and container time is billed separately.
* The dollar column is arithmetic, not a bill: the measured tokens times the Opus 5.5 list prices in [docs/research-notes.md](docs/research-notes.md), section 2 ($4 per million input tokens, $20 per million output tokens, $5 per million for a five-minute cache write, $0.20 per million for a cache read).
* [LAB_SPEC.md section 5.8](LAB_SPEC.md#58-cost-summary-estimates) has the same counts with thinking and cache columns, and the demo step by step.

### Re-recording

For maintainers. The recordings are real API traffic and are never edited by hand. Make them again when a lab's code or prompts change, or when a new model becomes the default.

1. Put a key in your shell, not only in `.env`: `make verify-live` and `scripts/run_labs.py` read it from the environment. bash `export ANTHROPIC_API_KEY=...`, PowerShell `$env:ANTHROPIC_API_KEY="..."`. A key from a workspace with a low spend limit is safest. When it records, lab 06 deletes the skill it uploaded, and so does the demo, so the run leaves none in your workspace. The run of 2026-11-27 also set `LAB_CLEANUP=1`, which asks a live run for the same.
2. Run `make verify-live`. It records every lab and keeps a new recording only when that lab's checks pass, then replays everything with `LAB_REPLAY_STRICT=1`. Then it records the demo, which keeps a step's recording only when the step finished, and replays it the same way. The Make targets table above has the commands for a machine with no `make`.
3. Run `make check` and `make verify-failures` against the new recordings. A new run words its replies differently, and Claude can pick another file name or another number of calls, so update what the sheets quote from the recording, and this section's dates and token table.
4. Commit the new `labs/*/fixtures/*.json` and `demo/fixtures/*.json`.

By the token counts above, one such run costs about $0.47 at list prices: about $0.25 for the labs and about $0.22 for the demo. That is an estimate, and a lab that has to be rerun adds to it.

## The nightly freshness run

[`.github/workflows/nightly.yml`](.github/workflows/nightly.yml) runs every night and on demand. It installs the locked versions and notes them, upgrades every dependency to its newest release, runs labkit's offline tests, then every lab's solution in replay with no secret, from the recordings in `labs/*/fixtures/`. When an `ANTHROPIC_API_KEY` repository secret exists, it also runs the labs live on Mondays and manual runs, and only that step sees the key. One live pass costs about $0.25 at list prices by the token counts above, an estimate. It checks that every quick reference was verified against the docs in the last 30 days. The quick references carry the date 2026-11-27, so verify them again, and give them a new date, by 2026-12-27: from 2026-12-28 that check fails. On a failure it opens or comments on one issue, `Nightly freshness run is failing`, and it closes that issue on the next green run. [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs the offline checks on pushes and pull requests. Neither has run on GitHub Actions yet. GitHub disables scheduled workflows after 60 days without repository activity, so check the Actions tab if the nightly run stops appearing.

## How this was built

Andrew Yu built these labs with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding tool. Under his direction, Claude Code drafted the specification from the current documentation and wrote the code and the tests. Two review passes, also run in Claude Code, then checked the work: one from a technical trainer's point of view, and one for platform accuracy against the installed packages and the docs. The labs were written and tested offline first, and then run once against the live API, on 2026-11-27. A read of the whole repository before publishing, on 2026-11-28, led to the changes listed in [LAB_SPEC.md section 8](LAB_SPEC.md#8-pre-publish-read-2026-11-28). [docs/research-notes.md](docs/research-notes.md) lists the sources the labs depend on.

## License

MIT. See [LICENSE](LICENSE). The SDKs the labs install are licensed by their authors.
