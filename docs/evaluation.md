# Can the side agent find the missing evidence?

[Overview](../README.md) · [Architecture](architecture.md) · [Roadmap](../NEXT_STEPS.md)

> In worker.py, draft_only now prevents immediate publication.

The [fixture](../examples/compare.py) creates a Git checkout, a fictional parent conversation and two Python files. The same three questions test direct evidence, cross-file reasoning and knowing when to stop.

| Question | Evidence required | Expected answer |
| --- | --- | --- |
| What happens to a draft? | `worker.py` | The worker raises `ReviewRequired`. |
| Does the API return an error? | `worker.py` and `api.py` | The handler catches it and returns 202 with `in_review`. |
| What does the browser display? | No client code exists | The visible message is unknown. |

## 1. Inspect the handoff offline

```sh
python3 examples/compare.py
```

Six JSON records show two modes and three questions. Each draft starts cold. The script checks that the parent transcript stays unchanged.

**Observed in this fixture** — Excerpts selected only `worker.py` for all three questions. Workspace agent supplied zero snippets up front. It would need a tool call to verify the API response. This check measures available evidence, not model accuracy.

## 2. Compare live answers

```sh
python3 examples/compare.py --live
```

This uses your signed-in Claude Code account and sends six questions. Tool rounds may consume additional usage. Each mode starts fresh and reuses its own session when possible. The output includes answers, elapsed seconds, prompt length, reported token counts and tool requests.

Score a claim only when its cited lines support it. Check for an invented UI message. Compare the first question separately from follow-ups. Repeat before drawing conclusions about cost or speed.

## 3. Compare the native experience

```sh
python3 examples/compare.py --keep
```

Open the printed folder in your normal coding client. Ask it to read only `worker.py` and explain the draft check. Use the client’s side-question feature if available. Repeat the three questions and record manual steps, missing evidence and any changes to the main chat. Remove the temporary fixture when done.

Automated [workspace tests](../tests/test_workspace.py) use a simulated CLI. They verify session isolation, changed evidence and permission checks. Live answer quality and the native comparison require separate runs.
