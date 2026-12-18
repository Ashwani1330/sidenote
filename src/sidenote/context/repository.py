"""Rank short excerpts from tracked files in the working tree."""

from __future__ import annotations

import re
import subprocess as sp
from collections import Counter
from pathlib import Path

from sidenote.common import clip, usable_file

from . import http, outcome

SUFFIXES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".py",
    ".cpp",
    ".cc",
    ".c",
    ".h",
    ".hpp",
    ".cs",
    ".java",
    ".go",
    ".rs",
    ".kt",
    ".swift",
    ".rb",
    ".vue",
    ".svelte",
}
SKIP = {"build", "dist", "node_modules", "vendor", "generated", "target", "coverage", "venv"}
PRIVATE = re.compile(
    r"(?i)(secret|credential|api[-_]?keys?|private[._-]?key|password|\.env|\.min\.|\.lock|token[._-])"
)
SENSITIVE = re.compile(
    r"(?i)(?:-----BEGIN .*PRIVATE KEY|(?:api[_-]?key|password|secret|token)\s*[:=]\s*['\x22]\S{6}|(?:sk-|ghp_|AKIA)[\w-]{12,})"
)


def git(root, *args):
    try:
        return (
            sp.check_output(
                ["git", "-c", "core.fsmonitor=false", "-C", str(root), *args],
                timeout=4,
                stderr=sp.DEVNULL,
            )
            .decode(errors="replace")
            .strip()
        )
    except (OSError, sp.SubprocessError):
        return ""


def identifiers(text):
    words = re.findall(r"[a-zA-Z_]\w{3,80}", text)
    return {w for w in words if re.search(r"[a-z][A-Z]|_|[A-Z].*[a-z].*[A-Z]", w)}


STOPWORDS = set(
    """the this that these those what where why from with file each then than they
their when into there for how does which will only new every have has return returns give explain
would can are now you one some any should here about your""".split()
)


def terms(text):
    tokens = re.findall(r"[A-Za-z]{3,}", re.sub(r"([a-z])([A-Z])", r"\1 \2", text))
    return {w.lower().removesuffix("s") for w in tokens if w.lower() not in STOPWORDS}


DECL = re.compile(r"\b(?:function|def|class|fn|func|const|interface|struct)\s+([\w$]+)")


class Repository:
    """Cache only local source files. Re-read changed files, rank before sending."""

    def __init__(self, root):
        self.root = root
        self.cache = {}
        self.branch = ""
        self.revision = ""
        self.map = {}
        self.paths = []

    def identity(self):
        """Identify the directory itself even if the path has been replaced."""
        if (
            self.root in (Path("/"), Path.home())
            or self.root.resolve(strict=True) != self.root
            or not self.root.is_dir()
        ):
            raise ValueError("Choose a specific, trusted workspace folder.")
        stat = self.root.stat()
        return stat.st_dev, stat.st_ino

    def head(self):
        branch = git(self.root, "branch", "--show-current")
        revision = git(self.root, "rev-parse", "--short", "HEAD")
        return branch or revision or "no Git branch", revision

    def refresh(self):
        self.branch, self.revision = self.head()
        raw = git(self.root, "ls-files", "-z", "--cached")
        paths = []
        for name in raw.split("\0"):
            p = Path(name)
            if (
                p.suffix in SUFFIXES
                and not p.is_absolute()
                and not PRIVATE.search(name)
                and not SKIP.intersection(p.parts)
                and not any(x.startswith(".") for x in p.parts)
                and not any(c in name for c in "\n\r\t")
            ):
                paths.append(name)
        self.paths = sorted(set(paths))
        modules = Counter("/".join(Path(p).parent.parts[:3]) for p in self.paths if "/" in p)
        self.map = {
            "workspace": self.root.name,
            "branch": self.branch,
            "HEAD": self.revision,
            "source_types": dict(Counter(Path(p).suffix for p in self.paths).most_common(6)),
            "areas_by_file_count": [clip(k, 68) for k, n in modules.most_common(8)],
        }
        current = set(self.paths)
        self.cache = {k: v for k, v in self.cache.items() if k in current}

    def read(self, name):
        path = self.root / name
        try:
            if not usable_file(path, self.root):
                return []
            info = path.stat()
            if info.st_size > 240_000:
                return []
            stamp = (info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if name in self.cache and self.cache[name][0] == stamp:
                return self.cache[name][1]
            text = path.read_text(encoding="utf-8")
            if "\x00" in text or SENSITIVE.search(text):
                return []
            lines = text.splitlines()
            if len(self.cache) >= 200:
                self.cache.pop(next(iter(self.cache)))
            self.cache[name] = stamp, lines
            return lines
        except (OSError, UnicodeError):
            return []

    def search(self, quote, question, focus):
        return self.lookup(quote, question, focus)[0]

    def lookup(self, quote, question, focus):
        """Keep optional outcome evidence separate from the default request."""
        direct = quote + "\n" + question
        strong = identifiers(direct)
        weak = identifiers(focus) - strong
        symbols = sorted(strong)[:10] + sorted(weak)[:10]
        refs = re.findall(r"[\w./-]+\.[a-z]{1,5}\b", direct + "\n" + focus)

        def weight(name):
            return max(
                (
                    24 if name.endswith(ref) else 10 if Path(name).name == Path(ref).name else 0
                    for ref in refs
                    if len(ref) > 4
                ),
                default=0,
            )

        words = terms(direct)
        if not (symbols or refs):
            return [], []
        candidates = sorted(((weight(p), p) for p in self.paths), key=lambda k: -k[0])
        ranked = []
        sources = {}
        requests = []
        field_names = sorted(strong)[:10] if http.REQUEST.search(direct) else []
        field = (
            re.compile(r"\b(" + "|".join(map(re.escape, field_names)) + r")\s*:")
            if field_names
            else None
        )
        pattern = (
            re.compile(r"\b(?:" + "|".join(map(re.escape, symbols)) + r")\b") if symbols else None
        )
        for file_score, name in candidates[:180]:
            if not file_score and not pattern:
                continue
            lines = self.read(name)
            if not lines:
                continue
            if field and name.endswith(http.JS) and not http.TEST.search(name):
                sources[name] = lines
            best = (file_score, 0)
            # Reward prose overlap in nearby lines, especially comments explaining intent.
            # A literal declaration beats an import, call site or incidental mention.
            nearby = [terms(line[:500]) & words for line in lines] if file_score else []
            for i, line in enumerate(lines):
                found = set(pattern.findall(line)) if pattern else set()
                if not found and not (file_score and nearby[i]):
                    continue
                score = file_score + 19 * len(found & strong) + 5 * len(found & weak)
                decl = DECL.search(line)
                if decl and decl[1] in found:
                    score += 22 if decl[1] in strong else 6
                if file_score:
                    score += 6 * len(set().union(*nearby[max(0, i - 2) : i + 4])) + len(nearby[i])
                if (
                    found
                    and name in sources
                    and (key := field.search(line))
                    and not line.strip().startswith("//")
                ):
                    request = http.request_at(lines, i)
                    if request:
                        requests.append((score, name, i, key[1], request))
                if score > best[0]:
                    best = score, i
            score, i = best
            if score:
                start = max(i - 3, 0)
                for j in range(i, max(i - 9, -1), -1):
                    if DECL.search(lines[j]) and not re.search(
                        r"\bconst\s+\w+\s*=\s*['\x22]", lines[j]
                    ):
                        start = min(start, j)
                        break
                snippet = "\n".join(
                    f"{j + 1} {clip(lines[j], 155)}" for j in range(start, min(len(lines), i + 13))
                )
                ranked.append((score, name, clip(snippet, 1150)))
        if requests:
            requests.sort(key=lambda hit: -hit[0])
            best = requests[0]
            if len(requests) == 1 or best[0] > requests[1][0]:
                _, caller, _, field_name, request = best
                blocks = http.request_evidence(sources, *best[1:])
                return blocks, outcome.trace(sources, caller, request[0], field_name, blocks)
        ranked.sort(key=lambda k: (-k[0], k[1]))
        return [
            {"path": name, "lines": lines}
            for score, name, lines in ranked[:2]
            if score >= 0.6 * ranked[0][0]
        ], []
