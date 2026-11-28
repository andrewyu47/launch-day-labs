"""Make async errors readable.

The MCP client (lab 04 in Part 2) and the Agent SDK run inside anyio task
groups. Any exception raised inside `async with Client(...)` reaches the caller
wrapped in an ExceptionGroup, often two levels deep (observed with mcp 2.3.0,
in memory and over stdio). The message a learner sees is then
"unhandled errors in a TaskGroup (1 sub-exception)", and the real error, such
as an open TODO or an API error, is buried at the bottom of a traceback tree.

    leaf_exception(exc)   the single innermost exception, or exc itself
    run_async(main)       anyio.run(main), re-raising that innermost exception
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

T = TypeVar("T")


def leaf_exception(exc: BaseException) -> BaseException:
    """Return the innermost exception of a chain of single-member exception groups.

    A group with more than one member is returned as it is, because there is no
    one error to name.
    """
    while isinstance(exc, BaseExceptionGroup) and len(exc.exceptions) == 1:
        exc = exc.exceptions[0]
    return exc


def run_async(main: Callable[..., Awaitable[T]], *args: Any) -> T:
    """Run an async lab function and raise its real error, not the task group wrapper."""
    import anyio

    try:
        return anyio.run(main, *args)
    except BaseExceptionGroup as group:
        leaf = leaf_exception(group)
        if leaf is group:
            raise
        raise leaf from None
