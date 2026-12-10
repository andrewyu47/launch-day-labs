# Quick reference: skills on the Claude API

A skill is a folder Claude opens only when a request needs it. Until then, it costs about 100 tokens.

## Three customer questions

**"We have fifty procedures. Do we pay for fifty prompts on every request?"**
No. Each attached skill adds only its name and description, about 100 tokens, and Claude opens the rest when a question needs it. At most 20 skills attach to one request, and anything Claude opens counts as input.

**"Where does the skill's code run?"**
In Anthropic's code execution container. Claude runs the script with bash, and only the output enters Claude's context, not the code itself. The container has no network and can't install packages, so the script has to rely on the standard library and whatever data it is handed.

**"Who can see our skills, and how long is data kept?"**
Custom skills are visible to the whole workspace, and container data is kept up to 30 days. Skills and code execution are not eligible for zero data retention.

## Who sends what to whom

`your code -> Claude API: upload (once); then messages + skill id + code execution tool; Claude API container: reads SKILL.md, runs the script; Claude API -> your code: the commands it ran with their output, then the answer`

## Status and availability

| Platform | Available | GA or beta | Beta header |
| --- | --- | --- | --- |
| Claude API | Yes | Out of beta | None |
| Claude Platform on AWS | Yes | Out of beta | None |
| Amazon Bedrock | No | | |
| Google Cloud | Yes, Anthropic managed only | Out of beta | None |
| Microsoft Foundry | Yes, hosted on Anthropic only | Out of beta | None |

Skills need the code execution tool (`code_execution_20250825`), which the docs list on the same four platforms with no beta header. The Bedrock row comes from the docs and hasn't been tested against a live AWS account.

* Verified on 2026-11-27 against https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
* Verified on 2026-11-27 against https://platform.claude.com/docs/en/build-with-claude/skills-guide
* Verified on 2026-11-27 against https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool

## Do not say

* "The skill is in the prompt." Say instead: "The name and description are; the rest loads on demand."
* "Bundle your data in the skill." Say instead: "The lab bundles a snapshot as a shortcut. In production a tool call supplies the data and hands it to the script."
* "Upload it once and it works everywhere." Say instead: "API uploads stay on the API. Claude Code and the Agent SDK read skills from folders on disk."

## The request shape

```python
skill = client.skills.create(files=files_from_dir("little-pika-returns"))  # once
client.messages.create(
    model=..., max_tokens=..., messages=[...],
    container={"skills": [{"type": "custom", "skill_id": skill.id, "version": "latest"}]},
    tools=[{"type": "code_execution_20250825", "name": "code_execution"}],
)
```
