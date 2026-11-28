"""Environment settings shared by every lab. Read once, in one place."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# `--replay` on any lab script means the same as LAB_REPLAY=1. It exists so no
# instruction depends on shell syntax (PowerShell and cmd cannot do `VAR=1 cmd`).
# It is read here, before .env is loaded, so replay never loads a key.
if "--replay" in sys.argv[1:]:
    os.environ["LAB_REPLAY"] = "1"


def _utf8_console() -> None:
    """Print model replies safely on Windows consoles and redirected output.

    A reply can hold characters outside the console code page (for example in
    Git Bash, or when output is piped to a file), which raises UnicodeEncodeError.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


_utf8_console()


class DotenvError(SystemExit):
    """The .env file exists but cannot be read as text."""


def read_dotenv(path: Path = REPO_ROOT / ".env") -> dict[str, str]:
    """Parse KEY=VALUE lines from a .env file. Returns {} when the file is missing.

    The file is read as UTF-8 with an optional byte order mark. A file saved as
    UTF-16 (what a PowerShell `>` redirect writes) holds NUL bytes, and is
    refused with a message instead of silently yielding no key.
    """
    if not path.is_file():
        return {}
    raw = path.read_bytes()
    if b"\x00" in raw:
        raise DotenvError(
            f"{path} is not plain text (it looks like UTF-16, which a PowerShell redirect writes). "
            "Delete it and recreate .env in your editor, saved as UTF-8."
        )
    values: dict[str, str] = {}
    for line in raw.decode("utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value:
            values[key] = value
    return values


def load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    """Copy KEY=VALUE lines from the repo's .env into os.environ, without overriding what is set.

    The SDKs do not read .env files themselves. Doing it here means a key saved in
    .env reaches both the Anthropic client and the Claude Code process lab 05 starts.
    A variable already set in the shell wins over .env; `python -m labkit.doctor`
    reports when that happens.
    """
    if _flag("LAB_REPLAY"):
        # Replay never needs a key, so it never loads one.
        return
    for key, value in read_dotenv(path).items():
        if key not in os.environ:
            os.environ[key] = value


# What turns a switch such as LAB_REPLAY or LAB_RECORD on, and what leaves it off.
_ON = {"1", "true", "yes", "on"}
_OFF = {"", "0", "false", "no", "off"}


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in _ON


def unreadable_switch(value: str) -> bool:
    """True when a switch's value is neither on nor off, such as `1  answer from fixtures`.

    _flag() reads such a value as off and says nothing, so a run that asked for replay would be
    live. `python -m labkit.doctor` reports it as a FAIL.
    """
    return value.strip().lower() not in _ON | _OFF


load_dotenv()

# The claude-api skill's default model for new code. Override with LAB_MODEL.
DEFAULT_MODEL = "claude-opus-5-5"

# Provider names the client factory accepts.
PROVIDERS = ("anthropic", "bedrock")


def provider() -> str:
    value = os.environ.get("LAB_PROVIDER", "anthropic").strip().lower() or "anthropic"
    if value not in PROVIDERS:
        raise SystemExit(f"LAB_PROVIDER must be one of {', '.join(PROVIDERS)}, got {value!r}")
    return value


def replay_enabled() -> bool:
    """LAB_REPLAY=1 (or --replay): answer every API call from fixtures/. No key, no network."""
    return _flag("LAB_REPLAY")


def record_enabled() -> bool:
    """LAB_RECORD=1: call the live API and save what came back into fixtures/."""
    return _flag("LAB_RECORD")


def replay_strict() -> bool:
    """LAB_REPLAY_STRICT=1: fail when a request body differs from the recorded one."""
    return _flag("LAB_REPLAY_STRICT")


def max_retries() -> int | None:
    """LAB_MAX_RETRIES: how many times the SDK retries 429, 5xx, and connection errors (SDK default 2).

    A facilitator can raise it for a room that shares one organization's rate limit.
    """
    value = os.environ.get("LAB_MAX_RETRIES", "").strip()
    if not value:
        return None
    try:
        return max(0, int(value))
    except ValueError:
        raise SystemExit(f"LAB_MAX_RETRIES must be a whole number, got {value!r}") from None


def mode() -> str:
    if replay_enabled() and record_enabled():
        raise SystemExit("Set LAB_REPLAY or LAB_RECORD, not both.")
    if replay_enabled():
        return "replay"
    if record_enabled():
        return "record"
    return "live"


def model() -> str:
    """The model id to send. Bedrock ids carry an 'anthropic.' prefix."""
    name = os.environ.get("LAB_MODEL", "").strip() or DEFAULT_MODEL
    if provider() == "bedrock" and mode() != "replay" and not name.startswith("anthropic."):
        return f"anthropic.{name}"
    return name


def aws_region() -> str | None:
    return os.environ.get("LAB_AWS_REGION") or os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
