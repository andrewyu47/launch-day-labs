"""Checkpoints for lab 02.

    uv run python labs/02-first-tool/check.py              # check starter.py
    uv run python labs/02-first-tool/check.py --only 1     # one checkpoint
    uv run python labs/02-first-tool/check.py --solution   # check the reference
    uv run python labs/02-first-tool/check.py --replay     # no key: answer from the recordings

Checkpoints 1 and 3 make no API call, so they run with no key and no network. Checkpoint 2
runs first_call() with a fresh client and its own recording (lab02-first.json). Checkpoint 4
runs answer() with another fresh client and recording (lab02-answer.json), so replay never
depends on how far you got. The API checkpoints read the requests your code really sent,
which labkit keeps a copy of in every mode.

Replay reads those recordings from fixtures/. If one is missing, checkpoint 2 or 4 says there
is no recording for the step, while checkpoints 1 and 3 still run.
"""

from __future__ import annotations

import contextlib
import io
import json

import anthropic

from labkit import Checks, captured_exchanges, expect, make_client, model
from labkit.replay import ReplayError

ORDER = "PK-1004"
TOOL_NAMES = ("lookup_order", "check_stock")
SAMPLING = ("temperature", "top_p", "top_k")

# Checkpoint 3 feeds this response through next_messages(). It is written here, in the documented
# response shape, so that checkpoint needs no API call: a thinking block, then two tool requests.
TWO_REQUESTS = {
    "id": "msg_check_lab02",
    "type": "message",
    "role": "assistant",
    "model": "claude-opus-5-5",
    "content": [
        {"type": "thinking", "thinking": "", "signature": "check-py-signature"},
        {"type": "tool_use", "id": "toolu_check_order", "name": "lookup_order", "input": {"order_id": "PK-1001"}},
        {"type": "tool_use", "id": "toolu_check_stock", "name": "check_stock", "input": {"sku": "TENT-2P-FERN"}},
    ],
    "stop_reason": "tool_use",
    "stop_sequence": None,
    "usage": {"input_tokens": 700, "output_tokens": 90},
}

checks = Checks(lab="02")
module = checks.load()
predicted = checks.prediction(module)

runs: dict = {}  # what each step returned and the traffic it made, so each step runs once per process


def client_for(step: str):
    """A fresh client for one step. In replay it answers from that step's own recording."""
    try:
        return make_client(module.FIXTURES[step])
    except ReplayError as no_recording:
        expect(False, str(no_recording))


def first() -> dict:
    """Run first_call() once per process: one API call."""
    if "first" not in runs:
        client = client_for("first")
        module.CALLS.clear()  # the proof starts from an empty list (checkpoint 1 ran lookups of its own)
        before = len(captured_exchanges())
        result = module.first_call(client, module.QUESTION)
        runs["first_traffic"] = captured_exchanges()[before:]
        runs["first_ran"] = list(module.CALLS)
        runs["first"] = result
    return runs["first"]


def answer() -> dict:
    """Run answer() once per process: every call of the loop."""
    if "answer" not in runs:
        client = client_for("answer")
        before = len(captured_exchanges())
        try:
            runs["answer"] = module.answer(client, module.QUESTION)
        finally:
            runs["answer_traffic"] = captured_exchanges()[before:]
    return runs["answer"]


def requests_sent() -> list[tuple[str, dict]]:
    """Every request body your code sent in this run, named the way the sheet names the calls."""
    named = []
    for step, traffic in (("first_call()", runs.get("first_traffic", [])), ("answer()", runs.get("answer_traffic", []))):
        for number, exchange in enumerate(traffic, start=1):
            named.append((f"{step} call {number}", exchange["request"]["body"] or {}))
    return named


def run_tool_quietly(name: str, tool_input: dict, if_it_raises: str) -> dict:
    """Call your run_tool() with the provided tools' [your code] lines muted. A raise is this checkpoint's failure."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            result = module.run_tool(name, tool_input)
    except NotImplementedError:
        raise
    except Exception as error:  # noqa: BLE001  (an error that goes up your stack is what checkpoint 1 is about)
        expect(False, f"run_tool({name!r}, {tool_input!r}) raised {type(error).__name__}: {error}. {if_it_raises}")
    expect(isinstance(result, dict), f"run_tool({name!r}, {tool_input!r}) returned a {type(result).__name__}. Return a dict")
    return result


def parsed(content) -> dict:
    """The JSON object inside a tool_result's content, or {} when the content is not one."""
    try:
        value = json.loads(content)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def results_sent_for(tool_name: str, messages: list) -> list:
    """The content your code sent back for each request Claude made for `tool_name`."""
    asked = {
        block.get("id")
        for message in messages if message.get("role") == "assistant" and isinstance(message.get("content"), list)
        for block in message["content"] if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == tool_name
    }
    return [
        block.get("content")
        for message in messages if message.get("role") == "user" and isinstance(message.get("content"), list)
        for block in message["content"] if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("tool_use_id") in asked
    ]


def check_turns(label: str, messages: list) -> None:
    """Every assistant turn is a list of blocks, and the next message answers each tool_use in it, results first."""
    for position, message in enumerate(messages):
        if message.get("role") != "assistant":
            continue
        content = message.get("content")
        expect(isinstance(content, list),
               f"{label} sends an assistant turn as a string. Append response.content, the list of blocks, so the tool_use blocks stay in")
        asked = [block.get("id") for block in content if isinstance(block, dict) and block.get("type") == "tool_use"]
        if not asked:
            continue
        following = messages[position + 1] if position + 1 < len(messages) else {}
        blocks = following.get("content") if following.get("role") == "user" else None
        expect(isinstance(blocks, list),
               f"{label}: the message after Claude's tool request should be a user message holding the tool_result blocks")
        leading = []
        for block in blocks:
            if not (isinstance(block, dict) and block.get("type") == "tool_result"):
                break
            leading.append(block.get("tool_use_id"))
        expect(sorted(map(str, leading)) == sorted(map(str, asked)),
               f"{label}: Claude asked with ids {asked}, and the next message starts with results for {leading}. "
               "Send one tool_result per tool_use, results first, all in one user message")


with checks.checkpoint(1, "Errors go back to Claude, not up your stack", offline=True) as run:
    if run:
        missing = run_tool_quietly("lookup_order", {"order_id": "PK-9999"}, "If you passed tool_input as one argument, unpack it: **tool_input")
        expect(missing.get("is_error") is True,
               "run_tool('lookup_order', {'order_id': 'PK-9999'}) should come back with is_error True: there is no such order, and the content says so")
        unknown = run_tool_quietly("refund_everything", {}, "For a name you never defined, return an error result instead of raising")
        expect(unknown.get("type") == "tool_result" and unknown.get("is_error") is True,
               "run_tool('refund_everything', {}) should come back as a tool_result with is_error True: you never defined that tool")
        expect(isinstance(unknown.get("content"), str) and unknown["content"].strip(),
               f"the result for an unknown tool has {type(unknown.get('content')).__name__} content. "
               "Send a string that says what went wrong")
        found = run_tool_quietly("lookup_order", {"order_id": ORDER}, "If you passed tool_input as one argument, unpack it: **tool_input")
        expect(found.get("type") == "tool_result", f"run_tool() returned type {found.get('type')!r}. A result for Claude has type 'tool_result'")
        expect(isinstance(found.get("content"), str),
               f"the content is a {type(found.get('content')).__name__}, not a string. Send the tool's JSON text, or json.dumps() it")
        expect(not found.get("is_error"), f"run_tool('lookup_order', {{'order_id': '{ORDER}'}}) came back with is_error True, but that order exists")
        expect(parsed(found["content"]).get("order_id") == ORDER, f"the content for lookup_order('{ORDER}') does not hold that order. Send what the tool returned")

evidence = ""
with checks.checkpoint(2, "Prediction check") as run:
    if run:
        result = first()
        traffic = runs["first_traffic"]
        expect(len(traffic) == 1, f"first_call() should make 1 API call, and it made {len(traffic)}")
        body = traffic[0]["request"]["body"] or {}
        offered = [tool.get("name") for tool in body.get("tools") or []]
        expect(set(TOOL_NAMES) <= set(offered),
               f"call 1 offered {', '.join(map(str, offered)) or 'no tools'}. Pass tools=TOOLS, so Claude can ask for lookup_order and check_stock")
        sent = body.get("messages") or []
        expect(len(sent) == 1, f"call 1 sent {len(sent)} messages. Send one user message: the customer's question")
        expect(ORDER in json.dumps(sent), "call 1's message does not hold the customer's question. Send `question` as the user message")
        expect(isinstance(result, dict) and "response" in result, "first_call() should end with the return that the starter provides")
        response = result["response"]
        expect(response.stop_reason == "tool_use", f"call 1 stopped with stop_reason {response.stop_reason!r}, not 'tool_use'")
        asked = [(block.name, block.input) for block in response.content if block.type == "tool_use"]
        expect(("lookup_order", {"order_id": ORDER}) in asked, f"call 1 asked for {asked or 'no tool'}, not lookup_order('{ORDER}')")
        expect(runs["first_ran"] == [], f"your code ran {runs['first_ran']} inside first_call(). first_call() makes one call and runs no tool")
        text = " ".join(block.text for block in response.content if block.type == "text").lower()
        expect("processing" not in text, "call 1's text already gives the order's status, which only lookup_order can know")
        evidence = "call 1 stopped at tool_use asking for lookup_order('PK-1004'), and your code had run no tool yet"
if evidence:  # reached only when every expect above passed; printed here so it sits under the PASSED line
    checks.reveal(predicted, "b", evidence)

with checks.checkpoint(3, "One message holds every result", offline=True) as run:
    if run:
        response = anthropic.types.Message.model_validate(TWO_REQUESTS)
        asked = {block.id: block.name for block in response.content if block.type == "tool_use"}
        question = {"role": "user", "content": module.QUESTION}
        new = module.next_messages([question], response)
        expect(isinstance(new, list), f"next_messages() returned a {type(new).__name__}. Return the list of messages")
        expect(len(new) == 3,
               f"next_messages() returned {len(new)} messages. Return 3: the question, Claude's turn, and one user message with every result")
        expect(new[0] == question, "the first message is not the one you passed in. Return the messages you were given, then the two new ones")
        turn, reply = new[1], new[2]
        expect(isinstance(turn, dict) and turn.get("role") == "assistant", "the second message should be Claude's turn, with role 'assistant'")
        expect(turn.get("content") == response.content,
               "Claude's turn should hold response.content unchanged: the thinking block and both tool_use blocks, as they came back")
        expect(isinstance(reply, dict) and reply.get("role") == "user", "the third message should be one user message that holds the results")
        blocks = reply.get("content")
        expect(isinstance(blocks, list), "the user message's content should be a list of tool_result blocks")
        results = [block for block in blocks if isinstance(block, dict) and block.get("type") == "tool_result"]
        expect(blocks[: len(results)] == results, "something comes before the tool_result blocks in the user message. Put the results first")
        ids = [block.get("tool_use_id") for block in results]
        expect(sorted(map(str, ids)) == sorted(asked),
               f"the user message answers ids {ids}, and Claude asked with {sorted(asked)}. Send one tool_result per tool_use, each with its tool_use_id")
        for block in results:
            expect(isinstance(block.get("content"), str),
                   f"the result for {asked[block['tool_use_id']]} has {type(block.get('content')).__name__} content. Send a string (json.dumps() it)")
        by_id = {block["tool_use_id"]: parsed(block["content"]) for block in results}
        expect(by_id["toolu_check_order"].get("order_id") == "PK-1001",
               "the result with the lookup_order request's id does not hold order PK-1001. Give each result the id of the block it answers")
        expect(by_id["toolu_check_stock"].get("sku") == "TENT-2P-FERN",
               "the result with the check_stock request's id does not hold TENT-2P-FERN. Give each result the id of the block it answers")

api_calls = 0
with checks.checkpoint(4, "The answer uses what your code returned", needs=(2, 3)) as run:
    if run:
        result = answer()
        traffic = runs["answer_traffic"]
        expect(traffic, "answer() made no API call")
        expect(isinstance(result, dict), f"answer() returned a {type(result).__name__}. Return the dict its docstring describes")
        last = traffic[-1]["response"]["body"] or {}
        expect(last.get("stop_reason") == "end_turn",
               f"the last call stopped with stop_reason {last.get('stop_reason')!r}. answer() returns once a call ends with 'end_turn'")
        expect(result.get("api_calls") == len(traffic), f"answer() reports {result.get('api_calls')} API calls, and your code made {len(traffic)}")
        expect(len(traffic) <= 6, f"answer() made {len(traffic)} API calls. Keep the max_turns guard: stop after six tries")
        conversation = (traffic[-1]["request"]["body"] or {}).get("messages") or []
        sent = results_sent_for("lookup_order", conversation)
        expect(sent, "no request carried a tool_result for lookup_order, so Claude never saw what your code found")
        statuses = [parsed(content).get("status") for content in sent]
        expect("processing" in statuses,
               f"the tool_result your code sent for lookup_order says status {statuses[0]!r}, and the shop's data says 'processing'. "
               "Claude sees only what your code sends")
        text = result.get("answer") or ""
        expect("28" in text, "the answer does not give the restock day, 28, which check_stock returned")
        lowered = text.lower()
        checks.wording("processing" in lowered or "not shipped" in lowered or "hasn't shipped" in lowered,
                       "the answer does not say that the order is still processing")
        api_calls = len(traffic)
if api_calls:
    print(f"    API calls for the whole answer: {api_calls}")

with checks.checkpoint(5, "Request hygiene", needs=(2,)) as run:
    if run:
        first()
        for label, body in requests_sent():
            expect(body.get("model") == model(), f"{label} sent model {body.get('model')!r}. Use model(), which is {model()!r}")
            for name in SAMPLING:
                expect(name not in body, f"{label} sent {name}. Delete it: the API returns a 400 for {', '.join(SAMPLING)}")
            choice = body.get("tool_choice")
            expect(not (isinstance(choice, dict) and choice.get("type") in ("any", "tool")),
                   f"{label} forces a tool with tool_choice {json.dumps(choice)}. This model returns a 400 for that: "
                   "leave tool_choice out and name the tool in the prompt")
            tools = body.get("tools") or []
            offered = [tool.get("name") for tool in tools]
            expect(set(TOOL_NAMES) <= set(offered),
                   f"{label} offered {', '.join(map(str, offered)) or 'no tools'}. Send the same tools=TOOLS in every request of the conversation")
            for tool in tools:
                if tool.get("strict"):
                    expect((tool.get("input_schema") or {}).get("additionalProperties") is False,
                           f"{label}: tool {tool.get('name')} has strict: true, and its input_schema lacks \"additionalProperties\": false")
            check_turns(label, body.get("messages") or [])

raise SystemExit(checks.finish())
