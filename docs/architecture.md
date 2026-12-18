# How a sentence becomes a question

[README](../README.md) · [Decisions](decisions.md) · [Evaluation](evaluation.md)

The important boundary is one-way. SideNote can read the visible conversation that led to an answer. There is no path that appends a question, answer or summary to the main agent.

```mermaid
flowchart TD
    A["Zed agent reply"] --> B["Main task continues"]
    B --> C["Tests and implementation"]
    A -. "Copy one sentence" .-> D["SideNote"]
    D --> E["Ask a question"]
    E --> F["Read the explanation"]
    F --> G{"Another question?"}
    G -->|Yes| E
    G -->|No| H["Hide or quit"]
```

## Walk through a real lookup

Run `python3 examples/trace.py` from the repository root. All code and messages in this example are invented, but the lookup runs through the application’s real preparation path.

A reader asks the main agent to fix a bug where French readers sometimes see English articles. The agent replies that it changed `article_key` in `cache.py`. You copy one sentence.

> The cache key now includes the locale.

Your question is “What would break if we left it out?” Four kinds of evidence help resolve that question.

1. **Workspace.** The chosen root establishes which saved conversations and tracked files to consider. The repository map describes the checkout with a branch, revision, source types and directory counts.
2. **Conversation.** The observer finds the selected string within an assistant message. The nearby text supplies the function and filename. The preceding user message says what went wrong.
3. **Current implementation.** Code search ranks the function definition. A numbered excerpt shows that changing the locale changes the key for the same article.
4. **Side history.** A subsequent “What about fallback languages?” can reuse the discussion without asking the main agent to reconstruct it.

```mermaid
flowchart TD
    Q["Selection and question"] --> M["Find matching replies"]
    T["Saved workspace transcripts"] --> M
    M --> N{"How many matches?"}
    N -->|One| A["Anchor to a turn"]
    N -->|Several| P["Choose a turn or skip"]
    P -->|Choose| A
    P -->|Skip| U["No parent messages"]
    N -->|None| U
    A --> S["Rank source excerpts"]
    U --> S
    R["Tracked files on disk"] --> S
    S --> D["Prepare a draft"]
    H["Scoped side history"] --> D
    D --> V["Review changed workspace context"]
    V --> W["Answer in the side chat"]
```

Source lookup is optional. A draft can contain only the selection and question. The observer reads local files on demand. It does not make inference requests while you work.

## When a request field crosses files

Suppose the selected sentence is “Sends `draftOnly: true` to `/publish`.” The question “Why?” needs both the caller and the code that decides whether to publish. [The HTTP lookup](../src/sidenote/context/http.py) runs locally over the same filtered source candidates as ordinary search.

1. Find the field inside a nearby JS or TS client call. Keep the opening call and URL even when the body is long.
2. Look for a URL literal or a simple constant or getter. A unique matching method and path can lead to a named handler. Duplicate routes stay unresolved.
3. Look for field forwarding and conditional checks. Numbered lines separated by an ellipsis come from different parts of a file.

This is a heuristic. Wrapper clients, computed URLs and aliased fields may need manual inspection. A source default can differ from the deployed target. SideNote never calls the endpoint or reads an environment file to resolve it.

### Following the result back

A publishing worker can reject an article while the API replies with HTTP 200 and a review status. Seeing only the outbound request leaves that distinction unexplained.

[The optional lookup](../src/sidenote/context/outcome.py) uses the same filtered files. It looks for a catch near a worker call, fallback assignments near field checks, and functions that use the field to guard a response. When a guard is shared, it looks for the handlers that call it and their route declarations. Matching registrations indicate which routes exist in the code. They cannot tell you which server processed a particular request.

The preview shows these candidates separately. Enabling **Trace outcome** adds a separate field to the reviewed message. If a Claude session remains active, an unchanged request excerpt can stay in that session while only the extra field and new question travel on the next turn. Toggling the option requires no model calls. Dynamic dispatch, nested functions and indirect imports can leave gaps.

## What the observer observes

[transcripts.py](../src/sidenote/context/transcripts.py) reads visible text from Claude and Codex JSONL records. A file cursor records the last complete line. When a writer appends half a JSON record, SideNote waits for the terminating newline. A changed inode or a detected truncation invalidates prior state.

The window checks the matched file’s metadata while visible. The next preparation reads new records. This is why a freshly streamed sentence can be absent even while you can see it in Zed.

A match identifies a local file and byte offset. The displayed turn number counts retained user messages and can change as old messages fall out of the window. A passage that occurs in two replies requires a choice. Repeated text *inside one reply* uses the first matching line.

Later messages are labelled separately. If the agent first suggests changing the cache key and later retracts that proposal, the answer should distinguish those two events. A current source excerpt is evidence about the working tree today. It cannot prove what the file looked like during the earlier discussion.

## What stays warm

[session.py](../src/sidenote/session.py) owns the side histories. [payload.py](../src/sidenote/context/payload.py) defines the identity and decides what goes into a new request.

A session key combines the resolved root, branch, parent transcript, observer generation, answering provider and whether source lookup is enabled. For an unmatched passage a digest of the quote replaces the parent transcript. A different quote can reuse a confirmed parent. Two unrelated unmatched quotes stay separate.

```mermaid
flowchart TD
    A["Prepare next question"] --> B{"Which provider?"}
    B -->|Claude| C{"Same live session and within budget?"}
    C -->|Yes| D["Question and changed fields"]
    C -->|No| E["Snapshot and recent exchanges"]
    B -->|Codex| F["Snapshot and recent exchanges"]
    D --> G["Existing Claude process"]
    E --> H["New Claude process"]
    F --> I["Ephemeral Codex process"]
    G --> J["Remember successful exchange"]
    H --> J
    I --> J
```

There is one active provider process at a time. Switching from one conversation to another can evict the active process while keeping the earlier side history in RAM. A cold request replays at most two clipped exchanges. A warm request replaces changed fields, with `null` marking a removed field. Providers can still process earlier tokens. Reducing the size of the newest message does not establish a billing reduction.

## Boundaries in the code

| Responsibility | Implementation |
| --- | --- |
| Parse flags, choose headless or graphical execution | [cli.py](../src/sidenote/cli.py) |
| Read transcripts and identify the parent | [transcripts.py](../src/sidenote/context/transcripts.py) |
| Select and number source lines | [repository.py](../src/sidenote/context/repository.py) |
| Build snapshots, deltas and session identities | [payload.py](../src/sidenote/context/payload.py) |
| Scope history, prepare, send and reset | [session.py](../src/sidenote/session.py) |
| Start, stop, time out and rotate a process | [driver.py](../src/sidenote/providers/driver.py) |
| Encode provider-specific requests and results | [claude.py](../src/sidenote/providers/claude.py) and [codex.py](../src/sidenote/providers/codex.py) |
| Display, keyboard events, context review and worker callbacks | [window.py](../src/sidenote/desktop/window.py) |
| Render model output as text with GTK tags | [markdown.py](../src/sidenote/desktop/markdown.py) |

The headless entry points never initialize GTK. Worker threads handle model calls and question preparation. Completion callbacks update widgets through the GLib main loop.
