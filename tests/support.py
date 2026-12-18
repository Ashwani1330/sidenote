"""A disposable Git checkout, scoped transcripts and two stub CLI executables."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sidenote.common import encode
from sidenote.session import SideChat


def claude(role, text, root):
    return (
        encode({"type": role, "cwd": str(root), "message": {"role": role, "content": text}}) + "\n"
    )


BACKEND = r"""
import sys, os, json, time
args = sys.argv[1:]
workspace = '--restricted' in args
if not workspace:
    assert not os.listdir('.')
if 'exec' in args:
    assert 'read-only' in args and '--ephemeral' in args
    d=json.loads(sys.stdin.read().split('\n')[-1])
    print("history=" + str(len(d["recent_side_chat"])))
else:
    tools = args[args.index('--tools')+1]
    assert 'stream-json' in args and '--no-session-persistence' in args
    assert '--strict-mcp-config' in args and 'mcp__*' in args and '--safe-mode' in args
    assert not {'--resume', '--continue', '--fork-session', '--add-dir'} & set(args)
    if workspace:
        assert tools == 'Read,Glob,Grep' and args[args.index('--permission-mode')+1] == 'dontAsk'
        assert '--max-turns' in args and '--settings' in args
        assert os.path.isfile('cache.ts')
    else:
        assert tools == ''
    for n,line in enumerate(sys.stdin,1):
        row=json.loads(line)
        assert row['type']=='user' and row['message']['role']=='user'
        d=json.loads(row['message']['content'].split('\n')[-1])
        if d['question']=='fail':
            print(json.dumps(dict(type='result',subtype='error',is_error=True,result='test error')),flush=True)
            continue
        if d['question']=='slow':
            time.sleep(5)
        if workspace:
            assert 'code_now' not in d and 'outcome_candidates' not in d
            if n == 1:
                enabled = tools.split(',') + (['Bash'] if d['question']=='unsafe' else [])
                print(json.dumps(dict(type='system',subtype='init',tools=enabled,permissionMode='dontAsk')),flush=True)
            for tool in ('Grep','Read'):
                block = dict(type='tool_use',name=tool)
                print(json.dumps(dict(type='assistant',message=dict(content=[block]))),flush=True)
            with open('cache.ts') as f:
                answer = f.read().strip()
        else:
            print(json.dumps(dict(type='system',subtype='init')),flush=True)
            answer = '**turn** '+str(n)
        print(json.dumps(dict(type='result',subtype='success',usage={'cache_read_input_tokens':99},result=answer)),flush=True)
"""


class WorkspaceCase(unittest.TestCase):
    quote = "Includes useLocale in the cache key"
    next_quote = "The fallback language is English"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        tmp = Path(self.temp.name)
        self.root = tmp / "demo"
        self.root.mkdir()

        def git(*args):
            subprocess.run(
                ["git", "-C", str(self.root), *args], check=True, stdout=subprocess.DEVNULL
            )

        git("init", "-q", "-b", "main")
        self.source = self.root / "cache.ts"
        self.source.write_text("function cacheKey(useLocale) { return useLocale ? 'a' : 'b' }\n")
        (self.root / "secret.ts").write_text("const useLocale = 'private'")
        (tmp / "other").write_text("extra material about useLocale")
        (self.root / "external.ts").symlink_to(tmp / "other")
        git("add", ".")
        self.state = SideChat()
        self.addCleanup(self.state.forget)
        self.state.workspace(self.root)
        self.log = tmp / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(self.root)) / "first.jsonl"
        self.log.parent.mkdir(parents=True)
        self.log.write_text(
            claude("user", "Why cache?", self.root)
            + claude(
                "assistant",
                "| cache.ts | Includes " + chr(96) + "useLocale" + chr(96) + " in the cache key |",
                self.root,
            )
            + claude("user", "What if the language is missing?", self.root)
            + claude("assistant", self.next_quote, self.root)
        )
        for provider in ("codex", "claude"):
            cli = tmp / provider
            cli.write_text("#!" + sys.executable + "\n" + BACKEND)
            cli.chmod(0o700)
        env = patch.dict(
            os.environ,
            {
                "CLAUDE_CONFIG_DIR": str(tmp),
                "CODEX_HOME": str(tmp),
                "PATH": str(tmp) + os.pathsep + os.environ["PATH"],
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def draft(self, q="Why?", quote=None, provider="claude", code=True, chosen=None):
        return self.state.prepare(quote or self.quote, q, provider, code, chosen)
