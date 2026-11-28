# Lab 01 quick reference: who holds the conversation

**The answer.** A plain API call carries no conversation state from one request to the next: your app stores the conversation and sends all of it each time.

## Customer questions

**"Does Anthropic keep my users' chat history?"** Not as conversation state from a plain call: your app holds the history and sends it with every request. *Caveat:* that is about conversation state, not data retention. For how long the API retains inputs and outputs, point to https://platform.claude.com/docs/en/manage-claude/api-and-data-retention. Message threads (beta) do keep a conversation, for minutes.

**"Doesn't resending everything cost more?"** Yes. The input grows every turn, billed at the full input price. *Caveat:* unless you cache the prefix (prompt caching), so the repeated part is read from the cache at a lower price.

**"Can the API keep it for us?"** For short gaps, message threads (beta) keep a conversation on the server. For a hosted, stateful agent, use Managed Agents sessions. *Caveat:* a thread expires 5 minutes after its last request, and the docs still tell you to keep your own copy. Threads are not ZDR eligible and not on Amazon Bedrock.

## Who sends what

`your code -> Claude API: system + the whole message list; Claude API -> your code: content blocks + usage`

## Status and availability

A plain Messages API call:

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | yes | GA | none |
| Amazon Bedrock | yes | GA | none |
| Google Cloud | yes (Anthropic managed and Google managed) | GA | none |
| Microsoft Foundry | yes | GA | none |

Message threads (question 3):

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | yes | beta | `message-threads-2026-08-12` |
| Amazon Bedrock | no | | |
| Google Cloud | yes, Anthropic managed only | beta | `message-threads-2026-08-12` |
| Microsoft Foundry | yes | beta | `message-threads-2026-08-12` |

Claude Platform on AWS, which is not Amazon Bedrock, has both (threads in beta, same header). The Amazon Bedrock rows come from the documentation; these labs have not been run against a live AWS account.

Verified on 2026-11-27 against https://platform.claude.com/docs/en/build-with-claude/working-with-messages
Verified on 2026-11-27 against https://platform.claude.com/docs/en/build-with-claude/message-threads

## Do not say

* "The API keeps nothing." It sounds like a retention promise. Say: "A plain call carries no conversation state."
* "Claude remembers you." Say: "Your app sends the history with each request."
* "With threads you don't need to store history." Say: "Threads are a beta, best-effort store for short gaps. You still keep your own copy."

## The request shape

```python
response = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=16000,
    system=SYSTEM,
    messages=messages,  # the whole conversation, every time
)
text = "".join(b.text for b in response.content if b.type == "text")
messages.append({"role": "assistant", "content": response.content})  # Claude's reply, unchanged
```
