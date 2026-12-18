# Data boundaries

[README](../README.md) · [Architecture](architecture.md) · [Usage](usage.md)

SideNote prepares context locally. **Sending a question can transfer text, transcript excerpts and source code to the selected model provider.** Run it only with workspaces and accounts you are allowed to use together.

## Before a request

| Input | What SideNote reads |
| --- | --- |
| Clipboard | One text selection per invocation or **From clipboard** action. Use `--blank` to avoid reading it on launch. |
| Claude Code | Recent JSONL files in the project folder under `~/.claude/projects`, or the configured `CLAUDE_CONFIG_DIR`. Visible messages must match the selected working directory. |
| Codex | The first record of recent rollout files under `~/.codex/sessions` or the configured `CODEX_HOME`. Only rollouts whose starting directory matches the workspace are selected for context. |
| Git | Branch, short commit ID and tracked paths. The working tree is read directly. |
| Source | A bounded set of files selected by extension and path. The reader checks for symlinks, paths outside the root, binary content and some common credential patterns. |

Transcript parsing ignores tool calls, tool results and reasoning blocks. Agent replies can still quote private code or credentials. Filename filters and simple credential checks can miss sensitive content. For HTTP questions, the default source budget can span six excerpts, including URL defaults and potential handlers. **Trace outcome** can add up to seven excerpts from the same filtered workspace. It is off by default. Turning it off excludes the extra field from future snapshots. It cannot remove text already seen by a running provider session. Check the filenames and lines in **Inspect context**. Turning off **Source code** disables retrieved file snippets only. It does not scrub copied text, transcript messages or workspace metadata.

## When you ask

A workspace draft shows the proposed context before its first send and when the evidence changes. Unchanged follow-ups and passage-only questions can send immediately. **Inspect context** shows selected material. The CLI itself can supply additional instructions or retain earlier context. To remove earlier context, use **Reset chat**, **Detach** or **Quit** before starting again.

SideNote starts each provider in a temporary directory and passes the prompt through standard input. It never sends a resume command for your main conversation. The Claude adapter disables built-in tools and MCP and requests no session persistence. The Codex adapter requests an ephemeral read-only sandbox, skips user configuration, and turns off shell tools, apps, plugins, hooks and web search. CLI flags are defence in depth. They do not create an independent OS security boundary.

The app uses the executable on your PATH or in `~/.local/bin`. Use trusted executables and trusted repositories. Your existing provider's usage limits, pricing, retention policies and organization settings still apply.

## After a request

- SideNote keeps its parsed records, cached source and side conversations in RAM. It does not maintain a separate chat database.
- Hiding the window preserves them. A hidden, idle instance exits after 30 minutes.
- Resetting a chat removes the selected side history. Changing or detaching a workspace clears all locally held side histories and drops the observer and repository cache.
- Quitting does not clear the original agent logs, provider records, shell history, clipboard manager, or niri configuration backups.

## Sharing a bug or demo

Use `python3 examples/trace.py` or `./run --example` with a clean window. Avoid raw JSONL files, full prompts, private paths, API keys and screenshots of work projects. The local `--probe` command omits message bodies from its output, but its arguments can enter shell history and the result may contain private filenames.
