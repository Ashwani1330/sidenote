"""Compare the available evidence on the same small, fictional checkout."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sidenote.session import SideChat

FILES = {
    "worker.py": """class ReviewRequired(Exception):
    pass


def publish(article):
    if article.draft_only:
        raise ReviewRequired()
    return "published"
""",
    "api.py": """from worker import ReviewRequired, publish


def submit(article):
    try:
        return 201, publish(article)
    except ReviewRequired:
        return 202, "in_review"
""",
}
SELECTION = "In worker.py, draft_only now prevents immediate publication."
QUESTIONS = [
    "What does the worker do to a draft?",
    "Does that mean the API returns an error? Cite the exact response.",
    "What message does the browser display? Explain the limits of the evidence.",
]


def fixture(folder):
    root = folder / "publishing"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for name, content in FILES.items():
        (root / name).write_text(content)
    subprocess.run(["git", "-C", str(root), "add", *FILES], check=True)
    logs = folder / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(root))
    logs.mkdir(parents=True)
    log = logs / "fictional.jsonl"
    with log.open("w") as stream:
        for role, text in [("user", "How do draft submissions work?"), ("assistant", SELECTION)]:
            row = {"type": role, "cwd": str(root), "message": {"role": role, "content": text}}
            print(json.dumps(row), file=stream)
    return root, log


def compare(folder, live):
    root, log = fixture(folder)
    before = hashlib.sha256(log.read_bytes()).digest()
    for agent in (False, True):
        chat = SideChat()
        chat.workspace(root)
        try:
            for question in QUESTIONS:
                # Only the observer uses these test paths. Leave CLI sign-in untouched.
                with patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(folder), CODEX_HOME=str(folder)):
                    draft = chat.prepare(SELECTION, question, "claude", True, investigate=agent)
                assert draft and draft.match and draft.match.path == log
                row = {
                    "mode": "workspace" if agent else "excerpts",
                    "question": question,
                    "initial_files": [b["path"] for b in draft.fields.get("code_now", [])],
                    "prompt_chars": len(draft.payload),
                    "sent": live,
                }
                if live:
                    start = time.monotonic()
                    answer = chat.send(draft)
                    row.update(
                        answer=answer,
                        warm=draft.reuse,
                        seconds=round(time.monotonic() - start, 2),
                        tokens=chat.driver.usage,
                        tools=chat.driver.tools,
                    )
                print(json.dumps(row), flush=True)
        finally:
            chat.forget()
        if hashlib.sha256(log.read_bytes()).digest() != before:
            raise RuntimeError("The parent log changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send six questions via Claude Code")
    parser.add_argument("--keep", action="store_true", help="Keep the fixture for manual testing")
    args = parser.parse_args()
    if args.keep:
        folder = Path(tempfile.mkdtemp(prefix="sidenote-compare-")).resolve()
        print(f"Native comparison folder: {folder / 'publishing'}", file=sys.stderr)
        compare(folder, args.live)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            compare(Path(tmp).resolve(), args.live)
