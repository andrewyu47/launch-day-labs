"""Record and replay for the Claude Agent SDK (lab 05 and `make demo`).

The Agent SDK does not call the Messages API from Python. It starts the
Claude Code runtime as a subprocess and talks to it over stdin and stdout with
JSON lines. The HTTP replay in labkit.replay therefore cannot see its traffic.

What we can replay is that JSON-line conversation. The SDK accepts a custom
`transport` in `query(prompt=..., options=..., transport=...)` (documented as
a low-level interface that may change):

* live mode:   agent_transport() returns None and the SDK starts Claude Code as usual.
* record mode: the real subprocess runs, and every message it sends back is saved.
* replay mode: no subprocess, no network, no key. The SDK's own initialize
  handshake is answered with a plain success, then the recorded messages are
  fed back. The SDK's real message parser turns them into AssistantMessage,
  ResultMessage, and so on, so a release that changes those types still
  breaks the lab in replay.

What replay does NOT cover: tool execution inside Claude Code (the MCP server
is never started), permission handling, and the runtime itself. The nightly
job runs lab 05 live when a key is configured to cover those.

Cassette format: {"format": 1, "kind": "agent-sdk", "recorded_with": {...}, "messages": [ {...}, ... ]}
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import anyio

from . import config
from .replay import ReplayError, _sdk_versions, pending_path, replay_banner, replay_fixture, write_json_atomically

try:
    from claude_agent_sdk import Transport
except ImportError:  # the Agent SDK is the optional `agent` extra; labkit imports without it
    Transport = object  # type: ignore[assignment,misc]

FORMAT = 1


def agent_transport(fixture: str | Path, prompt: str, options: Any):
    """Return the transport for the current mode, or None to let the SDK start Claude Code."""
    mode = config.mode()
    if mode == "replay":
        return ReplayCLITransport(replay_fixture(fixture))
    if mode == "record":
        return RecordingCLITransport(Path(fixture), prompt, options)
    return None


class ReplayCLITransport(Transport):  # type: ignore[misc,valid-type]
    def __init__(self, fixture: Path):
        self.fixture = fixture
        self.sent: list[dict] = []
        self._send, self._receive = anyio.create_memory_object_stream(math.inf)
        self._recorded: list[dict] = []
        self._ready = False
        self._replayed = False

    async def connect(self) -> None:
        if not self.fixture.exists():
            raise ReplayError(
                f"There is no recording for this agent run yet ({self.fixture.name}). "
                "Run without --replay if you have an API key, or ask your facilitator."
            )
        data = json.loads(self.fixture.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT or data.get("kind") != "agent-sdk":
            raise ReplayError(f"{self.fixture.name} is not an Agent SDK recording (format {FORMAT}).")
        replay_banner(self.fixture, str(data.get("recorded_at", "")))
        self._recorded = [m for m in data["messages"] if m.get("type") not in ("control_request", "control_response")]
        self._ready = True

    async def write(self, data: str) -> None:
        for line in data.splitlines():
            if not line.strip():
                continue
            message = json.loads(line)
            self.sent.append(message)
            if message.get("type") == "control_request":
                reply = {
                    "type": "control_response",
                    "response": {"subtype": "success", "request_id": message["request_id"], "response": {}},
                }
                await self._send.send(reply)
            elif message.get("type") == "user" and not self._replayed:
                self._replayed = True
                for recorded in self._recorded:
                    await self._send.send(recorded)
                await self._send.aclose()

    async def read_messages(self) -> AsyncIterator[dict[str, Any]]:
        async with self._receive:
            async for message in self._receive:
                yield message

    async def close(self) -> None:
        self._ready = False
        await self._send.aclose()

    def is_ready(self) -> bool:
        return self._ready

    async def end_input(self) -> None:
        return None


class RecordingCLITransport(Transport):  # type: ignore[misc,valid-type]
    def __init__(self, fixture: Path, prompt: str, options: Any):
        # SubprocessCLITransport is the SDK's own default transport. Its import path is internal.
        from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

        self.fixture = fixture
        self.inner = SubprocessCLITransport(prompt=prompt, options=options)
        self.messages: list[dict] = []

    async def connect(self) -> None:
        await self.inner.connect()

    async def write(self, data: str) -> None:
        await self.inner.write(data)

    async def read_messages(self) -> AsyncIterator[dict[str, Any]]:
        async for message in self.inner.read_messages():
            if message.get("type") not in ("control_request", "control_response"):
                self.messages.append(scrub(message))
            yield message

    async def close(self) -> None:
        await self.inner.close()
        # Keep only a run that finished. A recording of a failed run would make replay fail forever.
        if any(m.get("type") == "result" and m.get("subtype") == "success" for m in self.messages):
            self._save()

    def is_ready(self) -> bool:
        return self.inner.is_ready()

    async def end_input(self) -> None:
        await self.inner.end_input()

    def _save(self) -> None:
        payload = {
            "format": FORMAT,
            "kind": "agent-sdk",
            "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "recorded_with": {**_sdk_versions(), "model": os.environ.get("LAB_MODEL", "") or "default"},
            "messages": self.messages,
        }
        # Written beside the fixture as .new; scripts/run_labs.py promotes it after the checks pass.
        write_json_atomically(pending_path(self.fixture), payload)


# The init message lists absolute paths (cwd, plugins), the recording machine's MCP
# servers, and its API key source. Fixtures are committed to a public repository,
# so the recorder keeps only the fields lab 05's checks read.
_INIT_KEEP = ("type", "subtype", "session_id", "model", "permissionMode", "claude_code_version", "tools", "mcp_servers")


def scrub(message: dict) -> dict:
    """Drop machine-specific fields from a Claude Code stream message before it is saved."""
    if message.get("type") == "system" and message.get("subtype") == "init":
        return {k: message[k] for k in _INIT_KEEP if k in message}
    return message
