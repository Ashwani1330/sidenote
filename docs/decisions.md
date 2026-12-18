# Why SideNote works this way

[README](../README.md) · [Architecture](architecture.md) · [Evaluation](evaluation.md)

## Keep the question out of the coding agent’s history

The first use case was a developer reading a long reply in Zed. One sentence deserved a discussion, but the main agent still had a job to finish. Sending “why?” to that agent mixes a learning conversation with implementation instructions.

[Claude Code’s side questions](https://code.claude.com/docs/en/interactive-mode#side-questions-with-btw) demonstrate the value of a separate exchange. SideNote adds a selection as the starting point. It can also look up current source lines before the model is called. The side process never resumes the parent session.

The trade-off is incomplete awareness. The side model sees selected evidence. It cannot know everything the original model saw.

## Warm the workspace locally

The first prototype launched a new CLI for every question and replayed a fixed passage plus up to six exchanges. This worked for a short conversation. A new passage meant losing context, and repeatedly sending the same explanation made each follow-up heavier.

The current design warms two different things. A local index retains project metadata, parsed messages and cached files. Separately, a Claude process can keep recent turns. Only the second involves the model.

[Anthropic’s context engineering article](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) describes combining up-front context with evidence loaded when needed. [Aider’s repository map](https://aider.chat/docs/repomap.html) ranks information under a budget. SideNote takes a simpler approach for a small desktop application. It collects a short map and ranks filenames, identifiers, declarations and nearby terms. Most questions need only one or two excerpts.

**When a flag crosses an HTTP boundary.** An excerpt starting in the middle of a request body can show the value but omit the destination. A filename match can also crowd out the receiving code. For recognizable JS and TS calls, SideNote divides the same 2,300 characters of numbered source among the caller, URL setting, route, handler and field uses. The extra filenames and JSON framing still cost tokens. Literal paths and matching names help locate code. Only the running environment can tell us which deployment actually receives the request.

**A failure that changed the design.** In an early geometry example the user asked why measuring every point in a STEP file gives a misleading size. Retrieval found the geometry module, but selected the limits configuration. The relevant explanation was next to the code that filters vertices. Adding nearby prose to the score helped recover that explanation. This is why the evaluation checks line ranges as well as filenames.

A syntax index would help if tests repeatedly find call sites instead of definitions. Embeddings would be worth testing if ordinary questions routinely use different words from the implementation. Both add cost and invalidation work. The [evaluation guide](evaluation.md) describes how to test the need.

## Observe saved messages without changing Zed

The original 1.5 MB tail search missed replies in long sessions. The current observer can look further back, retains visible text, and remembers where it stopped reading. It watches file metadata and reads new complete records when another draft is prepared. There is no always-running model analysing the conversation.

This approach works without intercepting the editor’s connection. It does depend on internal formats. [Claude’s session documentation](https://code.claude.com/docs/en/sessions) warns that transcript entries can change. A missing or ambiguous match must remain visible to the user.

**When to reconsider.** If unsaved replies or duplicate phrases become frequent, prefer a supported editor integration that passes a session and message identity. [ACP prompt updates](https://agentclientprotocol.com/protocol/v1/prompt-turn) carry the session ID and can carry a message ID. Receiving those events would require explicit integration with the client or an opt-in adapter. SideNote currently has neither. Any future adapter should let the parent continue even when the side application fails.

## Invalidate what changed

[Cursor’s indexing design](https://cursor.com/blog/secure-codebase-indexing) explains how a Merkle tree can avoid reprocessing an entire remote index. SideNote has no shared index to synchronize. It checks local file identity, size and timestamps, rereads changed files, and refreshes the tracked path list when preparing a draft. This is cheap for small worktrees. Repeatedly scanning the same bounded set will miss some code in a monorepo.

## Spend context where it changes the answer

The Claude adapter keeps a tool-disabled process and sends changed fields. Codex receives bounded history in an ephemeral invocation. Model-specific transport belongs in the provider modules so that switching an adapter cannot silently change the parent-matching rules.

The process can be warm while the model cache is cold. Both [Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) and [OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching/) describe reuse of compatible prompt prefixes. Model settings, timing and the CLI’s own instructions affect that reuse. Application-level character counts are useful for debugging. Actual savings require provider-reported usage and measured latency.

## Keep the desktop easy to change

Python lets the retrieval code, subprocess adapters and tests run without a desktop. GTK supplies native text selection, keyboard shortcuts and a small Wayland window. Markdown is parsed into text spans and GTK tags. This avoids a browser runtime and prevents a model answer from fetching images or executing embedded HTML. Small tables use aligned columns. Wide or variable-width cells become labelled rows so they remain readable in a narrow window. Optional Pygments highlighting only styles short code blocks and leaves the copied Markdown untouched.

The workspace and selection stay above the scrolling transcript so you can check which passage a question belongs to. The selection grows to five typical lines before it scrolls. The composer holds the provider and context controls together. Less frequent actions live in the title bar menu, leaving more vertical space for the answer.

The [Python packaging guide](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/) explains why a `src/` layout helps catch imports from an uninstalled checkout. The repository has an explicit development launcher and separately tests the installed package. The standalone niri launcher bundles the same package and stylesheet into a Python zip application. It does not depend on the checkout staying in one place.
