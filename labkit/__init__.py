"""labkit: the few helpers the launch-day labs share.

A lab should read top to bottom without opening this package. What lives here
is only what every lab would otherwise repeat:

    make_client(fixture)      an Anthropic SDK client for live, record, or replay mode
    model()                   the model id from LAB_MODEL (default claude-opus-5-5)
    shop                      the fictional shop's orders and stock
    Checks, expect            the checkpoint helper check.py uses
    agent_transport(...)      record and replay for the Agent SDK lab
    run_async, leaf_exception readable errors from async code (MCP, Agent SDK)
    ReplayError               replay cannot answer: for example, a step's recording is missing

Every lab script also accepts --replay, which means the same as LAB_REPLAY=1.
Check a machine with:  uv run python -m labkit.doctor

Each name loads its module the first time it is used. A process that needs only
the shop's data, such as the MCP servers in labs 04 and 05, then imports no SDK
and never reads .env, so the key stays out of a process that makes no API call.
The first import of anything that talks to the API (make_client, model, Checks,
agent_transport, ...) still reads --replay and .env exactly as before.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

# Public name -> the module that defines it.
_EXPORTS = {
    "DEFAULT_MODEL": "config",
    "mode": "config",
    "model": "config",
    "provider": "config",
    "make_client": "client",
    "make_async_client": "client",
    "Checks": "checkpoint",
    "expect": "checkpoint",
    "agent_transport": "agent",
    "leaf_exception": "errors",
    "run_async": "errors",
    "ReplayError": "replay",
    "captured_exchanges": "replay",
    "captured_requests": "replay",
}
_SUBMODULES = ("agent", "checkpoint", "client", "config", "doctor", "errors", "replay", "shop")

__all__ = sorted([*_EXPORTS, "shop"])


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        value = getattr(importlib.import_module(f".{_EXPORTS[name]}", __name__), name)
    elif name in _SUBMODULES:
        value = importlib.import_module(f".{name}", __name__)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value  # later lookups skip this function
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


if TYPE_CHECKING:  # what editors and type checkers see; nothing here runs
    from . import shop
    from .agent import agent_transport
    from .checkpoint import Checks, expect
    from .client import make_async_client, make_client
    from .config import DEFAULT_MODEL, mode, model, provider
    from .errors import leaf_exception, run_async
    from .replay import ReplayError, captured_exchanges, captured_requests
