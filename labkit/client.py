"""The client factory. Every lab gets its Anthropic client from make_client().

    client = make_client(FIXTURE)

What you get back is a real SDK client (anthropic.Anthropic, or
anthropic.AnthropicBedrockMantle when LAB_PROVIDER=bedrock). The factory only
chooses where the bytes go:

    live (default)   the real API, with a copy of each request kept for checks
    LAB_RECORD=1     the real API, and every exchange saved to FIXTURE
    LAB_REPLAY=1     no network and no key: answers come from FIXTURE
"""

from __future__ import annotations

from pathlib import Path

import anthropic
import anyio.to_thread
import httpx2

from . import config
from .replay import LiveTransport, RecordTransport, ReplayTransport, cassette_for, replay_fixture

# Replay never sends this anywhere. The SDK just needs a credential to build headers.
_REPLAY_PLACEHOLDER_KEY = "replay-mode-no-key"


def make_client(fixture: str | Path | None = None, **kwargs):
    """Return a Messages API client for the current mode and provider.

    fixture: path of this lab's cassette file. Required for replay and record.
    kwargs:  passed to the client constructor (for example timeout=60).
    """
    mode = config.mode()
    if mode in ("replay", "record") and fixture is None:
        raise SystemExit(f"{mode} mode needs a fixture path: make_client(Path(__file__).parent / 'fixtures' / 'name.json')")

    if mode == "replay":
        # Replay always uses the first-party client shape, whatever LAB_PROVIDER says,
        # because fixtures are recorded against the Claude API.
        transport = ReplayTransport(cassette_for(replay_fixture(fixture), fresh=False))
        return anthropic.Anthropic(
            api_key=_REPLAY_PLACEHOLDER_KEY,
            http_client=anthropic.DefaultHttpxClient(transport=transport),
            max_retries=0,
            **kwargs,
        )

    if mode == "record":
        if config.provider() != "anthropic":
            raise SystemExit("Record fixtures against the Claude API: unset LAB_PROVIDER or set it to anthropic.")
        transport = RecordTransport(cassette_for(Path(fixture), fresh=True))
    else:
        transport = LiveTransport()

    http_client = anthropic.DefaultHttpxClient(transport=transport)
    kwargs = _with_room_retries(kwargs)

    if config.provider() == "bedrock":
        # Written from the Amazon Bedrock docs (bedrock-mantle endpoint, AnthropicBedrockMantle).
        # Not yet run against a live AWS account. Credentials come from AWS_BEARER_TOKEN_BEDROCK
        # or the standard AWS credential chain.
        region = config.aws_region()
        if not region:
            raise SystemExit("LAB_PROVIDER=bedrock needs a region: set LAB_AWS_REGION or AWS_REGION.")
        return anthropic.AnthropicBedrockMantle(aws_region=region, http_client=http_client, **kwargs)

    # Credentials resolve the SDK's usual way: ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN, or an `ant` profile.
    return anthropic.Anthropic(http_client=http_client, **kwargs)


def make_async_client(fixture: str | Path | None = None, **kwargs):
    """Async twin of make_client(), for labs that run inside async code (lab 04's MCP client)."""
    mode = config.mode()
    if mode in ("replay", "record") and fixture is None:
        raise SystemExit(f"{mode} mode needs a fixture path.")
    if mode == "replay":
        transport = _AsyncAdapter(ReplayTransport(cassette_for(replay_fixture(fixture), fresh=False)))
        return anthropic.AsyncAnthropic(
            api_key=_REPLAY_PLACEHOLDER_KEY,
            http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
            max_retries=0,
            **kwargs,
        )
    if mode == "record":
        if config.provider() != "anthropic":
            raise SystemExit("Record fixtures against the Claude API: unset LAB_PROVIDER or set it to anthropic.")
        transport = _AsyncAdapter(RecordTransport(cassette_for(Path(fixture), fresh=True)))
    else:
        transport = _AsyncAdapter(LiveTransport())
    http_client = anthropic.DefaultAsyncHttpxClient(transport=transport)
    kwargs = _with_room_retries(kwargs)
    if config.provider() == "bedrock":
        region = config.aws_region()
        if not region:
            raise SystemExit("LAB_PROVIDER=bedrock needs a region: set LAB_AWS_REGION or AWS_REGION.")
        return anthropic.AsyncAnthropicBedrockMantle(aws_region=region, http_client=http_client, **kwargs)
    return anthropic.AsyncAnthropic(http_client=http_client, **kwargs)


def _with_room_retries(kwargs: dict) -> dict:
    """Apply LAB_MAX_RETRIES unless the caller passed max_retries itself."""
    retries = config.max_retries()
    if retries is not None and "max_retries" not in kwargs:
        return {**kwargs, "max_retries": retries}
    return kwargs


class _AsyncAdapter(httpx2.AsyncBaseTransport):
    """Runs one of the sync transports from an async client, in a worker thread."""

    def __init__(self, inner) -> None:
        self.inner = inner

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        await request.aread()
        response = await anyio.to_thread.run_sync(self.inner.handle_request, request)
        return response

    async def aclose(self) -> None:
        close = getattr(self.inner, "close", None)
        if close:
            close()
