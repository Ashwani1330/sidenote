# How SideNote follows a conversation

[SideNote](../README.md) / Architecture · [Why this design](decisions.md)

> **Copied** — “The cache key now includes the locale.”<br>
> **You** — “What would break if we left it out?”

French readers sometimes saw English articles. Without the locale, both translations share the key `article:42`. The first reader picks the language for everyone.

## Trace one question

```sh
python3 examples/trace.py
```

The [offline example](../examples/trace.py) runs the lookup on a temporary checkout.

| Field | What it tells you |
| --- | --- |
| `user_at_selection` | Why the developer asked for a fix |
| `reply_near_selection` | The reply names `article_key` in `cache.py` |
| `code_now` | How the saved function builds `article:42:fr` |
| `sent` | `false` means the example made no provider call |

## How a line finds its conversation

```mermaid
flowchart TD
    A["Copied sentence"] --> C{"Match in this project?"}
    B["Saved replies"] --> C
    C -->|One| D["Attach surrounding messages"]
    C -->|Several| E["Choose a turn or skip"]
    E -->|Choose| D
    E -->|Skip| F["Prepare side question"]
    C -->|None| F
    D --> F
    F --> G["Apply source access and review"]
    G --> H["Separate Claude or Codex session"]
```

The [observer](../src/sidenote/context/transcripts.py) reads complete log records on demand. It normalizes Markdown and punctuation, then includes the preceding exchange, the selected turn and up to two later messages. Later corrections stay separate. SideNote never resumes the main session.

## Who finds the code?

In **Excerpts** mode, [local search](../src/sidenote/context/repository.py) ranks tracked files by filename, identifiers and nearby words. For some JS and TS calls, [Trace outcome](../src/sidenote/context/outcome.py) adds possible error and response paths.

**Workspace agent** skips ranking. After approval, Claude decides when to search. The [adapter](../src/sidenote/providers/claude.py) checks the reported tool set and counts requests. [See the missing-handler example](evaluation.md).

## What changes on a follow-up?

| Session | What SideNote sends |
| --- | --- |
| Same live Claude process | New question and changed fields |
| New Claude process or any Codex call | Current context and up to two clipped exchanges |

A [session](../src/sidenote/context/payload.py) belongs to one project, branch, parent log, provider and source mode. Without a match, only the same passage can reuse it.

<details>
<summary>Memory limits and cancellation</summary>

The session key also tracks observer resets and, for workspace access, directory identity. [SideChat](../src/sidenote/session.py) retains up to six histories of eight exchanges each. The [driver](../src/sidenote/providers/driver.py) starts a fresh Claude process after eight questions or 32,000 prompt and answer characters. A timeout after 120 seconds stops the process and keeps the draft. Tool results can add tokens beyond that character count.

</details>
