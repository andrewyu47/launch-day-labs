# Research notes for lab builders

Verified on 2026-11-25 from the live documentation, PyPI, and the packages installed in this repo's `.venv`, and corrected on 2026-11-27 after the platform-accuracy review (each correction re-checked against the cited page or the installed source). Each point carries its source. "Observed" means it was run locally, offline, against the installed package. These notes were written before anything ran against the live API. The labs' first live run was on 2026-11-27, after the notes; where it settled a point below, the point says so, and the README's Verification status has the rest.

If something below disagrees with what you see when you build, trust the installed package and the live page, then fix this file.

## 1. Package versions (PyPI, checked 2026-11-25)

Source: `https://pypi.org/pypi/<package>/json`, field `info.version`.

| Package | Version | Released | Requires Python | Notes |
| --- | --- | --- | --- | --- |
| `anthropic` | 2.14.0 | 2026-11-24 | >=3.10 | Built on `httpx2`, not `httpx`. Extras: `bedrock`, `aws`, `vertex`, `google-cloud`, `mcp`, `aiohttp`, `webhooks`. |
| `claude-agent-sdk` | 0.2.189 | 2026-11-25 | >=3.10 | Bundles Claude Code CLI 2.1.332 (`claude_agent_sdk/_cli_version.py`). The wheel is about 367 MB installed, so it is the optional `agent` extra (`uv sync --extra agent`). Depends on `mcp>=1.23,<3`. |
| `mcp` | 2.3.0 | 2026-10-02 | >=3.10 (docs say 3.11+) | v2 is a rebuild. Depends on `httpx2`, `mcp-types==2.3.0`. |
| `httpx2` | 2.16.2 | 2026-11-16 | >=3.11 | So the repo needs Python 3.11 or later. uv picked 3.12.12 here. |
| `boto3` | 1.44.12 | 2026-11-25 | >=3.10 | Only for the Bedrock extra. |
| `pytest` | 9.2.0 | 2026-10-27 | >=3.10 | Dev group only. |

Surprises:

* **The Python SDK is at v2.** The claude-api skill bundled with Claude Code still describes `anthropic` 1.x. v2 is the first release that sends `anthropic-version: 2026-10-21` (observed: `client.default_headers["anthropic-version"] == "2026-10-21"`). Migration guide: https://platform.claude.com/docs/en/api/migration-2026-10-21 (Python tab: "Upgrade the anthropic package to version 2.0.0").
* **Apache 2.0.** From the 2026-10-21 SDK releases on, the SDKs are Apache 2.0 licensed (same migration page, "The license is Apache 2.0"). Our repo is MIT; depending on Apache 2.0 packages is fine, but do not copy SDK source into the repo.
* **MCP Python SDK v2 renamed everything** (section 6).

## 2. Models, prices, and the default

Sources: claude-api skill (cached 2026-11-03), https://platform.claude.com/docs/en/about-claude/pricing

* Default model for the labs: `claude-opus-5-5` (the skill's prescribed default). Read from `LAB_MODEL`. Use the bare id, never a date suffix.
* Opus 5.5 prices: $4 per million input tokens, $20 per million output tokens, 5-minute cache write $5, 1-hour cache write $8, cache read $0.20 (pricing page table row "Claude Opus 5.5").
* Tool use system prompt overhead on Opus 5.5: 286 tokens when `tool_choice` is auto or none (pricing page, "Tool use system prompt tokens"). The any/tool column is empty for Opus 5.5 because forced tool choice is rejected.
* Code execution: billed by container time, 5-minute minimum, 1,550 free hours per organization per month, then $0.05 per container hour. Free when the request also has `web_search_20260209` or `web_fetch_20260209` (pricing page, "Code execution tool").

Opus 5.5 behaviors every lab must respect (skill, "Claude Opus 5.5" section; https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking):

* **Thinking cannot be turned off.** Omit `thinking`. `{"type": "disabled"}` and `budget_tokens` return 400. Effort (`output_config={"effort": ...}`) is the only control; Opus 5.5's default is `medium`.
* **Claude decides per request whether to think.** Adaptive thinking page: "Thinking is optional for the model ... A simple factual question might get a direct response with no thinking block at all", "Don't build application logic that assumes every assistant turn starts with one", and the effort table row "`medium` (default on Claude Opus 5.5 and Claude Haiku 5.5) ... Might skip thinking for simple queries." When a thinking block is present, its text is empty by default (`display` defaults to `"omitted"`). So `response.content[0].text` raises `AttributeError: 'ThinkingBlock' object has no attribute 'text'` on some responses and works on others: an intermittent bug. Always pick text blocks by `block.type == "text"`. Thinking counts toward `max_tokens`. Seen in the live run of 2026-11-27: of lab 01's four recorded replies, three start with a thinking block and one does not.
* **Forced tool choice returns 400:** `tool_choice` `{"type": "any"}` or `{"type": "tool", ...}` gives `tool_choice: type "tool" and "any" are not supported for this model.` Use `auto` (the default), name the tool in the prompt, and set `strict: true` on the tool.
* **No assistant prefill** (400).
* **Sampling parameters are gone under API version 2026-10-21:** `temperature`, `top_p`, `top_k` return 400 on every model (migration page, "Sampling parameters are removed": "As of the latest major versions, the SDK and the CLI no longer have the three parameters"). Observed on anthropic 2.14.0: `client.messages.create(..., temperature=0.2)` raises `TypeError: Messages.create() got an unexpected keyword argument 'temperature'` before any request is sent, so a learner never sees the 400.
* **No credential:** observed on anthropic 2.14.0 with no key, token, or profile, the first call raises `TypeError: "Could not resolve authentication method. Expected one of api_key, auth_token, or credentials to be set..."`, not `AuthenticationError`. The 2.x client sends the key as `Authorization: Bearer` (migration page, "API keys are sent as Authorization: Bearer"), so older error text that mentions `x-api-key` may not apply.
* **Preserved thinking.** Thinking blocks are bound to the conversation: the system prompt, tools, and every earlier message must be byte-identical when a block is replayed, and accounts created on or after 2026-08-31 get a 400 if they are not (skill, `shared/model-migration.md`, "Migrating to Claude Opus 5.5", breaking change 3). Practical rule for the labs: append `response.content` unchanged as the assistant turn, never a rewritten text string, and never edit earlier turns or the tool list mid-conversation.
* **Refusals.** Check `stop_reason == "refusal"` before reading content. The skill recommends opting into server-side `fallbacks` (beta `server-side-fallback-2026-07-01`) by default for Opus 5.5 code. See "Open questions" in LAB_SPEC.md for why the labs do not.

## 3. Messages API basics (lab 01)

Sources: https://platform.claude.com/docs/en/build-with-claude/working-with-messages, https://platform.claude.com/docs/en/api/messages/create, skill `python/claude-api/README.md`

* `client = anthropic.Anthropic()` resolves credentials in order: `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, an `ant auth login` profile, Workload Identity Federation env vars (skill, "Authentication").
* `client.messages.create(model=..., max_tokens=..., system=..., messages=[...])`. Observed v2 signature parameters: `max_tokens, messages, model, cache_control, container, diagnostics, inference_geo, metadata, output_config, service_tier, speed, stop_sequences, stream, system, thinking, tool_choice, tools, user_profile_id, workspace_id` plus `extra_*` and `timeout`.
* Response fields used by the labs: `id`, `content` (list of typed blocks), `stop_reason` (seven values: `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal`, `model_context_window_exceeded`; observed in the SDK's `StopReason` literal), `stop_details` (only set on refusal), `usage.input_tokens`, `usage.output_tokens`, `container` (code execution), `_request_id`.
* "The Messages API is stateless, which means that you always send the full conversational history to the API" (working-with-messages, "Multiple conversational turns").
* **Framing correction for lab 01:** with **message threads** (beta `message-threads-2026-08-12`) the API keeps the conversation. Message threads page, "How message threads work": "It expires 5 minutes after its last request, and the API deletes it no more than 1 hour after its last use. Each response that the API stores restarts the 5 minutes." Threads are best effort, keep your own copy, and cannot be combined with compaction, batches, or token counting. Not ZDR eligible; platforms: Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Microsoft Foundry (not Bedrock). Managed Agents sessions are also server-side state. So lab 01 says "a plain Messages API call carries no conversation state" rather than "the API keeps nothing", which sounds like a retention promise.
* **The beta tool runner uses a thread by default.** Message threads page, helper methods table: "Tool runner without a thread: `tool_runner(..., thread=False)`". The platform review observed offline on anthropic 2.14.0 that `client.beta.messages.tool_runner(...)` sent `thread={"type": "create"}` with the threads beta header, and neither with `thread=False`. `client.beta.messages.thread(...)` exists in 2.14.0 (settles the earlier open question about its signature).
* v2 SDK typing change: `MessageParam` is now a union of `UserMessageParam`, `AssistantMessageParam`, `SystemMessageParam`. Dict literals need no change; calling `MessageParam(...)` raises `TypeError` (migration page, "MessageParam is a union").

## 4. Tool use (lab 02)

Sources: https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview, https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools (the old `implement-tool-use` URL now serves this page; forced tool choice is under `#forcing-tool-use`), https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls, https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner, skill `shared/tool-use-concepts.md`, `python/claude-api/tool-use.md`. Python SDK docs page: https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python

* Tool definition: `{"name", "description", "input_schema"}`; optional `"strict": True` (top-level on the tool) requires `additionalProperties: False` in the schema. `required` is not needed: the structured outputs limits table allows up to 24 optional parameters across strict schemas ("Each parameter not listed in `required` counts toward this limit").
* Client tools run in your code: Claude returns `tool_use` blocks (`id`, `name`, `input`), `stop_reason == "tool_use"`; you reply with a `user` message holding `tool_result` blocks (`tool_use_id`, `content`, optional `is_error`).
* Parallel tool calls are on by default. Return **all** `tool_result` blocks in **one** user message; splitting them trains Claude to stop calling in parallel.
* Append the full `response.content` as the assistant turn (keeps `tool_use` and thinking blocks).
* Descriptions should say when to call the tool ("Call this when the customer gives an order id"); recent Opus models reach for tools more conservatively.
* Server tools (web search, web fetch, code execution) run on Anthropic's infrastructure, not in your code and not "in the model". `pause_turn` can come back from long server-tool turns; resend the conversation to continue, and for code execution send the container id back too (code execution page, "`pause_turn` stop reason": "Send the response's container ID back with that request ... Without it, the request runs in a new container, and files from earlier in the turn are lost"). Observed: `ContainerParams` has the keys `id` and `skills`; `Message` has a `container` field.
* Error results should tell Claude what to try next. `labkit.shop.check_stock` lists every valid SKU in its error, and `shop.find_products(query)` backs lab 03's third tool.
* SDK tool runner (beta, for "Go further"): `from anthropic import beta_tool`, `client.beta.messages.tool_runner(model=..., max_tokens=..., tools=[fn], messages=[...])`, `runner.until_done()`. Observed methods on `BetaToolRunner`: `add_tools, append_messages, close, compact_before_next_turn, generate_tool_call_response, remove_tools, set_messages_params, until_done`.

## 5. Agent Skills and code execution (lab 06)

Sources: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview, https://platform.claude.com/docs/en/build-with-claude/skills-guide, https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool

* **Skills API is out of beta.** Use `client.skills.*`, no beta header. `client.beta.skills` with `skills-2025-10-02` is the old shape (fields `display_title`, `latest_version`); new shape uses `display_name`, `latest_version_id` (`skver_...`), `source` as an object (skills-guide, "Migrate from skills-2025-10-02"). Observed: `client.skills` exists on the v2 client.
* Upload: `from anthropic.lib import files_from_dir`, then `skill = client.skills.create(files=files_from_dir("path/to/skill"))`; read `skill.id` and `skill.latest_version_id`. New version: `client.skills.versions.create(skill_id, files=files_from_dir(...))`. Delete: deleting a Skill now deletes all its versions (skills-guide, "Deleting a Skill").
* `SKILL.md` frontmatter: `name` up to 64 characters, lowercase letters, numbers, hyphens, no XML tags, no reserved words `anthropic` or `claude`; `description` non-empty, up to 1,024 characters, no XML tags. Upload under 30 MB. `display_name` optional, derived from `name`, not unique (skills-guide, "Requirements").
* Use in a request: `container={"skills": [{"type": "custom", "skill_id": "skill_...", "version": "latest"}]}` and a code execution tool in `tools`. Up to 20 skills per request (skills guide, "Request limits": "Maximum Skills for each request: 20").
* `client.skills.create(files=..., display_name=...)`: `display_name` is an optional parameter (observed signature, anthropic 2.14.0). `files_from_dir` walks every file, so filter out dotfiles and `__pycache__` before uploading.
* **Data handling:** "Custom Skills are accessible to your entire workspace, not scoped to an end user, conversation, or session" (skills guide warning). Agent Skills: ZDR "Not eligible" (overview). Code execution: ZDR not eligible, "Container data retained up to 30 days" (code execution page, data handling).
* **Code execution tool version for lab 06:** the Skills guide's examples use `code_execution_20250825`, whose results are `bash_code_execution_tool_result` and `text_editor_code_execution_tool_result`. Versions 20260120 and later add a Python REPL path (`server_tool_use` named `code_execution`, result `code_execution_tool_result`, per the platform review; not re-checked). Lab 06 uses 20250825 and its collectors accept both shapes.
* **Conflict found:** the claude-api skill says to call Skills through `client.beta.messages.create` with beta `code-execution-2025-08-25` and tool `code_execution_20260521`. The live docs say none of the three code execution tool versions (`code_execution_20250825`, `code_execution_20260120`, `code_execution_20260521`) needs a beta header, and the Skills guide's Python example uses plain `client.messages.create(..., container=..., tools=[{"type": "code_execution_20250825", "name": "code_execution"}])`. Observed: v2's non-beta `messages.create` accepts `container`. **Use the docs:** plain `client.messages.create`. Revised 2026-11-27: lab 06 uses `code_execution_20250825`, the version in every Skills guide example (see the bullet above); every supported model accepts all three.
* Loading model (overview, "How Skills work"): level 1, `name` and `description`, always in the system prompt, about 100 tokens per skill; level 2, the `SKILL.md` body, read with bash when the request matches; level 3, bundled files, read or run only when referenced, and a script's code never enters context, only its output. Files land at `/skills/{skill-name}/` in the container, where the folder is the `SKILL.md` `name`, not the `skill_01...` id (skills-guide, "How Skills are loaded"). Seen in the live run of 2026-11-27: Claude opened `/skills/little-pika-returns/SKILL.md` with the text editor's `view` command, not with bash, and then ran the script with bash.
* Container limits: no network, no runtime package installs, fresh container unless you pass a container id (skills-guide, "Environment constraints"). So a skill that needs shop data must bundle it.
* Availability: Messages API on Claude API, Claude Platform on AWS, Claude Models on Google Cloud (Anthropic managed), Foundry hosted on Anthropic. **Not on Amazon Bedrock** (skill `shared/platform-availability.md`, "Agent Skills (Messages API)" row: Bedrock No; code execution row: Bedrock No). Lab 06 cannot run with `LAB_PROVIDER=bedrock`.
* Response blocks: `server_tool_use` (what Claude ran, for example `bash_code_execution` with `input.command`), `bash_code_execution_tool_result` (`content.stdout`, `.stderr`, `.return_code`), `text_editor_code_execution_tool_result` (code-execution-tool page, "Response format"; skill `python/claude-api/tool-use.md`).
* Custom skills do not sync across surfaces: API uploads are not visible in claude.ai or Claude Code, and Claude Code's `.claude/skills/` folders are separate (overview, "Cross-surface availability").

Lab numbers in this file follow the revised order: 01 first call, 02 tools, 03 memory, 04 MCP, 05 Agent SDK, 06 skills.

## 6. MCP Python SDK v2 (lab 04)

Sources: https://modelcontextprotocol.io/llms.txt, https://py.sdk.modelcontextprotocol.io/whats-new/, https://py.sdk.modelcontextprotocol.io/client/, https://py.sdk.modelcontextprotocol.io/client/transports/, https://py.sdk.modelcontextprotocol.io/get-started/testing/, https://py.sdk.modelcontextprotocol.io/servers/tools/, https://py.sdk.modelcontextprotocol.io/run/

* Package `mcp` 2.3.0. Protocol revision `2026-07-28`, which drops the connection handshake and the session; v2 clients probe and fall back for older servers.
* **Server:** `from mcp.server import MCPServer` (v1's `from mcp.server.fastmcp import FastMCP` is gone, not deprecated). `mcp = MCPServer("name")`, `@mcp.tool()` on a typed function (name from the function, description from the docstring, schema from type hints), `mcp.run()` defaults to stdio; `mcp.run(transport="streamable-http", port=...)` serves `http://127.0.0.1:<port>/mcp`. Errors for the model: `from mcp.server.mcpserver.exceptions import ToolError`.
* **Client:** `from mcp import Client, StdioServerParameters`. `async with Client(StdioServerParameters(command=sys.executable, args=[server_path])) as client:` then `await client.list_tools()` (`.tools`, each with `.name`, `.description`, `.input_schema`) and `await client.call_tool(name, arguments)` (`.content`, `.structured_content`, `.is_error`). `Client("http://.../mcp")` uses Streamable HTTP. `Client(mcp_server_object)` connects in memory, for tests.
* **Field names are snake_case in v2** (`input_schema`, `structured_content`, `is_error`); v1 used camelCase (`inputSchema`). Old tutorials break here with `AttributeError`.
* Observed with mcp 2.3.0 (offline, stdio subprocess and in memory): `client.protocol_version == "2026-07-28"`; a tool returning `str` gets an `output_schema` of `{"result": string}`; a tool returning `dict` came back with `structured_content=None` and an indented JSON text block; bad arguments come back as `is_error=True` with a pydantic validation message, not an exception. **The generated `input_schema` includes `title` keys** (`"title": "Order Id"`, `"title": "lookup_orderArguments"`), although the Tools docs page says titles are dropped. Harmless for the Claude API, but do not assert on exact schemas.
* stdout is the wire for stdio servers. v2 diverts flushed prints to stderr while serving, but import-time or buffered prints can still corrupt the stream. Log with `logging`.
* **The stdio child does not inherit your environment.** Client transports page: "It gets a minimal allow-list (`HOME`, `LOGNAME`, `PATH`, `SHELL`, `TERM` and `USER` on POSIX) ... Pass it explicitly with `env=`; those variables are merged on top of the allow-list." So lab 04 passes `env={"LAB_REPLAY": ...}`, or labkit in the child would load `.env` during replay.
* **Errors inside `async with Client(...)` arrive as nested exception groups** (platform and trainer reviews, observed with mcp 2.3.0; reproduced in `tests/test_labkit_behaviors.py`). `labkit.run_async` and `Checks.checkpoint` report the innermost error. A server tool body that raises `NotImplementedError` reaches the client as `is_error` with `Error executing tool <name>`.
* `ClientSession` plus manual `initialize()` still works in v2 (the migration guide says its public surface is unchanged), so it is not a failure row. Removed v1 names that are: `streamablehttp_client` and `McpError` imports (per the platform review, from the v2 migration guide; not re-checked here).
* Anthropic SDK helpers (optional, for "Go further"): `from anthropic.lib.tools.mcp import async_mcp_tool, mcp_tool` convert MCP tools for the tool runner; they read `input_schema` in both camelCase and snake_case, so they work with mcp 2.x (source: https://github.com/anthropics/anthropic-sdk-python/blob/main/src/anthropic/lib/tools/mcp.py).

### MCP connector (context for lab 04's framing)

Source: https://platform.claude.com/docs/en/agents-and-tools/mcp-connector

* The Messages API can act as the MCP client for remote servers: `client.beta.messages.create(..., mcp_servers=[{"type": "url", "url": ..., "name": ..., "authorization_token": ...}], tools=[{"type": "mcp_toolset", "mcp_server_name": ...}], betas=[...])`. Both halves are required.
* **New beta header:** `mcp-client-2026-09-15` includes everything in `mcp-client-2025-11-20` and adds pinning of a server's tool list. Claude API and Google Cloud (Anthropic managed) accept it; Claude Platform on AWS and Foundry take only `mcp-client-2025-11-20`. Not on Bedrock or Vertex.
* Remote servers only, reachable from Anthropic's infrastructure. A `localhost` server from lab 04 cannot be used with the connector; that is why lab 04 uses a client in your own code. Connector page, "Limitations": "only tool calls are currently supported" and "The server must be publicly exposed through HTTP".

## 7. Claude Agent SDK for Python (lab 05)

Sources: https://code.claude.com/docs/en/agent-sdk/overview, https://code.claude.com/docs/en/agent-sdk/python, https://code.claude.com/docs/en/agent-sdk/quickstart, https://code.claude.com/docs/en/agent-sdk/mcp, https://code.claude.com/docs/en/agent-sdk/permissions

* Install: `uv add claude-agent-sdk`. The wheel bundles a native Claude Code binary; installs from the source distribution (for example ARM64 Windows) do not, and raise `CLINotFoundError` until Claude Code is installed natively.
* `from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, UserMessage, SystemMessage, ResultMessage, TextBlock, ToolUseBlock, ToolResultBlock`.
* `async for message in query(prompt=..., options=..., transport=None)`. `transport` accepts a custom `Transport` (documented as a low-level interface that may change).
* `ClaudeAgentOptions` fields the lab uses: `model`; `system_prompt` (modifying system prompts page: "Custom string: a prompt you write yourself. The SDK sends only what you provide"); `mcp_servers` (`{"shop": {"type": "stdio", "command": ..., "args": [...]}}`); `tools` (`[]` removes every built-in tool; source: the CLI reference for `--tools`. It also matters for tool search, which is on by default and defers MCP tools; per the platform review, leaving ToolSearch out of `--tools` makes MCP tools load up front); `strict_mcp_config` (Python reference: "When True, use the servers passed in mcp_servers and ignore project .mcp.json, user settings, plugin-provided MCP servers, and claude.ai connectors"; default False); `allowed_tools` (pre-approves; MCP tools are named `mcp__<server>__<tool>`); `permission_mode` (`"dontAsk"` denies anything not pre-approved); `setting_sources` (`[]` stops loading user, project, and local settings, CLAUDE.md, and `.claude/` skills); `env`; `max_turns`; `max_budget_usd` (a client-side estimate; the run stops soon after it); `effort`.
* **What `setting_sources=[]` does not stop** (Use Claude Code features in the SDK, "What settingSources does not control"): managed policy settings; "`~/.claude.json` global config: Always read"; auto memory ("Loaded into the system prompt at session start"; disable with `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in `env`); claude.ai MCP connectors when the session uses a claude.ai login. Lab 05 therefore also sets `strict_mcp_config=True` and the auto-memory variable.
* The init `SystemMessage` carries machine-specific fields (`cwd`, `plugins` with absolute paths, `apiKeySource`, every configured MCP server). `labkit.agent.scrub` keeps only the fields lab 05 reads before a fixture is saved.
* `query()` can also yield `StreamEvent`, `RateLimitEvent`, and `ConversationResetMessage` (per the platform review, from the installed signature); `summarize()` skips types it does not handle.
* Claude Code is a separate program for networking: behind TLS inspection it takes extra certificates from `NODE_EXTRA_CA_CERTS` (Claude Code network configuration docs, referenced from the Bedrock page's troubleshooting section), and it reads `HTTPS_PROXY` itself.
* `ResultMessage` fields: `subtype` (`success`, `error_during_execution`, `error_max_turns`, `error_max_budget_usd`, ...), `is_error`, `num_turns`, `result`, `total_cost_usd` (client-side estimate), `usage`, `model_usage`, `permission_denials`, `stop_reason`.
* Auth: `ANTHROPIC_API_KEY` in the environment of the process. "The SDK doesn't load .env files automatically." Third-party products may not offer claude.ai login; use API keys (overview note). If a learner is signed in to Claude Code, the bundled runtime can use that login when no key is set (platform review). Which wins when both exist: in the live run of 2026-11-27, with a key set on a machine that also had a Claude Code login, Claude Code printed that `ANTHROPIC_API_KEY or another auth source is set and takes precedence over your claude.ai login` (one machine, one run). Bedrock: `CLAUDE_CODE_USE_BEDROCK=1` is the Invoke API with ids like `us.anthropic.claude-opus-5-5`; the Mantle endpoint, which uses the `anthropic.` ids labkit sends, needs `CLAUDE_CODE_USE_MANTLE=1` (Claude Code on Amazon Bedrock page, "Use the Mantle endpoint").
* MCP startup: stdio servers in `options.mcp_servers` get a first-turn connection wait of up to `MCP_TIMEOUT` (30 s default). The `system` init message lists connected `mcp__` tools (MCP page, "Connection timing").
* **Replay design, observed offline:** with a custom `Transport`, the SDK writes an `initialize` `control_request`, waits for a `control_response` whose `response.request_id` matches, then writes the prompt as a `user` line and parses whatever the transport yields with its real message parser. A transport that answers control requests with `{"subtype": "success", "request_id": ..., "response": {}}` and then yields recorded CLI messages produced `SystemMessage, AssistantMessage, UserMessage, AssistantMessage, ResultMessage` with SDK 0.2.189 (see `tests/test_offline_replay.py`). The default subprocess transport is `claude_agent_sdk._internal.transport.subprocess_cli.SubprocessCLITransport(prompt=..., options=...)`, an internal path.

## 8. Memory tool (lab 03)

Source: https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool

* Declare `{"type": "memory_20250818", "name": "memory"}` on plain `client.messages.create`. No beta header. Available on every model.
* Client-side: Claude sends `tool_use` blocks with `input.command` in `view`, `create`, `str_replace`, `insert`, `delete`, `rename`; paths start with `/memories`, which your handler maps to real storage. "Memory lives entirely in your application."
* The API adds a memory protocol to the system prompt when the tool is present ("ALWAYS VIEW YOUR MEMORY DIRECTORY BEFORE DOING ANYTHING ELSE..."); you do not send it.
* Python helpers: `from anthropic.tools import BetaLocalFilesystemMemoryTool, BetaAbstractMemoryTool` (note: `anthropic.tools`, the docs' path; `anthropic.lib.tools` also exports `BetaAbstractMemoryTool`). Observed: `BetaLocalFilesystemMemoryTool(base_path="./memory")` (`base_path` is typed `str`) stores `/memories/x` at `<base_path>/memories/x`, creates the root on init, rejects paths that do not start with `/memories` or that escape it by raising `anthropic.lib.tools.ToolError`.
* `memory.call(input)` is `BetaAbstractMemoryTool.call(self, input)` in the SDK source (`anthropic/lib/tools/_beta_builtin_memory_tool.py`); the docs page shows only the tool runner. It builds the command without validation, so a malformed input can raise `AttributeError` or `NotImplementedError` rather than `ToolError`: catch `Exception` in a manual loop.
* All six methods are abstract (observed `__abstractmethods__`: create, delete, insert, rename, str_replace, view), so a subclass must define all six.
* Security: never store secrets; restrict paths; use per-user directories in multi-user systems (memory page, "Security considerations").

## 9. Amazon Bedrock client setup

Source: https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock

* Python: `from anthropic import AnthropicBedrockMantle`; `AnthropicBedrockMantle(aws_region="us-east-1")`. Install `anthropic[bedrock]`. Observed constructor: `aws_access_key, aws_secret_key, aws_session_token, aws_region, aws_profile, api_key, skip_auth, base_url, timeout, max_retries, default_headers, default_query, open_telemetry, http_client, middleware`. It accepts `http_client`, so the replay transport could be injected, but fixtures are recorded against the Claude API only.
* Credentials: what you pass, else `AWS_BEARER_TOKEN_BEDROCK`, else the AWS credential chain.
* Model ids carry an `anthropic.` prefix: `anthropic.claude-opus-5-5` (access "See Access" on that page; some models need an access request).
* API version 2026-10-21 on Bedrock is available only for Claude 4.7 and later (migration page warning).
* `AnthropicBedrock` (no "Mantle") is the legacy `bedrock-runtime` path.
* Not on Bedrock: Agent Skills, code execution, MCP connector, Files API, Batches, Models API (skill platform table). Memory tool and client tools are available. Observed: `AnthropicBedrockMantle` has no `skills` attribute, so lab 06 must refuse before touching it. SigV4 signing happens inside the client, so the labkit transport does not interfere (platform review).
* **Nothing Bedrock was run.** There are no AWS credentials on the build machine.

## 10. Record and replay mechanism (labkit)

Sources: skill `python/claude-api/README.md` ("Custom HTTP client"), observed in `.venv`

* The v2 client takes `http_client=anthropic.DefaultHttpxClient(...)`. `DefaultHttpxClient` forwards `transport=` to `httpx2.Client` (observed). Use `httpx2`, never `httpx`; an `httpx` object is rejected or fails at request time.
* Replay returns `httpx2.Response(status, headers, content)` from a `httpx2.BaseTransport.handle_request`; the SDK parses it into `anthropic.types.Message` exactly as it would a live response (observed in `tests/test_offline_replay.py`, including `_request_id` from the `request-id` header).
* Async clients take `anthropic.DefaultAsyncHttpxClient(transport=<httpx2.AsyncBaseTransport>)`; labkit wraps the sync transports with a small adapter.
* The v2 client also has a `middleware=` parameter (observed, not researched further). The transport approach is enough.
* **A custom transport turns off proxy environment variables.** Observed in `httpx2/_client.py`: `allow_env_proxies = trust_env and transport is None`. So `LiveTransport` and `RecordTransport` send through an inner `httpx2.Client()`, which reads `HTTPS_PROXY`, `NO_PROXY`, and `SSL_CERT_FILE`; `tests/test_live_proxy.py` proves the client sends `CONNECT` to a local proxy socket. httpx2 uses `SSL_CERT_FILE` first and otherwise the operating system trust store on macOS and Windows (trainer review, from `httpcore2/_ssl.py`), so a stale `SSL_CERT_FILE` is a likely cause of certificate errors, not the fix.
* **Multipart uploads arrive as an unread stream.** Reading `request.content` first raises `httpx2.RequestNotRead`, which the SDK reports as `APIConnectionError: Connection error`. labkit calls `request.read()` first; `tests/test_labkit_behaviors.py` replays a `skills.create` upload.
* The SDK's retry logic reads `retry-after-ms`, `retry-after`, and `x-should-retry` (observed in `anthropic/_base_client.py`), so live responses pass every header except hop-by-hop ones, and record mode never stores a 408, 409, 429, or 5xx.
