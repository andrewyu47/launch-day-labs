"""Shared test setup. `offline` blocks every outbound socket and removes credentials.

These tests are for maintainers. Many of them read each lab's starter files as shipped: no
prediction set, and every TODO open. In a copy where you have started a lab, the tests for
that lab are skipped, and the end of the run says why (tests/shipped.py). To check your own
work, run the lab's check.py or `make check-starters`. On CI, where the CI variable is set,
nothing is skipped, so a starter committed with a prediction or a finished TODO fails there.
"""

from __future__ import annotations

import os
import socket

import pytest

import shipped

_CHANGED: dict[str, list[str]] = {}  # lab number -> what no longer reads as shipped
_SKIPPED: dict[str, int] = {}  # lab number -> tests skipped for that reason


def pytest_collection_modifyitems(config, items):
    if os.environ.get("CI"):
        return
    _CHANGED.update(shipped.changes())
    _SKIPPED.update(shipped.skip_changed_labs(items, _CHANGED))


def pytest_terminal_summary(terminalreporter):
    if not _SKIPPED:
        return
    terminalreporter.section("starter files changed")
    for lab, count in sorted(_SKIPPED.items()):
        terminalreporter.line(f"Skipped {count} tests: {shipped.reason(lab, _CHANGED[lab])}")


@pytest.fixture
def offline(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_BASE_URL",
                 "LAB_RECORD", "LAB_PROVIDER", "LAB_REPLAY_STRICT", "LAB_MAX_RETRIES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("LAB_REPLAY", "1")

    def refuse(*args, **kwargs):
        raise AssertionError(f"network access attempted: {args!r}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)

    from labkit import replay

    replay.reset()
    yield
    replay.reset()
