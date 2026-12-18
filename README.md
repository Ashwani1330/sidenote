<h1 align="center">SideNote</h1>

<p align="center">
  <strong>Ask about one line while your coding agent keeps working.</strong><br>
  A Linux companion for Zed. Copy a sentence and ask Claude Code or Codex in a separate chat.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/architecture.md">How it works</a> ·
  <a href="docs/privacy.md">Privacy</a> ·
  <a href="docs/evaluation.md">Run the experiment</a>
</p>

<p align="center">
  <a href="docs/assets/inspect-context.png"><img src="docs/assets/inspect-context.png" width="364" alt="Inspect context shows the original bug report and the two lines that build the cache key."></a>
  <a href="docs/assets/sidenote.png"><img src="docs/assets/sidenote.png" width="364" alt="The offline answer explains how two readers could get the same language from a shared cache entry."></a>
  <br>
  <em>The same cache bug in two views. Inspect the context, then read the offline answer.</em>
</p>

## Quick start

**Linux · Wayland · Python 3.11+ · GTK 4.12+**

[Install dependencies](docs/usage.md#install), then try either command from the checkout.

```sh
./run --example    # Preview the app offline
./run --blank      # Start a real side chat
```

For a live chat, sign in to Claude Code or Codex first.

1. Click **Open folder** and select the project you use in Zed.
2. Copy a line from a reply. Click the clipboard icon in SideNote and ask your question.
3. Check the context and send. Your main thread stays untouched.

On niri, [bind the shortcut](docs/usage.md#niri-shortcut) to open copied text with <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>Q</kbd>.

## What happens when you ask “Why?”

Run [`python3 examples/trace.py`](examples/trace.py) to inspect the cache example without GTK or a model account.

| Step | What SideNote does | Implementation |
| --- | --- | --- |
| Find the turn | Match a saved reply. You choose between duplicates. | [Observer](src/sidenote/context/transcripts.py) |
| Gather evidence | Show the original question and nearby code for review. | [Context](src/sidenote/context/payload.py) |
| Keep talking | Reuse Claude’s side session or give Codex recent turns. | [Side chat](src/sidenote/session.py) |

> [!IMPORTANT]
> **Excerpts** is the default. The experimental **Workspace agent** lets Claude search a trusted folder and send file contents without a per-file preview. [Compare access modes](docs/privacy.md).

[Design decisions](docs/decisions.md) · [Roadmap](NEXT_STEPS.md) · [Contributing](CONTRIBUTING.md)
