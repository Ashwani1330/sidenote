"""Coordinate context retrieval, review and bounded side conversations."""

from __future__ import annotations

from collections import OrderedDict, deque
from pathlib import Path

from .common import digest, encode
from .context.payload import Draft, SessionKey, snapshot
from .context.repository import Repository
from .context.transcripts import Match, Observer
from .providers.driver import Driver


class SideChat:
    """Local memory scoped to a workspace, branch, parent session and answering CLI."""

    def __init__(self):
        self.repo = self.observer = None
        self.history = OrderedDict()
        self.driver = Driver()
        self.matches: list[Match] = []
        self.approved = None

    def workspace(self, root: Path | None) -> None:
        if self.repo and root == self.repo.root:
            return
        self.forget()
        self.repo = Repository(root) if root else None
        self.observer = Observer(root) if root else None

    def forget(self):
        self.driver.close()
        self.history.clear()
        self.matches.clear()
        self.approved = None
        self.repo = self.observer = None

    def reset(self, key: SessionKey) -> None:
        self.driver.close()
        self.history.pop(key, None)
        self.approved = None

    def prepare(
        self,
        quote: str,
        q: str,
        provider: str,
        code: bool,
        chosen=None,
        *,
        trace=False,
        investigate=False,
    ) -> Draft | None:
        if self.repo:
            self.repo.refresh()
            self.observer.refresh()
            self.matches = self.observer.find(quote)
        match = None
        if chosen == "manual":
            pass
        elif chosen:
            match = next((m for m in self.matches if (m.path, m.offset) == chosen), None)
            if not match and self.matches:
                return
        elif len(self.matches) == 1:
            match = self.matches[0]
        elif self.matches:
            return
        key, fields, outcome_chars = snapshot(
            self.repo,
            self.observer,
            match,
            quote,
            q,
            provider,
            code,
            trace,
            investigate=investigate,
        )
        payload, reuse = self.driver.prepare(provider, key, fields, q, self.history.get(key, []))
        return Draft(key, fields, q, payload, reuse, match, outcome_chars)

    def send(self, draft: Draft) -> str:
        if not draft.reuse:
            self.driver.close()
        backend = draft.key.provider
        try:
            if draft.key.investigate and (
                not self.repo
                or str(self.repo.root) != draft.key.root
                or self.repo.identity() != draft.key.workspace_id
                or self.repo.head() != (draft.key.branch, draft.fields["workspace"]["HEAD"])
            ):
                raise RuntimeError("Workspace changed. Review again before sending.")
            result = self.driver.run(backend, draft.key, draft.fields, draft.payload, draft.reuse)
        except Exception:
            self.driver.close()
            raise
        if backend == "codex":
            self.driver.close()
        self.history.setdefault(draft.key, deque(maxlen=8)).append(
            (draft.fields["selection"], draft.question, result)
        )
        self.history.move_to_end(draft.key)
        if len(self.history) > 6:
            self.history.popitem(last=False)
        self.approved = self.signature(draft)
        return result

    @staticmethod
    def signature(draft: Draft):
        return draft.key, digest(encode(draft.fields))

    def needs_review(self, draft: Draft) -> bool:
        return self.repo is not None and (
            self.approved != self.signature(draft) or (draft.key.investigate and not draft.reuse)
        )
