"""Small, dependency-free text and path operations shared across layers."""

from __future__ import annotations

import json
import stat
from hashlib import sha256


def digest(value):
    return sha256(value.encode()).hexdigest()


def clip(s, n):
    return s if len(s) <= n else s[: n - 1] + "…"


def usable_file(path, root):
    try:
        return (
            not path.is_symlink()
            and path.resolve().is_relative_to(root.resolve())
            and stat.S_ISREG(path.stat().st_mode)
        )
    except (OSError, ValueError):
        return False


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
