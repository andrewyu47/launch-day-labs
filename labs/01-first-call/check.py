"""Checkpoints for lab 01.

    uv run python labs/01-first-call/check.py              # check starter.py
    uv run python labs/01-first-call/check.py --only 1     # one checkpoint
    uv run python labs/01-first-call/check.py --solution   # check the reference
    uv run python labs/01-first-call/check.py --replay     # no key: answer from the recording

The lab makes four API calls in a fixed order: forgetful() makes calls 1 and 2,
remembering() makes calls 3 and 4. Every checkpoint reads the requests your code
really sent, which labkit keeps a copy of in every mode. --only keeps that order:
a later checkpoint makes the earlier calls first, so replay answers each one.
"""

from __future__ import annotations

import json

from labkit import Checks, captured_exchanges, captured_requests, expect, make_client, model
from labkit.replay import ReplayError

ORDER = "PK-1002"
SAMPLING = ("temperature", "top_p", "top_k")

checks = Checks(lab="01")
module = checks.load()
predicted = checks.prediction(module)

try:
    client = make_client(module.FIXTURE)
except ReplayError as no_recording:
    # --replay was asked for, and there is no recording to answer from. Say so on stdout,
    # where every other result goes, so `python -m labkit.doctor` can show this line too.
    print(no_recording)
    raise SystemExit(1) from None

results: dict[str, dict] = {}


def forgetful() -> dict:
    """Run forgetful() once per process: API calls 1 and 2."""
    if "forgetful" not in results:
        results["forgetful"] = module.forgetful(client)
    return results["forgetful"]


def remembering() -> dict:
    """Run remembering() once per process, after forgetful(): API calls 3 and 4."""
    forgetful()
    if "remembering" not in results:
        results["remembering"] = module.remembering(client)
    return results["remembering"]


with checks.checkpoint(1, "Prediction check") as run:
    if run:
        result = forgetful()
        sent = captured_requests()
        expect(len(sent) == 2, f"forgetful() should make 2 API calls, and {len(sent)} were sent")
        second = sent[1]["body"]
        expect(result["messages_sent"] == 1, f"forgetful() reports {result['messages_sent']} messages sent in call 2, not 1")
        expect(len(second["messages"]) == 1, f"call 2's request held {len(second['messages'])} messages, not 1")
        expect(ORDER not in json.dumps(second), f"call 2's request holds {ORDER}, so it was not a fresh request")
        expect(ORDER not in result["answer"], f"the answer to call 2 names {ORDER}, which call 2's request never held")
        checks.reveal(predicted, "b", "call 2's request held 1 message and no order number")

with checks.checkpoint(2, "Requests carry the history", needs=(1,)) as run:
    if run:
        result = remembering()
        exchanges = captured_exchanges()
        expect(len(exchanges) == 4, f"the lab should make 4 API calls in all, and {len(exchanges)} were sent")
        call_1, call_2 = exchanges[2], exchanges[3]  # remembering() makes the third and fourth calls
        messages = call_2["request"]["body"]["messages"]
        roles = [message["role"] for message in messages]
        expect(roles == ["user", "assistant", "user"],
               f"the last request held {len(messages)} messages with roles {', '.join(roles)}; it needs user, assistant, user")
        expect(messages[0] == call_1["request"]["body"]["messages"][0],
               "the first message in the last request differs from the one call 1 sent. Send earlier turns back "
               "unchanged: on Opus 5.5 a change to a message before a thinking block can return a 400")
        turn = messages[1]["content"]
        expect(isinstance(turn, list),
               "the assistant turn in the last request is a string. Append response.content itself, the list of content blocks")
        returned = [block["type"] for block in call_1["response"]["body"]["content"]]
        resent = [block.get("type") for block in turn]
        expect(resent == returned,
               f"call 1 returned these blocks: {', '.join(returned)}. The assistant turn you sent back holds: "
               f"{', '.join(str(kind) for kind in resent)}. Append response.content unchanged")
        expect(ORDER in result["answer"], f"the answer does not name {ORDER}, though the request carried the first message")

tokens: list[int] = []
with checks.checkpoint(3, "You paid for the history", needs=(2,)) as run:
    if run:
        counts = remembering()["input_tokens"]
        expect(len(counts) == 2, f"input_tokens should hold 2 numbers, one per call, and it holds {len(counts)}")
        expect(counts[1] > counts[0],
               f"call 2 used {counts[1]} input tokens and call 1 used {counts[0]}; call 2 should cost more because it resends call 1")
        tokens = list(counts)
if tokens:
    print(f"    input tokens: call 1 = {tokens[0]}, call 2 = {tokens[1]}")

with checks.checkpoint(4, "Request hygiene", needs=(1,)) as run:
    if run:
        forgetful()
        sent = captured_requests()
        expect(sent, "no request was captured")
        for number, request in enumerate(sent, start=1):
            body = request["body"]
            expect(body.get("model") == model(), f"call {number} sent model {body.get('model')!r}; use model(), which is {model()!r}")
            for name in SAMPLING:
                expect(name not in body, f"call {number} sent {name}. Delete it: the API returns a 400 for {', '.join(SAMPLING)}")
            expect(body.get("system"), f"call {number} sent no system prompt. Pass system=SYSTEM")

raise SystemExit(checks.finish())
