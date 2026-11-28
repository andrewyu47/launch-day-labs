"""Record and replay HTTP traffic for the Anthropic Python SDK.

How it works: the client factory builds a real `anthropic.Anthropic` client and
hands it an `http_client` whose transport is one of the classes below. The SDK
does everything it normally does (builds the request, validates parameters,
parses the response into typed objects). Only the last step, putting bytes on
the wire, is swapped:

* LiveTransport sends the request through an ordinary httpx2.Client, which
  reads HTTPS_PROXY, NO_PROXY, and SSL_CERT_FILE from the environment as usual,
  and keeps a copy of each exchange in memory so a check can inspect what the
  lab sent. (A custom transport turns those environment settings off in
  httpx2, so sending through an inner client is what keeps proxies working.)
* RecordTransport does the same and also writes the exchange to a fixture file
  (a "cassette"). It writes `<name>.json.new`; scripts/run_labs.py renames it to
  `<name>.json` only after the lab's checks pass, so a failed recording never
  replaces a good one.
* ReplayTransport never touches the network. It answers each request with the
  next recorded response from the cassette.

A cassette is a JSON file:

    {
      "format": 1,
      "recorded_at": "2026-11-25T18:00:00Z",
      "recorded_with": {"anthropic": "2.14.0", "model": "claude-opus-5-5"},
      "interactions": [
        {"request": {"method": "POST", "path": "/v1/messages", "body": {...}},
         "response": {"status": 200, "headers": {"content-type": "application/json"}, "body": {...}}}
      ]
    }

Replay matches requests by order, then checks method and path. Each cassette
holds one independently runnable step (for example lab03-session1.json and
lab03-session2.json), because every process starts at the first recording. A
body that differs from the recording is reported as a note (or a failure under
LAB_REPLAY_STRICT=1), because a learner's starter code may phrase a prompt
differently and still be correct.

One difference is never reported: the size column of a memory folder listing
(lab 03). Those sizes come from the local disk, not from the code a lab
teaches, so both bodies are compared with that column blanked (see
_without_listing_sizes below).

A missing cassette raises ReplayError when the client is made. A check.py can
catch it and report it; a lab script that does not catch it ends with the
message alone, not a traceback (see _plain_replay_errors below).
"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx2

from . import config
from .errors import leaf_exception

CASSETTE_FORMAT = 1
# Headers stored in a cassette. Live responses pass every header through except
# the hop-by-hop ones below, so the SDK's retry logic sees retry-after and friends.
_KEEP_RESPONSE_HEADERS = ("content-type", "request-id")
_DROP_LIVE_HEADERS = {"content-encoding", "content-length", "transfer-encoding", "connection"}
# Responses that the SDK retries. Recording them would make replay fail forever,
# because replay runs with max_retries=0.
_TRANSIENT_STATUS = {408, 409, 429}

# Every transport created in this process, so checks can read what was sent.
_TRANSPORTS: list["_CapturingTransport"] = []


class ReplayError(Exception):
    """The lab made a request that the cassette cannot answer."""


def _plain_replay_errors(previous):
    """Wrap sys.excepthook so an uncaught ReplayError prints its message and nothing else.

    When a step's recording is missing, `starter.py --replay` stops in make_client() with
    "There is no recording for this step yet". Most lab scripts do not catch it, so without
    this hook the learner reads a traceback. The process still exits with status 1. Every
    other error, and LAB_TRACEBACK=1, keeps the full traceback.
    """

    def hook(kind, value, tb):
        leaf = leaf_exception(value) if isinstance(value, BaseException) else value
        if isinstance(leaf, ReplayError) and not config._flag("LAB_TRACEBACK"):
            print(leaf, file=sys.stderr)
            return
        previous(kind, value, tb)

    hook.labkit_replay_hook = True  # type: ignore[attr-defined]
    return hook


if not getattr(sys.excepthook, "labkit_replay_hook", False):
    sys.excepthook = _plain_replay_errors(sys.excepthook)


def _decode_body(content: bytes, content_type: str) -> Any:
    if not content:
        return None
    if "json" in content_type:
        try:
            return json.loads(content)
        except ValueError:
            pass
    if "multipart" in content_type:
        # File uploads (for example the Skills API). Keep a short, readable stub.
        return {"_multipart": True, "_bytes": len(content)}
    return {"_text": content.decode("utf-8", errors="replace")}


def _encode_body(body: Any, content_type: str) -> bytes:
    if body is None:
        return b""
    if isinstance(body, dict) and "_text" in body and len(body) == 1:
        return body["_text"].encode("utf-8")
    return json.dumps(body).encode("utf-8")


def _request_record(request: httpx2.Request) -> dict:
    # Multipart bodies (Skills uploads) arrive as an unread stream; reading
    # request.content before read() raises httpx2.RequestNotRead.
    request.read()
    content_type = request.headers.get("content-type", "")
    path = request.url.path + (f"?{request.url.query.decode()}" if request.url.query else "")
    record = {
        "method": request.method,
        "path": path,
        "body": _decode_body(request.content, content_type),
    }
    beta = request.headers.get("anthropic-beta")
    if beta:
        record["anthropic_beta"] = beta
    return record


def _sdk_versions() -> dict:
    """The installed version of each SDK the labs use, for a cassette's header and for result rows.

    Read from the package metadata, as labkit.doctor does: mcp 2.3.0 has no __version__
    attribute. A package that is not installed (the Agent SDK is an optional extra) is left out.
    """
    from importlib.metadata import PackageNotFoundError, version

    versions: dict[str, str] = {}
    for name in ("anthropic", "mcp", "claude_agent_sdk"):
        try:
            versions[name] = version(name)
        except PackageNotFoundError:
            pass
    return versions


# The SDK's memory handler (lab 03) answers a view of a folder with a listing: one line for
# each entry, with its size on disk first, then a tab and its path.
#
#     Here're the files and directories up to 2 levels deep in /memories, excluding hidden items:
#     96B     /memories
#     96B     /memories/customers/
#     98B     /memories/customers/C-200.md
#
# The size column comes from the local disk. A folder's size depends on the file system, so the
# same code sends other numbers from another machine. This pattern finds that column.
_LISTING_SIZE = re.compile(r"(?m)^\d+(?:\.\d+)?[BKMG]\t(?=/memories)")


def _without_listing_sizes(body: Any) -> Any:
    """A copy of a request body with the size column of every memory folder listing blanked.

    Only tool results are read, and in them only a line that starts with a size and a tab,
    followed by a path under /memories. The paths, and everything else in the body, stay as they are.
    """
    if not isinstance(body, dict) or not isinstance(body.get("messages"), list):
        return body
    body = copy.deepcopy(body)
    for message in body["messages"]:
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict) or block.get("type") != "tool_result":
                continue
            result = block.get("content")
            if isinstance(result, str):
                block["content"] = _LISTING_SIZE.sub("<size>\t", result)
            for part in result if isinstance(result, list) else []:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    part["text"] = _LISTING_SIZE.sub("<size>\t", part["text"])
    return body


def _same_request_body(recorded: Any, sent: Any) -> bool:
    """Whether a request body matches the recorded one, apart from the sizes in memory folder listings."""
    return recorded == sent or _without_listing_sizes(recorded) == _without_listing_sizes(sent)


def pending_path(path: Path) -> Path:
    """Where record mode writes a cassette until the lab's checks pass."""
    return path.with_name(path.name + ".new")


def write_json_atomically(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")
    os.replace(tmp, path)


_BANNERS_SHOWN: set[Path] = set()


def replay_banner(path: Path, recorded_at: str) -> None:
    """Say once per fixture that the replies are a recording."""
    if path in _BANNERS_SHOWN:
        return
    _BANNERS_SHOWN.add(path)
    if recorded_at == HAND_WRITTEN:
        # The repository's own tests use cassettes written by hand. Never call those a recording.
        print(
            "REPLAY: these replies were written by hand for testing and were never recorded; "
            "your requests are real and are checked.",
            file=sys.stderr,
        )
        return
    when = recorded_at[:10] if recorded_at and recorded_at[:4].isdigit() else recorded_at or "an unknown date"
    print(f"REPLAY: replies were recorded on {when}; your requests are real and are checked.", file=sys.stderr)


HAND_WRITTEN = "hand-written"


def replay_fixture(path: str | Path) -> Path:
    """Where replay reads a cassette from.

    Normally the path the lab passed in, which holds the lab's recording. The repository's own
    tests set LAB_FIXTURE_DIR to a folder of hand-written cassettes with the same file names, so
    they can test every lab against replies they control, or to an empty folder, to test what a
    missing recording does. Record mode never uses the override.
    """
    override = os.environ.get("LAB_FIXTURE_DIR", "").strip()
    return Path(override) / Path(path).name if override else Path(path)


class Cassette:
    """A list of recorded request and response pairs stored in one JSON file."""

    def __init__(self, path: Path, interactions: list[dict] | None = None, meta: dict | None = None):
        self.path = Path(path)
        self.interactions: list[dict] = interactions or []
        self.meta: dict = meta or {}
        self.cursor = 0
        self.warnings: list[str] = []

    @classmethod
    def load(cls, path: Path) -> "Cassette":
        path = Path(path)
        if not path.exists():
            raise ReplayError(
                f"There is no recording for this step yet ({path.name}). Replay needs one. "
                "Run without --replay if you have an API key, or ask your facilitator."
            )
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format") != CASSETTE_FORMAT:
            raise ReplayError(f"{path.name} has format {data.get('format')!r}; this labkit reads format {CASSETTE_FORMAT}.")
        meta = {k: v for k, v in data.items() if k != "interactions"}
        replay_banner(path, str(meta.get("recorded_at", "")))
        return cls(path, data.get("interactions", []), meta)

    def save(self) -> None:
        payload = {
            "format": CASSETTE_FORMAT,
            "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "recorded_with": {**_sdk_versions(), "model": os.environ.get("LAB_MODEL", "") or "default"},
            "interactions": self.interactions,
        }
        write_json_atomically(pending_path(self.path), payload)

    def next_interaction(self, request: dict) -> dict:
        if self.cursor >= len(self.interactions):
            raise ReplayError(
                f"Your code just made API call {self.cursor + 1} ({request['method']} {request['path']}), "
                f"but the recording for this step holds {len(self.interactions)}. "
                "Look for an extra loop turn, or a step run twice in one process."
            )
        interaction = self.interactions[self.cursor]
        recorded = interaction["request"]
        if (recorded["method"], recorded["path"].split("?")[0]) != (request["method"], request["path"].split("?")[0]):
            raise ReplayError(
                f"API call {self.cursor + 1}: your code sent {request['method']} {request['path']}, "
                f"but the recording has {recorded['method']} {recorded['path']} at this point."
            )
        if not _same_request_body(recorded.get("body"), request.get("body")) and not (
            isinstance(recorded.get("body"), dict) and recorded["body"].get("_multipart")
        ):
            message = f"API call {self.cursor + 1}: your request differs from the recorded one ({request['path']}). Replies are still the recorded ones."
            if config.replay_strict():
                raise ReplayError(message)
            self.warnings.append(message)
        self.cursor += 1
        return interaction


# One cassette object per file, so two clients in one run share a cursor.
_CASSETTES: dict[Path, Cassette] = {}


def cassette_for(path: Path, *, fresh: bool) -> Cassette:
    key = Path(path).resolve()
    if key not in _CASSETTES:
        _CASSETTES[key] = Cassette(key) if fresh else Cassette.load(key)
    return _CASSETTES[key]


class _CapturingTransport(httpx2.BaseTransport):
    """Base class: remembers every request and response that passed through."""

    mode = "live"

    def __init__(self) -> None:
        self.exchanges: list[dict] = []
        _TRANSPORTS.append(self)

    def _capture(self, request: dict, response: dict) -> None:
        self.exchanges.append({"request": request, "response": response})


class LiveTransport(_CapturingTransport):
    mode = "live"

    def __init__(self) -> None:
        super().__init__()
        # An inner client with no transport argument, so httpx2 honors HTTPS_PROXY,
        # NO_PROXY, and SSL_CERT_FILE (trust_env defaults to True).
        self._inner = httpx2.Client(timeout=None)

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        record = _request_record(request)
        response = self._inner.send(request)
        response.read()
        content_type = response.headers.get("content-type", "")
        self._capture(record, {"status": response.status_code, "body": _decode_body(response.content, content_type)})
        return httpx2.Response(
            status_code=response.status_code,
            headers=[(k, v) for k, v in response.headers.items() if k.lower() not in _DROP_LIVE_HEADERS],
            content=response.content,
            request=request,
        )

    def close(self) -> None:
        self._inner.close()


class RecordTransport(LiveTransport):
    mode = "record"

    def __init__(self, cassette: Cassette) -> None:
        super().__init__()
        self.cassette = cassette

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        response = super().handle_request(request)
        if response.status_code in _TRANSIENT_STATUS or response.status_code >= 500:
            # The SDK will retry this one; the retry is what belongs in the recording.
            return response
        exchange = self.exchanges[-1]
        headers = {k.lower(): v for k, v in response.headers.items() if k.lower() in _KEEP_RESPONSE_HEADERS}
        self.cassette.interactions.append(
            {"request": exchange["request"], "response": {"status": response.status_code, "headers": headers, "body": exchange["response"]["body"]}}
        )
        self.cassette.save()
        return response


class ReplayTransport(_CapturingTransport):
    mode = "replay"

    def __init__(self, cassette: Cassette) -> None:
        super().__init__()
        self.cassette = cassette

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        record = _request_record(request)
        try:
            interaction = self.cassette.next_interaction(record)
        except ReplayError as exc:
            print(f"[labkit replay] {exc}", file=sys.stderr)
            self._capture(record, {"status": 400, "body": {"replay_error": str(exc)}})
            # Answer with an API-shaped error so the SDK raises it with this message attached.
            body = {"type": "error", "error": {"type": "invalid_request_error", "message": f"[labkit replay] {exc}"}}
            return httpx2.Response(400, json=body, request=request)
        recorded = interaction["response"]
        headers = dict(recorded.get("headers") or {"content-type": "application/json"})
        content = _encode_body(recorded.get("body"), headers.get("content-type", ""))
        self._capture(record, {"status": recorded["status"], "body": recorded.get("body")})
        return httpx2.Response(recorded["status"], headers=headers, content=content, request=request)


def captured_requests() -> list[dict]:
    """Every request any labkit client sent in this process, oldest first."""
    return [exchange["request"] for transport in _TRANSPORTS for exchange in transport.exchanges]


def captured_exchanges() -> list[dict]:
    return [exchange for transport in _TRANSPORTS for exchange in transport.exchanges]


def replay_warnings() -> list[str]:
    return [w for cassette in _CASSETTES.values() for w in cassette.warnings]


def reset() -> None:
    """Forget captured traffic and cassette cursors. check.py calls this between runs."""
    _TRANSPORTS.clear()
    _CASSETTES.clear()
