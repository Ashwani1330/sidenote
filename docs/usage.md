# Ask your first question

[SideNote](../README.md) / Setup · [Access modes](privacy.md)

## Install

Clone the repository and open its directory. On **Arch or CachyOS**, run these commands.

```sh
sudo pacman -S --needed python git gtk4 python-gobject python-markdown-it-py wl-clipboard
./run --example
```

You should see a cache-key example. The preview is offline. New questions use your signed-in Claude Code or Codex CLI.

<details>
<summary>Other Linux distributions</summary>

Use Python 3.11+, Git, GTK 4.12+, [PyGObject](https://pygobject.gnome.org/getting_started.html), markdown-it-py 3 or 4 and wl-clipboard. Pygments adds syntax highlighting. A desktop session bus lets repeated launches reach the same window.

</details>

## From Zed to SideNote

```sh
./run --blank
```

1. **Open folder** — Pick the exact project directory your main agent uses.
2. **From clipboard** — Copy a distinctive sentence from Zed and click the clipboard icon. Choose the matching turn if prompted.
3. **Inspect context** — Type your question. Check the original request and the proposed code.
4. **Send** — Ask another question or copy a second passage. Review again if the context changes.

For some JavaScript and TypeScript requests, **Trace outcome** adds likely error handlers and responses to the review.

| Shortcut | Action |
| --- | --- |
| <kbd>Enter</kbd> | Review or send. Unchanged follow-ups can send immediately. |
| <kbd>Shift</kbd> + <kbd>Enter</kbd> | Insert a line break |
| <kbd>Esc</kbd> | Hide the window. Use **Stop** to cancel a request. |

## niri shortcut

```sh
./run --install
```

Copy text and press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>Q</kbd>. The installer validates the niri config and backs up changes under `~/.local/state/sidenote/`.

**Updating?** Choose **… → Quit** and rerun the installer. The shortcut launches a standalone copy at `~/.local/bin/sidenote`. Remove it with `./run --uninstall`.

<details>
<summary>No match, missing code or an unsupported CLI flag?</summary>

- Try a longer selection, at least eight normalized characters. SideNote cannot see unsaved Zed tabs. Some integrations never write compatible logs.
- Excerpts search tracked, saved source files. For direct file lookup in a trusted project, select **Claude → Workspace agent** and review **Allow & ask**.
- If Claude rejects `--restricted`, update the CLI or choose Excerpts.

```sh
./run --help
./run -w ~/dev/my-project --probe "A non-sensitive sentence from the reply"
```

The probe reports matches and filenames locally. Its arguments can appear in shell history.

</details>
