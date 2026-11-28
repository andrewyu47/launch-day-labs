"""Print the installed versions of the packages the labs depend on, as JSON.

`uv lock --upgrade` moves every package, not only the three SDKs, so the
nightly report tracks the transitive ones labkit touches too.
"""

import json
from importlib.metadata import PackageNotFoundError, version

PACKAGES = ("anthropic", "mcp", "claude-agent-sdk", "httpx2", "pydantic", "anyio")

versions = {}
for name in PACKAGES:
    try:
        versions[name] = version(name)
    except PackageNotFoundError:
        versions[name] = "not installed"
print(json.dumps(versions))
