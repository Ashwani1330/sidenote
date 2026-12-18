"""Claude Code streaming JSON transport for a dedicated side conversation."""

from __future__ import annotations

import json

from sidenote.common import encode

READ_TOOLS = ("Read", "Glob", "Grep")
# Extra guardrails for common private paths, not a complete secret detector.
DENY = [
    f"Read(./**/{pattern})"
    for pattern in (
        ".env*",
        ".git/**",
        ".claude/**",
        ".codex/**",
        "*.pem",
        "*.key",
        "*.jsonl",
        "secrets/**",
        "credentials*",
    )
]


def command(binary, *, investigate=False):
    args = [
        binary,
        "-p",
        "--safe-mode",
        "--tools",
        ",".join(READ_TOOLS) if investigate else "",
        "--strict-mcp-config",
        "--disallowedTools",
        "mcp__*",
        "--no-session-persistence",
        "--disable-slash-commands",
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    if investigate:
        args += [
            "--restricted",
            "--permission-mode",
            "dontAsk",
            "--settings",
            encode({"permissions": {"deny": DENY}}),
            "--max-turns",
            "8",
        ]
    return args


def exchange(proc, payload, errors, *, investigate, first):
    message = {
        "type": "user",
        "message": {"role": "user", "content": payload},
        "parent_tool_use_id": None,
        "session_id": "",
    }
    proc.stdin.write((encode(message) + "\n").encode())
    proc.stdin.flush()
    tools = {}
    verified = not (investigate and first)
    for raw in proc.stdout:
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict):
            continue
        if investigate and row.get("type") == "system" and row.get("subtype") == "init":
            if (
                set(row.get("tools") or []) != set(READ_TOOLS)
                or row.get("mcp_servers")
                or row.get("permissionMode") != "dontAsk"
            ):
                raise RuntimeError("Unexpected Claude tools or permissions. Switch to Excerpts.")
            verified = True
        if row.get("type") == "assistant":
            for block in row.get("message", {}).get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    name = block.get("name")
                    if not verified or not investigate or name not in READ_TOOLS:
                        raise RuntimeError("Unexpected Claude tool request. Session stopped.")
                    tools[name] = tools.get(name, 0) + 1
        if row.get("type") != "result":
            continue
        if not verified:
            raise RuntimeError("Cannot verify Claude tools. Update Claude Code or use Excerpts.")
        if row.get("is_error") or row.get("subtype") != "success":
            raise RuntimeError(str(row.get("result") or row.get("errors") or "Claude failed")[:350])
        reported = row.get("usage")
        if isinstance(reported, dict):
            usage = {
                key: reported[key]
                for key in (
                    "input_tokens",
                    "cache_read_input_tokens",
                    "cache_creation_input_tokens",
                    "output_tokens",
                )
                if type(reported.get(key)) is int
            }
        else:
            usage = {}
        return str(row.get("result") or "").strip(), usage, tools
    raise RuntimeError(
        "Claude exited. Check sign-in and update Claude Code. " + " ".join(errors)[-240:]
    )
