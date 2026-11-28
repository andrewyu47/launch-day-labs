"""Lab 06: package know-how as a skill. This is the finished file.

Run it:    uv run python labs/06-skills/solution.py
Ask more:  uv run python labs/06-skills/solution.py "Can I return the headlamp from PK-1005?"
Clean up:  uv run python labs/06-skills/solution.py --delete
Check it:  uv run python labs/06-skills/check.py --solution

The lab sheet is README.md in this folder. A question of your own needs a key. With
--replay the replies come from the recordings in fixtures/, and no key is needed.
"""

PREDICTION = ""  # the solution carries no prediction; yours goes in starter.py

import argparse
import os
import sys
from pathlib import Path

import anthropic
from anthropic.lib import files_from_dir

import labkit
from labkit import make_client, model, shop

FIXTURES = {  # what --replay answers from: one recording per step
    "upload": Path(__file__).parent / "fixtures" / "lab06-upload.json",
    "returns": Path(__file__).parent / "fixtures" / "lab06-returns.json",
    "offtopic": Path(__file__).parent / "fixtures" / "lab06-offtopic.json",
}
MAX_TOKENS = 16000  # a cap, not a target: thinking and the answer both count toward it
SKILL_DIR = Path(__file__).parent / "little-pika-returns"  # the folder that holds SKILL.md
SKILL_ID_FILE = Path(__file__).parent / ".skill_id"  # live runs keep the skill's id here, so you keep one skill
QUESTION = "Hi, this is Rosa. On order PK-1001 I'd like to return the tent and the stove. Can I?"
OFF_TOPIC = "Do you sell gift cards?"
CODE_EXECUTION = {"type": "code_execution_20250825", "name": "code_execution"}
BEDROCK_REFUSAL = (
    "Lab 06 cannot run with LAB_PROVIDER=bedrock: Agent Skills and code execution are not available on "
    "Amazon Bedrock. Remove LAB_PROVIDER from .env and from your shell (bash: unset LAB_PROVIDER, "
    "PowerShell: Remove-Item Env:LAB_PROVIDER) to run this lab on the Claude API."
)

# TODO 1, finished. In the starter you write this line into little-pika-returns/SKILL.md.
# This file writes it into the copy of SKILL.md that it uploads, so the finished lab runs
# the same whether or not you have written yours.
DESCRIPTION = (
    "Decide whether a Little Pika Gear Co. order item can be returned, and draft the reply to the customer. "
    "Use when a customer asks to return, refund, or exchange something they bought."
)


def refuse_on_bedrock() -> None:
    """Provided. Stop before anything touches client.skills, which the Amazon Bedrock client does not have.

    Replay is allowed: it always answers with the Claude API's client.
    """
    if labkit.provider() == "bedrock" and labkit.mode() != "replay":
        raise SystemExit(BEDROCK_REFUSAL)


def refresh_snapshot() -> None:
    """Provided. Copy the shop's data files (labkit/data/*.json) into the skill folder's data/.

    A lab shortcut: the container has no network, so the skill carries its own copy of the
    data. In production the order data comes from a tool call and is handed to the script.
    """
    for source in sorted(shop.DATA_DIR.glob("*.json")):
        target = SKILL_DIR / "data" / source.name
        if not target.exists() or target.read_bytes() != source.read_bytes():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())


def skill_files() -> list:
    """Provided. What the upload sends: every file in SKILL_DIR as a (path, bytes) pair.

    files_from_dir() names each file from the folder's parent, such as
    little-pika-returns/SKILL.md. Dotfiles and __pycache__ folders are left out.
    In this file the copy of SKILL.md also gets DESCRIPTION (TODO 1, finished).
    """
    files = [
        (path, data)
        for path, data in files_from_dir(SKILL_DIR)
        if not any(part.startswith(".") or part == "__pycache__" for part in Path(path).parts)
    ]
    skill_md = f"{SKILL_DIR.name}/SKILL.md"
    return sorted((path, with_description(data) if path == skill_md else data) for path, data in files)


def with_description(skill_md: bytes) -> bytes:
    """Return SKILL.md with DESCRIPTION written into its frontmatter: TODO 1, finished."""
    lines = skill_md.decode("utf-8").splitlines(keepends=True)
    for number, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            break  # the end of the frontmatter
        if line.startswith("description:"):
            lines[number] = f'description: "{DESCRIPTION}"\n'
            break
    return "".join(lines).encode("utf-8")


def skill_description(files: list) -> str:
    """Provided. The description in the frontmatter of the SKILL.md about to be uploaded.

    An empty description means TODO 1 is still open, so this stops before anything is uploaded.
    """
    text = dict(files).get(f"{SKILL_DIR.name}/SKILL.md", b"").decode("utf-8")
    frontmatter = text.split("---", 2)[1] if text.startswith("---") else ""
    for line in frontmatter.splitlines():
        if line.startswith("description:"):
            value = line.partition(":")[2].strip()
            if value[:1] in ('"', "'"):
                value = value[1:].partition(value[0])[0]  # a quoted value ends at its closing quote
            else:
                value = value.partition(" #")[0]  # an unquoted value ends where a comment starts
            if value.strip():
                return value.strip()
    # TODO 1 is not in this file. Open little-pika-returns/SKILL.md and write the description there.
    raise NotImplementedError(
        "TODO 1: write the description in little-pika-returns/SKILL.md: "
        "what the skill does and when Claude should use it"
    )


def upload_skill(client) -> str:
    """Provided. Upload the skill folder and return the skill's id.

    Bookkeeping, so that you keep one skill and not one per run: a live run saves the id in
    .skill_id and later live runs upload a new version of the same skill. Record and replay
    always create, so a recording never depends on a file left on this machine.
    """
    refuse_on_bedrock()
    files = skill_files()
    skill_description(files)  # stops here while TODO 1 is open, before anything is uploaded
    saved = SKILL_ID_FILE.read_text().strip() if labkit.mode() == "live" and SKILL_ID_FILE.exists() else ""
    if saved:
        try:
            version = client.skills.versions.create(saved, files=files)
            print(f"[skills] uploaded a new version of {SKILL_DIR.name} to {saved} (version {version.id})")
            return saved
        except anthropic.NotFoundError:
            SKILL_ID_FILE.unlink()  # that skill was deleted on the server, so create a new one
    learner = os.environ.get("LAB_LEARNER", "").strip()
    skill = client.skills.create(files=files, **({"display_name": f"little-pika-returns {learner}"} if learner else {}))
    if labkit.mode() == "live":
        SKILL_ID_FILE.write_text(skill.id)
    print(f"[skills] uploaded {SKILL_DIR.name} as {skill.id} (version {skill.latest_version_id})")
    return skill.id


def stop_unless_expected(response) -> None:
    """Provided. Stop with a clear message unless Claude finished (end_turn) or paused a long turn (pause_turn)."""
    if response.stop_reason not in ("end_turn", "pause_turn"):
        raise RuntimeError(
            f"Claude stopped with stop_reason {response.stop_reason!r}. This lab finishes on 'end_turn' and "
            "resends on 'pause_turn', so it stops here instead of printing a partial answer. "
            "'refusal' means Claude declined; 'max_tokens' means the reply was cut off at MAX_TOKENS."
        )


def collect(response, commands: list, stdout: list) -> None:
    """Provided. Note what Claude ran in the container and what it printed.

    code_execution_20250825 runs bash (server_tool_use named bash_code_execution) and a file
    viewer and editor (text_editor_code_execution). Newer versions of the tool add a Python
    path named code_execution, which is collected too, in case you swap the version.
    """
    for block in response.content:
        if block.type == "server_tool_use":
            if block.name == "bash_code_execution":
                commands.append(str(block.input.get("command", "")))
            elif block.name == "text_editor_code_execution":
                commands.append(f"{block.input.get('command', 'view')} {block.input.get('path', '')}".strip())
            elif block.name == "code_execution":
                commands.append(str(block.input.get("code", "")))
        elif block.type in ("bash_code_execution_tool_result", "code_execution_tool_result"):
            printed = getattr(block.content, "stdout", None)  # an error result has no stdout
            if printed:
                stdout.append(printed)


def final_text(response) -> str:
    """Provided. Claude's answer: the text after its last container step.

    Blocks are picked by type, never by position, because a reply may or may not start with
    a thinking block. Text written before a container step is a progress note, such as
    "I'll check the policy", so it is left out when text follows the last step.
    """
    texts, after_last_step = [], []
    for block in response.content:
        if block.type == "text":
            texts.append(block.text)
            after_last_step.append(block.text)
        elif block.type == "server_tool_use" or block.type.endswith("_tool_result"):
            after_last_step = []
    return "".join(after_last_step or texts).strip()


def ask_with_skill(client, skill_id: str, question: str = QUESTION, max_continuations: int = 5) -> dict:
    """Ask one question with the skill attached. Return the answer and what ran in the container."""
    messages = [{"role": "user", "content": question}]
    skills = [{"type": "custom", "skill_id": skill_id, "version": "latest"}]
    container = {"skills": skills}
    commands, stdout, api_calls = [], [], 0
    for _ in range(max_continuations + 1):
        response = client.messages.create(
            model=model(),
            max_tokens=MAX_TOKENS,
            container=container,
            tools=[CODE_EXECUTION],
            messages=messages,
        )
        api_calls += 1
        stop_unless_expected(response)
        collect(response, commands, stdout)
        if response.stop_reason != "pause_turn":
            break
        # A long server-side turn paused. Send it back unchanged and Claude carries on from there.
        messages.append({"role": "assistant", "content": response.content})
        # Without the container id, the next request runs in a new container and earlier files are gone.
        container = {"id": response.container.id, "skills": skills}
    return {  # keep this: check.py reads every value
        "answer": final_text(response),
        "commands": commands,
        "stdout": stdout,
        "api_calls": api_calls,
        "container_id": response.container.id if response.container else None,
        "stop_reason": response.stop_reason,
    }


def delete_skill(client, skill_id: str = "") -> None:
    """Provided. Delete the skill and forget its id. Deleting a skill deletes every version of it.

    With no skill_id it deletes the one a live run saved in .skill_id.
    """
    saved = SKILL_ID_FILE.read_text().strip() if SKILL_ID_FILE.exists() else ""
    skill_id = skill_id or saved
    if labkit.mode() == "replay":
        later = f" Run without --replay to delete {saved}, which a live run saved in .skill_id." if saved else ""
        print(f"[skills] nothing to delete in replay: no skill was created.{later}")
        return
    if not skill_id:
        print("[skills] nothing to delete: .skill_id holds no skill id")
        return
    refuse_on_bedrock()
    try:
        client.skills.delete(skill_id)
        print(f"[skills] deleted {skill_id} and every version of it")
    except anthropic.NotFoundError:
        print(f"[skills] {skill_id} was already deleted")
    if saved == skill_id:
        SKILL_ID_FILE.unlink()


def show(result: dict) -> None:
    """Provided. Print what Claude ran in the container, then its answer."""
    for command in result["commands"] or ["(no commands)"]:
        first, _, rest = command.strip().partition("\n")
        print(f"[container] {first}" + (" ..." if rest else ""))
    if result["stop_reason"] == "pause_turn":
        print("Claude was still working when this run stopped resending. Raise max_continuations and run again.")
    print(result["answer"])


def main(argv: list[str]) -> dict:
    """Provided. Upload the skill, ask the return question, then the off-topic one, and print what ran."""
    parser = argparse.ArgumentParser(description="Lab 06: upload a skill, then ask the shop assistant with the skill attached.")
    parser.add_argument("question", nargs="?", help="a question of your own (live runs only)")
    parser.add_argument("--question", dest="question_flag", metavar="QUESTION", help="the same, as a flag")
    parser.add_argument("--delete", action="store_true", help="delete the uploaded skill, then stop")
    args, _ = parser.parse_known_args(argv)  # leaves labkit's --replay flag alone
    refuse_on_bedrock()

    if args.delete:
        # Replay never creates a skill, so deleting needs no client and no recording.
        delete_skill(None if labkit.mode() == "replay" else make_client(FIXTURES["upload"]))
        return {"skill_id": None, "answers": {}}

    steps = [("returns", QUESTION), ("offtopic", OFF_TOPIC)]
    own = (args.question_flag or args.question or "").strip()
    if own == OFF_TOPIC:
        steps = [("offtopic", OFF_TOPIC)]  # the off-topic question has a recording of its own
    elif own and labkit.mode() == "live":
        steps = [("returns", own)]
    elif own:
        if labkit.mode() == "replay":
            print("Replay answers only the recorded question. Run without --replay to ask your own.")
        steps = [("returns", QUESTION)]

    refresh_snapshot()
    skill_description(skill_files())  # stops here while TODO 1 is open, before any client is made
    uploader = make_client(FIXTURES["upload"])
    skill_id = upload_skill(uploader)
    answers = {}
    try:
        for step, question in steps:
            if step == "offtopic" and len(steps) > 1:
                print("--- off-topic question ---")
            print("Server-side steps take time. In the run recorded on 2026-11-27 each question came back within about 12 seconds. Allow a minute or more (an estimate).")
            answers[step] = ask_with_skill(make_client(FIXTURES[step]), skill_id, question)
            show(answers[step])
    finally:
        if os.environ.get("LAB_CLEANUP", "").strip() == "1" or labkit.mode() == "record":
            delete_skill(uploader, skill_id)  # nightly runs and recordings never leave a skill behind
    return {"skill_id": skill_id, "answers": answers}


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except NotImplementedError as todo:
        # An open TODO stops the run here and names itself, with no traceback to read.
        raise SystemExit(f"NOT YET: {todo} (did you save the file?)") from None
    except labkit.replay.ReplayError as no_recording:
        # --replay was asked for, and this step's recording is missing.
        raise SystemExit(str(no_recording)) from None
