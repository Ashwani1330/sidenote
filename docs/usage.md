# Running SideNote

[README](../README.md) · [Privacy](privacy.md) · [Development](../CONTRIBUTING.md)

## Choose a way to run it

| Use case | Command from the repository root |
| --- | --- |
| Inspect retrieval without GTK or an account | `python3 examples/trace.py` |
| Preview the rendered answer without reading the clipboard | `./run --example` |
| Open a blank window | `./run --blank` |
| Attach a worktree and start blank | `./run -w ~/dev/my-project --blank` |
| Start with copied text and choose the answering CLI | `./run --clipboard --provider codex` |
| Try the Wayland primary selection | `./run --primary` |
| List all options | `./run --help` |

The launcher uses the first `python3` on your PATH. A package installation also provides `sidenote` and `python3 -m sidenote`. An offline preview displays a static answer on launch. Asking a new question in that window uses a real CLI.

## Desktop requirements

Use Linux, Python 3.11+, Git, GTK 4.12+, PyGObject, markdown-it-py 3 or 4 and wl-clipboard. A desktop session bus lets repeated invocations reach the same window. For distribution-specific bindings see the [PyGObject installation guide](https://pygobject.gnome.org/getting_started.html).

On Arch or CachyOS, use the system interpreter with the packages in the [quick start](../README.md#quick-start). In a virtual environment, enable system site packages so Python can import the distribution's GTK bindings. Python package installation alone cannot install the native desktop libraries.

The default choice is Claude when available, otherwise Codex. Sign in to the desired CLI separately. The adapter needs a Claude Code build supporting streaming JSON, safe mode and disabled session persistence, or a Codex build supporting ephemeral read-only execution and the feature flags in [codex.py](../src/sidenote/providers/codex.py). If a command rejects a flag, check its local help and version. Avoid removing restrictions just to get a reply.

## A working session

1. Pick the same directory the parent agent is using. Workspace search is scoped to that directory. A matching repository name alone is insufficient.
2. Copy a sentence from a reply. Use **From clipboard** or the niri shortcut. Plain text and Markdown usually both work. A distinctive phrase of eight or more normalized characters helps.
3. If several replies match, choose the intended turn. You can also skip the transcript. Inspect the workspace and excerpts before sending.
4. Ask your question with **Enter**. Use **Shift + Enter** for a new line. A new or changed workspace snapshot requires review. Press **Send** or Enter again to submit. An unchanged follow-up can go directly to the provider. A passage-only chat sends on Enter.
5. Use **Copy Markdown** to keep the original formatting. **Stop** cancels an in-flight request. **Esc** hides the window. It does not cancel a request. **Reset chat** discards the current side thread. **Detach** clears the workspace and histories, leaving the selection in the editor. **Quit** clears in-memory state.

## Optional niri integration

From the checkout run `./run --install`. The installer writes an executable Python archive to `~/.local/bin/sidenote`, validates a candidate config with `niri validate` and adds a managed block with **Ctrl + Alt + Q** and a floating-window rule. It backs up changed config files in `~/.local/state/sidenote/`. The config location is `$XDG_CONFIG_HOME/niri/config.kdl` or the default `~/.config/niri/config.kdl`. If you use symlinked dotfiles, the resolved target receives the change.

To upgrade, quit the running application and repeat the install command. Unmodified v0.1 and v0.2 prototype files and managed launchers are recognized. An unrelated or edited file at the same path blocks replacement. A pip console script installed at that exact path also counts as unrelated. Use a virtual environment for the package installation if you want both.

Run `./run --uninstall` or `~/.local/bin/sidenote --uninstall` to remove the managed shortcut and launcher. Backups remain. Without niri you can bind the absolute path of the checkout's `run` script to your compositor's shortcut.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| No match | Confirm the workspace, try a longer phrase, and wait until the parent finishes saving. Some ACP setups produce no compatible log. |
| Multiple matches | Select the turn with the correct preceding question. Add nearby words to narrow the match. |
| Source missing | Check that the file is tracked, saved and a supported source type. Search skips some files and limits the number scanned. |
| Clipboard empty | Try an explicit copy instead of primary selection, or paste directly into the selection box. |
| A new window opens each time | Check the desktop session bus. **From clipboard** continues the current window even without reactivation. |
| Missing GTK | Check the Python interpreter, GTK version and system site packages. Headless probes work without GTK. |
| Shortcut launches an older version | Quit any running copy, rerun the installer and check the shortcut target. |
