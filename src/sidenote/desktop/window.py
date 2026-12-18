"""Wire user actions to the side chat. Lookup and model calls run in workers."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk, Pango

from ..common import clip, encode
from ..providers.driver import executable
from .clipboard import read_clipboard
from .demo import DEMO, EXAMPLE, QUESTION
from .markdown import render, tags, theme

HOME = Path.home()
LIMIT = 6000


def value(widget):
    buf = widget.get_buffer()
    return buf.get_text(*buf.get_bounds(), False).strip()


class Window:
    """One desktop window. All GTK updates run on the main loop."""

    def __init__(self, app, state):
        self.app = app
        self.state = state
        self.win = Gtk.ApplicationWindow(application=self.app, title="SideNote")
        self.win.set_default_size(605, 730)
        self.win.add_css_class("sidenote")
        style = Gtk.CssProvider()
        style.load_from_string(theme())
        Gtk.StyleContext.add_provider_for_display(self.win.get_display(), style, 800)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        body.add_css_class("page")
        self.win.set_child(body)

        def row():
            bar = Gtk.Box(spacing=7)
            body.append(bar)
            return bar

        def label(bar, text, css="small", expand=True):
            item = Gtk.Label(label=text, xalign=0, hexpand=expand)
            item.add_css_class(css)
            item.set_wrap(True)
            item.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            bar.append(item)
            return item

        def button(bar, text, action):
            b = Gtk.Button(label=text)
            b.connect("clicked", lambda *_: action())
            bar.append(b)
            return b

        def area(height, edit=True):
            scroll = Gtk.ScrolledWindow(min_content_height=height, vexpand=not edit)
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add_css_class("box")
            view = Gtk.TextView(
                wrap_mode=Gtk.WrapMode.WORD_CHAR,
                editable=edit,
                left_margin=12,
                right_margin=12,
                top_margin=10,
                bottom_margin=10,
                pixels_below_lines=3,
                accepts_tab=False,
                cursor_visible=edit,
            )
            if not edit:
                scroll.add_css_class("chat")
            scroll.set_child(view)
            body.append(scroll)
            return view

        header = row()
        label(header, "SideNote", "brand")
        self.backend = Gtk.DropDown.new_from_strings(["Claude", "Codex"])
        self.backend.set_selected(0 if executable("claude") else 1)
        header.append(self.backend)
        self.reset = button(header, "Reset chat", self.reset_chat)
        button(header, "Quit", self.finish)
        bar = row()
        self.workspace_button = button(bar, "Open folder", self.pick_folder)
        self.workspace_button.set_tooltip_text(
            "Choose a project root to enable local transcript and code search"
        )
        self.project = label(bar, "Excerpt only")
        self.code = Gtk.CheckButton(label="Source code", active=True)
        self.code.set_tooltip_text("Include up to two excerpts from matching tracked files")
        bar.append(self.code)
        self.detach = button(bar, "Detach", lambda: self.choose(None))
        tools = row()
        label(tools, "Selection", "tag")
        self.paste = button(tools, "From clipboard", lambda: self.load(read_clipboard()))
        self.excerpt = area(78)
        self.selector = Gtk.DropDown.new_from_strings(["Choose a turn"])
        body.append(self.selector)
        self.selector.set_visible(False)
        self.info = label(body, "")
        self.transcript = area(165, False)
        self.log = self.transcript.get_buffer()
        tags(self.log)
        options = row()
        label(options, "Follow-up", "tag")
        self.inspect = button(options, "Inspect context", self.review)
        self.copy = button(options, "Copy Markdown", self.copy_answer)
        self.entry = area(66)
        footer = row()
        self.status = label(footer, "Enter to ask   ·   Shift + Enter for a new line")
        self.send = button(footer, "Ask  ↵", self.ask)
        self.send.add_css_class("ask")
        self.widgets = (
            self.workspace_button,
            self.selector,
            self.backend,
            self.code,
            self.detach,
            self.paste,
            self.reset,
            self.inspect,
        )
        self.busy = self.closed = self.demo = self.updating = self.reviewing = False
        self.draft = self.pending = None
        self.changed_at = time.monotonic()
        self.hidden_at = 0
        self.current_stamp = None
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.win.add_controller(keys)
        self.win.connect("close-request", self.hide)
        self.selector.connect("notify::selected", lambda *_: self.invalidate(keep=True))
        self.backend.connect("notify::selected", lambda *_: self.invalidate(keep=True))
        self.code.connect("toggled", lambda *_: self.invalidate(keep=True))
        self.excerpt.get_buffer().connect("changed", self.invalidate)
        self.entry.get_buffer().connect("changed", self.edit_entry)
        GLib.timeout_add(350, self.tick)
        self.controls()

    def provider(self):
        return ("claude", "codex")[self.backend.get_selected()]

    def stamp(self, path):
        try:
            st = path.stat()
            return (st.st_ino, st.st_size, st.st_mtime_ns)
        except OSError:
            return None

    def controls(self):
        for w in self.widgets:
            w.set_sensitive(not self.busy)
        self.code.set_sensitive(not self.busy and bool(self.state.repo))
        self.detach.set_sensitive(not self.busy and bool(self.state.repo))
        self.reset.set_sensitive(not self.busy and self.draft is not None)
        self.excerpt.set_editable(not self.busy)
        self.entry.set_editable(not self.busy)
        self.send.set_sensitive(self.busy == "ask" or (not self.busy and self.draft is not None))
        self.send.set_label(
            "Stop" if self.busy == "ask" else "Send  ↵" if self.reviewing else "Ask  ↵"
        )
        self.inspect.set_label("Back to chat" if self.reviewing else "Inspect context")

    def history(self):
        return self.state.history.get(self.draft.key, ()) if self.draft else ()

    def copy_answer(self):
        if self.history() or self.demo:
            self.win.get_clipboard().set(self.history()[-1][2] if self.history() else DEMO)
            self.status.set_text("Markdown copied")

    def draw(self):
        self.log.set_text("")
        self.copy.set_sensitive(bool(self.history()) or self.demo)
        if self.reviewing and self.draft:
            self.log.insert_with_tags_by_name(
                self.log.get_end_iter(), "CONTEXT FOR " + self.provider().upper() + "\n\n", "reply"
            )
            if self.draft.reuse:
                self.log.insert(
                    self.log.get_end_iter(),
                    "This Claude session already knows earlier turns. Only changed fields and the question will be added.\n\n",
                )
            for k, v in self.draft.fields.items():
                if k == "selection":
                    continue
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), k.replace("_", " ").upper() + "\n", "column"
                )
                if k == "code_now":
                    for block in v:
                        self.log.insert_with_tags_by_name(
                            self.log.get_end_iter(), block["path"] + "\n", "inline"
                        )
                        self.log.insert_with_tags_by_name(
                            self.log.get_end_iter(), block["lines"] + "\n\n", "block"
                        )
                else:
                    for name, text in v.items():
                        self.log.insert_with_tags_by_name(
                            self.log.get_end_iter(), name.replace("_", " ") + "   ", "strong"
                        )
                        self.log.insert(
                            self.log.get_end_iter(),
                            (text if isinstance(text, str) else encode(text)) + "\n",
                        )
                    self.log.insert(self.log.get_end_iter(), "\n")
            if not self.draft.reuse and self.history():
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), "RECENT SIDE CHAT\n", "column"
                )
                for p, q, a in list(self.history())[-2:]:
                    self.log.insert(
                        self.log.get_end_iter(),
                        f"{clip(p, 175)}\n{clip(q, 250)}\n{clip(a, 550)}\n\n",
                    )
            if not self.state.repo:
                self.log.insert(
                    self.log.get_end_iter(), "Using your selection and side conversation only.\n"
                )
            self.log.insert(
                self.log.get_end_iter(), "\nSelection and question are shown in the editors."
            )
            self.transcript.scroll_to_iter(self.log.get_start_iter(), 0, True, 0, 0)
        elif self.demo and (not self.history()):
            self.log.insert_with_tags_by_name(
                self.log.get_end_iter(), "OFFLINE EXAMPLE\n\n", "reply"
            )
            render(self.log, DEMO)
        elif self.history():
            mark = None
            for p, q, a in self.history():
                if mark:
                    self.log.delete_mark(mark)
                mark = self.log.create_mark(None, self.log.get_end_iter(), True)
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(),
                    "YOU   ·   " + clip(" ".join(p.split()), 62) + "\n",
                    "you",
                )
                self.log.insert(self.log.get_end_iter(), q + "\n\n")
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), self.provider().upper() + "\n", "reply"
                )
                render(self.log, a)
                self.log.insert(self.log.get_end_iter(), "\n")
            self.transcript.scroll_to_mark(mark, 0, True, 0, 0)
            self.log.delete_mark(mark)
        else:
            render(
                self.log,
                "**Ask about this passage**\n\nChoose the project folder to find the original question and relevant source lines. You can inspect them before sending.\n\nPress **Esc** to hide SideNote. Copy another sentence and use the shortcut to return. **Quit** clears this session.",
            )

    def pick_folder(self):
        chooser = Gtk.FileDialog(title="Choose the project root")

        def picked(dialog, result):
            try:
                path = dialog.select_folder_finish(result).get_path()
                if path and (not self.busy):
                    root = Path(path).resolve()
                    if root in (HOME, Path("/")):
                        self.info.set_text("Choose a specific project directory.")
                    else:
                        self.choose(root)
            except GLib.Error:
                pass

        chooser.select_folder(self.win, None, picked)

    def choose(self, root):
        self.demo = False
        self.state.workspace(root)
        self.project.set_text(root.name if root else "Excerpt only")
        self.project.set_tooltip_text(str(root) if root else "No transcript or code lookup")
        self.selector.set_visible(False)
        self.invalidate()

    def reset_chat(self):
        if self.draft:
            self.state.reset(self.draft.key)
        self.demo = False
        self.invalidate()

    def load(self, text, example=False):
        self.updating = True
        self.demo = example
        if example:
            self.choose(None)
            self.demo = True
        self.excerpt.get_buffer().set_text(text[:LIMIT])
        self.entry.get_buffer().set_text(QUESTION if example else "")
        self.selector.set_visible(False)
        self.updating = False
        self.invalidate()
        if len(text) > LIMIT:
            self.status.set_text("Selection clipped to 6,000 characters")
        (self.entry if text else self.excerpt).grab_focus()

    def invalidate(self, *_, keep=False):
        if self.updating or self.busy:
            return
        self.reviewing = False
        self.draft = None
        self.current_stamp = None
        if not keep:
            self.selector.set_visible(False)
        self.info.set_text(
            "Checking local context…"
            if self.state.repo
            else "Excerpt only   ·   no workspace linked"
        )
        self.changed_at = time.monotonic()
        self.controls()

    def selection(self):
        if self.selector.get_visible():
            idx = self.selector.get_selected()
            if idx == 1:
                return "manual"
            if 2 <= idx < len(self.state.matches) + 2:
                m = self.state.matches[idx - 2]
                return (m.path, m.offset)
        return None

    def worker(self, job, done):

        def run():
            try:
                result, error = (job(), None)
            except Exception as exc:
                result, error = (None, str(exc))
            if not self.closed:
                GLib.idle_add(done, result, error)

        threading.Thread(target=run, daemon=True).start()

    def refresh(self, intent="load"):
        if self.busy or self.closed:
            return
        self.changed_at = 0
        text, q, chosen = (value(self.excerpt), value(self.entry), self.selection())
        if not text or len(text) > LIMIT or len(q) > 3000:
            if len(q) > 3000:
                self.status.set_text("Shorten the question before asking.")
            if self.state.repo and (not text):
                self.state.repo.refresh()
                self.project.set_text(
                    clip(f"{self.state.repo.root.name}  /  {self.state.repo.branch}", 47)
                )
                self.info.set_text(
                    f"Workspace ready   ·   {len(self.state.repo.paths)} tracked source files. Paste a passage."
                )
            else:
                self.info.set_text(
                    "Paste up to 6,000 characters and ask a question of up to 3,000 characters."
                )
            self.draw()
            return
        self.busy = "load"
        self.controls()
        model, include = (self.provider(), self.code.get_active() if self.state.repo else False)

        def done(result, error):
            if self.closed:
                return
            self.busy, self.updating = (False, True)
            self.draft = result
            self.reviewing = False
            options = ["Choose the matching turn…", "Skip transcript for this passage"]
            options.extend(m.label() for m in self.state.matches)
            self.selector.set_model(Gtk.StringList.new(options))
            self.selector.set_visible(len(self.state.matches) > 1 or chosen == "manual")
            if chosen == "manual":
                self.selector.set_selected(1)
            elif self.draft and self.draft.match:
                self.selector.set_selected(2 + self.state.matches.index(self.draft.match))
            else:
                self.selector.set_selected(0)
            self.updating = False
            if error:
                self.info.set_text(clip(error, 200))
            elif not self.draft:
                self.info.set_text("Select a turn above or skip the transcript. No request sent.")
            else:
                if self.draft.match:
                    self.current_stamp = self.stamp(self.draft.match.path)
                    origin = f"Turn {self.draft.match.turn}  ·  watching saved messages"
                else:
                    self.current_stamp = None
                    origin = "No transcript match" if self.state.repo else "Excerpt only"
                    if chosen == "manual":
                        origin = "Transcript skipped"
                count = len(self.draft.fields.get("code_now", []))
                mode = (
                    "warm Claude"
                    if self.draft.reuse
                    else "local history"
                    if self.history()
                    else "new chat"
                )
                self.info.set_text(
                    f"{origin}  ·  {count} code excerpt{('s' if count != 1 else '')}  ·  {mode}"
                )
                if self.state.repo:
                    self.project.set_text(
                        clip(f"{self.state.repo.root.name}  /  {self.state.repo.branch}", 47)
                    )
                self.reviewing = intent == "review" or (
                    intent == "ask" and self.state.needs_review(self.draft)
                )
                if self.reviewing:
                    self.status.set_text(
                        f"Review before sending  ·  {len(self.draft.payload):,} new characters"
                    )
                elif intent != "ask":
                    self.status.set_text("Enter to ask   ·   Esc to hide")
            self.controls()
            self.draw()
            if self.pending:
                later = self.pending
                self.pending = None
                self.show(later)
            elif self.draft and intent == "ask" and (not self.reviewing):
                self.submit()

        self.worker(lambda: self.state.prepare(text, q, model, include, chosen), done)

    def review(self):
        if self.reviewing:
            self.reviewing = False
            self.controls()
            self.draw()
            self.status.set_text("Back to chat")
        elif not self.busy:
            self.refresh("review")

    def submit(self):
        self.busy, self.reviewing, self.demo = ("ask", False, False)
        self.controls()
        self.status.set_text(f"Waiting for {self.provider()}…")

        def done(answer, error):
            if self.closed:
                return
            self.busy = False
            self.controls()
            if error:
                self.info.set_text(clip(error, 260))
                self.status.set_text("Retry or change provider")
                self.draw()
            else:
                self.updating = True
                self.entry.get_buffer().set_text("")
                self.updating = False
                self.draw()
                counts = self.state.driver.usage
                brief = f"Sent {len(self.draft.payload):,} characters"
                if "cache_read_input_tokens" in counts:
                    brief += f"  ·  {counts['cache_read_input_tokens']:,} cached tokens reported"
                self.status.set_tooltip_text(
                    "Claude CLI usage. " + encode(counts) if counts else None
                )
                self.status.set_text(brief)
                self.info.set_text("Same side chat   ·   copy another passage or ask a follow-up")
            self.entry.grab_focus()
            if self.pending:
                later = self.pending
                self.pending = None
                self.show(later)

        self.worker(lambda: self.state.send(self.draft), done)

    def ask(self):
        if self.busy == "ask":
            self.state.driver.stop()
            self.status.set_text("Stopping…")
        elif not self.busy:
            if not value(self.entry):
                self.entry.grab_focus()
                self.status.set_text("Type a question first")
            elif self.reviewing and self.draft and (self.draft.question == value(self.entry)):
                self.submit()
            else:
                self.refresh("ask")

    def edit_entry(self, *_):
        if self.reviewing and (not self.updating) and (not self.busy):
            self.reviewing = False
            self.controls()
            self.draw()
            self.status.set_text("Question changed. Review again before sending.")

    def finish(self):
        self.closed = True
        if self.busy:
            self.state.driver.stop()
        else:
            self.state.forget()
        self.app.quit()

    def hide(self, *_):
        self.hidden_at = time.monotonic()
        self.win.set_visible(False)
        return True

    def show(self, opts):
        self.hidden_at = 0
        self.win.present()
        if self.busy:
            self.pending = opts
            return
        self.updating = True
        if opts.get("workspace"):
            self.choose(Path(opts["workspace"]))
        if opts.get("provider"):
            self.backend.set_selected(int(opts["provider"] == "codex"))
        self.updating = False
        text = (
            EXAMPLE
            if opts.get("example")
            else ""
            if opts.get("blank")
            else read_clipboard(opts.get("primary", False))
        )
        self.load(text, opts.get("example", False))

    def tick(self):
        if self.closed:
            return False
        if not self.busy:
            if self.hidden_at and time.monotonic() - self.hidden_at > 1800:
                self.finish()
                return False
            if not self.hidden_at:
                if self.changed_at and time.monotonic() - self.changed_at > 0.18:
                    self.refresh()
                elif (
                    self.draft
                    and self.draft.match
                    and (self.current_stamp != self.stamp(self.draft.match.path))
                ):
                    self.current_stamp = self.stamp(self.draft.match.path)
                    self.info.set_text(
                        "Parent transcript changed. The next question will refresh context."
                    )
        return True

    def key(self, _, keyval, keycode, modifiers):
        if keyval == Gdk.KEY_Escape:
            return self.hide()
        if (
            keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
            and self.entry.has_focus()
            and (not modifiers & Gdk.ModifierType.SHIFT_MASK)
        ):
            if not self.busy:
                self.ask()
            return True
        return False
