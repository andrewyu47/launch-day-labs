# Lab 03 quick reference: assistant memory

## The answer, in customer words

The assistant's memory is files your code stores and hands back when Claude asks.

## Three customer questions

**"Where does the memory of my customers live?"** In storage your code chooses: a folder per customer in this lab, a database in production.
Caveat: at rest it is your storage. When Claude reads a file, its text is sent to the API like any other prompt content.

**"Can one customer see another's memory?"** Only if your code points them at the same folder.
Caveat: your handler is what maps `/memories` to real storage, so give each customer a folder (or key prefix) of their own.

**"Can we delete it?"** Yes. It is your file or row; delete it.
Caveat: that removes your copy. Text that earlier requests already sent to the API follows the API's retention rules: https://platform.claude.com/docs/en/manage-claude/api-and-data-retention

## Who sends what to whom

`Claude API -> your code: tool_use memory view /memories/x; your code -> your storage; your code -> Claude API: tool_result with the file's text`

## Status and availability

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | Yes, all models | GA (not marked beta) | None |
| Amazon Bedrock | Yes, all models (mantle and bedrock-runtime) | GA (not marked beta) | None |
| Google Cloud | Yes, all models (Anthropic managed and Google managed) | GA (not marked beta) | None |
| Microsoft Foundry | Yes, all models | GA (not marked beta) | None |

The docs page also lists Claude Platform on AWS, and marks the memory tool ZDR eligible (covered models excluded), since the storage is yours. The Bedrock row was written from the documentation and has not been run against a live account. This lab ran live once, on the Claude API, on 2026-11-27; the other rows come from the documentation.

Verified on 2026-11-27 against https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool

## Do not say

* "Claude remembers your customers." Say instead: "Your app stores what Claude asks it to keep."
* "The data never leaves your systems." Say instead: "It is stored in your systems. When Claude reads it, the text is sent to the API."
* "Memory is a beta feature." Say instead: "The memory tool needs no beta header. Only the SDK's helper class has Beta in its name."

## The request shape

```python
client.messages.create(..., tools=[..., {"type": "memory_20250818", "name": "memory"}])  # plain call, no beta header

memory = BetaLocalFilesystemMemoryTool(base_path=str(MEMORY_ROOT / customer_id))  # from anthropic.tools
reply = memory.call(block.input)  # for each tool_use named "memory"; send reply back as its tool_result
```
