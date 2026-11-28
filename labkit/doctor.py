"""Check this machine before lab 01 (lab 00, "Check your setup").

    uv run python -m labkit.doctor           # offline checks only, no key needed
    uv run python -m labkit.doctor --live    # also one free API call (models.retrieve)

Every check prints `ok`, `warn`, or `FAIL` with one line of advice. The last
line is a summary you can paste as proof of pre-work. It never prints any part
of your key beyond its first seven characters.
"""

from __future__ import annotations

import argparse
import importlib
import os
import platform
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from . import config

MIN_UV = (0, 9)
RESULTS: list[tuple[str, str, str]] = []


def report(status: str, name: str, detail: str) -> None:
    RESULTS.append((status, name, detail))
    print(f"{status:4}  {name}: {detail}")


def _version_tuple(text: str) -> tuple[int, ...]:
    parts = []
    for piece in text.split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def check_uv() -> None:
    uv = shutil.which("uv")
    if not uv:
        report("warn", "uv", "not on PATH in this shell. Install it from https://docs.astral.sh/uv/ and open a new terminal.")
        return
    try:
        out = subprocess.run([uv, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        report("warn", "uv", f"found at {uv} but `uv --version` failed: {exc}")
        return
    version = out.split()[1] if len(out.split()) > 1 else out
    if _version_tuple(version) < MIN_UV:
        report("FAIL", "uv", f"{version} is older than {'.'.join(map(str, MIN_UV))}. Run `uv self update`.")
    else:
        report("ok", "uv", version)


def check_python() -> None:
    v = sys.version_info
    if v < (3, 11):
        report("FAIL", "python", f"{platform.python_version()} is too old; the labs need 3.11 or later. Run through `uv run`, which uses the repo's .python-version.")
    elif not sys.prefix.startswith(str(config.REPO_ROOT)):
        report("warn", "python", f"{platform.python_version()} at {sys.executable} is not the repo's .venv. Run commands with `uv run`.")
    else:
        report("ok", "python", f"{platform.python_version()} in the repo's .venv")


def check_imports() -> None:
    from importlib.metadata import PackageNotFoundError, version

    for name in ("anthropic", "httpx2", "anyio", "mcp"):
        try:
            importlib.import_module(name)
            try:
                found = version(name)
            except PackageNotFoundError:
                found = "installed"
            report("ok", f"import {name}", found)
        except ImportError as exc:
            report("FAIL", f"import {name}", f"{exc}. Run `uv sync`, then use `uv run python ...`, not plain `python`.")
    try:
        module = importlib.import_module("claude_agent_sdk")
        report("ok", "import claude_agent_sdk", getattr(module, "__version__", "installed"))
    except ImportError:
        report("warn", "import claude_agent_sdk", "not installed. Only the Agent SDK lab needs it: `uv sync --extra agent` (a large download).")


def check_key() -> None:
    try:
        from_file = config.read_dotenv().get("ANTHROPIC_API_KEY", "")
    except config.DotenvError as exc:
        report("FAIL", ".env", str(exc.code))
        from_file = ""
    env_file = config.REPO_ROOT / ".env"
    if env_file.is_file():
        report("ok", ".env", f"found at {env_file}")
    else:
        stray = [p.name for p in config.REPO_ROOT.glob(".env*") if p.name not in (".env", ".env.example")]
        hint = f" Found {', '.join(stray)}: rename it to exactly .env." if stray else ""
        report("warn", ".env", f"no .env at the repo root ({config.REPO_ROOT}).{hint}")

    value = os.environ.get("ANTHROPIC_API_KEY", "")
    if config.replay_enabled():
        report("ok", "api key", "replay mode: no key needed, and none is loaded")
        return
    if not value:
        others = [n for n in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE") if os.environ.get(n)]
        if others:
            report("warn", "api key", f"ANTHROPIC_API_KEY is not set; the SDK will use {others[0]} instead.")
        else:
            report("warn", "api key", "no ANTHROPIC_API_KEY. Live labs need one; replay (--replay) does not.")
        return
    source = ".env" if from_file and value == from_file else "your shell"
    if from_file and value != from_file:
        report("warn", "api key source", "ANTHROPIC_API_KEY is set in your shell and differs from .env. The shell value wins. "
               "Unset it (bash: `unset ANTHROPIC_API_KEY`, PowerShell: `Remove-Item Env:ANTHROPIC_API_KEY`) to use .env.")
    problems = []
    if not value.startswith("sk-ant-"):
        problems.append("does not start with sk-ant-")
    if any(ch.isspace() for ch in value):
        problems.append("contains a space or line break")
    if any(ch in value for ch in "\"'“”‘’"):
        problems.append("contains a quote mark")
    if "..." in value or value.lower().endswith("your-key") or len(value) < 40:
        problems.append("looks like a placeholder")
    if problems:
        report("FAIL", "api key shape", f"the key from {source} " + ", ".join(problems) + ". Copy it again from the Console.")
    else:
        report("ok", "api key shape", f"{value[:7]}... from {source}")


def check_modes() -> None:
    """LAB_REPLAY and LAB_RECORD: a value labkit cannot read as on or off is a FAIL.

    labkit reads such a value as off and says nothing, so a run you meant for replay would call
    the live API. One way to get there is a description left after the value on the same line of
    .env. Prints nothing when both are unset or readable.
    """
    try:
        from_file = config.read_dotenv()
    except config.DotenvError:
        from_file = {}  # check_key() has already reported the unreadable .env
    effects = {"LAB_REPLAY": "so your runs would call the live API", "LAB_RECORD": "so nothing would be recorded"}
    for name, effect in effects.items():
        in_file, in_shell = from_file.get(name, ""), os.environ.get(name, "")
        # labkit copies .env into the environment when it loads, so one value in both places came from .env.
        found = {in_file: ".env"}
        if in_shell != in_file:
            found[in_shell] = "your shell"
        for value, source in found.items():
            if config.unreadable_switch(value):
                shown = value if len(value) <= 40 else value[:37] + "..."
                report("FAIL", name, f"{source} sets it to {shown!r}. labkit reads that as off, {effect}. "
                       f"Write exactly {name}=1, with nothing after it on the line, or remove the line.")


def check_network_settings() -> None:
    for name in ("ANTHROPIC_BASE_URL", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "NO_PROXY", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        value = os.environ.get(name)
        if not value:
            continue
        if name == "SSL_CERT_FILE" and not Path(value).is_file():
            report("FAIL", name, f"points at {value}, which does not exist. Unset it so the system trust store is used.")
        elif name == "SSL_CERT_FILE":
            report("warn", name, f"set to {value}. It replaces the system trust store; if you see CERTIFICATE_VERIFY_FAILED, unset it.")
        elif name == "ANTHROPIC_BASE_URL":
            report("warn", name, f"set to {value}. Every live call goes there instead of the Claude API.")
        else:
            report("ok", name, "set; live calls use it")


# Never passed to the replay run below: it needs no credentials, it must not record (LAB_RECORD
# beside --replay stops it), and its checkpoints must not land in the caller's results file.
_REPLAY_CHILD_DROPS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LAB_RECORD", "LAB_RESULTS_FILE")


def check_replay_lab01() -> None:
    from .replay import replay_fixture

    labs = sorted((config.REPO_ROOT / "labs").glob("01-*/check.py"))
    if not labs:
        report("warn", "replay lab 01", "lab 01 is not built yet in this checkout; skipped")
        return
    if not replay_fixture(labs[0].parent / "fixtures" / "lab01.json").exists():
        # The repository ships this recording, so a missing one is a fault of the checkout, not of this machine.
        report("warn", "replay lab 01", "lab 01's recording, lab01.json, is missing, so replay cannot run; "
               "get labs/01-first-call/fixtures/lab01.json back from the repository")
        return
    hand_written = bool(os.environ.get("LAB_FIXTURE_DIR", "").strip())  # set only by the repository's tests and run_labs.py --hand-written
    env = {k: v for k, v in os.environ.items() if k not in _REPLAY_CHILD_DROPS}
    try:
        done = subprocess.run([sys.executable, str(labs[0]), "--solution", "--replay"], cwd=config.REPO_ROOT,
                              env=env, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        report("FAIL", "replay lab 01", "timed out after 120 seconds")
        return
    if done.returncode == 0:
        source = "hand-written test replies (LAB_FIXTURE_DIR), not a recording" if hand_written else "the recording"
        report("ok", "replay lab 01", f"the solution passes from {source}")
    else:
        last = (done.stdout.strip().splitlines() or ["no output"])[-1]
        report("FAIL", "replay lab 01", f"exit code {done.returncode}: {last}")


def check_mcp_stdio() -> None:
    try:
        import anyio
        from mcp import Client, StdioServerParameters

        from .errors import leaf_exception
    except ImportError as exc:
        report("FAIL", "mcp stdio", f"cannot import the MCP client: {exc}")
        return

    async def round_trip() -> str:
        server = StdioServerParameters(command=sys.executable, args=["-m", "labkit._doctor_server"], cwd=str(config.REPO_ROOT))
        with anyio.fail_after(60):
            async with Client(server) as client:
                result = await client.call_tool("echo", {"text": "pika"})
                return "".join(getattr(block, "text", "") for block in result.content)

    try:
        text = anyio.run(round_trip)
    except BaseException as exc:  # noqa: BLE001
        if isinstance(exc, KeyboardInterrupt):
            raise
        leaf = leaf_exception(exc)
        report("FAIL", "mcp stdio", f"{type(leaf).__name__}: {leaf}")
        return
    if "pika" in text:
        report("ok", "mcp stdio", "started a local MCP server and called a tool")
    else:
        report("FAIL", "mcp stdio", f"the tool answered {text!r}")


def check_claude_code_binary() -> None:
    try:
        import claude_agent_sdk
    except ImportError:
        report("warn", "claude code binary", "Agent SDK not installed; skipped")
        return
    bundled = Path(claude_agent_sdk.__file__).parent / "_bundled"
    found = [p for p in (bundled / "claude", bundled / "claude.exe") if p.exists()]
    if found:
        report("ok", "claude code binary", f"bundled at {found[0]}")
    elif shutil.which("claude"):
        report("ok", "claude code binary", f"not bundled; the SDK will use {shutil.which('claude')}")
    else:
        report("FAIL", "claude code binary", "no bundled binary and no `claude` on PATH. Install Claude Code natively before the Agent SDK lab.")


def check_live() -> None:
    import anthropic

    from .client import make_client

    try:
        client = make_client(max_retries=0)
        info = client.models.retrieve(config.model())
        report("ok", "live call", f"models.retrieve({info.id}) answered")
    except anthropic.AuthenticationError:
        report("FAIL", "live call", "401: the key is wrong, revoked, or expired. Create a new one in the Console.")
    except anthropic.PermissionDeniedError:
        report("FAIL", "live call", "403: this key's workspace or organization is not allowed to use this model or API.")
    except anthropic.NotFoundError:
        report("FAIL", "live call", f"404: the model {config.model()!r} was not found. Unset LAB_MODEL or fix its spelling.")
    except anthropic.RateLimitError:
        report("warn", "live call", "429: rate limited. Limits belong to the organization and workspace; wait, or use --replay.")
    except anthropic.APIConnectionError as exc:
        report("FAIL", "live call", f"cannot reach the API ({exc}). Behind a proxy, set HTTPS_PROXY; otherwise use --replay.")
    except TypeError as exc:
        report("FAIL", "live call", f"{exc}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check this machine for the launch-day labs.")
    parser.add_argument("--live", action="store_true", help="also make one free API call (models.retrieve)")
    parser.add_argument("--replay", action="store_true", help="check for replay mode only")
    args = parser.parse_args(argv)

    print(f"labkit doctor, {platform.system()} {platform.release()}, repo {config.REPO_ROOT}")
    check_uv()
    check_python()
    check_imports()
    check_key()
    check_modes()
    check_network_settings()
    check_replay_lab01()
    check_mcp_stdio()
    check_claude_code_binary()
    if args.live:
        check_live()

    counts = {s: sum(1 for r in RESULTS if r[0] == s) for s in ("ok", "warn", "FAIL")}
    try:
        import anthropic
        sdk = anthropic.__version__
    except ImportError:
        sdk = "missing"
    print()
    print(f"labkit doctor {date.today().isoformat()}: {counts['ok']} ok, {counts['warn']} warn, {counts['FAIL']} failed | "
          f"python {platform.python_version()} | anthropic {sdk} | {platform.system()} | live call {'checked' if args.live else 'not checked'}")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
