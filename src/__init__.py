## @file src/__init__.py
#  @brief Main source entry point
#
#  @author Lachlan Harris
#  @date 2026-12-08

from . import ui


def initialise_addon() -> None:
    ui.gui_hooks.browser_will_show.append(ui.on_browser_will_show)
