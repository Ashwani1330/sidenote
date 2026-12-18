"""Trace a selection through the real retrieval code using synthetic data only."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sidenote.desktop.demo import EXAMPLE, QUESTION
from sidenote.session import SideChat


def trace(folder: Path) -> dict:
    root = folder / "translations"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "cache.py").write_text(
        'def article_key(article_id, locale):\n    return f"article:{article_id}:{locale}"\n'
    )
    subprocess.run(["git", "-C", str(root), "add", "cache.py"], check=True)
    logs = folder / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(root))
    logs.mkdir(parents=True)
    messages = [
        ("user", "Fix the bug where French readers sometimes see English articles."),
        ("assistant", f"In `cache.py` I updated `article_key`. {EXAMPLE}"),
    ]
    with (logs / "example.jsonl").open("w") as output:
        for role, content in messages:
            row = {"type": role, "cwd": str(root), "message": {"role": role, "content": content}}
            print(json.dumps(row), file=output)
    with patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(folder), "CODEX_HOME": str(folder)}):
        chat = SideChat()
        chat.workspace(root)
        draft = chat.prepare(EXAMPLE, QUESTION, "claude", True)
        if draft is None or not draft.match:
            raise RuntimeError("Expected a unique synthetic turn")
        return {"turn": draft.match.turn, "question": QUESTION, **draft.fields, "sent": False}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(trace(Path(folder).resolve()), indent=2))
