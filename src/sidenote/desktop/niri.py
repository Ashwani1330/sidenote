"""Opt-in niri integration with a standalone copy of the application package."""

from __future__ import annotations

import os
import subprocess as sp
import tempfile
import time
from hashlib import sha256
from importlib.resources import files
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

START = "// BEGIN SideNote (managed)\n"
END = "// END SideNote (managed)\n"
RULES = r"""binds {
    Ctrl+Alt+Q { spawn-sh "exec \"$HOME/.local/bin/sidenote\" --clipboard"; }
}
window-rule {
    match app-id="^io[.]sidenote[.]QuickAsk$"
    open-floating true
}
"""
# Only replace a previous script if it is one of the two unchanged prototypes.
LEGACY = {
    "35ab1186f8b5d61a45f861332d41a5ed9893e4ab465af06b5eccda9e700d4b78",
    "403455a51a2fe42ca6a16bd40e11bf2cba2131c655c2695bee8c33b52e6eae3f",
}
HEADER = b"#!/usr/bin/env python3\n# SideNote launcher v1 "


def managed(data: bytes) -> bool:
    if data.startswith(HEADER):
        checksum, _, payload = data[len(HEADER) :].partition(b"\n")
        return checksum == sha256(payload).hexdigest().encode()
    return sha256(data).hexdigest() in LEGACY


def launcher() -> bytes:
    """Keep the niri launcher usable after the checkout is moved."""
    buf = BytesIO()
    with ZipFile(buf, mode="w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("__main__.py", "from sidenote.cli import main\nraise SystemExit(main())\n")
        for package in ("sidenote", "sidenote.context", "sidenote.desktop", "sidenote.providers"):
            for item in files(package).iterdir():
                if (
                    item.is_file()
                    and item.name.endswith((".py", ".css"))
                    and not getattr(item, "is_symlink", lambda: False)()
                ):
                    archive.writestr(package.replace(".", "/") + "/" + item.name, item.read_bytes())
    payload = buf.getvalue()
    return HEADER + sha256(payload).hexdigest().encode() + b"\n" + payload


def config_text(original: str, remove: bool) -> str:
    if original.count(START) != original.count(END) or original.count(START) > 1:
        raise ValueError("Check the SideNote markers in the niri config.")
    if START in original:
        before, rest = original.split(START, 1)
        if END not in rest:
            raise ValueError("Invalid SideNote markers")
        original = before + rest.split(END, 1)[1]
    if remove:
        return original
    if original and not original.endswith("\n"):
        original += "\n"
    return original + START + RULES + END


def replace_file(path: Path, data: bytes, mode: int):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(data)
        tmp.chmod(mode)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def configure(remove=False):
    home = Path.home()
    cfg = (Path(os.getenv("XDG_CONFIG_HOME", home / ".config")) / "niri/config.kdl").resolve()
    original = cfg.read_text()
    target = home / ".local/bin/sidenote"
    new = config_text(original, remove)
    if target.is_symlink() or (target.exists() and not managed(target.read_bytes())):
        raise ValueError(f"Refusing to change an unrelated launcher at {target}")
    existing = target.read_bytes() if target.exists() else None
    if remove and START not in original:
        print("No managed niri block found.")
        return
    # Resolve relative niri includes against the same directory as the original.
    with tempfile.NamedTemporaryFile(dir=cfg.parent, suffix=".kdl", mode="w") as candidate:
        candidate.write(new)
        candidate.flush()
        sp.run(["niri", "validate", "-c", candidate.name], check=True)
    if cfg.read_text() != original:
        raise ValueError("Config changed during validation. Run again.")
    if new != original:
        backup = home / ".local/state/sidenote" / f"config-{time.time_ns()}.kdl"
        replace_file(backup, original.encode(), 0o600)
        print("Backup saved to", backup)
    if not remove:
        replace_file(target, launcher(), 0o700)
    try:
        if new != original:
            replace_file(cfg, new.encode(), cfg.stat().st_mode & 0o777)
    except OSError:
        if not remove:
            if existing is None:
                target.unlink(missing_ok=True)
            else:
                replace_file(target, existing, 0o700)
        raise
    if remove:
        target.unlink(missing_ok=True)
        print("Removed the SideNote integration. Backups retained.")
    else:
        print("Copy a passage and press Ctrl+Alt+Q. Undo with ~/.local/bin/sidenote --uninstall.")
