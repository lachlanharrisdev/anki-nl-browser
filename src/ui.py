## @file src/ui.py
#  @brief Handles direct UI integration into Anki
#
#  @author Lachlan Harris
#  @date 2026-12-07 (Created)
#  @date 2026-12-08 (Modified)

# usage:
#
# declaring a hook on initialisation, e.g.
# `gui_hooks.browser_will_show.append(on_browser_will_show)`


from __future__ import annotations

import asyncio
import inspect
from concurrent.futures import Future
from typing import Optional

import aqt
from aqt import gui_hooks
from aqt.browser import Browser
from aqt.qt import (
    QBoxLayout,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QTimer,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import qconnect

from .pipeline import nl_process

_NL_BUFFER_MS = 100


def _find_browser_search_combo(browser: Browser) -> Optional[QComboBox]:
    """!
    @brief Locate Anki's native search widget inside the Browser window

    @param browser Anki's browser widget
    @return QComboBox reference to the search object
    """
    form = getattr(browser, "form", None)
    search_edit = getattr(form, "searchEdit", None)
    if isinstance(search_edit, QComboBox):
        return search_edit

    # fallback to the first child combo whose object name contains "search"
    for combo in browser.findChildren(QComboBox):
        if "search" in combo.objectName().lower():
            return combo
    return None


def _layout_containing_widget(layout: QLayout, widget: QWidget) -> Optional[QLayout]:
    """!
    @brief Return the (possibly nested) layout that directly manages the widget

    @param layout QLayout object which contains the widget
    @param widget Widget to determine the layout for
    @return QLayout reference to the governing layout
    """
    if layout.indexOf(widget) != -1:
        return layout
    for index in range(layout.count()):
        sub_layout = layout.itemAt(index).layout()
        if sub_layout is not None:
            owner = _layout_containing_widget(sub_layout, widget)
            if owner is not None:
                return owner
    return None


def _inject_dual_search_bar(browser: Browser) -> None:
    """!
    @brief Wraps the search input with the natural-language input

    @param browser Reference to the anki browser widget
    """

    if getattr(browser, "_nl_dual_bar_installed", False):
        return

    native_combo = _find_browser_search_combo(browser)
    if native_combo is None:
        return

    parent = native_combo.parentWidget()
    if parent is None:
        return

    parent_layout = parent.layout()
    if parent_layout is None:
        return
    owner = _layout_containing_widget(parent_layout, native_combo)
    if owner is None:
        return

    index = owner.indexOf(native_combo)
    if isinstance(owner, QGridLayout):
        row, column, row_span, column_span = owner.getItemPosition(index)
    elif isinstance(owner, QBoxLayout):
        row = column = row_span = column_span = None
    else:
        # unsupported layout type
        return

    nl_edit = QLineEdit(parent)
    nl_edit.setObjectName("nlSearchEdit")
    nl_edit.setPlaceholderText("Natural language filter...")
    nl_edit.setClearButtonEnabled(True)

    nl_box = QVBoxLayout()
    nl_box.setContentsMargins(0, 0, 0, 0)
    nl_box.setSpacing(2)
    nl_box.addWidget(QLabel("Natural Language"))
    nl_box.addWidget(nl_edit)

    query_box = QVBoxLayout()
    query_box.setContentsMargins(0, 0, 0, 0)
    query_box.setSpacing(2)
    query_box.addWidget(QLabel("Search cards/notes..."))

    pair_container = QWidget(parent)
    pair_layout = QHBoxLayout(pair_container)
    pair_layout.setContentsMargins(0, 0, 0, 0)
    pair_layout.setSpacing(8)
    pair_layout.addLayout(nl_box, stretch=1)
    pair_layout.addLayout(query_box, stretch=1)
    pair_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    owner.removeWidget(native_combo)
    query_box.addWidget(native_combo)

    if row is None:
        owner.insertWidget(index, pair_container)
    else:
        owner.addWidget(pair_container, row, column, row_span, column_span)

    browser._nl_dual_bar_installed = True  # type: ignore[attr-defined]
    browser._nl_search_edit = nl_edit  # type: ignore[attr-defined]
    browser._nl_search_combo = native_combo  # type: ignore[attr-defined]
    browser._nl_request_id = 0  # type: ignore[attr-defined]

    buffer_timer = QTimer(pair_container)
    buffer_timer.setSingleShot(True)
    qconnect(buffer_timer.timeout, lambda: _on_nl_buffer_elapsed(browser))
    browser._nl_buffer_timer = buffer_timer  # type: ignore[attr-defined]

    qconnect(nl_edit.textChanged, lambda text: _on_nl_text_changed(browser, text))


def _on_nl_text_changed(browser: Browser, text: str) -> None:
    """!
    @brief Slot invoked on every natural-language input change

    @param browser Reference to the Anki browser widget
    @param text Current contents of the natural-language field
    """

    native_combo = getattr(browser, "_nl_search_combo", None)
    if native_combo is None:
        return

    # supersede any pipeline result that is still in flight
    browser._nl_request_id += 1  # type: ignore[attr-defined]
    native_combo.setEnabled(False)
    browser._nl_buffer_timer.start(_NL_BUFFER_MS)  # type: ignore[attr-defined]


def _on_nl_buffer_elapsed(browser: Browser) -> None:
    """!
    @brief Slot invoked once the buffer period expires without further input

    Runs the pipeline and hands the output to the native search field. If the
    pipeline returns an awaitable, it is resolved off the main thread through
    Anki's task manager.

    @param browser Reference to the Anki browser widget
    """

    nl_edit = getattr(browser, "_nl_search_edit", None)
    if nl_edit is None:
        return

    request_id = browser._nl_request_id  # type: ignore[attr-defined]
    outcome = nl_process(nl_edit.text())

    if not inspect.isawaitable(outcome):
        _finish_request(browser, request_id, outcome)
        return

    def resolve() -> str:
        async def _await_result() -> str:
            return await outcome

        # worker threads have no running event loop, so provide one
        return asyncio.run(_await_result())

    def on_done(future: Future) -> None:
        try:
            result = future.result()
        except Exception as error:
            print(f"nl pipeline failed: {error}")
            _finish_request(browser, request_id, None)
            return
        _finish_request(browser, request_id, result)

    aqt.mw.taskman.run_in_background(resolve, on_done, uses_collection=False)


def _finish_request(browser: Browser, request_id: int, result: Optional[str]) -> None:
    """!
    @brief Apply a pipeline result and release the native search field

    @param browser Reference to the Anki browser widget
    @param request_id Identifier of the pipeline request being completed
    @param result Pipeline output to fill the field with, or None to leave the
    field untouched (e.g. on pipeline failure)
    """

    native_combo = getattr(browser, "_nl_search_combo", None)
    if native_combo is None:
        return

    if request_id != browser._nl_request_id:  # type: ignore[attr-defined]
        # a newer request owns the field and will finish it instead
        return

    try:
        if result is not None:
            native_combo.setEditText(result)
        native_combo.setEnabled(True)
    except RuntimeError:
        # browser window was torn down while the result was in flight
        pass


def on_browser_will_show(browser: Browser) -> None:
    """!
    @brief public helper function for the browser hook

    @param browser Reference to the Anki browser widget
    """

    _inject_dual_search_bar(browser)
