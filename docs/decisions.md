# Why these boundaries exist

[Overview](../README.md) · [Architecture](architecture.md) · [Test the trade-offs](evaluation.md)

## Keep the main thread untouched

[Claude Code’s terminal side questions](https://code.claude.com/docs/en/interactive-mode#side-questions-with-btw) work well when the answer is already in context. [Codex side chats](https://developers.openai.com/codex/cli/slash-commands/) are another option. Try them first if you work inside those clients.

SideNote targets a narrower workflow. You select text in Zed, choose the answering provider independently and ask follow-ups while the original task continues. A separate process keeps the exchange out of the main session. It needs an explicit handoff because it starts without the parent’s history.

## Read on demand

[Zed external agents](https://zed.dev/docs/ai/external-agents) manage their own sessions. Saved transcripts let SideNote work without sitting between Zed and the agent. The cost is incomplete visibility into unsaved turns and dependence on changing log formats.

**Revisit if** a supported integration can supply a stable session ID, turn and selected text. A direct reference would be more reliable than matching words.

## Let the agent investigate

A worker can throw while the API returns success. Following that path with language-specific rules gets brittle when a project changes frameworks. The [Hermes side-thread example](https://hermesagent.com/docs/developer-guide/plugin-llm-access) illustrates how to give a separate investigation a small set of tools.

SideNote delegates search to Claude Code in trusted projects. Excerpts keep their place because a developer can inspect the exact snippets first. Codex stays in reviewed mode until its access limits are tested independently.

**Revisit if** the [comparison](evaluation.md) shows that the extra access rarely improves evidence or costs too much.

## Measure warm sessions honestly

Reusing a Claude process makes short follow-ups possible. A smaller message tells us how much SideNote sent. Provider-reported usage tells us how many tokens were processed or cached. Measure both before claiming savings.
