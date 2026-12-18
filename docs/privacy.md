# What leaves your machine?

[SideNote](../README.md) / Privacy · [Setup](usage.md)

**Preparing a draft is local.** Sending can share the selection, question, workspace metadata, matched messages and recent side history with the provider you chose. Messages can contain credentials. Your provider’s usage and retention policies apply.

| Source mode | Additional access | Provider |
| --- | --- | --- |
| **Excerpts** · default | Reviewed snippets from tracked files. Up to 2,300 source characters, plus up to 2,300 with **Trace outcome**. | Claude or Codex |
| **No source** | No file lookup. Conversation context stays attached. | Claude or Codex |
| **Workspace agent** · experimental | Claude can search the folder and send file contents, including untracked files, without a per-file preview. | Claude only |

> [!WARNING]
> Use **Allow & ask** only for trusted projects. Read access can expose secrets. Choose **… → Detach** to clear side histories and ask about just the passage.

## What SideNote reads

- **Clipboard** on launch or paste. Use `--blank` to start empty.
- **Saved conversations** under `~/.claude/projects` and `~/.codex/sessions`, respecting `CLAUDE_CONFIG_DIR` and `CODEX_HOME`. Only matching project messages supply context. Reasoning and tool records are excluded.
- **Git and source** for project metadata and excerpts. Path and credential filters can miss sensitive content.

<details>
<summary>CLI permissions and session lifetime</summary>

Excerpts and No source launch in a temporary directory. Claude tools are disabled. [Codex](../src/sidenote/providers/codex.py) uses ephemeral read-only execution with shell, apps, plugins, hooks and web search disabled.

[Workspace agent](../src/sidenote/providers/claude.py) requests safe and [restricted mode](https://code.claude.com/docs/en/cli-reference), Read, Glob and Grep, disabled MCP and [read exclusions](https://code.claude.com/docs/en/permissions). CLI controls cannot guarantee OS-level isolation.

Approval covers follow-ups. Changing provider or source mode closes the process. The next workspace session needs approval. Reset clears the active history. Detaching, changing projects or quitting clears all local side histories. Hidden idle windows exit after 30 minutes. Original logs, clipboard history and provider records may remain.

</details>
