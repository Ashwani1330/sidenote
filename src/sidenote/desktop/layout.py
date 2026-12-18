"""Compact GTK controls shared by the selection, conversation and composer."""

from gi.repository import Gtk, Pango


def row(parent, css, spacing=4):
    box = Gtk.Box(spacing=spacing)
    box.add_css_class(css)
    parent.append(box)
    return box


def label(parent, text, css, *, expand=False):
    item = Gtk.Label(label=text, xalign=0, hexpand=expand)
    item.add_css_class(css)
    parent.append(item)
    return item


def button(parent, name, action, *, icon=None):
    item = Gtk.Button()
    if icon:
        item.set_icon_name(icon + "-symbolic")
        item.set_tooltip_text(name)
        item.update_property([Gtk.AccessibleProperty.LABEL], [name])
    else:
        item.set_label(name)
    item.connect("clicked", lambda *_: action())
    parent.append(item)
    return item


def editor(parent, name, height, *, max_height=None, placeholder=None):
    """Grow short inputs with their text. The transcript takes all spare space."""
    editable = max_height is not None
    scroll = Gtk.ScrolledWindow(min_content_height=height, vexpand=not editable)
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    if editable:
        scroll.set_max_content_height(max_height)
        scroll.set_propagate_natural_height(True)
    scroll.add_css_class(name.lower())
    view = Gtk.TextView(
        wrap_mode=Gtk.WrapMode.WORD_CHAR,
        editable=editable,
        left_margin=0 if editable else 20,
        right_margin=0 if editable else 20,
        top_margin=0 if editable else 16,
        bottom_margin=0 if editable else 6,
        pixels_below_lines=3,
        pixels_inside_wrap=3,
        accepts_tab=False,
        cursor_visible=editable,
    )
    view.update_property([Gtk.AccessibleProperty.LABEL], [name])
    scroll.set_child(view)
    if placeholder is not None:
        overlay = Gtk.Overlay(child=scroll)
        hint = placeholder
        hint.set_halign(Gtk.Align.START)
        hint.set_valign(Gtk.Align.START)
        hint.set_can_target(False)
        hint.add_css_class("hint")
        hint.set_ellipsize(Pango.EllipsizeMode.END)
        overlay.add_overlay(hint)
        view.get_buffer().connect("changed", lambda b: hint.set_visible(b.get_char_count() == 0))
        parent.append(overlay)
    else:
        parent.append(scroll)
    return view


def menu(parent):
    popover = Gtk.Popover(has_arrow=False, halign=Gtk.Align.END)
    items = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    popover.set_child(items)
    trigger = Gtk.MenuButton(icon_name="view-more-horizontal-symbolic", popover=popover)
    trigger.set_tooltip_text("Chat and workspace options")
    parent.append(trigger)

    def add(name, action):
        def activate():
            popover.popdown()
            action()

        item = button(items, name, activate)
        item.get_child().set_xalign(0)
        return item

    return add
