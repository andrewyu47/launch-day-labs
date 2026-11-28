"""Checkpoints for lab 06.

    uv run python labs/06-skills/check.py              # check starter.py
    uv run python labs/06-skills/check.py --only 1     # checkpoint 1 only: no API call, no key
    uv run python labs/06-skills/check.py --solution   # check the reference
    uv run python labs/06-skills/check.py --replay     # no key: answer from the recordings

Checkpoint 1 reads the skill folder and runs its script on this machine. The others make
the lab's API calls once each, in this order: the upload (fixtures/lab06-upload.json), the
return question (lab06-returns.json), and the off-topic question (lab06-offtopic.json).
Every check reads what your code really sent and what came back, which labkit keeps a
copy of in every mode.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from labkit import Checks, captured_requests, expect, make_client, mode, model, provider, shop
from labkit.replay import ReplayError

MARKER = "Pika return procedure v1"  # a phrase that appears only in the body of SKILL.md
MAX_UPLOAD_BYTES = 30 * 1024 * 1024  # the Skills API's limit for one upload, all files together
GROUND_TRUTH = [  # LAB_SPEC.md section 3.2: order, SKU, and whether the shop's rules allow the return
    ("PK-1001", "TENT-2P-FERN", True),
    ("PK-1001", "STOVE-CAN-MINI", False),
    ("PK-1003", "JKT-RAIN-M-BLU", False),
    ("PK-1005", "HDLP-300", False),
    ("PK-1005", "BOOT-HIKE-10W", True),
    ("PK-1002", "PAD-INS-R4", False),
]
TODO_1 = (
    "TODO 1: write the description in little-pika-returns/SKILL.md: "
    "what the skill does and when Claude should use it"
)
SAMPLING = ("temperature", "top_p", "top_k")


def read_frontmatter(text: str) -> tuple[dict, str]:
    """Parse the `key: value` lines between the two --- lines at the top of SKILL.md. Return them and the body."""
    expect(text.startswith("---"), "SKILL.md must start with a line that holds only ---")
    parts = text.split("---", 2)
    expect(len(parts) == 3, "the frontmatter in SKILL.md has no closing --- line")
    fields = {}
    for line in parts[1].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        expect(":" in line and not line[0].isspace(), f"this frontmatter line is not `key: value`: {line.strip()!r}")
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if value[:1] in ('"', "'"):
            inner, closing, rest = value[1:].partition(value[0])
            expect(closing, f"the value of {key} opens a quote and never closes it")
            expect(not rest.strip() or rest.strip().startswith("#"), f"the value of {key} has text after its closing quote")
            value = inner
        else:
            value = value.partition(" #")[0].strip()
            expect(value not in (">", "|", ">-", "|-"), f"keep the value of {key} on one line")
            expect(
                ": " not in value,
                f"the value of {key} holds a colon followed by a space, which YAML reads as a new key. "
                "Put the whole value in double quotes",
            )
        fields[key] = value.strip()
    return fields, parts[2]


def json_lines(printed: list) -> list:
    """Every line of container output that parses as a JSON object."""
    rows = []
    for text in printed:
        for line in text.splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def messages_requests() -> list:
    """The body of every Messages request sent so far. The upload goes to /v1/skills and is left out."""
    return [r["body"] for r in captured_requests() if r["path"].split("?")[0] == "/v1/messages" and isinstance(r["body"], dict)]


def first_line(command: str) -> str:
    lines = command.strip().splitlines()
    return lines[0] + (" ..." if len(lines) > 1 else "") if lines else command


def main() -> int:
    checks = Checks(lab="06")
    module = checks.load()
    predicted = checks.prediction(module)
    state: dict = {}

    # TODO 1 lives in SKILL.md, not in starter.py, so checkpoint 1's NOT YET line names that file.
    lab_file, checks.target = checks.target, module.SKILL_DIR / "SKILL.md"
    with checks.checkpoint(1, "The folder is a valid skill", offline=True) as run:
        if run:
            module.refresh_snapshot()
            files = module.skill_files()
            paths = [path for path, _ in files]
            folders = {path.split("/")[0] for path in paths}
            expect(len(folders) == 1, f"skill_files() must hold one top-level folder, and it holds {sorted(folders)}")
            folder = folders.pop()
            expect(
                f"{folder}/SKILL.md" in paths,
                "skill_files() holds no SKILL.md at the top of the skill folder. "
                "Upload the folder that holds SKILL.md, not its parent: files_from_dir(SKILL_DIR)",
            )
            hidden = [p for p in paths if any(part.startswith(".") or part == "__pycache__" for part in p.split("/"))]
            expect(not hidden, f"skill_files() would upload {hidden[0] if hidden else ''}; leave out dotfiles and __pycache__")
            size = sum(len(data) for _, data in files)
            expect(size < MAX_UPLOAD_BYTES, f"the skill folder is {size:,} bytes; one upload must stay under 30 MB")

            fields, body = read_frontmatter(dict(files)[f"{folder}/SKILL.md"].decode("utf-8"))
            name = fields.get("name", "")
            expect(
                re.fullmatch(r"[a-z0-9-]{1,64}", name),
                f"name is {name!r}; it must be 1 to 64 characters of lowercase letters, digits, and hyphens",
            )
            expect("anthropic" not in name and "claude" not in name, f"name is {name!r}; it cannot contain 'anthropic' or 'claude'")
            expect(
                name == folder,
                f"name is {name!r} and the folder is {folder!r}. Keep them the same: the container puts the skill at /skills/<name>/",
            )
            expect(MARKER in body, f"the body of SKILL.md no longer holds the line '{MARKER}'. Checkpoint 2 looks for it, so put it back")
            description = fields.get("description", "")
            if not description:
                raise NotImplementedError(TODO_1)
            expect(len(description) <= 1024, f"the description is {len(description):,} characters; the limit is 1,024")
            expect("<" not in description and ">" not in description, "the description cannot contain < or >")
            checks.wording(
                re.search(r"use when|when a customer", description, re.IGNORECASE),
                "the description does not say when to use the skill; try a sentence that starts with 'Use when'",
            )

            script = module.SKILL_DIR / "scripts" / "check_return.py"
            for order_id, sku, eligible in GROUND_TRUTH:
                truth = shop.return_eligibility(order_id, sku)
                expect(truth.get("eligible") is eligible, f"the shop data changed: {order_id} {sku} is now {truth}")
                done = subprocess.run([sys.executable, str(script), order_id, sku], capture_output=True, text=True, timeout=60)
                rows = json_lines([done.stdout])
                expect(rows, f"check_return.py {order_id} {sku} printed no JSON line: {(done.stderr or done.stdout).strip()[:200]!r}")
                row = rows[-1]
                expect(
                    {key: row.get(key) for key in truth} == truth,
                    f"check_return.py says {row} for {order_id} {sku}, and the shop's rules say {truth}",
                )
            state["valid"] = True
    checks.target = lab_file

    # Checkpoints 2 to 6 call the API. They need checkpoint 1 to pass, unless --only leaves it out.
    wanted = [n for n in range(2, 7) if not checks.only or n in checks.only]
    checked_1 = not checks.only or 1 in checks.only
    clients: dict = {}
    if wanted and (state.get("valid") or not checked_1):
        if provider() == "bedrock" and mode() != "replay":
            print(module.BEDROCK_REFUSAL)
            checks.finish()
            return 2
        try:
            clients = {step: make_client(path) for step, path in module.FIXTURES.items()}
        except ReplayError as no_recording:
            # --replay was asked for, and a recording this lab answers from is missing.
            print(no_recording, file=sys.stderr)
            numbers = "2 to 6" if len(wanted) == 5 else ", ".join(str(n) for n in wanted)
            print(f"Checkpoint{'s' if len(wanted) > 1 else ''} {numbers} did not run: replay has no recording to answer from.")
            checks.finish()
            return 1

    def uploaded() -> str:
        if "skill_id" not in state:
            state["skill_id"] = module.upload_skill(clients["upload"])
        return state["skill_id"]

    def returns_run() -> dict:
        if "returns" not in state:
            skill_id = uploaded()
            state["returns"] = module.ask_with_skill(clients["returns"], skill_id)
        return state["returns"]

    def offtopic_run() -> dict:
        if "offtopic" not in state:
            skill_id = uploaded()
            state["offtopic"] = module.ask_with_skill(clients["offtopic"], skill_id, module.OFF_TOPIC)
        return state["offtopic"]

    try:
        with checks.checkpoint(2, "Prediction check", needs=(1,)) as run:
            if run:
                skill_id = uploaded()
                result = returns_run()
                sent = messages_requests()
                expect(sent, "ask_with_skill() returned without sending a Messages request")
                container = sent[0].get("container")
                attached = (container.get("skills") or []) if isinstance(container, dict) else []
                expect(
                    any(skill.get("type") == "custom" and skill.get("skill_id") == skill_id for skill in attached),
                    "your Messages request did not attach the skill. Pass container=container, "
                    "the dict ask_with_skill() builds with the skill's type, id, and version",
                )
                expect(
                    any(str(tool.get("type", "")).startswith("code_execution_") for tool in sent[0].get("tools") or []),
                    "your Messages request did not offer the code execution tool, so Claude had no way to open the skill. "
                    "Pass tools=[CODE_EXECUTION]",
                )
                commands = result["commands"]
                opened = next((command for command in commands if "SKILL.md" in command), None)
                expect(opened, f"Claude never opened SKILL.md. The container ran {len(commands)} commands: {commands}")
                expect(
                    any("little-pika-returns" in command for command in commands),
                    f"no container command names the little-pika-returns folder: {commands}",
                )
                expect(
                    any("check_return.py" in command for command in commands),
                    f"Claude opened the skill and never ran scripts/check_return.py: {commands}",
                )
                for number, body in enumerate(sent, start=1):
                    # Assistant turns are Claude's own output, sent back after a pause_turn. They can hold
                    # what the container printed, SKILL.md included, so only the rest of the request counts.
                    yours = {key: value for key, value in body.items() if key != "messages"}
                    yours["messages"] = [m for m in body.get("messages", []) if m.get("role") != "assistant"]
                    expect(
                        MARKER not in json.dumps(yours),
                        f"Messages request {number} holds the text of SKILL.md. Send the skill's id in container= "
                        "and nothing from the skill folder",
                    )
                checks.reveal(
                    predicted,
                    "c",
                    "your Messages requests carried the skill id, and your code never sent the SKILL.md text; "
                    f"Claude opened SKILL.md with: {first_line(opened)}",
                )

        with checks.checkpoint(3, "The script decided, not the prompt", needs=(2,)) as run:
            if run:
                rows = json_lines(returns_run()["stdout"])

                def printed(sku: str, eligible: bool) -> bool:
                    return any(
                        row.get("order_id") == "PK-1001" and row.get("sku") == sku and row.get("eligible") is eligible
                        for row in rows
                    )

                expect(
                    printed("TENT-2P-FERN", True),
                    f"no line of script output says TENT-2P-FERN on PK-1001 can be returned. The container printed {len(rows)} JSON lines",
                )
                expect(
                    printed("STOVE-CAN-MINI", False),
                    f"no line of script output says STOVE-CAN-MINI on PK-1001 cannot be returned. The container printed {len(rows)} JSON lines",
                )

        with checks.checkpoint(4, "The answer matches the shop's rules", needs=(3,)) as run:
            if run:
                result = returns_run()
                expect(result["stop_reason"] == "end_turn", f"the last response stopped with {result['stop_reason']!r}, not 'end_turn'")
                expect(result["answer"], "the last response held no text")
                answer = result["answer"].lower()
                checks.wording("tent" in answer, "the answer does not mention the tent")
                checks.wording("stove" in answer, "the answer does not mention the stove")
                checks.wording(re.search(r"\bused\b", answer), "the answer does not say the stove has been used")

        with checks.checkpoint(5, "Closed when not needed", needs=(2,)) as run:
            if run:
                touched = [command for command in offtopic_run()["commands"] if "SKILL.md" in command]
                checks.wording(
                    not touched,
                    f"Claude opened SKILL.md for a question that is not about returns: {first_line(touched[0]) if touched else ''}",
                )

        with checks.checkpoint(6, "Request hygiene", needs=(2,)) as run:
            if run:
                returns_run()
                sent = messages_requests()
                expect(sent, "no Messages request was captured")
                for number, body in enumerate(sent, start=1):
                    expect(body.get("model") == model(), f"Messages request {number} sent model {body.get('model')!r}; use model(), which is {model()!r}")
                    for key in SAMPLING:
                        expect(key not in body, f"Messages request {number} sent {key}. Delete it: the API returns a 400 for {', '.join(SAMPLING)}")
                    turns = [m for m in body.get("messages", []) if m.get("role") == "assistant"]
                    expect(
                        all(isinstance(turn.get("content"), list) for turn in turns),
                        f"Messages request {number} rewrote an assistant turn as text; send response.content back unchanged",
                    )
                    if turns:
                        container = body.get("container")
                        expect(
                            isinstance(container, dict) and container.get("id"),
                            f"Messages request {number} continues a paused turn without the container id, so it would run in a new container",
                        )
    finally:
        if (os.environ.get("LAB_CLEANUP", "").strip() == "1" or mode() == "record") and state.get("skill_id"):
            module.delete_skill(clients["upload"], state["skill_id"])  # nightly runs and recordings never leave a skill behind

    return checks.finish()


if __name__ == "__main__":
    raise SystemExit(main())
