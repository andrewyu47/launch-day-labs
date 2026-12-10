# Quick reference: give Claude a tool

## The answer

Claude asks for a lookup, and your code runs it and decides what Claude sees.

## Customer questions

"Can Claude get into our order database?" No. It can only ask your code, and it only sees what your code returns. Note that server tools like web search and code execution do run on Anthropic's side without your code.

"What stops it calling something dangerous?" You only define the tools you want, and your code can refuse any call. Keep in mind that a tool you define runs with whatever access your code gives it, so scope that access.

"How many calls does an answer take?" One per round of tool requests, plus one for the final answer, so at least two when a tool is used. Claude picks the count each run. Our recorded run took three calls: two lookups, then the answer.

## Who sends what to whom

`your code -> Claude API: tools + messages; Claude API -> your code: tool_use; your code -> your database; your code -> Claude API: tool_result`

## Status and availability

Tools you define (client tools) are part of the Messages API.

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | yes | GA | none |
| Amazon Bedrock | yes | GA | none |
| Google Cloud | yes (Anthropic managed and Google managed) | GA | none |
| Microsoft Foundry | yes | GA | none |

The SDK's tool runner (the lab's Go further task) is in beta on all four. By default it keeps the conversation in a message thread. Threads need the beta header `message-threads-2026-08-12` and exist only on the Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), and Microsoft Foundry. On Amazon Bedrock and Google Cloud (Google managed), pass `thread=False`. I wrote the Amazon Bedrock rows from the documentation without running them against a live account.

Verified on 2026-11-27 against https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools

Verified on 2026-11-27 against https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner

Verified on 2026-11-27 against https://platform.claude.com/docs/en/build-with-claude/message-threads

## Do not say

* "Claude connects to your database." Say "Claude asks your code, and your code queries the database."
* "Claude executes your functions." Say "Your code executes them and sends back the result."
* "The model looked it up." Say "Our code looked it up and sent the model what it found."

## The request shape

```python
response = client.messages.create(model=..., max_tokens=..., system=..., messages=messages,
                                  tools=[{"name": ..., "description": ..., "input_schema": {...}, "strict": True}])
# stop_reason == "tool_use": your code runs each tool_use block, then the next request adds
messages += [{"role": "assistant", "content": response.content},
             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": ..., "content": "...", "is_error": False}]}]
```
