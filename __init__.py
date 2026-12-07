#!/usr/bin/env python3
##
# @file __init__.py
# @brief Anki add-on entry point
#
# @author Lachlan Harris
# @date 2026-12-07

import sys
from pathlib import Path


def ensure_addon_root_on_sys_path() -> Path:
    """!
    @brief Ensure the add-on root directory is importable regardless of folder name.
    """
    addon_root_directory = Path(__file__).resolve().parent
    addon_root_str = str(addon_root_directory)
    if addon_root_str not in sys.path:
        sys.path.insert(0, addon_root_str)
    return addon_root_directory


def main() -> None:
    """!
    @brief Initialise the add-on when loaded inside Anki.
    """
    ensure_addon_root_on_sys_path()
    from src import initialise_addon

    initialise_addon()


# only run initialisation when loaded inside Anki
try:
    import aqt  # noqa: F401

    main()
except ImportError:
    pass
