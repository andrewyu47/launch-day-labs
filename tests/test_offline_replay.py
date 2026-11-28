"""Offline proof: the replay support answers a real SDK client with no key and no network.

Run:  uv run pytest -q
These tests block every outbound socket, remove Anthropic credentials from the
environment, and point HOME at an empty folder so no `ant` profile can be found.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import anthropic
import pytest

FIXTURES = Path(__file__).parent / "fixtures"

pytestmark = pytest.mark.usefixtures("offline")  # tests/conftest.py


def test_real_sdk_client_returns_the_recorded_message():
    from labkit import captured_requests, make_client, model

    client = make_client(FIXTURES / "hand_written_message.json")
    assert isinstance(client, anthropic.Anthropic)

    message = client.messages.create(
        model=model(),
        max_tokens=1024,
        messages=[{"role": "user", "content": "Which shop is this?"}],
    )

    # The SDK parsed the fixture into its own typed objects.
    assert isinstance(message, anthropic.types.Message)
    assert message.id == "msg_handwritten_0001"
    assert message.stop_reason == "end_turn"
    assert [block.type for block in message.content] == ["thinking", "text"]
    text = next(block.text for block in message.content if block.type == "text")
    assert text == "This is Little Pika Gear Co., a fictional outdoor-gear shop."
    assert message.usage.input_tokens == 14
    assert message._request_id == "req_handwritten_0001"

    # The request the SDK built is captured for checks, and it matches the recording.
    sent = captured_requests()
    assert len(sent) == 1
    assert sent[0]["method"] == "POST" and sent[0]["path"] == "/v1/messages"
    recorded = json.loads((FIXTURES / "hand_written_message.json").read_text())["interactions"][0]["request"]["body"]
    assert sent[0]["body"] == recorded

    print(f"\nanthropic {anthropic.__version__}: replayed {message.id} -> {text!r}")


def test_async_client_replays_too():
    from labkit import make_async_client, model

    async def run():
        client = make_async_client(FIXTURES / "hand_written_message.json")
        assert isinstance(client, anthropic.AsyncAnthropic)
        return await client.messages.create(
            model=model(), max_tokens=1024, messages=[{"role": "user", "content": "Which shop is this?"}]
        )

    message = asyncio.run(run())
    assert message.content[-1].text.startswith("This is Little Pika Gear Co.")


def test_extra_call_fails_with_a_clear_message():
    from labkit import make_client, model

    client = make_client(FIXTURES / "hand_written_message.json")
    request = dict(model=model(), max_tokens=1024, messages=[{"role": "user", "content": "Which shop is this?"}])
    client.messages.create(**request)
    with pytest.raises(anthropic.BadRequestError) as caught:
        client.messages.create(**request)
    assert "the recording for this step holds 1" in str(caught.value)
    assert "make verify-live" not in str(caught.value)  # learner wording, no maintainer advice


def test_missing_fixture_is_explained():
    from labkit import make_client
    from labkit.replay import ReplayError

    with pytest.raises(ReplayError, match="no recording for this step"):
        make_client(FIXTURES / "does_not_exist.json")


def test_agent_sdk_replay_transport_feeds_the_real_parser():
    pytest.importorskip("claude_agent_sdk", reason="the Agent SDK is the optional `agent` extra")
    from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, SystemMessage, TextBlock, ToolUseBlock, query

    from labkit.agent import ReplayCLITransport

    async def run():
        transport = ReplayCLITransport(FIXTURES / "hand_written_agent.json")
        options = ClaudeAgentOptions(setting_sources=[], max_turns=4)
        seen = [m async for m in query(prompt="Where is order PK-1002?", options=options, transport=transport)]
        return seen, transport

    seen, transport = asyncio.run(run())
    kinds = [type(m).__name__ for m in seen]
    assert any(isinstance(m, SystemMessage) for m in seen), kinds
    assistants = [m for m in seen if isinstance(m, AssistantMessage)]
    assert isinstance(assistants[0].content[0], ToolUseBlock)
    assert assistants[0].content[0].name == "mcp__shop__lookup_order"
    assert isinstance(assistants[-1].content[0], TextBlock)
    result = seen[-1]
    assert isinstance(result, ResultMessage) and result.subtype == "success"
    assert result.result == "Order PK-1002 has shipped with UPS."
    # The SDK really sent its initialize request and the prompt through the transport.
    assert [m["type"] for m in transport.sent][:2] == ["control_request", "user"]
    print(f"\nagent replay message kinds: {kinds}")


def test_shop_data_is_consistent():
    from labkit import shop

    assert shop.lookup_order("pk-1002")["status"] == "shipped"
    assert shop.check_stock("BOOT-HIKE-10") == {"sku": "BOOT-HIKE-10", "name": "Scree mid hiking boot, US 10", "in_stock": 0, "restock_date": "2026-11-28"}
    assert "error" in shop.lookup_order("PK-9999")
    assert shop.return_eligibility("PK-1001", "TENT-2P-FERN")["eligible"] is True
    assert shop.return_eligibility("PK-1001", "STOVE-CAN-MINI")["reasons"] == ["item condition is used"]
    assert shop.return_eligibility("PK-1003", "JKT-RAIN-M-BLU")["eligible"] is False
    assert shop.return_eligibility("PK-1005", "HDLP-300")["reasons"] == ["item is final sale"]
