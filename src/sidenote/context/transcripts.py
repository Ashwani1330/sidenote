"""Match a selection to visible messages in a single project. No model calls."""

from __future__ import annotations

import json
import os
import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from sidenote.common import clip, usable_file

HOME = Path.home()


def compact(text):
    text = re.sub(r"</?(ul|ol|li|br|p|code|b|strong)\s*/?>", " ", text, flags=re.I)
    text = text.translate(str.maketrans("’‘“”", "''\"\""))
    text = re.sub(r"[\x60*]", "", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    return " ".join(text.replace("|", " ").casefold().split())


def extract(row):
    """Parse allowlisted visible messages. Never include reasoning or tool records."""
    if not isinstance(row, dict) or row.get("isSidechain") or row.get("isMeta"):
        return
    if row.get("type") in ("user", "assistant"):
        message = row.get("message")
    elif row.get("type") == "response_item" and isinstance(row.get("payload"), dict):
        message = row["payload"]
        if message.get("type") != "message":
            return
    else:
        return
    if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
        return
    text = message.get("content")
    if isinstance(text, list):
        text = "\n".join(
            b["text"]
            for b in text
            if isinstance(b, dict)
            and b.get("type") in ("text", "input_text", "output_text")
            and isinstance(b.get("text"), str)
        )
    if not isinstance(text, str):
        return
    text = text.replace("\x00", "").strip()
    if text and not text.startswith(
        (
            "<environment_context>",
            "<system-reminder>",
            "# AGENTS.md instructions",
            "<permissions instructions>",
            "<local-command-",
            "<command-name>",
            "<task-notification>",
        )
    ):
        return message["role"], text


def same_root(cwd, root):
    try:
        return isinstance(cwd, str) and Path(cwd).is_absolute() and Path(cwd).resolve() == root
    except (ValueError, OSError):
        return False


def sources(root):
    """Read only scoped Claude files and Codex rollouts with matching first-line metadata."""
    base = Path(os.getenv("CLAUDE_CONFIG_DIR", HOME / ".claude")) / "projects"
    folder = base / re.sub(r"[^a-zA-Z0-9]", "-", str(root))
    codex = Path(os.getenv("CODEX_HOME", HOME / ".codex")) / "sessions"

    def newest(base, pattern, count):
        paths = []
        for path in base.glob(pattern):
            try:
                if usable_file(path, base):
                    paths.append((path.stat().st_mtime_ns, path))
            except OSError:
                continue
        return [p for _, p in sorted(paths, reverse=True)[:count]]

    files = []
    if not folder.is_symlink():
        files.extend((p, "claude") for p in newest(folder, "*.jsonl", 12))
    for path in newest(codex, "*/*/*/rollout-*.jsonl", 64):
        try:
            with path.open("rb") as stream:
                row = json.loads(stream.readline(256_000))
            if row.get("type") == "session_meta" and same_root(row["payload"].get("cwd"), root):
                files.append((path, "codex"))
        except (OSError, ValueError, KeyError, AttributeError, RecursionError):
            continue
    return files[:24]


@dataclass(frozen=True)
class Match:
    path: Path
    offset: int
    turn: int
    question: str
    reply: str
    focus: str
    before: str

    def label(self):
        return f"{self.path.stem[-7:]}  ·  turn {self.turn}  ·  {clip(' '.join(self.question.split()), 48)}"


def focus_on(text, phrase):
    """Prefer one table row or paragraph. Keep original Markdown for the model."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if phrase in compact(line):
            if "|" in line or len(line) > 450:
                return clip(line, 1050)
            return clip("\n".join(lines[max(i - 1, 0) : i + 2]), 1050)
    simple = compact(text)
    i = simple.index(phrase)
    return simple[max(0, i - 220) : i + 830]


class Observer:
    """Local, pull-based observer. Follow complete new records, detect rotation/truncation."""

    def __init__(self, root):
        self.root = root
        self.files = {}
        self.read_bytes = 0
        self.generation = 0

    def refresh(self):
        paths = dict(sources(self.root))
        for old in set(self.files) - set(paths):
            del self.files[old]
            self.generation += 1
        for path, origin in paths.items():
            try:
                self._read(path, origin)
            except OSError:
                self.files.pop(path, None)

    def _read(self, path, origin):
        info = path.stat()
        stamp = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        old, offset, messages = self.files.get(path, (None, 0, deque(maxlen=450)))
        if stamp == old:
            return
        if old and (old[:2] != stamp[:2] or info.st_size <= old[2]):
            messages = deque(maxlen=450)
            offset = 0
            self.generation += 1
        with path.open("rb") as stream:
            if info.st_size - offset > 20_000_000:
                stream.seek(info.st_size - 20_000_000)
                stream.readline()
                messages.clear()
                self.generation += 1
                offset = stream.tell()
            stream.seek(offset)
            while stream.tell() < info.st_size:
                pos = stream.tell()
                raw = stream.readline(1_000_001)
                if len(raw) > 1_000_000:
                    while raw and not raw.endswith(b"\n"):
                        raw = stream.readline(100_000)
                    if not raw:
                        break
                    offset = stream.tell()
                    continue
                if not raw.endswith(b"\n"):
                    break
                offset = stream.tell()
                self.read_bytes += len(raw)
                if b'"message"' not in raw:
                    continue
                try:
                    row = json.loads(raw)
                except (ValueError, RecursionError):
                    continue
                item = extract(row)
                if not item:
                    continue
                if origin == "claude" and not same_root(row.get("cwd"), self.root):
                    continue
                role, text = item
                messages.append((pos, role, clip(text, 32_000)))
        self.files[path] = stamp, offset, messages

    def find(self, quote):
        needle = compact(quote)
        if len(needle) < 8:
            return []
        matches = []
        for path, (_, _, messages) in self.files.items():
            turn, question, before, last = 0, "", "", ""
            for pos, role, text in messages:
                if role == "user":
                    turn += 1
                    before = clip(question, 200) + " " + clip(last, 350) if question else ""
                    question, last = text, ""
                else:
                    last = text
                    if needle in compact(text):
                        matches.append(
                            Match(
                                path,
                                pos,
                                turn,
                                clip(question, 780),
                                text,
                                focus_on(text, needle),
                                before,
                            )
                        )
        return list(reversed(matches))

    def context(self, match):
        if not match:
            return {}
        rows = self.files[match.path][2]
        later = [(role, text) for pos, role, text in rows if pos > match.offset]
        data = {
            "preceding_exchange": match.before,
            "user_at_selection": match.question,
            "reply_near_selection": match.focus,
        }
        if later:
            data["later_messages"] = [
                {"role": role, "text": clip(text, 380)} for role, text in later[-2:]
            ]
        return {k: v for k, v in data.items() if v}
