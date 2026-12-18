# Why build a separate chat?

[SideNote](../README.md) / Design decisions · [Architecture](architecture.md)

[Claude Code’s `/btw`](https://code.claude.com/docs/en/interactive-mode#side-questions-with-btw) and [Codex’s `/side`](https://developers.openai.com/codex/cli/slash-commands/) already cover quick questions in their clients. SideNote is for the moment you copy a line in **Zed** and want another session, possibly with a different provider, to explain it.

## Four choices and their costs

| Choice | Why | Cost |
| --- | --- | --- |
| [Read saved turns](../src/sidenote/context/transcripts.py) | No background model calls or editor proxy | Unsaved replies can be missing. Repeated text needs a choice. |
| [Keep a separate session](../src/sidenote/session.py) | A follow-up never steers the main agent | The side agent only knows the context it receives. |
| [Review excerpts first](../src/sidenote/context/repository.py) | You see which snippets will leave the machine | Ranking can miss the file that handles an error. |
| [Offer Claude search](../src/sidenote/providers/claude.py) | Claude can follow references across files | Each read may share more code and consume more tokens. |

## Why keep both search paths?

A worker throws. Does the caller get an error? The answer lives in the handler. The [experiment](evaluation.md) shows exactly where a short excerpt stops helping.

The [Hermes side-thread pattern](https://hermesagent.com/docs/developer-guide/plugin-llm-access) informed the limited tool set. SideNote uses the installed Claude CLI for the investigation. Its results stay in the side chat.
