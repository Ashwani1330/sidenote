# A worker throws. Does the API fail?

[SideNote](../README.md) / Evaluation · [Example code](../examples/compare.py)

The selected sentence says a draft cannot be published. A second file decides what the caller receives.

```mermaid
flowchart TD
    A["Submit article"] --> B{"Draft only?"}
    B -->|No| C["201 · published"]
    B -->|Yes| D["worker.py raises ReviewRequired"]
    D --> E["api.py catches it"]
    E --> F["202 · in_review"]
```

## Reproduce the missing context

```sh
python3 examples/compare.py
```

The script creates two Python files and a fictional chat. It prepares three questions in each mode and checks that the original log stays unchanged.

| Question | Evidence needed | Expected answer |
| --- | --- | --- |
| What happens to a draft? | `worker.py` | Raises `ReviewRequired` |
| Does the API return an error? | Both files | Returns 202 with `in_review` |
| What does the browser show? | Client code is absent | Unknown |

**Offline result** — Excerpts selected only `worker.py` for all three questions. Workspace agent started with zero snippets. It would need to read `api.py` to verify the response. Live answer quality remains unmeasured.

<details>
<summary>Compare live answers, latency and tokens</summary>

```sh
python3 examples/compare.py --live
```

This sends **six questions** to your signed-in Claude account. Additional tool rounds consume usage. Each mode starts fresh and can reuse its own session.

Check each citation against the code. Score the browser question as correct only if the answer acknowledges missing evidence. Compare cold and warm turns separately using reported tokens, elapsed seconds and tool counts. Prompt length alone cannot establish savings.

</details>

<details>
<summary>Compare with a native side chat</summary>

Run `python3 examples/compare.py --keep`. Open the printed folder in your usual client. Ask it to read only `worker.py`, then repeat the three questions in a native side chat. Record manual steps and any changes to the main thread. Remove the temporary project when finished.

</details>

[Automated tests](../tests/test_workspace.py) use a simulated CLI to check isolation and permissions.
