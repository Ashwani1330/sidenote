# From selection to side chat

[Overview](../README.md) · [Design decisions](decisions.md) · [Evaluation](evaluation.md)

A developer copies “The cache key now includes the locale” and asks “Why?” The preceding question explains the bug. French readers were seeing English articles. The checkout shows whether the fix actually separates the two entries.

```mermaid
flowchart TD
    A["Copied sentence"] --> C{"Matching replies?"}
    B["Saved messages in this project"] --> C
    C -->|One| D["Attach the surrounding exchange"]
    C -->|Several| E["Choose a turn or skip"]
    E -->|Choose| D
    E -->|Skip| F["Use the selection alone"]
    C -->|None| F
    D --> G["Prepare the side question"]
    F --> G
    G --> H{"Source access"}
    H -->|Excerpts| I["Review ranked snippets"]
    H -->|Workspace agent| J["Approve Claude file access"]
    H -->|No source| K["Skip code lookup"]
    I --> L["Separate side session"]
    J --> L
    K --> L
```

## What the observer sees

The [observer](../src/sidenote/context/transcripts.py) reads complete records from saved Claude and Codex transcripts. It matches the copied words after normalizing Markdown and punctuation. For a match, it includes the preceding exchange, the original question, nearby reply text and up to two later messages.

The later messages stay separate so a correction can't silently replace the original statement. A changed preview requires another review. An unsaved buffer or missing log leaves a gap. Run `python3 examples/trace.py` to see the fields.

## Who finds the code?

| Path | Decision |
| --- | --- |
| [Excerpts](../src/sidenote/context/repository.py) | Rank tracked files locally. Some JS and TS requests also offer [Trace outcome](../src/sidenote/context/outcome.py) to inspect the return path. |
| [Workspace agent](../src/sidenote/providers/claude.py) | Skip ranking. Claude chooses whether to search, which files to read and when to answer. SideNote checks the reported tools and counts requests. |
| No source | Skip both paths. The conversation may still contain code. |

## What survives a follow-up?

The [session key](../src/sidenote/context/payload.py) separates projects, branches, parent logs, observer resets, providers and access levels. An unmatched passage uses its own digest. Workspace access also depends on directory identity.

```mermaid
flowchart TD
    A["Next question"] --> B{"Same live Claude session within budget?"}
    B -->|Yes| C["Send only changed fields and question"]
    B -->|No| D["Send snapshot and up to two recent exchanges"]
    D --> E["New Claude or ephemeral Codex process"]
    C --> F{"Answer received?"}
    E --> F
    F -->|Yes| G["Keep exchange in side history"]
    F -->|No| H["Close process and preserve draft"]
```

[SideChat](../src/sidenote/session.py) keeps six histories of eight exchanges in memory. The [driver](../src/sidenote/providers/driver.py) rotates Claude after eight questions or 32,000 prompt and answer characters. Tool results can add tokens beyond this count. Each question has a 120-second timeout.
