# Running SideNote

[Overview](../README.md) · [Privacy](privacy.md) · [Development](../CONTRIBUTING.md)

## Setup

Use Linux with Python 3.11+, Git, GTK 4.12+, PyGObject, markdown-it-py 3 or 4 and wl-clipboard. Pygments adds syntax highlighting. A desktop session bus lets repeated launches reach the same window.

See the [Arch and CachyOS quick start](../README.md#quick-start) or [PyGObject setup](https://pygobject.gnome.org/getting_started.html). Sign in to Claude Code or Codex separately. Use trusted binaries on your PATH.

| From the checkout | Result |
| --- | --- |
| `./run --example` | Offline preview. Asking a new question uses a real CLI. |
| `./run -w ~/dev/my-project --blank` | Attach a project without reading the clipboard. |
| `./run --provider codex` | Ask Codex about copied text. |
| `./run --primary` | Read the Wayland primary selection. |
| `./run -w ~/dev/my-project --probe "The cache key now includes the locale."` | Check matches and filenames locally. Use non-sensitive text in shell history. |

## Ask about a saved reply

1. Select the exact folder your main agent uses. Copy a distinctive sentence and click **From clipboard**. For repeated text, choose a matching turn or skip the transcript.
2. Pick **Excerpts**, **No source** or **Workspace agent**. Workspace agent requires Claude Code with `--restricted` support. Either provider can answer a matched Claude or Codex passage.
3. Type your question. Press **Enter** to review new context. **Shift + Enter** inserts a line break.
4. Check the project and messages. **Send** submits reviewed context. **Allow & ask** grants Claude file access for the side session, including follow-ups. [Read the limits](privacy.md).
5. Ask another question or copy a new sentence. If a main-thread correction arrives, the next refresh picks it up. **Stop** cancels a request. **Copy Markdown** preserves the original answer.

In Excerpts mode, **Trace outcome** appears when local JS or TS lookup finds likely response or error paths. Review the extra snippets before sending.

## Window and shortcut

**Esc** hides the app. Use **…** to reset one chat, detach the workspace or quit. Quit before upgrading.

```sh
./run --install
```

The niri installer validates the config and adds **Ctrl + Alt + Q** with a floating-window rule. It installs a standalone copy at `~/.local/bin/sidenote`. Repeat the command after updating the checkout. Changed configs are backed up under `~/.local/state/sidenote/`. Use `./run --uninstall` to remove the managed launcher and shortcut.

## If context is missing

- Try eight or more distinctive characters. Some editor integrations never save compatible logs.
- Excerpts require saved, tracked source in a supported format. Workspace agent sees files on disk.
- If Claude rejects a flag or reports unexpected tools, update the CLI or switch to Excerpts.
