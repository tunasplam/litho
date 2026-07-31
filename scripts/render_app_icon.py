"""Render icons.app_icon_pixmap() to a PNG on disk.

Needed because the toolbar icons are painted at runtime with no asset
files (see icons.py's module docstring), but a desktop icon has to be a
real file: the .desktop launcher and the PyInstaller executable icon both
require a path, not a QIcon object.

Usage: uv run python scripts/render_app_icon.py [output_path] [size]
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from litho.icons import app_icon_pixmap

DEFAULT_OUTPUT = "assets/litho.png"
DEFAULT_SIZE = 256


def main() -> None:
    output = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUTPUT
    size = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_SIZE

    app = QApplication.instance() or QApplication(sys.argv[:1])
    pixmap = app_icon_pixmap(size)
    if not pixmap.save(output, "PNG"):
        sys.exit(f"litho: failed to write icon to '{output}'")
    print(f"wrote {output} ({size}x{size})")


if __name__ == "__main__":
    main()
