# Sentinel

Sentinel checks each command and file action that a coding agent proposes, and stops the riskiest ones before they run.
It works in Claude Code, Codex, GitHub Copilot CLI, GitHub Copilot in VS Code, Pi, and Google Antigravity, and it applies the same policy in each.

An agent can make a mistake or follow harmful instructions (prompt injection) hidden in a file, web page, or tool output it reads.
It can then run a command that damages your work or exposes private data.
Sentinel checks every tool call against deterministic, fixed rules with the goal of intercepting risky commands and escalating them to the user's judgement, so the check does not depend on the model's judgment.

## What Sentinel does with an action

Sentinel lets ordinary work through, asks you about actions that seem risky but may be legitimate, and refuses an action that an agent has no reason to take for you:

| Action                                                     | Sentinel's response |
| ---------------------------------------------------------- | ------------------- |
| Read project files, run tests, or commit                   | Allow               |
| Discard uncommitted changes with `git reset --hard`        | Ask                 |
| Change Sentinel's installed files or settings              | Ask                 |
| Read a private SSH key used to sign in to another computer | Refuse              |
| Run a command as an administrator with `sudo`              | Refuse              |

Your agent's own approval settings still apply on top of Sentinel's responses.

> **Note:** Sentinel can respond only in the ways each agent supports, so the same rule can reach you differently from one agent to the next.
> For example, Codex cannot show Sentinel's question, so in Codex Sentinel refuses each action that it asks about in other agents.
> The [response reference](https://ahgraber.github.io/sentinel-hooks/user-guide/asks-and-refusals.html#when-sentinel-prompts) lists what each agent shows.

## Limits

Sentinel inspects the text of each tool call, which is the agent's request to run a command or use a file tool.
It does not watch what a command does after it starts, so a command that hides its effect, for example in a variable or inside a script, can get past Sentinel.
Keep your agent's sandbox (its restrictions on file and network access) turned on, and read the [limits](https://ahgraber.github.io/sentinel-hooks/user-guide/limits.html) before you rely on Sentinel.

## Start here

1. [Install Sentinel in your agent](https://ahgraber.github.io/sentinel-hooks/user-guide/install.html).
2. [Try a first session](https://ahgraber.github.io/sentinel-hooks/user-guide/first-session.html) to see Sentinel allow an action, ask about one, and refuse one.
3. If Sentinel stops your work, [troubleshoot Sentinel](https://ahgraber.github.io/sentinel-hooks/user-guide/troubleshoot.html).

## More

- [Clear session-start findings](https://ahgraber.github.io/sentinel-hooks/user-guide/session-start-report.html)
- [Protect your own locations](https://ahgraber.github.io/sentinel-hooks/user-guide/user-policy.html)
- [Response reference](https://ahgraber.github.io/sentinel-hooks/user-guide/asks-and-refusals.html)
- [User policy reference](https://ahgraber.github.io/sentinel-hooks/user-guide/policy-reference.html)
- [Limits](https://ahgraber.github.io/sentinel-hooks/user-guide/limits.html)
