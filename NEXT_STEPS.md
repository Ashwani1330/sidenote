# Next decisions

[Overview](README.md) · [Run the comparison](docs/evaluation.md)

**Current experiment** — A separate Claude session can search a trusted workspace. Excerpts remain the default. The existing JS and TS helpers are frozen while we compare both approaches.

| Question | Evidence to collect | Decision |
| --- | --- | --- |
| Does workspace access help? | Correct citations, unsupported claims, latency and reported tokens for the same questions | Keep it opt-in until cross-file answers improve consistently. |
| Is SideNote easier than native side chats? | Time and manual steps from copying a sentence to a verified answer | Focus on the handoff if native tools already handle the search. |
| Does the observer follow the right turn? | Repeated passages, delayed saves, corrections and simultaneous threads | Prefer stable turn IDs if the editor exposes them. |
| Can Codex offer comparable access? | Verify read scope, command restrictions and isolation on a disposable project | Enable workspace access only after testing these controls. |

Before adding retrieval rules, repeat the experiment in a second language. Publish synthetic fixtures and measured results. Keep personal chat logs and employer code private.
