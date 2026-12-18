# What leaves your machine?

[Overview](../README.md) · [Setup](usage.md) · [Architecture](architecture.md)

**A question can send copied text, conversation excerpts and code to the selected provider.** Use accounts and workspaces you are authorized to use together. Your provider’s pricing, retention rules and organization policies apply.

## Choose the boundary

| Mode | Access after you send |
| --- | --- |
| No source | Selection, question, relevant side history, workspace metadata and any matched conversation. Messages can contain private code. |
| Excerpts | The above plus reviewed snippets from tracked files. Up to 2,300 source characters, with up to 2,300 more if you enable **Trace outcome**. |
| Workspace agent | The initial handoff skips snippets. Claude Code runs in the chosen project and may send additional file contents, including untracked files, without individual approval. |

For **just the passage**, use **… → Detach**. This clears local side histories and removes the workspace. A detached question can send immediately.

## Before you ask

- Clipboard access occurs on invocation or a clipboard action. Use `--blank` to start without it.
- The observer checks recent project logs in `~/.claude/projects` and rollout headers in `~/.codex/sessions`, respecting `CLAUDE_CONFIG_DIR` and `CODEX_HOME`. Only matching workspace messages supply context. Tool and reasoning records are excluded.
- Git supplies branch, revision and tracked paths. Excerpts filter paths, symlinks, binary files and common credential patterns. These checks can miss secrets.
- Preparing a draft makes no model request. Review new or changed workspace context. Unchanged follow-ups can send on Enter.

## After you approve

Excerpts and No source launch in a temporary directory. Claude starts with tools disabled. Codex uses ephemeral read-only execution with shell, apps, plugins, hooks and web search disabled.

Workspace agent requests [restricted mode](https://code.claude.com/docs/en/cli-reference), safe mode, the Read, Glob and Grep tools, and automatic denial of permission prompts. It disables MCP and requests [read exclusions](https://code.claude.com/docs/en/permissions) for common private paths. **CLI restrictions are not an OS sandbox.** They cannot guarantee that secrets stay local. Use Excerpts for per-snippet control.

Access continues for follow-ups. Switching source mode or provider closes the process. The next workspace session requires approval. Earlier answers remain in their separate histories until reset, eviction, detachment, project change or quit.

**Esc** hides the window. A hidden idle instance exits after 30 minutes. Quitting leaves provider records, original agent logs and clipboard history intact.
