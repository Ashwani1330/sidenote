# Roadmap

[SideNote](README.md) / Roadmap · [Run the comparison](docs/evaluation.md)

**Shipped in the preview** — Saved-turn matching, reviewed excerpts, independent side sessions and opt-in Claude workspace search.

## What would change the design?

| Question | Next check | Decision |
| --- | --- | --- |
| Does search improve answers? | Score citations, latency and tokens in two languages. | Keep it opt-in until results justify wider access. |
| Does SideNote save effort? | Count steps for the same question in a native side chat. | Prioritize the steps users still repeat. |
| Does matching find the right turn? | Test repeated passages, delayed saves and concurrent threads. | Prefer stable editor turn IDs when available. |
| Can Codex search safely? | Verify read scope, command restrictions and isolation. | Keep Codex on reviewed or no-source access until verified. |

The existing JS and TS lookup rules stay frozen during this comparison. Publish results with fictional examples only.
