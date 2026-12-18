"""Entry points shared by an installed package, a checkout and the niri launcher."""

from __future__ import annotations

import argparse
import json
import subprocess as sp
import sys
from pathlib import Path

from . import APP_ID
from .session import SideChat


def parser():
    cli = argparse.ArgumentParser(
        prog="sidenote", description="Ask about a passage without interrupting a coding agent."
    )
    actions = cli.add_mutually_exclusive_group()
    for name, help_text in {
        "example": "Preview a fixed Markdown answer offline",
        "blank": "Start without reading the clipboard",
        "clipboard": "Read copied text once (default)",
        "primary": "Read the Wayland primary selection",
        "install": "Install a local niri launcher and Ctrl+Alt+Q shortcut",
        "uninstall": "Remove the managed niri shortcut and launcher",
    }.items():
        actions.add_argument("--" + name, action="store_true", help=help_text)
    actions.add_argument(
        "--probe",
        metavar="QUOTE",
        help="Show local matches and paths as JSON without contacting a model",
    )
    cli.add_argument(
        "--workspace", "-w", type=Path, help="Project root for transcript and source lookup"
    )
    cli.add_argument("--provider", choices=["claude", "codex"], help="Select the answering CLI")
    return cli


def probe(root: Path, quote: str) -> dict:
    state = SideChat()
    state.workspace(root)
    draft = state.prepare(quote, "Why?", "claude", True)
    return {
        "matches": len(state.matches),
        "turns": [m.turn for m in state.matches],
        "files": [c["path"] for c in draft.fields.get("code_now", [])] if draft else [],
        "characters": len(draft.payload) if draft else 0,
        "sent": False,
    }


def launch(args):
    # Keep headless commands, tests and packaging independent of GTK.
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        from gi.repository import Gdk, Gio, GLib, Gtk
    except (ImportError, ValueError) as exc:
        raise RuntimeError(
            "Install GTK 4.12+ and PyGObject with your system package manager."
        ) from exc
    if Gtk.check_version(4, 12, 0):
        raise RuntimeError("GTK 4.12 or newer is required.")
    if Gdk.Display.get_default() is None:
        raise RuntimeError("No graphical display. Run from your desktop or use --probe.")
    from .desktop.window import Window

    GLib.set_prgname(APP_ID)
    GLib.set_application_name("SideNote")
    app = Gtk.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    state = SideChat()
    window = None

    def command(application, command_line):
        nonlocal window
        options = json.loads(command_line.get_arguments()[1])
        if window is None:
            window = Window(application, state)
        window.show(options)
        return 0

    app.connect("command-line", command)
    app.connect("shutdown", lambda *_: state.driver.stop())
    return app.run([sys.argv[0], json.dumps(vars(args), default=str)])


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if args.workspace:
        args.workspace = args.workspace.expanduser().resolve()
        if not args.workspace.is_dir() or args.workspace in (Path.home(), Path("/")):
            cli.error("Choose a specific project directory")
    try:
        if args.install or args.uninstall:
            if args.workspace:
                cli.error("Use --workspace when launching, separately from installation.")
            from .desktop.niri import configure

            configure(remove=args.uninstall)
            return 0
        if args.probe is not None:
            if not args.workspace:
                cli.error("--probe requires --workspace")
            print(json.dumps(probe(args.workspace, args.probe)))
            return 0
        return launch(args)
    except (ImportError, OSError, RuntimeError, ValueError, sp.SubprocessError) as exc:
        print(f"SideNote: {exc}", file=sys.stderr)
        return 1
