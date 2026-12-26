# SPDX-License-Identifier: MIT
"""Importação centralizada de GTK 3 (carregada apenas quando a GUI é aberta)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

__all__ = ["Gdk", "Gio", "GLib", "Gtk", "Pango"]
