"""Own the one active subprocess, cancellation and rotation budget."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess as sp
import tempfile
import threading
from collections import deque
from pathlib import Path

from ..context.payload import make_payload
from . import claude, codex

HOME = Path.home()


def executable(name):
    return shutil.which(name, path=os.environ.get("PATH", "") + ":" + str(HOME / ".local/bin"))


def cli(provider, *, investigate=False):
    adapters = {"claude": claude, "codex": codex}
    if provider not in adapters:
        raise ValueError("Unknown provider")
    binary = executable(provider)
    if not binary:
        raise RuntimeError(f"{provider} was not found on PATH. Install it or switch providers.")
    if investigate:
        if provider != "claude":
            raise ValueError("Workspace agent is available only with Claude.")
        return claude.command(binary, investigate=True)
    return adapters[provider].command(binary)


class Driver:
    """One isolated Claude side session. Codex uses bounded one-shot calls."""

    def __init__(self):
        self._clear()

    def _clear(self):
        self.proc = None
        self.scratch = None
        self.previous = None
        self.key = None
        self.turns = 0
        self.size = 0
        self.cancel = threading.Event()
        self.err = deque(maxlen=4)
        self.usage = {}
        self.tools = {}

    def reusable(self, key):
        return (
            self.proc is not None
            and self.proc.poll() is None
            and self.key == key
            and self.turns < 8
            and self.size < 32_000
        )

    def prepare(self, provider, key, fields, question, history):
        reuse = provider == "claude" and self.reusable(key)
        payload = make_payload(
            fields, question, self.previous if reuse else None, history, investigate=key.investigate
        )
        return payload, reuse

    def stop(self):
        self.cancel.set()
        proc = self.proc
        if proc and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def close(self):
        self.stop()
        if self.proc:
            self.proc.wait(timeout=3)
            for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                if stream and not stream.closed:
                    try:
                        stream.close()
                    except OSError:
                        pass
        if self.scratch:
            self.scratch.cleanup()
        self._clear()

    def _start(self, provider, key):
        if self.proc:
            raise RuntimeError("The previous session is still open.")
        if key.investigate:
            cwd = key.root
        else:
            self.scratch = tempfile.TemporaryDirectory(prefix="sidenote-")
            cwd = self.scratch.name
        self.proc = sp.Popen(
            cli(provider, investigate=key.investigate),
            cwd=cwd,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=sp.PIPE,
            start_new_session=True,
        )
        if provider == "claude":

            def drain(stream, errors):
                for line in stream:
                    errors.append(line.decode(errors="replace").strip()[:200])

            threading.Thread(target=drain, args=(self.proc.stderr, self.err), daemon=True).start()

    def run(self, provider, key, fields, payload, reuse):
        """Run in a worker. Caller closes the driver after failure, cancellation or a Codex turn."""
        if reuse and not self.reusable(key):
            raise RuntimeError("Session expired. Review the fresh snapshot and retry.")
        if not reuse:
            self._start(provider, key)
        if self.cancel.is_set():
            self.stop()
            raise RuntimeError("Stopped")
        timer = threading.Timer(120, self.stop)
        timer.daemon = True
        timer.start()
        try:
            if provider == "claude":
                answer, self.usage, self.tools = claude.exchange(
                    self.proc, payload, self.err, investigate=key.investigate, first=not reuse
                )
            else:
                answer = codex.exchange(self.proc, payload)
            if not answer:
                raise RuntimeError("No answer returned.")
        except Exception:
            if self.cancel.is_set():
                raise RuntimeError("Stopped or timed out. Your draft is still available.") from None
            raise
        finally:
            timer.cancel()
        self.turns += 1
        self.size += len(payload) + len(answer)
        self.key = key
        self.previous = fields
        return answer
