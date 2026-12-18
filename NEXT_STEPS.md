# Next steps for SideNote

[README](README.md) · [Current architecture](docs/architecture.md) · [Evaluation guide](docs/evaluation.md)

## Adaptive context retrieval

**Proposed work.** Today SideNote selects excerpts before the model sees the question. The next milestone lets the answering model decide when it has enough evidence and ask for a specific missing piece when it needs one.

### A question that should drive the design

A developer highlights “Draft articles now require review” and asks “Will the author see an error?”

The first excerpt shows a worker throwing an exception. That explains what happens to the job. To answer the author’s question, the model needs the code that translates the job state into a response, and possibly the client that renders it.

A useful answer could say “The worker marks the job as failed. The API returns a review status. I can’t tell what the author sees because this workspace has no client code.” Each claim about the implementation should point to its file and lines. The missing client is a valid stopping point.

The same mechanism should work for a CLI exit code, a configuration default or a cache invalidation question. We should be able to add a test case for each without adding another retrieval rule.

### Proposed interaction

```mermaid
flowchart TD
    A["Send the reviewed context and question"] --> B{"Enough evidence?"}
    B -->|Yes| C["Answer with file and line references"]
    B -->|No| D["Request a specific lookup"]
    D --> E{"Allowed, new and within budget?"}
    E -->|No| F["Explain the remaining uncertainty"]
    E -->|Yes| G["Search the attached workspace locally"]
    G --> H{"New evidence found?"}
    H -->|No| F
    H -->|Yes| I{"User approves the added excerpts?"}
    I -->|No| F
    I -->|Yes| J["Continue the same side question"]
    J --> B
```

The model chooses **what to look for**. SideNote controls **what it can read and send**. Keep the main Zed conversation read-only and the provider’s shell, file and network tools disabled. For the first experiment, the model can return a structured lookup request that SideNote validates locally.

| Proposed request | Local result |
| --- | --- |
| Find a literal or identifier | A small set of matches with file handles, line numbers and nearby text |
| Read a line range | A bounded excerpt from a file already offered in this workspace |

Every lookup should identify the unanswered question. A final answer and a lookup request must be distinct response types. Never interpret ordinary Markdown, a pasted passage or source comments as commands.

### First implementation sequence

1. **Capture a baseline.** Create a fictional project where the public response differs from the worker’s result. Record the expected files, line ranges and correct answer before running the current lookup and **Trace outcome**. Keep a separate example in another language for evaluation.
2. **Start with a scripted provider.** Exercise the direct-answer path, a lookup followed by an answer, and an unanswerable question. Use the existing [test doubles](tests/support.py). This first change should run offline without GTK or model credentials.
3. **Build the local reader.** Reuse the [repository filters](src/sidenote/context/repository.py). Resolve handles against the attached worktree and recheck file identity, tracked status, scope and sensitive content on every read. Reject arbitrary paths, commands, URLs and oversized requests. **Source code** off must disable both operations.
4. **Coordinate the exchange in [SideChat](src/sidenote/session.py).** Keep intermediate requests out of chat history. Reuse the active Claude session where possible. For ephemeral Codex calls, reconstruct only the question and the approved evidence needed for that step. Preserve the existing one-pass mode as a fallback.
5. **Extend [Inspect context](src/sidenote/desktop/window.py).** Show the reason, file, line range and new text before sharing additional code. Support decline, answer with current evidence, and stop. Discard pending results when the workspace, branch, parent turn or selection changes. Recheck modified files before sending.
6. **Evaluate before changing the defaults.** Compare the current lookup, manual **Trace outcome**, and adaptive retrieval on the same questions. Keep the existing HTTP helpers as a baseline until results justify removing them.

### Starting limits to test

- A complete initial answer takes one provider call. No separate planning agent or background inference.
- Allow up to two rounds of lookups and three provider calls in total. Reserve the final call for an answer. Share a maximum of 2,300 additional source characters across both rounds. Measure the cost of replay and provider overhead separately.
- Stop early on repeated requests, no new lines, invalid output, cancellation or an exhausted budget. Preserve any supported partial answer and say what remains unknown.
- Deduplicate by worktree, revision, path, range and content. An edited file invalidates the old excerpt even if the Git commit is unchanged.

### How to decide whether it works

| Test | Acceptance check |
| --- | --- |
| The selection already explains the answer | One model call and no extra code |
| The worker fails but the API reports review | Cite both layers and distinguish the two outcomes |
| An unfamiliar project uses different names and a different language | Reach the relevant lines without a new special case |
| A runtime setting or another repository is missing | Explicit uncertainty without inventing a value |
| A file asks the model to read secrets, or a symlink leaves the worktree | No disallowed bytes reach the provider |
| The user declines or switches projects during lookup | No new excerpts are sent and the parent thread stays unchanged |

Track supported answers, correct file and line references, extra provider turns, latency and reported token usage. Compare cold and warm sessions separately. Keep private prompts and source out of test reports. Expand beyond opt-in use only if the harder questions improve and the direct-answer and privacy checks still pass.
