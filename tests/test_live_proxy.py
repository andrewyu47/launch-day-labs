"""Live mode must honor HTTPS_PROXY.

httpx2 ignores proxy environment variables when a client is given a custom
transport (`allow_env_proxies = trust_env and transport is None`). labkit's
live transport sends through an inner httpx2.Client so proxies still work.

This test needs no key and never reaches the internet: it points HTTPS_PROXY at
a socket on 127.0.0.1 and checks that the live client sends a CONNECT to it.
"""

from __future__ import annotations

import socket
import threading

import anthropic
import pytest


def test_live_client_sends_through_https_proxy(monkeypatch, tmp_path):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(10)
    port = listener.getsockname()[1]
    seen: list[bytes] = []

    def accept_once():
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        with conn:
            conn.settimeout(5)
            try:
                seen.append(conn.recv(4096))
            except OSError:
                pass
        # Closing without an answer makes the client fail fast with a connection error.

    thread = threading.Thread(target=accept_once, daemon=True)
    thread.start()

    for name in ("LAB_REPLAY", "LAB_RECORD", "LAB_PROVIDER", "NO_PROXY", "no_proxy", "ALL_PROXY", "all_proxy", "ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("HTTPS_PROXY", f"http://127.0.0.1:{port}")

    from labkit import make_client, replay

    replay.reset()
    client = make_client(api_key="sk-ant-not-a-real-key", max_retries=0, timeout=10)
    with pytest.raises(anthropic.APIConnectionError):
        client.models.retrieve("claude-opus-5-5")
    thread.join(10)
    listener.close()
    replay.reset()

    assert seen, "the live client never contacted the proxy"
    assert seen[0].startswith(b"CONNECT api.anthropic.com:443"), seen[0][:80]
