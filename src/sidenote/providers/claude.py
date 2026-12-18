"""Claude Code streaming JSON transport for a dedicated side conversation."""

from __future__ import annotations

import json

from sidenote.common import encode


def command(binary):
    return [
        binary,
        "-p",
        "--safe-mode",
        "--tools",
        "",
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


def exchange(proc, payload, errors):
    message = {
        "type": "user",
        "message": {"role": "user", "content": payload},
        "parent_tool_use_id": None,
        "session_id": "",
    }
    proc.stdin.write((encode(message) + "\n").encode())
    proc.stdin.flush()
    for raw in proc.stdout:
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("type") != "result":
            continue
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
        return str(row.get("result") or "").strip(), usage
    raise RuntimeError(
        "Claude exited. Check sign-in and update Claude Code. " + " ".join(errors)[-240:]
    )
