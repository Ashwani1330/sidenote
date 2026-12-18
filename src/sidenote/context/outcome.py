"""Optional return-path evidence for an already identified JS/TS request.

These are candidate lines for review. Matching a symbol cannot identify a live service.
"""

from __future__ import annotations

import re
from collections import defaultdict

from sidenote.common import clip

from .http import definition

# Top-level named functions and arrow functions. Avoid treating nested locals as handlers.
FUNCTION = re.compile(
    r"^(?:export\s+)?(?:async\s+)?(?:function|const)\s+(\w+)\s*(?:=\s*(?:async\s*)?)?\("
)
ROUTE = re.compile(r"""\.\s*(?:get|post|put|delete|patch)\s*\(\s*['"`]/""")
RETURN = re.compile(r"\breturn\s+(\w+)\(")
FALLBACK = re.compile(r"\b(\w+)\s*=\s*(\w*fallback\w*)\b", re.I)
MAX_CHARS = 2300


def enclosing(lines, pos):
    for j in range(pos, max(-1, pos - 300), -1):
        if match := FUNCTION.match(lines[j]):
            return j, match[1]
        if lines[j].startswith("}"):
            break
    return None


def caller_checks(lines, check, rows):
    """Find handlers that use the guard and the response helper they return."""
    callers, helpers = set(), set()
    call = re.compile(rf"\b{re.escape(check)}\s*\(")
    for j, line in enumerate(lines):
        if not call.search(line) or line.lstrip().startswith("//"):
            continue
        parent = enclosing(lines, j)
        if not parent:
            continue
        start, name = parent
        if name == check:
            continue
        callers.add(name)
        rows.update((start, j))
        for k in range(j, min(len(lines), j + 7)):
            if lines[k].startswith("}"):
                break
            if lines[k].strip().startswith("if"):
                rows.add(k)
            if ret := RETURN.search(lines[k]):
                rows.add(k)
                helpers.add(ret[1])
                # An earlier unsuccessful result may go to the same helper.
                for n in range(max(start, j - 16), j):
                    if (".status" in lines[n] and "console." not in lines[n]) or ret[0] in lines[n]:
                        rows.add(n)
                break
    return callers, helpers


def routes(sources, handlers):
    """Keep route declarations tied to exact handler references."""
    if not handlers:
        return
    calls = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(handlers))) + r")\s*[(,)]")
    for name, lines in sources.items():
        for i, line in enumerate(lines):
            if not ROUTE.search(line) or line.lstrip().startswith("//"):
                continue
            for j in range(i, min(i + 10, len(lines))):
                if j != i and (ROUTE.search(lines[j]) or lines[j].strip().startswith("});")):
                    break
                if calls.search(lines[j]):
                    yield name, (i, j)
                    break


def catch_rows(lines, i):
    """Follow a thrown error into a nearby catch and a stored failure state."""
    for j in range(i, min(i + 35, len(lines))):
        if lines[j].startswith("}"):
            break
        if "catch (" in lines[j] or "catch(" in lines[j]:
            for k in range(j, min(j + 6, len(lines))):
                if "console." in lines[k]:
                    continue
                if re.search(r"\b(?:return|throw|failed|failure|rejected)\b", lines[k], re.I):
                    yield j
                    yield k
                    writer = re.search(r"\bawait\s+(\w+)\(", lines[k])
                    if writer:
                        for n, line in enumerate(lines):
                            if re.search(
                                r"""\bstatus\s*:\s*['"](?:failed|failure|rejected)['"]""",
                                line,
                                re.I,
                            ):
                                parent = enclosing(lines, n)
                                if parent and parent[1] == writer[1]:
                                    yield parent[0]
                                    yield n
                    break
            break


def fallback_rows(lines, i):
    """A guarded early exit may precede an alternative method in the same function."""
    for j in range(i + 1, min(i + 81, len(lines))):
        if lines[j].startswith("}"):
            break
        if fallback := FALLBACK.search(lines[j]):
            for k in range(j - 1, max(-1, j - 45), -1):
                if lines[k].lstrip().startswith("if (") and len(lines[k]) - len(
                    lines[k].lstrip()
                ) < len(lines[j]) - len(lines[j].lstrip()):
                    yield k
                    break
            for k in range(max(0, i - 30), j):
                if re.search(rf"\b(?:const|let)\s+(?:{fallback[1]}|{fallback[2]})\s*=", lines[k]):
                    yield k
            yield j
            break


def trace(sources, caller, start, field, blocks):
    """Use only the request lookup's filtered source set, never read other paths."""
    selected = defaultdict(set)
    for block in blocks:
        selected[block["path"]].update(
            int(n) - 1
            for n in re.findall(r"(?m)^([0-9]{1,6}) ", block["lines"])
            if 0 < int(n) <= len(sources[block["path"]])
        )
    rows = defaultdict(set)
    handlers = set()
    route_groups = set()
    for name, positions in selected.items():
        for i in positions:
            if ROUTE.search(sources[name][i]) and (owner := enclosing(sources[name], i)):
                route_groups.add(owner[1])
                rows[name].add(owner[0])
    checked = set()
    caller_text = "\n".join(sources[caller])
    referenced = set(re.findall(r"\b(\w+)\s*\(", "\n".join(b["lines"] for b in blocks)))
    use = re.compile(rf"^\s*if\s*\([^)]*\b{re.escape(field)}\b")
    for name, lines in sources.items():
        for i, line in enumerate(lines):
            if (
                i in selected.get(name, ())
                and "await " in line
                and name != caller
                and not ROUTE.search(line)
                and "enqueue(" not in line
            ):
                rows[name].update(catch_rows(lines, i))
            if field not in line or not use.search(line):
                continue
            visible = i in selected.get(name, ())
            if visible:
                rows[name].update(fallback_rows(lines, i))
            owner = enclosing(lines, i)
            if not owner or owner[1] in checked or len(checked) >= 12:
                continue
            if owner[1] not in caller_text and owner[1] not in referenced:
                continue
            checked.add(owner[1])
            if not definition(sources, owner[1]):
                continue
            if not visible and owner[1] in referenced:
                rows[name].update([owner[0], i])
                rows[name].update(fallback_rows(lines, i))
            callers, helpers = caller_checks(sources[caller], owner[1], rows[caller])
            if not callers:
                continue
            handlers.update(callers)
            rows[name].update([owner[0], i])
            rows[name].update(
                k
                for k in range(max(owner[0], i - 6), i)
                if lines[k].strip().startswith(("const ", "if ("))
            )
            for j, text in enumerate(lines):
                if (decl := FUNCTION.match(text)) and decl[1] in helpers:
                    rows[name].update(range(j, min(j + 4, len(lines))))
    for name, positions in routes(sources, handlers):
        rows[name].update(positions)
        if owner := enclosing(sources[name], positions[0]):
            route_groups.add(owner[1])
            rows[name].add(owner[0])
    if len(route_groups) >= 2:
        # Only show registrations when the same file contains both groups.
        register = re.compile(r"\.register\(\s*(\w+)\s*[,)]")
        for name, lines in sources.items():
            hits = {
                m[1]: j
                for j, line in enumerate(lines)
                if ".register(" in line and (m := register.search(line)) and m[1] in route_groups
            }
            if len(hits) >= 2:
                rows[name].update(hits.values())
    for j in range(start + 1, min(start + 40, len(sources[caller]))):
        if sources[caller][j].startswith("}"):
            break
        if ".get(" in sources[caller][j]:
            rows[caller].add(j)
            break

    remaining = MAX_CHARS
    extra = []
    for name, positions in rows.items():
        parts = []
        last = None
        for n in sorted(positions - selected.get(name, set())):
            line = sources[name][n].strip()
            if not line or line.startswith("//"):
                continue
            gap = "…\n" if last is not None and n > last + 1 else ""
            text = f"{gap}{n + 1} {clip(line, 155)}"
            if len(text) + 1 > remaining:
                break
            parts.append(text)
            last = n
            remaining -= len(text) + 1
        if parts:
            extra.append({"path": name, "lines": "\n".join(parts)})
        if len(extra) == 7:
            break
    return extra
