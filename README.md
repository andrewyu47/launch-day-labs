# Launch-day labs

Six hands-on labs for the Claude Developer Platform, plus a setup check and a demo. Each lab starts with a prediction, then you build one piece of a shop assistant and run it. The demo walks one customer through all six. Solo, the whole set takes about 2 hours 40 minutes.

They're the labs you'd want ready on the day a platform feature launches.

This is an independent project. It is not an Anthropic product, and Anthropic has not reviewed it. If a quick reference disagrees with the linked documentation, trust the documentation.

Every lab uses the same scenario, a support assistant for **Little Pika Gear Co.**, a small outdoor-gear shop. The shop and its data are invented. The data lives in two JSON files in `labkit/data/`.

**The labs passed their first live run on 2026-11-27.** That run made the recordings, so with `--replay` every lab and the demo run with no API key and no network. It was one run on one Mac, and the times and dollar figures here are estimates. [Verification status](#verification-status) has the details.

## Who this is for

* **Solutions architects and sales engineers** who show customers the platform and field their questions. Each lab has a one-page `quickref.md` to keep open on a call. If your Python is rusty, make the prediction, run `solution.py`, and skip the TODOs.
* **Developers** new to the Claude API, or coming back after the 2025 and 2026 changes (API version `2026-10-21`, the v2 Python SDK, MCP SDK v2, Skills out of beta).

Running the labs for a room? Start with [FACILITATOR.md](FACILITATOR.md).

## What you need

* [uv](https://docs.astral.sh/uv/) 0.9 or later. It installs Python 3.12 for you (the repo's `.python-version`).
* A Claude API key, for live runs. Without one, add `--replay` to any command. The replies come from the recordings made on 2026-11-27, and your requests are still real and checked.
* For lab 05, the Agent SDK: `uv sync --extra agent`. It's about 370 MB with its bundled Claude Code binary.
* For lab 06, an organization that allows Skills and code execution.
* About $0.25 at list prices for one live pass through all six labs, or about five times that if you rerun labs while debugging ([Measured token usage](#measured-token-usage)). Replay is free.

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

Without a key in `.env`, the last command in the second block stops with an authentication error.

On PowerShell, use `Copy-Item .env.example .env` instead of `cp`. Save `.env` as UTF-8 from your editor, not with a `>` redirect.

If the doctor's `replay lab 01` line says `ok`, replay works on your machine.

`LAB_REPLAY=1` (or `--replay`) covers `check.py` and a plain run of `starter.py` or `solution.py` in every lab. It does not cover lab 05's live-only checks or any Go further task. Those need a key, and so do the "Now break it" runs in labs 01 and 05.

Each lab keeps its recordings in its `fixtures/` folder. A replay run prints `REPLAY: replies were recorded on 2026-11-27; your requests are real and are checked.` once for each recording it opens. On a live run, Claude words things differently and can take a different number of calls.

Next, open [labs/01-first-call/README.md](labs/01-first-call/README.md), set `PREDICTION` at the top of `starter.py`, and work through the TODOs. Check your work with:

```bash
uv run python labs/01-first-call/check.py
```

If the labs won't install on your laptop, try a GitHub Codespace. `.devcontainer/` sets one up, though nobody has tested it yet.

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

Labs 01 to 03 (Part 1) use only the plain Messages API. Labs 04 to 06 (Part 2) add async code and subprocesses, and lab 06 uses a feature that runs on Anthropic's side.

Labs 01 to 06 each hold `README.md` (the lab sheet), `starter.py` (with numbered TODOs), `solution.py`, `check.py`, `quickref.md`, and `fixtures/` (the recordings for replay). Lab 00 has only its sheet and a `check.py`. Lab 04 adds its two servers and `peek_server.py`, and lab 06 adds the skill folder, `little-pika-returns/`. All six sheets have the same thirteen parts in the same order ([LAB_SPEC.md section 2.2](LAB_SPEC.md#22-lab-sheet-sections-in-this-order)).

**Have one hour?** Do lab 00 as pre-work, then labs 01 and 02, then run the demo.

## The demo

`demo/demo.py` follows one customer, Sam Okafor (C-200), through all six labs. His order number carries into a second call because your code sends it again, then Claude looks up the order's status, finds his boot size in memory in a new session, answers the same question over MCP and through an agent, and finally refuses a return the shop's rules don't allow. Each step runs that lab's `solution.py`. Before each one, the demo prints a line for the presenter to say and waits for Enter.

```bash
uv run python demo/demo.py --replay         # no key and no network: the replies were recorded on 2026-11-27
uv run python demo/demo.py                  # live; about $0.22 a run at list prices
uv run python demo/demo.py --no-pause       # without waiting for Enter
uv run python demo/demo.py --steps 4 5 6    # only some steps
```

Each step says whether its replies are live or recorded. If a step fails, it prints why and the demo moves on. `demo/fixtures/` holds one recording per step, made on 2026-11-27.

## How it runs

* **Python and uv.** One `pyproject.toml`, one `uv.lock`, Python 3.12 from `.python-version`. Always run through `uv run`.
* **Model.** `claude-opus-5-5` unless you set `LAB_MODEL`.
* **Providers.** `LAB_PROVIDER=anthropic` (the default) or `bedrock`. The Bedrock path uses `AnthropicBedrockMantle` and was written from the Amazon Bedrock documentation. It has not been run against a live AWS account. Lab 06 needs Skills and code execution, which Amazon Bedrock does not offer.
* **Three modes.** Live (the default) calls the API, through your `HTTPS_PROXY` if you set one. `--replay` (or `LAB_REPLAY=1`) answers from `fixtures/` with no key and no network. `LAB_RECORD=1` calls the API and saves what came back.
* **labkit.** A small shared package for the code every lab would otherwise repeat, such as the client factory, the checkpoint helper, the setup doctor, and record and replay. You don't need to open it to follow a lab.

`labkit.make_client()` returns a real `anthropic.Anthropic` client. In replay, it gets a custom HTTP transport that answers each request from a recording instead of the network. The SDK still validates parameters, serializes the request, and parses the response. The checks read the requests your code actually sent, so replay still tests your work, and an SDK release that breaks a lab fails in replay too. Lab 05's Agent SDK drives a Claude Code subprocess, so its replay feeds a recorded message stream through the SDK's `Transport` interface instead. That tests the SDK's parser but not Claude Code. See [LAB_SPEC.md section 5.3](LAB_SPEC.md#53-record-and-replay-design).

Most of the repository's own tests replay hand-written cassettes from `tests/fixtures/`, so each test controls its replies. Those runs say their replies were written by hand. A lab's own `fixtures/` folder holds only real recordings, never edited.

## Make targets and the commands behind them

Most Windows machines have no `make`, so each target is also a command you can type.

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

The replay pass in `make check` answers from the recordings in `labs/*/fixtures/`. A lab with no recording fails it. `make check-starters` checks your own `starter.py` files the same way, so it passes only after you've set every prediction and finished every TODO. For the repository's own tests, `scripts/run_labs.py --hand-written` lets a lab with no recording replay the hand-written cassettes in `tests/fixtures/labs`, and the run says so.

`make test` and `make check` are for maintainers. Their tests expect every `starter.py` as shipped, so once you edit a lab's starter, its tests are skipped and the run tells you why. To check your own work, run the lab's `check.py` or `make check-starters`.

`make verify-failures` triggers each offline failure in the sheets' "If it fails" tables, checks that the sheet quotes the real message, and writes `docs/captured-failures.md`. It lists the rows that need the live API but doesn't run them.

## Verification status

<!-- Update this section after every re-recording. Mark nothing as run until it has run, and say where a number is an estimate. -->

The labs have had one live run, on one machine. Here's what that run and the offline checks covered, and what hasn't been tested.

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
| A second live run, or a second machine | **Not run.** Model behavior can change between runs. Claude picks which tools to call and how many calls an answer takes, and words every reply afresh. Lab 02's call count and lab 03's pass rate over 20 runs are not measured |
| The starters, live | **Not run.** The live run checked each lab's `solution.py`. The starters are tested offline: every partial state against hand-written replies, and each finished starter against its lab's recording |
| The "Now break it" and Go further steps | **Not run** live. Lab 06's "Now break it" is the one exception: its off-topic question is part of the recorded run |
| The doctor's `--live` check | **Not run** |
| The failure rows that need the API | **Not triggered.** In the sheets' failure tables, 40 rows are still marked expected, not yet observed, and 3 more need the API or the network. The live run triggered none of them |
| Windows (`.env` encoding, console encoding, PowerShell commands) | **Not run** |
| The Codespace (`.devcontainer/`) | **Not tested** |
| Amazon Bedrock | Written from the documentation. **Not run** against a live AWS account |
| Replay on Windows | **Not run.** Lab 03's recorded requests hold folder sizes from the recording machine's disk, and other file systems report other sizes. Replay ignores that column when it compares requests. The GitHub Actions rows above cover Linux |
| Times in this repository | **Estimates** until a pilot with learners measures them |
| Costs in dollars | **Estimates**, computed from the measured tokens below at list prices, not from a bill |

### Measured token usage

Measured on 2026-11-27, one run. These are the `usage` counts from each response while `make verify-live` ran each lab's `check.py --solution` once, summed from the recordings in `labs/*/fixtures/` and, for the demo, `demo/fixtures/`. Output tokens include thinking tokens. Another run can differ.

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

Lab 05's numbers come from the `usage` object of Claude Code's result message and count its three requests on `claude-opus-5-5`. That message also reports 1,194 input tokens and 224 output tokens on `claude-haiku-5-5`, a model the lab's code never names. Those aren't in the table.

Lab 06's two requests are its two questions. The skill upload and delete report no tokens, and container time is billed separately.

The dollar column multiplies the measured tokens by the Opus 5.5 list prices in [docs/research-notes.md](docs/research-notes.md), section 2: $4 per million input tokens, $20 per million output tokens, $5 per million for a five-minute cache write, and $0.20 per million for a cache read. [LAB_SPEC.md section 5.8](LAB_SPEC.md#58-cost-summary-estimates) has the same counts with thinking and cache columns, and the demo step by step.

### Re-recording

For maintainers. The recordings are real API traffic, never edited by hand. Make them again when a lab's code or prompts change, or when a new model becomes the default.

1. Export a key in your shell. `.env` isn't enough, because `make verify-live` and `scripts/run_labs.py` read the environment. bash `export ANTHROPIC_API_KEY=...`, PowerShell `$env:ANTHROPIC_API_KEY="..."`. Use a workspace with a low spend limit if you can. Lab 06 and the demo delete the skills they upload when they record, so the run leaves none behind. The run of 2026-11-27 also set `LAB_CLEANUP=1`, which asks a live run to do the same.
2. Run `make verify-live`. It records every lab, keeping a new recording only when that lab's checks pass, then replays everything with `LAB_REPLAY_STRICT=1`. It does the same for the demo, keeping a step's recording only when the step finished. Without `make`, use the commands in the table above.
3. Run `make check` and `make verify-failures` against the new recordings. A new run words its replies differently, and Claude can pick another file name or another number of calls, so update what the sheets quote from the recording, plus this section's dates and token table.
4. Commit the new `labs/*/fixtures/*.json` and `demo/fixtures/*.json`.

One such run costs about $0.47 at list prices, about $0.25 for the labs and $0.22 for the demo, more if a lab has to be rerun.

## The nightly freshness run

[`.github/workflows/nightly.yml`](.github/workflows/nightly.yml) runs every night and on demand. It notes the locked versions, upgrades every dependency to its newest release, runs labkit's offline tests, then replays every lab's solution from `labs/*/fixtures/` with no secret. If the repository has an `ANTHROPIC_API_KEY` secret, it also runs the labs live on Mondays and on manual runs, and only that step sees the key. A live pass costs about $0.25.

It also checks that every quick reference was verified against the docs in the last 30 days. The quick references are dated 2026-11-27, so verify and re-date them by 2026-12-27, or the check fails from 2026-12-28. On a failure, the run opens or comments on one issue, `Nightly freshness run is failing`, and closes it on the next green run.

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs the offline checks on pushes and pull requests. GitHub disables scheduled workflows after 60 days without repository activity, so check the Actions tab if the nightly run stops appearing.

## How this was built

Andrew Yu built these labs with [Claude Code](https://claude.com/claude-code), Anthropic's AI coding tool. Under his direction, Claude Code drafted the specification from the current documentation and wrote the code and tests. Two more Claude Code passes reviewed the work, one as a technical trainer and one for platform accuracy against the installed packages and docs. The labs were built and tested offline, then run once against the live API on 2026-11-27. A full read before publishing, on 2026-11-28, led to the changes in [LAB_SPEC.md section 8](LAB_SPEC.md#8-pre-publish-read-2026-11-28). [docs/research-notes.md](docs/research-notes.md) lists the sources the labs depend on.

## License

MIT. See [LICENSE](LICENSE). The SDKs the labs install are licensed by their authors.
