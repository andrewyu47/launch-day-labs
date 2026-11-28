"""Lab 02: give Claude a tool. This is the finished file.

Run it:    uv run python labs/02-first-tool/solution.py
Ask more:  uv run python labs/02-first-tool/solution.py "Do you have the tent in stock?"
Check it:  uv run python labs/02-first-tool/check.py --solution

The lab sheet is README.md in this folder.
"""

PREDICTION = ""  # the solution carries no prediction; yours goes in starter.py

import argparse
import json
import sys
from pathlib import Path

from labkit import make_client, mode, model, shop

FIXTURES = {  # what --replay answers from: one recording for each step that runs on its own
    "first": Path(__file__).parent / "fixtures" / "lab02-first.json",  # first_call(): one API call
    "answer": Path(__file__).parent / "fixtures" / "lab02-answer.json",  # answer(): every call of the loop
}
MAX_TOKENS = 16000  # a cap, not a target: you pay for the tokens Claude writes, not for the cap
SYSTEM = (
    "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
    "Answer in two or three short sentences. Use the tools to look things up instead of guessing.\n"
    "If you cannot find something, say so and ask for the order id."
)

# What Claude is told about each tool: a name, when to call it, and the shape of its arguments.
# This is all Claude ever sees of a tool. The functions that do the work are further down.
TOOLS = [
    {
        "name": "lookup_order",
        "description": "Look up one Little Pika Gear Co. order by its id, such as PK-1001. "
                       "Call this whenever the customer mentions an order id or asks about an order's status, items, or delivery.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "Order id, such as PK-1001"}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "check_stock",
        "description": "Check how many units of one product SKU are in stock and, when none are, the restock date. "
                       "Call this when the customer asks whether something is available. SKUs appear in order lookups.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"sku": {"type": "string", "description": "Product SKU, such as TENT-2P-FERN"}},
            "required": ["sku"],
            "additionalProperties": False,
        },
    },
]
QUESTION = "Has my order PK-1004 shipped, and if the boots are out of stock, when are they back?"

CALLS = []  # Provided. Every tool your code runs is added here, as (name, arguments).


def lookup_order(order_id: str) -> str:
    """Provided. Look up one order in the shop's data, here in your process, and return it as JSON text."""
    print(f"[your code] lookup_order({order_id!r})")
    CALLS.append(("lookup_order", {"order_id": order_id}))
    order = shop.lookup_order(order_id)
    return json.dumps(order)


def check_stock(sku: str) -> str:
    """Provided. Look up the stock of one product SKU, here in your process, and return it as JSON text."""
    print(f"[your code] check_stock({sku!r})")
    CALLS.append(("check_stock", {"sku": sku}))
    stock = shop.check_stock(sku)
    return json.dumps(stock)


def stop_unless_expected(response) -> None:
    """Provided. Return if Claude finished (end_turn) or asked for a tool (tool_use). Stop with the reason otherwise."""
    if response.stop_reason in ("end_turn", "tool_use"):
        return
    why = {
        "refusal": "Claude declined to answer.",
        "max_tokens": "The reply was cut off at MAX_TOKENS.",
        "model_context_window_exceeded": "The conversation no longer fits in the model's context window.",
    }.get(response.stop_reason, "This loop has no case for that value.")
    raise RuntimeError(f"Claude stopped with stop_reason {response.stop_reason!r}. {why}")


def run_tool(name: str, tool_input: dict) -> dict:
    """Run the tool Claude asked for, here in your process, and wrap what it returned for Claude.

    Returns {"type": "tool_result", "content": <text>, "is_error": True or False}.
    next_messages() adds the tool_use_id that ties the result to Claude's request.
    """
    tools = {"lookup_order": lookup_order, "check_stock": check_stock}
    if name in tools:
        content = tools[name](**tool_input)  # strict: True in TOOLS means the arguments match the schema
    else:
        # A tool you never defined. Say so in the result instead of raising: Claude reads it and can recover.
        content = json.dumps({"error": f"There is no tool named {name!r}. The tools are lookup_order and check_stock."})
    return {"type": "tool_result", "content": content, "is_error": "error" in json.loads(content)}


def first_call(client, question: str) -> dict:
    """One API call that offers Claude both tools. Report what came back, and run nothing."""
    response = client.messages.create(
        model=model(),
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        tools=TOOLS,
        messages=[{"role": "user", "content": question}],
    )

    return {  # keep this: check.py reads all four values
        "response": response,
        "stop_reason": response.stop_reason,
        "block_types": [block.type for block in response.content],
        "tool_uses": [(block.name, block.input) for block in response.content if block.type == "tool_use"],
    }


def next_messages(messages: list, response) -> list:
    """Run every tool Claude asked for. Return the message list for the next call."""
    results = []
    for block in response.content:
        if block.type == "tool_use":
            result = run_tool(block.name, block.input)  # your code runs the tool
            result["tool_use_id"] = block.id  # ties the result to the request it answers
            results.append(result)
    return messages + [
        {"role": "assistant", "content": response.content},  # Claude's turn, unchanged
        {"role": "user", "content": results},  # every result, in one message
    ]


def answer(client, question: str, max_turns: int = 6) -> dict:
    """Ask the question and keep going until Claude has answered it.

    Returns {"answer": str, "api_calls": int, "tool_calls": [(name, arguments)], "messages": list}.
    """
    messages = [{"role": "user", "content": question}]
    tool_calls_before = len(CALLS)  # so tool_calls holds only the tools this answer ran

    for call_number in range(1, max_turns + 1):
        response = client.messages.create(  # ask Claude
            model=model(),
            max_tokens=MAX_TOKENS,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
        )
        print(f"[api] call {call_number} -> stop_reason={response.stop_reason}")
        stop_unless_expected(response)
        if response.stop_reason == "end_turn":  # it is done: return the text
            return {
                "answer": "".join(block.text for block in response.content if block.type == "text"),
                "api_calls": call_number,
                "tool_calls": CALLS[tool_calls_before:],
                "messages": messages + [{"role": "assistant", "content": response.content}],
            }
        messages = next_messages(messages, response)  # it asked for tools: run them, add the results, ask again
    raise RuntimeError(f"No answer after {max_turns} API calls: Claude was still asking for tools.")  # stop after six tries


def main(argv: list[str]) -> dict:
    """Provided. Each TODO in turn: a tool nobody defined, one call, your code running the tools, the whole loop."""
    parser = argparse.ArgumentParser(description="Lab 02: give Claude a tool.")
    parser.add_argument("question", nargs="?", default=QUESTION, help="a question of your own (live runs only)")
    args, _ = parser.parse_known_args(argv)  # leaves labkit's --replay flag alone

    question = args.question
    if question != QUESTION and mode() == "replay":
        print("Replay answers only the recorded question. Run without --replay to ask your own.")
        question = QUESTION
    print(f"Question: {question}")

    print("\n0. A tool you never defined (run_tool)")
    refused = run_tool("refund_everything", {})
    print(f"run_tool('refund_everything', {{}}) -> is_error={refused['is_error']}")

    print("\n1. One call, with both tools on offer (first_call)")
    first = first_call(make_client(FIXTURES["first"]), question)
    print(f"[api] call 1 -> stop_reason={first['stop_reason']}")
    print(f"content blocks: {', '.join(first['block_types'])}")
    for name, tool_input in first["tool_uses"]:
        print(f"Claude asked for: {name}({tool_input})")
    print(f"tools your code has run: {len(CALLS)}")

    if first["tool_uses"]:
        print("\n2. Your code runs what Claude asked for (next_messages)")
        messages = next_messages([{"role": "user", "content": question}], first["response"])
        print(f"the next request would send {len(messages)} messages: {', '.join(m['role'] for m in messages)}")

    print("\n3. The whole loop, in a new conversation (answer)")
    result = answer(make_client(FIXTURES["answer"]), question)
    print(f"\n{result['answer']}")
    print(f"API calls: {result['api_calls']}")
    return result


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except NotImplementedError as todo:
        # An open TODO stops the run here and names itself, with no traceback to read.
        raise SystemExit(f"NOT YET: {todo} (in {Path(__file__).name}; did you save the file?)") from None
