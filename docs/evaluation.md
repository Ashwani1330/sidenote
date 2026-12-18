# How to tell whether context helped

[README](../README.md) · [Architecture](architecture.md) · [Decisions](decisions.md)

Start with retrieval. A model can produce a plausible answer even when it sees the wrong conversation.

## A reproducible check

```sh
python3 examples/trace.py
```

In the JSON output, verify four things.

1. `user_at_selection` describes French readers seeing English articles.
2. `reply_near_selection` mentions the cache function.
3. `code_now` includes the line that interpolates the locale in the key.
4. `sent` is false.

The example creates and deletes a temporary Git repository and synthetic Claude transcript. Both agent log roots point to temporary storage. No provider binary is required.

For an existing workspace, run a probe from the SideNote checkout. Substitute a non-sensitive sentence from a saved agent reply.

```sh
./run --workspace ~/dev/my-project --probe "The cache key now includes the locale."
```

A probe lists match counts, approximate turn numbers, filenames and the size of a proposed first message. A duplicate reply yields multiple turns and no automatic draft. A zero-match result may still include code found from the copied text. The query used for ranking here is “Why?”. The actual question in the app can change the ranking.

## Test cases worth keeping

| Test | Correct result |
| --- | --- |
| Same sentence in two replies | Ask the user to choose the correct turn |
| Similar folder names in separate projects | A message from one project never appears in the other |
| A main agent corrects its earlier claim | Mark the correction as later evidence |
| Half a JSON line arrives | Wait until the line is complete before using it |
| The implementation changes between questions | Include the new lines and request review |
| A symbol is both imported and declared | Prefer the definition for a question about behavior |
| A related question uses a second selection | Reuse only a matching side session |
| A flag crosses an HTTP boundary | Show the client call and URL, matching route, forwarding and conditional use. See [test_http.py](../tests/test_http.py) |
| An error returns through a shared guard | Enable **Trace outcome** and verify the error, response and both callers. Turning it off keeps the original source excerpts unchanged. |
| Two handlers share a method and path | Leave the receiving route unresolved |
| A provider call fails or is stopped | Record no successful exchange and discard the failed process |

## Compare three versions on the same questions

Try the quote by itself, the quote with nearby messages, and the quote with messages plus code. Use fictional examples or approved local material. Keep the provider, model and questions constant. Start a fresh session between variants. Repeat separately with a warm session for latency measurements.

Record the expected turn and source line range **before** looking at the answer. Report ambiguous cases separately. A correct file with the wrong lines counts as a miss. Review whether the answer explains the mechanism, cites appropriate evidence and admits uncertainty. Track wrong-thread attachment, correct source range, median latency, and actual input and cache counters where available. Do not turn character counts into claimed token savings.

## Current bounds

| Resource | Limit |
| --- | --- |
| Transcript candidates | 12 recent Claude files, 64 Codex headers, 24 scoped files overall |
| Per file | Last 20 MB on initial lookup, up to 450 visible records retained. Records over 1 MB are skipped. |
| Code | Up to 180 tracked file candidates, 240 KB each, up to 2,300 characters of numbered source in two ordinary excerpts or up to six HTTP excerpts |
| Optional outcome lookup | Up to 2,300 additional numbered source characters in seven excerpts. Filenames and JSON framing are extra. |
| Input | Up to 6,000 selection characters and 3,000 question characters in the window |
| Side memory | Six histories with eight exchanges each. A cold request includes up to two clipped exchanges. |
| Active Claude process | Rotate before the next send after eight exchanges or 32,000 cumulative application-level characters |
| Provider timeout | 120 seconds |

These are implementation limits, not performance guarantees. If a test fails because a candidate fell outside a bound, record that separately from a ranking error.
