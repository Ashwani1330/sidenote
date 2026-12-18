"""Turn Markdown into text and GTK styles without evaluating HTML."""

from __future__ import annotations

import re


def markdown_runs(text):
    """Yield plain Unicode and style names. Never evaluate HTML, links, or remote images."""
    from markdown_it import MarkdownIt

    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])

    def inline(children, base):
        active = list(base)
        styles = {"strong": "strong", "em": "em", "s": "strike", "link": "link"}
        for token in children or []:
            kind = token.type
            if kind in ("text", "html_inline", "image"):
                yield token.content, tuple(active)
            elif kind == "code_inline":
                yield token.content, tuple(active + ["inline"])
            elif kind in ("hardbreak", "softbreak"):
                yield "\n" if kind == "hardbreak" else " ", tuple(active)
            elif kind.endswith("_open") and kind[:-5] in styles:
                active.append(styles[kind[:-5]])
            elif kind.endswith("_close") and kind[:-6] in styles and len(active) > len(base):
                active.pop()

    # Zed sometimes returns generated HTML lists inside Markdown table cells.
    def render_list_markup(text):
        if re.search(r"<li>", text, re.I):
            text = re.sub(r"</?(?:ul|ol)>|</li>", "", text, flags=re.I)
            text = re.sub("<li>", "  • ", text, flags=re.I)
        return re.sub(r"<br\s*/?>", "  /  ", text, flags=re.I)

    base, lists = [], []
    rows, cells = [], []
    in_table = False
    for t in md.parse(text):
        kind = t.type
        if kind == "heading_open":
            base.append("heading")
        elif kind == "heading_close":
            base.pop()
            yield "\n", ()
        elif kind in ("fence", "code_block"):
            if t.info.strip():
                yield t.info.strip().split()[0][:20].upper() + "\n", ("language",)
            yield t.content.rstrip("\n") + "\n", ("block",)
            yield "\n", ()
        elif kind == "table_open":
            in_table, rows = True, []
        elif kind == "tr_open":
            cells = []
        elif kind == "tr_close":
            rows.append(cells)
        elif kind == "table_close":
            in_table = False
            if rows:
                # Stack wide rows as readable labelled values in a narrow floating pane.
                for row in rows[1:]:
                    for head, cell in zip(rows[0], row, strict=False):
                        yield "".join(v for v, _ in head).strip() + "   ", ("column",)
                        yield from cell
                        yield "\n", ()
                    yield "\n", ()
        elif kind in ("bullet_list_open", "ordered_list_open"):
            lists.append(int(t.attrGet("start") or 1) if kind.startswith("ordered") else 0)
        elif kind == "list_item_open":
            n = lists[-1]
            yield "    " * (len(lists) - 1) + (f"{n}.  " if n else "•  "), ("bullet",)
            if n:
                lists[-1] += 1
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
            if not lists:
                yield "\n", ()
        elif kind == "blockquote_open":
            base.append("quote")
        elif kind == "blockquote_close":
            base.pop()
        elif kind == "inline":
            runs = list(inline(t.children, base))
            if in_table:
                cells.append(
                    [
                        (render_list_markup(v) if "inline" not in tags else v, tags)
                        for v, tags in runs
                    ]
                )
            else:
                yield from runs
        elif kind == "paragraph_close":
            yield "\n" if lists else "\n\n", ()
        elif kind == "hr":
            yield "────────────\n", ("quote",)


def tags(log):
    from gi.repository import Pango

    log.create_tag("you", foreground="#adb9d7", weight=Pango.Weight.BOLD, scale=0.86)
    log.create_tag("reply", foreground="#a0bfff", weight=Pango.Weight.BOLD, scale=0.86)
    log.create_tag("strong", weight=Pango.Weight.BOLD)
    log.create_tag(
        "heading",
        weight=Pango.Weight.BOLD,
        scale=1.13,
        pixels_above_lines=6,
        pixels_below_lines=6,
        foreground="#f0f1f6",
    )
    log.create_tag("em", style=Pango.Style.ITALIC)
    log.create_tag("strike", strikethrough=True)
    log.create_tag("link", foreground="#94b7f2", underline=Pango.Underline.SINGLE)
    log.create_tag("inline", family="monospace", foreground="#d6dcf3", background="#303239")
    log.create_tag(
        "block",
        family="monospace",
        paragraph_background="#23252a",
        foreground="#b3cbff",
        left_margin=24,
        right_margin=14,
        pixels_above_lines=3,
        pixels_below_lines=3,
    )
    log.create_tag("language", family="monospace", scale=0.84, foreground="#b8a8d9")
    log.create_tag("quote", foreground="#afb3bf", left_margin=22, style=Pango.Style.ITALIC)
    log.create_tag("bullet", foreground="#94b7f2", weight=Pango.Weight.BOLD)
    log.create_tag("column", foreground="#adc0eb", weight=Pango.Weight.BOLD)


def render(log, text):
    try:
        parts = list(markdown_runs(text))
    except (ImportError, ValueError, RecursionError):
        parts = [(text, ())]
    for string, style in parts:
        if string and style:
            log.insert_with_tags_by_name(log.get_end_iter(), string, *style)
        elif string:
            log.insert(log.get_end_iter(), string)


def theme():
    from importlib.resources import files

    return files("sidenote.desktop").joinpath("theme.css").read_text(encoding="utf-8")
