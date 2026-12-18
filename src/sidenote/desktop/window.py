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
from .layout import button, editor, label, menu, row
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
        self.win.set_default_size(640, 790)
        self.win.add_css_class("sidenote")
        style = Gtk.CssProvider()
        style.load_from_string(theme())
        Gtk.StyleContext.add_provider_for_display(self.win.get_display(), style, 800)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.add_css_class("page")
        self.win.set_child(body)

        # Keep the workspace visible even when the conversation scrolls.
        title = Gtk.WindowHandle()
        self.win.set_titlebar(title)
        header = Gtk.Box(spacing=4)
        header.add_css_class("header-strip")
        title.set_child(header)
        mark = Gtk.Image.new_from_icon_name("sidebar-show-right-symbolic")
        mark.add_css_class("mark")
        header.append(mark)
        label(header, "SideNote", "brand")
        label(header, "/", "separator")
        self.workspace_button = Gtk.Button()
        self.workspace_button.set_tooltip_text("Open folder for transcript and source lookup")
        self.workspace_button.connect("clicked", lambda *_: self.pick_folder())
        self.project = Gtk.Label(label="Open folder", ellipsize=Pango.EllipsizeMode.END)
        self.workspace_button.set_child(self.project)
        header.append(self.workspace_button)
        header.append(Gtk.Box(hexpand=True))
        options = menu(header)
        self.reset = options("Reset chat", self.reset_chat)
        self.detach = options("Detach", lambda: self.choose(None))
        options("Quit", self.finish)
        button(header, "Hide (Esc)", self.hide, icon="window-close")

        context = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        context.add_css_class("context")
        body.append(context)
        toolbar = row(context, "selection-tools", 8)
        label(toolbar, "Selection", "section")
        self.info = label(toolbar, "", "small", expand=True)
        self.info.set_xalign(1)
        self.info.set_wrap(True)
        self.info.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.paste = button(
            toolbar, "From clipboard", lambda: self.load(read_clipboard()), icon="edit-paste"
        )
        self.paste.set_valign(Gtk.Align.START)
        self.excerpt = editor(
            context,
            "Selection",
            22,
            max_height=100,
            placeholder=Gtk.Label(label="Paste a passage from your agent…"),
        )
        self.selector = Gtk.DropDown.new_from_strings(["Choose a turn"])
        context.append(self.selector)
        self.selector.set_visible(False)

        self.trace = Gtk.CheckButton(visible=False, halign=Gtk.Align.START)
        self.trace.set_tooltip_text(
            "Include likely fallback, error handling and response code for this selection"
        )
        context.append(self.trace)
        self.transcript = editor(body, "Conversation", 110)
        self.log = self.transcript.get_buffer()
        tags(self.log)

        composer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        composer.add_css_class("composer")
        body.append(composer)
        self.prompt = Gtk.Label(label="Ask about this selection…")
        self.entry = editor(composer, "Question", 46, max_height=120, placeholder=self.prompt)
        tools = row(composer, "actions")
        self.inspect = button(tools, "Inspect context", self.review)
        self.backend = Gtk.DropDown.new_from_strings(["Claude", "Codex"])
        self.backend.set_selected(0 if executable("claude") else 1)
        self.backend.set_tooltip_text("Answering agent")
        self.code = Gtk.DropDown.new_from_strings(self.source_modes())
        self.code.update_property([Gtk.AccessibleProperty.LABEL], ["Source access"])
        self.code.set_tooltip_text("Choose source access. Workspace agent requires Claude.")
        tools.append(self.code)
        self.copy = button(tools, "Copy Markdown", self.copy_answer, icon="edit-copy")
        tools.append(Gtk.Box(hexpand=True))
        tools.append(self.backend)
        self.send = button(tools, "→", self.ask)
        self.send.add_css_class("ask")
        footer = row(body, "statusbar")
        self.status = label(
            footer, "Enter to ask   ·   Shift + Enter for a new line", "small", expand=True
        )
        self.status.set_wrap(True)
        self.status.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        label(footer, "Esc to hide", "small")
        self.widgets = (
            self.workspace_button,
            self.selector,
            self.backend,
            self.code,
            self.detach,
            self.paste,
            self.reset,
        )
        self.busy = self.closed = self.demo = self.updating = self.reviewing = False
        self.copy.set_visible(False)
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
        self.backend.connect("notify::selected", self.change_provider)
        self.trace.connect("toggled", self.trace_changed)
        self.code.connect("notify::selected", self.change_source)
        self.excerpt.get_buffer().connect("changed", self.invalidate)
        self.entry.get_buffer().connect("changed", self.edit_entry)
        GLib.timeout_add(350, self.tick)
        self.controls()

    def provider(self):
        return ("claude", "codex")[self.backend.get_selected()]

    def source_modes(self):
        modes = ["Excerpts", "No source"]
        if self.provider() == "claude":
            modes.append("Workspace agent")
        return modes

    def change_provider(self, *_):
        selected = int(self.code.get_selected() == 1)
        self.code.set_model(Gtk.StringList.new(self.source_modes()))
        self.code.set_selected(selected)
        self.change_source()

    def change_source(self, *_):
        if not self.busy:
            self.state.driver.close()
            self.state.approved = None
            self.invalidate(keep=True)

    def stamp(self, path):
        try:
            st = path.stat()
            return (st.st_ino, st.st_size, st.st_mtime_ns)
        except OSError:
            return None

    def controls(self):
        for w in self.widgets:
            w.set_sensitive(not self.busy)
        self.code.set_visible(bool(self.state.repo))
        size = self.draft.outcome_chars if self.draft else 0
        self.trace.set_visible(bool(self.reviewing and size))
        self.trace.set_sensitive(not self.busy)
        self.trace.set_label(f"Trace outcome   ·   {size:,} source characters")
        self.detach.set_sensitive(not self.busy and bool(self.state.repo))
        self.reset.set_sensitive(not self.busy and self.draft is not None)
        self.excerpt.set_editable(not self.busy)
        self.entry.set_editable(not self.busy)
        self.send.remove_css_class("arrow")
        self.send.set_sensitive(self.busy == "ask" or (not self.busy and self.draft is not None))
        if self.busy == "ask":
            self.send.set_icon_name("media-playback-stop-symbolic")
            action = "Stop"
        elif self.reviewing:
            allow = self.draft.key.investigate
            self.send.set_label("Allow & ask" if allow else "Send")
            action = (
                "Allow workspace search and ask (Enter)"
                if allow
                else "Send reviewed context (Enter)"
            )
        else:
            self.send.set_label("→")
            self.send.add_css_class("arrow")
            action = "Ask (Enter)"
        self.send.set_tooltip_text(action)
        self.send.update_property([Gtk.AccessibleProperty.LABEL], [action])
        self.inspect.set_label("Back to chat" if self.reviewing else "Inspect context")
        self.inspect.set_sensitive(not self.busy and self.draft is not None)

    def history(self):
        return self.state.history.get(self.draft.key, ()) if self.draft else ()

    def copy_answer(self):
        if self.history() or self.demo:
            self.win.get_clipboard().set(self.history()[-1][2] if self.history() else DEMO)
            self.status.set_text("Markdown copied")

    def draw(self):
        self.log.set_text("")
        self.prompt.set_text("Ask a follow-up…" if self.history() else "Ask about this selection…")
        self.copy.set_visible((bool(self.history()) or self.demo) and not self.reviewing)
        if self.reviewing and self.draft:
            self.log.insert_with_tags_by_name(
                self.log.get_end_iter(),
                "Context for " + self.provider().title() + "\n",
                "heading",
            )
            if self.draft.key.investigate:
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), "Allow Claude to search this folder?\n", "strong"
                )
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), self.draft.key.root + "\n", "inline"
                )
                self.log.insert(
                    self.log.get_end_iter(),
                    "Claude may send file contents to your provider without another preview, "
                    "including untracked files. Shell and editing tools are disabled.\n\n"
                    "Access continues for follow-ups. Choose Excerpts for per-snippet review.\n\n",
                )
            if self.draft.reuse:
                self.log.insert(
                    self.log.get_end_iter(),
                    "This Claude session already knows earlier turns. Only changed fields and the question will be added.\n\n",
                )
            titles = {"code_now": "Source excerpts", "outcome_candidates": "Possible return paths"}
            fields = self.draft.fields
            for k in sorted(fields, key=lambda name: name != "outcome_candidates"):
                v = fields[k]
                if k == "selection":
                    continue
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(),
                    titles.get(k, k.capitalize()) + "\n",
                    "reply",
                )
                if k in titles:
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
                            self.log.get_end_iter(),
                            (
                                "Project"
                                if name == "workspace"
                                else name
                                if name == "HEAD"
                                else name.replace("_", " ").capitalize()
                            )
                            + "   ",
                            "strong",
                        )
                        if name == "later_messages":
                            for message in text:
                                self.log.insert_with_tags_by_name(
                                    self.log.get_end_iter(),
                                    "\n" + message["role"].title() + "   ",
                                    "you",
                                )
                                self.log.insert(self.log.get_end_iter(), message["text"])
                            self.log.insert(self.log.get_end_iter(), "\n")
                        else:
                            if isinstance(text, dict):
                                text = "   ·   ".join(f"{kind} × {n}" for kind, n in text.items())
                            elif isinstance(text, list):
                                text = ", ".join(text)
                            self.log.insert(self.log.get_end_iter(), (text or "—") + "\n")
                    self.log.insert(self.log.get_end_iter(), "\n")
            if not self.draft.reuse and self.history():
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), "Recent side chat\n", "reply"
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
            self.log.insert_with_tags_by_name(self.log.get_end_iter(), "You\n", "you")
            self.log.insert(self.log.get_end_iter(), QUESTION + "\n\n")
            self.log.insert_with_tags_by_name(
                self.log.get_end_iter(), "SideNote   ·   Offline example\n", "reply"
            )
            render(self.log, DEMO)
        elif self.history():
            mark = None
            for p, q, a in self.history():
                if mark:
                    self.log.delete_mark(mark)
                mark = self.log.create_mark(None, self.log.get_end_iter(), True)
                speaker = "You"
                if p != self.draft.fields["selection"]:
                    speaker += "   ·   " + clip(" ".join(p.split()), 62)
                self.log.insert_with_tags_by_name(self.log.get_end_iter(), speaker + "\n", "you")
                self.log.insert(self.log.get_end_iter(), q + "\n\n")
                self.log.insert_with_tags_by_name(
                    self.log.get_end_iter(), self.provider().title() + "\n", "reply"
                )
                render(self.log, a)
                self.log.insert(self.log.get_end_iter(), "\n")
            self.transcript.scroll_to_mark(mark, 0, True, 0, 0)
            self.log.delete_mark(mark)
        else:
            render(
                self.log,
                "**Ask about this passage**\n\n"
                + (
                    "Claude can search the project after you approve access. "
                    "Use **Inspect context** to check the folder and conversation."
                    if self.state.repo and self.code.get_selected() == 2
                    else "Use **Inspect context** to see which messages and source lines go with your selection."
                    if self.state.repo
                    else "Choose **Open folder** to include matching messages and code from your project."
                ),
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
        if self.code.get_selected() == 2 and (not self.state.repo or self.state.repo.root != root):
            self.code.set_selected(0)
        self.state.workspace(root)
        self.project.set_text(root.name if root else "Open folder")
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
        self.entry.get_buffer().set_text("")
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
        self.trace.set_active(False)
        self.draft = None
        self.current_stamp = None
        if not keep:
            self.selector.set_visible(False)
        self.info.set_text("Checking local context…" if self.state.repo else "Excerpt only")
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
                self.project.set_text(f"{self.state.repo.root.name}  /  {self.state.repo.branch}")
                self.info.set_text(f"{len(self.state.repo.paths)} tracked files")
            else:
                self.info.set_text(
                    "Excerpt only"
                    if not text
                    else "Limit of 6,000 characters per selection and 3,000 per question"
                )
            self.draw()
            return
        self.busy = "load"
        self.controls()
        model = self.provider()
        include = self.state.repo is not None and self.code.get_selected() != 1
        investigate = include and self.code.get_selected() == 2
        reviewed = self.draft if intent == "confirm" else None

        def done(result, error):
            if self.closed:
                return
            self.busy, self.updating = (False, True)
            self.draft = result
            if not result or not result.outcome_chars:
                self.trace.set_active(False)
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
                self.info.set_text("Choose a turn or skip the transcript")
            else:
                if self.draft.match:
                    self.current_stamp = self.stamp(self.draft.match.path)
                else:
                    self.current_stamp = None
                self.show_origin()
                if self.state.repo:
                    self.project.set_text(
                        f"{self.state.repo.root.name}  /  {self.state.repo.branch}"
                    )
                changed = reviewed is not None and (
                    reviewed.key != self.draft.key or reviewed.payload != self.draft.payload
                )
                self.reviewing = (
                    changed
                    or intent == "review"
                    or (intent == "ask" and self.state.needs_review(self.draft))
                )
                if self.reviewing:
                    if changed:
                        self.status.set_text("Context changed. Review again before sending.")
                    elif investigate:
                        self.status.set_text("Workspace access  ·  Further reads have no preview")
                    else:
                        self.status.set_text(
                            f"Review before sending  ·  {len(self.draft.payload):,} new characters"
                        )
                elif intent != "ask":
                    self.status.set_text(
                        f"Enter to ask {self.provider().title()}   ·   Shift + Enter for a new line"
                    )
            self.controls()
            self.draw()
            if self.pending:
                later = self.pending
                self.pending = None
                self.show(later)
            elif self.draft and intent in ("ask", "confirm") and not self.reviewing:
                self.submit()

        trace = self.trace.get_active()
        self.worker(
            lambda: self.state.prepare(
                text, q, model, include, chosen, trace=trace, investigate=investigate
            ),
            done,
        )

    def trace_changed(self, *_):
        if self.reviewing and not self.busy and not self.updating:
            self.refresh("review")

    def show_origin(self):
        if not self.state.repo:
            self.info.set_text("Excerpt only")
            return
        if self.draft.match:
            origin = f"Turn {self.draft.match.turn}"
        else:
            origin = "Transcript skipped" if self.selection() == "manual" else "No transcript match"
        count = len(self.draft.fields.get("code_now", [])) + len(
            self.draft.fields.get("outcome_candidates", [])
        )
        mode = "warm Claude" if self.draft.reuse else "same chat" if self.history() else "new chat"
        access = f"{count} code excerpt{('s' if count != 1 else '')}"
        if self.draft.key.investigate:
            access = "workspace search"
        elif not self.draft.key.include_code:
            access = "no source"
        self.info.set_text(f"{origin}  ·  {access}  ·  {mode}")

    def review(self):
        if self.reviewing:
            self.reviewing = False
            self.controls()
            self.draw()
            self.status.set_text("Enter to ask   ·   Shift + Enter for a new line")
        elif not self.busy:
            self.refresh("review")

    def submit(self):
        self.busy, self.reviewing, self.demo = ("ask", False, False)
        self.controls()
        self.status.set_text(f"Waiting for {self.provider().title()}…")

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
                if self.draft.key.investigate:
                    tools = self.state.driver.tools
                    brief = (
                        "  ·  ".join(f"{name} × {n}" for name, n in tools.items())
                        or "No tools requested"
                    )
                if "cache_read_input_tokens" in counts:
                    brief += f"  ·  {counts['cache_read_input_tokens']:,} cached tokens reported"
                self.status.set_tooltip_text(
                    "Claude CLI usage. " + encode(counts) if counts else None
                )
                self.status.set_text(brief)
                self.show_origin()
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
                self.refresh("confirm")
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
