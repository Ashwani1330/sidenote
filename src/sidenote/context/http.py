"""Find source evidence for JS/TS request fields. Never resolve a URL over the network."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from sidenote.common import clip

BUDGET = 2300
JS = (".ts", ".tsx", ".js", ".jsx")
TEST = re.compile(r"(?:^|/)(?:tests?|__tests__)/|[.](?:test|spec)[.]")
REQUEST = re.compile(
    r"(?:^|\s|[`'\"(])/[a-zA-Z]|\b(?:api|endpoint|payload|post|http|request|sends?)\b", re.I
)
CALL = re.compile(r"\.(post|put|patch|delete)\s*\(", re.I)
LITERAL = re.compile(r"""["'`]((?:https?://|/)[^\s"'`]*)["'`]""")


def unique(sources, pattern):
    """Decline ambiguous local definitions and routes."""
    match = None
    for name, lines in sources.items():
        for i, line in enumerate(lines):
            if line.lstrip().startswith(("//", "*")):
                continue
            found = pattern.search(line)
            if found:
                if match:
                    return None
                match = name, i, found
    return match


def definition(sources, symbol):
    return unique(sources, re.compile(r"\b(?:const|function)\s+" + re.escape(symbol) + r"\b"))


def request_at(lines, i):
    """Look for an enclosing request without crossing a completed statement."""
    for start in range(i, max(-1, i - 18), -1):
        line = lines[start]
        if line.strip().startswith("//"):
            continue
        if start < i and (";" in line or line.strip().endswith(")")):
            break
        call = CALL.search(line)
        if call:
            args = "\n".join(lines[start : i + 1])[call.end() :].strip()
            if "," in args:
                return start, call[1].lower(), args.split(",", 1)[0].strip()
            break
    return None


def route_for(sources, method, target):
    """A matching method and literal path indicate a candidate, not a deployment."""
    literal = LITERAL.search(target)
    if not literal or "$" in literal[1]:
        return None
    try:
        path = urlsplit(literal[1]).path
    except ValueError:
        return None
    if not path:
        return None
    return unique(
        sources,
        re.compile(rf"""\.{method}\s*\(\s*['"`]{re.escape(path)}['"`]\s*,\s*([\w$]+)\s*\)"""),
    )


def handler_rows(lines, n):
    rows = [n]
    dispatches = []
    for j in range(n, min(n + 70, len(lines))):
        line = lines[j]
        if line.startswith("}"):
            break
        if re.search(r"\b\w+\.body\b|\bbody\.async\b|\.status\(202\)", line):
            rows.append(j)
        elif re.search(r"\(.*\bbody\s*[,)]", line):
            dispatches.append(j)
    return [*rows, *dispatches[-2:]]


def field_uses(sources, caller, field):
    """Rank explicit forwarding and repeated conditional checks ahead of mentions."""
    key = re.escape(field)
    forward = re.compile(rf"\b{key}\s*:\s*\w+\.{key}\b")
    guard = re.compile(rf"^\s*if\s*\([^)]*\b{key}\b")
    uses = []
    for name, lines in sources.items():
        if name == caller:
            continue
        passes, checks = [], []
        for j, line in enumerate(lines):
            if field not in line or line.lstrip().startswith(("//", "*")):
                continue
            if forward.search(line):
                passes.append(j)
            if guard.search(line):
                checks.append(j)
        if passes:
            n = passes[0]
            first = next(
                (
                    j
                    for j in range(n, max(n - 40, -1), -1)
                    if re.search(r"\bfunction\s+\w+", lines[j])
                ),
                n,
            )
            rows = [first, *passes[:3]]
            # Include the local call into the forwarding function if one is visible.
            function = re.search(r"\bfunction\s+(\w+)\s*\(", lines[first])
            if function:
                call = re.compile(r"\b" + re.escape(function[1]) + r"\s*\(")
                rows.extend(
                    [k for k, line in enumerate(lines) if k != first and call.search(line)][:1]
                )
            rows.extend(
                j for j in range(first, n) if ".includes(" in lines[j] or "return " in lines[j]
            )
            uses.append((0, -len(passes), name, rows, 425))
        if checks:
            rows = []
            for j in checks[:3]:
                for k in range(j, min(j + 6, len(lines))):
                    rows.append(k)
                    if re.search(r"\b(?:throw|return|raise)\b|^\s*}", lines[k]):
                        break
            uses.append((1, -len(checks), name, rows, 790))
    for _, _, name, rows, limit in sorted(uses):
        yield name, rows, limit


def request_evidence(sources, caller, i, field, request):
    """Share the ordinary source budget across up to six numbered excerpts."""
    start, method, target = request
    blocks = []
    remaining = BUDGET

    def add(name, positions, limit):
        nonlocal remaining
        if len(blocks) >= 6 or remaining < 40:
            return
        lines = sources[name]
        rows = []
        last = None
        for n in sorted(set(positions)):
            if 0 <= n < len(lines):
                if last is not None and n > last + 1:
                    rows.append("…")
                rows.append(f"{n + 1} {clip(lines[n], 155)}")
                last = n
        while len(rows) > 1 and len("\n".join(rows)) > min(limit, remaining):
            rows.pop()
        if rows and rows[-1] == "…":
            rows.pop()
        text = clip("\n".join(rows), min(limit, remaining))
        if text:
            blocks.append({"path": name, "lines": text})
            remaining -= len(text)

    lines = sources[caller]
    end = next(
        (
            j + 1
            for j in range(i, min(i + 6, len(lines)))
            if lines[j].rstrip().endswith((");", ")"))
        ),
        i + 4,
    )
    # Retain the call, URL and selected field if a long payload has to be cut.
    before = sum(len(line) + 6 for line in lines[start : i + 1])
    head = range(start, i) if before <= 500 else (start, start + 1)
    add(caller, [*head, *range(i, end)], 600)

    getter = re.fullmatch(r"([\w$]+)(?:\(\))?", target)
    if getter and (decl := definition(sources, getter[1])):
        name, n, _ = decl
        target = sources[name][n]
        if target.rstrip().endswith(("=", "=>", "{")) and n + 1 < len(sources[name]):
            target += "\n" + sources[name][n + 1]
        target = target.split(";", 1)[0]
        add(name, range(n, n + target.count("\n") + 1), 220)

    route = route_for(sources, method, target)
    if route:
        name, n, match = route
        add(name, [n], 150)
        handler = definition(sources, match[1])
        if handler:
            name, n, _ = handler
            add(name, handler_rows(sources[name], n), 460)

    for name, rows, limit in field_uses(sources, caller, field):
        add(name, rows, limit)
    return blocks
