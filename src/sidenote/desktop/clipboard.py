"""Read the Wayland selection only on an explicit user action."""

from __future__ import annotations

import subprocess as sp


def read_clipboard(primary=False):
    flags = ["--primary"] if primary else []
    try:
        data = sp.check_output(
            ["wl-paste", "-n", "--type", "text", *flags], timeout=2, stderr=sp.DEVNULL
        )
        return data.decode("utf-8", "replace").replace("\x00", "").strip()
    except (OSError, sp.SubprocessError):
        return ""
