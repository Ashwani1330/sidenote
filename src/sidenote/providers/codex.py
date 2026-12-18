"""Codex runs a fresh read-only process with bounded context on each question."""

from __future__ import annotations


def command(binary):
    return [
        binary,
        "exec",
        "--skip-git-repo-check",
        "--ignore-user-config",
        "--ephemeral",
        "--sandbox",
        "read-only",
        "--disable",
        "shell_tool",
        "--disable",
        "unified_exec",
        "--disable",
        "apps",
        "--disable",
        "plugins",
        "--disable",
        "hooks",
        "--disable",
        "multi_agent",
        "-c",
        'web_search="disabled"',
        "--color",
        "never",
        "-",
    ]


def exchange(proc, payload):
    out, err = proc.communicate(payload.encode())
    answer = out.decode(errors="replace").strip()
    if proc.returncode:
        raise RuntimeError((answer or err.decode(errors="replace") or "Codex failed")[-360:])
    return answer
