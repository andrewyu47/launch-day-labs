"""Lab 01: your first Messages API call. This is the file you work in.

    uv run python labs/01-first-call/starter.py     run your work
    uv run python labs/01-first-call/check.py       check your work

The shop, Little Pika Gear Co., is invented, and so are its orders.
The lab sheet is README.md in this folder. Make your prediction first.
"""

PREDICTION = ""  # set to "a", "b" or "c" before you run check.py

import argparse
import os
import sys
from pathlib import Path

from labkit import make_client, model

FIXTURE = Path(__file__).parent / "fixtures" / "lab01.json"  # what --replay answers from
MAX_TOKENS = 16000  # a cap, not a target: thinking counts toward it, and you pay only for what Claude writes
SYSTEM = (
    "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
    "Answer in two or three short sentences.\n"
    "If you cannot find something, say so and ask for the order id."
)
FIRST = "Hi, my order number is PK-1002. Please keep it in mind."
FOLLOW_UP = "What was my order number?"


def stop_unless_expected(response) -> None:
    """Provided. Raise unless Claude finished its answer (stop_reason "end_turn")."""
    if response.stop_reason == "end_turn":
        return
    reasons = {
        "refusal": "Claude declined the request.",
        "max_tokens": "The reply was cut off at MAX_TOKENS before it finished.",
        "model_context_window_exceeded": "The conversation no longer fits in the model's context window.",
    }
    why = reasons.get(response.stop_reason, "This lab has no case for that value.")
    raise RuntimeError(f"Claude stopped with stop_reason={response.stop_reason!r}. {why}")


def reply_text(response) -> str:
    """Provided. Return the text of a reply.

    A reply is a list of content blocks, and the first block is not always text:
    Claude decides on each request whether to think first. So this picks blocks
    by type and never reads response.content[0]. It checks stop_reason first, so
    a refusal or a cut-off reply stops here instead of passing for an answer.
    """
    stop_unless_expected(response)
    return "".join(block.text for block in response.content if block.type == "text")


def block_types(response) -> list[str]:
    """Provided. The type of each content block, in order: ["thinking", "text"] or ["text"]."""
    return [block.type for block in response.content]


def ask(client, messages: list) -> tuple[str, object]:
    """Send `messages` to Claude in one call. Return the reply's text and the whole response."""
    # TODO 1: make one call to the Messages API with the model, the token cap, the system
    #         prompt, and the messages. Return the reply's text and the response, in that order.
    raise NotImplementedError("TODO 1: make one Messages API call in ask() and return the text and the response")


def forgetful(client, follow_up: str = FOLLOW_UP) -> dict:
    """Provided. Two separate calls. Call 2 sends the follow-up question and nothing else."""
    ask(client, [{"role": "user", "content": FIRST}])  # call 1 tells Claude the order number

    second = [{"role": "user", "content": follow_up}]  # call 2 starts a new list
    answer, response = ask(client, second)
    return {"answer": answer, "messages_sent": len(second), "block_types": block_types(response)}


def remembering(client, follow_up: str = FOLLOW_UP) -> dict:
    """Two calls again. This time call 2 sends your first message, Claude's reply, and the follow-up."""
    messages = [{"role": "user", "content": FIRST}]

    # TODO 2: ask with `messages` and keep the response as `first` (call 1). Add Claude's reply
    #         to `messages` as the assistant turn, with its content blocks unchanged. Add
    #         `follow_up` as a new user turn. Ask again with the whole list, and keep the
    #         results as `answer` and `second` (call 2).
    raise NotImplementedError("TODO 2: in remembering(), add both turns to messages and ask again with the whole list")

    return {  # keep this: check.py reads all three values
        "answer": answer,
        "messages": messages,
        "input_tokens": [first.usage.input_tokens, second.usage.input_tokens],
    }


def main(argv: list[str]) -> dict:
    """Provided. Ask the follow-up without the history, then with it, and print what came back."""
    parser = argparse.ArgumentParser(description="Lab 01: ask a follow-up without the history, then with it.")
    parser.add_argument("question", nargs="?", default=FOLLOW_UP, help="a follow-up question of your own (needs a key)")
    follow_up = parser.parse_known_args(argv)[0].question  # parse_known_args leaves labkit's --replay flag alone
    replaying = os.environ.get("LAB_REPLAY", "").strip().lower() in ("1", "true", "yes", "on")  # --replay sets this
    if replaying and follow_up != FOLLOW_UP:
        print("Replay answers only the recorded question. Run without --replay to ask your own.")
        follow_up = FOLLOW_UP

    client = make_client(FIXTURE)

    without = forgetful(client, follow_up)
    print(f"Without history: {without['answer']}")
    print(f"content blocks: {', '.join(without['block_types'])}")

    with_history = remembering(client, follow_up)
    print(f"With history:    {with_history['answer']}")
    call_1, call_2 = with_history["input_tokens"]
    print(f"Input tokens: call 1 = {call_1}, call 2 = {call_2}")
    return {"forgetful": without, "remembering": with_history}


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except NotImplementedError as todo:
        # An open TODO stops the run here and names itself, with no traceback to read.
        raise SystemExit(f"NOT YET: {todo} (in {Path(__file__).name}; did you save the file?)") from None
