# SideNote

**Ask about one line while your coding agent keeps working.**

Copy a sentence from a Zed agent reply. SideNote finds the conversation behind it and opens a separate chat with Claude Code or Codex. Your questions stay out of the main thread.

[Quick start](#quick-start) · [How it works](docs/architecture.md) · [Try the experiment](docs/evaluation.md) · [Privacy](docs/privacy.md)

<p align="center">
  <img src="docs/assets/sidenote.png" width="520" alt="The SideNote GTK window showing a selected sentence, a follow-up about a cache key and an explanation with Python code.">
  <br>
  <em>SideNote on Linux, running its offline example.</em>
</p>

## Quick start

Desktop preview for Linux and Wayland. On Arch or CachyOS, run these commands from the checkout.

```sh
sudo pacman -S --needed python git gtk4 python-gobject python-markdown-it-py wl-clipboard
./run --example
```

For a live question, sign in to Claude Code or Codex and run `./run --blank`.

1. **Open folder** and pick the project you opened in Zed.
2. Copy a sentence from the agent and click the clipboard icon in SideNote.
3. Ask your question, review the context and send. Copy another line to continue in the same side chat.

On niri, `./run --install` binds **Ctrl + Alt + Q** to open the clipboard selection. [Setup and shortcuts](docs/usage.md)

## When one excerpt isn't enough

> The worker rejects draft articles.

**Does the API return an error?** In the [example project](examples/compare.py), the worker raises an exception. A handler in a different file catches it and returns HTTP 202. The answer depends on which file you see.

| Source access | What happens |
| --- | --- |
| **Excerpts** · default | Review selected code before sending it to Claude or Codex. |
| **Workspace agent** · experimental | Let Claude Code follow references in a trusted folder using Read, Glob and Grep. |
| **No source** | Use the selection and conversation without retrieving files. |

**Workspace agent can send file contents to your provider without a per-file preview.** Use Excerpts when you need to review each snippet. [Data boundaries](docs/privacy.md)

## Under the hood

SideNote matches saved replies on demand. It cannot see an unsaved Zed tab. If several replies match, you choose the turn. If none match, you can still ask about the passage.

```sh
python3 examples/trace.py     # Inspect a matched turn offline
python3 examples/compare.py   # Compare the two approaches offline
```

[Architecture](docs/architecture.md) · [Design decisions](docs/decisions.md) · [Roadmap](NEXT_STEPS.md) · [Contributing](CONTRIBUTING.md)
