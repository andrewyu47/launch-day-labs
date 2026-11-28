"""Lab 03: give your assistant memory. This is the finished file.

Run it:    uv run python labs/03-memory/solution.py              (session 1, then session 2)
           uv run python labs/03-memory/solution.py session1     (one session per process)
           uv run python labs/03-memory/solution.py session2
           uv run python labs/03-memory/solution.py --reset      (delete the memory folder)
Ask more:  uv run python labs/03-memory/solution.py "Do you have the tent in stock?"   (live runs ask it in session 2)
Check it:  uv run python labs/03-memory/check.py --solution

The lab sheet is README.md in this folder. Little Pika Gear Co. and its customers are invented.
"""

PREDICTION = ""  # the solution carries no prediction; yours goes in starter.py

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from anthropic.tools import BetaLocalFilesystemMemoryTool

from labkit import make_client, mode, model, shop

# One recording per session, because each session can run in a process of its own.
FIXTURES = {
    "session1": Path(__file__).parent / "fixtures" / "lab03-session1.json",
    "session2": Path(__file__).parent / "fixtures" / "lab03-session2.json",
}
MAX_TOKENS = 16000  # a cap, not a target: you pay for the tokens Claude writes, not for the cap
SYSTEM = (
    "You are the support assistant for Little Pika Gear Co., a small outdoor-gear shop.\n"
    "Answer in two or three short sentences. Use the tools to look things up instead of guessing.\n"
    "If you cannot find something, say so and ask for the order id.\n"
    "Use your memory tool to keep and recall each customer's preferences."
)

# Lab 02's two tools, a third that finds a SKU from words in a product name, and the memory tool.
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
    {
        "name": "find_products",
        "description": "Search the Little Pika Gear Co. catalog by words in the product name or SKU, such as 'Scree wide'. "
                       "Call this when the customer names a product but you do not have its SKU.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Words from the product name, such as Scree wide"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    # The memory tool has no schema of yours: its type names a tool Claude already knows how to use.
    {"type": "memory_20250818", "name": "memory"},
]

MEMORY_ROOT = Path(__file__).parent / "memories"  # every customer's memory folder goes in here
CUSTOMER = "C-200"  # Sam Okafor, the customer in both sessions

SESSION_1 = "Hi, I'm Sam, customer C-200. Please remember for next time: I wear US 10 wide in boots, and I want updates by text, not email."
SESSION_2 = "Hi, it's Sam again (C-200). Are the Scree boots in my size in stock?"


def memory_for(customer_id: str) -> BetaLocalFilesystemMemoryTool:
    """Return the memory handler for one customer.

    The handler keeps the file Claude calls /memories/x at <its folder>/memories/x on your disk.
    """
    return BetaLocalFilesystemMemoryTool(base_path=str(MEMORY_ROOT / customer_id))


def run_tool(name: str, tool_input: dict, memory: BetaLocalFilesystemMemoryTool) -> dict:
    """Run one tool Claude asked for, and wrap what came back for Claude.

    Returns {"type": "tool_result", "content": <text>, "is_error": <True or False>}, the same
    shape as lab 02. session() adds the tool_use_id.
    """
    if name == "memory":
        try:
            reply = memory.call(tool_input)  # one command: view, create, str_replace, insert, delete, or rename
        except Exception as error:  # a path outside /memories, a missing file, or an input it cannot read
            return {"type": "tool_result", "content": f"{type(error).__name__}: {error}", "is_error": True}
        return {"type": "tool_result", "content": reply, "is_error": False}

    # Provided: the three shop tools, the same pattern as lab 02.
    shop_tools = {"lookup_order": shop.lookup_order, "check_stock": shop.check_stock, "find_products": shop.find_products}
    if name in shop_tools:
        # strict: True in TOOLS means the arguments always match the schema, so ** is safe here.
        result = shop_tools[name](**tool_input)
    else:
        # An error is an answer for Claude to read. It says what to try next.
        result = {"error": f"There is no tool named {name!r}. The tools are: {', '.join(shop_tools)}, memory."}
    return {"type": "tool_result", "content": json.dumps(result), "is_error": "error" in result}


def stop_unless_expected(response) -> None:
    """Provided. Raise unless Claude finished its turn (end_turn) or asked for a tool (tool_use)."""
    if response.stop_reason in ("end_turn", "tool_use"):
        return
    reasons = {
        "refusal": "Claude declined the request.",
        "max_tokens": "The reply was cut off at MAX_TOKENS before it finished.",
        "model_context_window_exceeded": "The conversation no longer fits in the model's context window.",
    }
    why = reasons.get(response.stop_reason, "This loop has no case for that value.")
    raise RuntimeError(f"Claude stopped with stop_reason={response.stop_reason!r}. {why}")


def describe(name: str, tool_input: dict) -> str:
    """Provided. One printed line per tool call, so you can watch the session."""
    if name == "memory":
        if tool_input.get("command") == "rename":
            where = f"{tool_input.get('old_path')} -> {tool_input.get('new_path')}"
        else:
            where = tool_input.get("path") or "(no path)"
        return f"[memory] {tool_input.get('command')} {where}"
    return f"[your code] {name}({', '.join(repr(value) for value in tool_input.values())})"


def print_sent_back(name: str, result: dict, most: int = 8) -> None:
    """Provided. Under a memory call, print what your code sent back: a file's text, or an error."""
    if name != "memory":
        return
    content = str(result["content"])
    if result["is_error"]:
        print(f"    your code sent back an error: {content.splitlines()[0] if content else '(empty)'}")
        return
    header, _, body = content.partition("\n")
    if not header.startswith("Here's the content of"):
        return  # a folder listing or a confirmation: the [memory] line says enough
    lines = [line.partition("\t")[2] for line in body.splitlines()]  # drop the line numbers
    lines = [line for line in lines if line.strip()]
    print("    your code sent back:")
    for line in lines[:most]:
        print(f"      {line}")
    if len(lines) > most:
        print(f"      ... and {len(lines) - most} more lines")


def session(name: str, customer_id: str, text: str, max_turns: int = 8) -> dict:
    """Provided. One conversation with one customer, starting from an empty history.

    This is lab 02's loop with one more tool. It returns
    {"answer", "api_calls", "tool_calls", "first_request_messages", "tool_results"}.
    """
    memory = memory_for(customer_id)  # the same folder for this customer in every session
    client = make_client(FIXTURES[name])  # a new client; replay answers from this session's recording
    messages = [{"role": "user", "content": text}]  # a new list: nothing from another session is in it
    first_request_messages = list(messages)
    tool_calls, tool_results = [], []

    for api_calls in range(1, max_turns + 1):
        response = client.messages.create(
            model=model(),
            max_tokens=MAX_TOKENS,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
        )
        stop_unless_expected(response)
        if response.stop_reason == "end_turn":
            return {
                "answer": "".join(block.text for block in response.content if block.type == "text"),
                "api_calls": api_calls,
                "tool_calls": tool_calls,
                "first_request_messages": first_request_messages,
                "tool_results": tool_results,
            }
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(describe(block.name, block.input))
                result = run_tool(block.name, block.input, memory)
                result["tool_use_id"] = block.id  # ties this result to the request it answers
                print_sent_back(block.name, result)
                tool_calls.append((block.name, block.input))
                tool_results.append(result)
                results.append(result)
        messages.append({"role": "assistant", "content": response.content})  # Claude's turn, unchanged
        messages.append({"role": "user", "content": results})  # every result in one message
    raise RuntimeError(f"No final answer after {max_turns} API calls. Claude was still asking for tools.")


def memory_files(customer_id: str) -> list[str]:
    """Provided. The files in one customer's memory folder, as paths you can open in your editor."""
    folder = MEMORY_ROOT / customer_id / "memories"
    return [shown(path) for path in sorted(folder.rglob("*")) if path.is_file() and not path.name.startswith(".")]


def shown(path: Path) -> str:
    """Provided. A path relative to the folder you ran the command from, when there is one."""
    try:
        return os.path.relpath(path)
    except ValueError:  # Windows: the folder is on another drive
        return str(path)


def why_not_delete(folder: Path) -> str | None:
    """Provided. Why --reset will not delete `folder`, or None when it is safe to delete.

    --reset deletes a whole folder with everything in it. So it deletes only a folder named
    memories inside this lab's folder, which is where MEMORY_ROOT points as shipped.
    """
    lab_folder, target = Path(__file__).resolve().parent, Path(folder).resolve()
    if target.name == "memories" and lab_folder in target.parents:
        return None
    return (f"MEMORY_ROOT is {target}, and --reset deletes that whole folder. It only deletes a folder named memories "
            f"inside {shown(lab_folder)}, so nothing was deleted. Set MEMORY_ROOT back to Path(__file__).parent / \"memories\".")


def main(argv: list[str]) -> dict:
    """Provided. Run session 1, session 2, or both. Each session starts with a new message list."""
    parser = argparse.ArgumentParser(description="Lab 03: two sessions with one customer, and a memory folder between them.")
    parser.add_argument("words", nargs="*", help="session1 or session2 to run one session; or a question of your own (live runs ask it in session 2)")
    parser.add_argument("--reset", action="store_true", help="delete the memory folder and start clean")
    args, _ = parser.parse_known_args(argv)  # leaves labkit's --replay flag alone

    if args.reset:
        refused = why_not_delete(MEMORY_ROOT)
        if refused:
            raise SystemExit(refused)
        if MEMORY_ROOT.exists():
            shutil.rmtree(MEMORY_ROOT)
            print(f"Deleted the memory folder {shown(MEMORY_ROOT)}. The next session starts with no memory.")
        else:
            print(f"There is no memory folder yet ({shown(MEMORY_ROOT)}), so there is nothing to delete.")
        if not args.words:
            return {}

    texts = {"session1": SESSION_1, "session2": SESSION_2}
    if args.words and args.words[0] in texts:
        names, question = [args.words[0]], " ".join(args.words[1:])
    else:
        names, question = ["session1", "session2"], " ".join(args.words)
    if question:
        names = names[-1:]  # your own question goes to one session: session 2, unless you named session1
        if mode() == "replay":
            print("Replay answers only the recorded question. Run without --replay to ask your own.")
        else:
            texts[names[0]] = question

    results = {}
    for name in names:
        if name == "session1":
            print(f"--- session 1 ({CUSTOMER}) ---")
        else:
            print(f"--- session 2 ({CUSTOMER}), new message list ---")
        results[name] = session(name, CUSTOMER, texts[name])
        print(results[name]["answer"])
        if name == "session1":
            print("Memory files: " + (", ".join(memory_files(CUSTOMER)) or "none yet"))
    return results


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except NotImplementedError as todo:
        # An open TODO stops the run here and names itself, with no traceback to read.
        raise SystemExit(f"NOT YET: {todo} (in {Path(__file__).name}; did you save the file?)") from None
