# SideNote

**Ask about one line while your coding agent keeps working.**

Copy a sentence from Zed, open SideNote and ask a follow-up. SideNote can find the question that prompted the reply and the code it refers to. The exchange stays out of your main thread.

[Quick start](#quick-start) · [How it works](docs/architecture.md) · [Privacy](docs/privacy.md) · [Next steps](NEXT_STEPS.md) · [Contributing](CONTRIBUTING.md)

<p align="center">
  <img src="docs/assets/sidenote.png" width="564" alt="SideNote showing a selected sentence about a cache key, a follow-up question and an answer with Python code and a table of translations.">
  <br>
  <em>The GTK app running its offline example. Try it with <code>./run --example</code>.</em>
</p>

**Developer preview** for Linux and Wayland. Built with Python and GTK 4. Works with Claude Code and Codex through their local CLIs. The niri shortcut is optional.

## Quick start

From the repository root, try the context lookup with Python 3.11+ and Git.

```sh
python3 examples/trace.py
```

This creates a temporary Git project and a fictional conversation about translated articles. Look for `user_at_selection`, the matching lines of `cache.py`, and `"sent": false`. It runs offline without GTK, a model account or your chat history.

### Open the app

On Arch Linux or CachyOS, install any missing desktop dependencies and preview a sample answer.

```sh
sudo pacman -S --needed python git gtk4 python-gobject python-markdown-it-py wl-clipboard
./run --example
```

Choose **… → Quit** after the preview. For live questions, sign in to either Claude Code or Codex and make sure its command is available on your PATH. Use a project you trust.

```sh
./run --blank
```

1. Click **Open folder** and select the project root you opened in Zed.
2. Copy a distinct sentence from an agent reply. Click the clipboard icon beside **Selection**.
3. If the passage appears more than once, choose the matching turn. Type a question and press **Enter**. Review the proposed context and choose **Send**.
4. Ask a follow-up or copy a different passage. **Esc** hides the window. **… → Quit** clears SideNote’s in-memory history.

Use **Inspect context** to see the evidence, **Source code** to control file excerpts and **… → Detach** for a passage-only chat. An unchanged follow-up can send immediately on Enter. The selected CLI can send data to its provider and consume your usage allowance. [See what leaves the machine](docs/privacy.md).

For a question like “What does the caller receive if this fails?”, open **Inspect context**. When SideNote finds related JavaScript or TypeScript code, **Trace outcome** lets you review and include the return path. [See an example](docs/architecture.md#following-the-result-back).

### Open from anywhere with niri

```sh
./run --install
```

Copy text, then press **Ctrl + Alt + Q**. This installs a launcher in `~/.local/bin`, backs up the default niri config before changing it, and adds a shortcut and floating-window rule. Undo it with `./run --uninstall`. [Setup, upgrades and troubleshooting](docs/usage.md)

To upgrade an existing install, choose **… → Quit** and run `./run --install` from the updated checkout. The shortcut launches a separate copy of the app.

## What makes an answer specific?

In the screenshot, “What would break if we left it out?” only makes sense if the assistant knows what *it* refers to. SideNote looks for the copied sentence in saved replies from the selected workspace. It can then include the original bug report, a nearby paragraph, and the function that builds the cache key.

| Evidence | Where it comes from |
| --- | --- |
| Project | Branch, revision, language counts and a small directory map |
| Conversation | Visible messages around the selected reply, with later updates kept separate |
| Implementation | Ranked source lines from tracked files, including both sides of recognizable HTTP calls |
| Side chat | A reusable Claude session or bounded history for Codex |

A workspace match depends on saved local transcripts. SideNote has no direct connection to Zed’s active tab or unsaved buffers. Ambiguous matches require a choice. If no saved reply matches, you can still ask about the selection.

## Explore the project

- [Architecture and diagrams](docs/architecture.md) follow a question from the clipboard to the provider.
- [Engineering decisions](docs/decisions.md) explain the trade-offs behind retrieval, session reuse and the current limits.
- [Evaluation guide](docs/evaluation.md) shows how to check a match without calling a model.
- [Next steps](NEXT_STEPS.md) outlines the proposed move to adaptive context retrieval and how to evaluate it.
- [Contributing](CONTRIBUTING.md) covers the package layout, local checks and how to extend it.
