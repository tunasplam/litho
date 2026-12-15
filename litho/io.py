"""Open/save/export. Kept separate from canvas/scene.py (see ARCHITECTURE.md
§3): loading a file and flattening a scene to a raster image for export are
their own concern, testable without any GUI event loop or main_window.py
involvement.
"""

from __future__ import annotations

import re
from contextlib import contextmanager

from PySide6.QtCore import QBuffer, QIODevice, QRectF
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgGenerator, QSvgRenderer

from litho.canvas.scene import CanvasScene

OPEN_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.svg *.svgz)"

_SVG_EXTENSIONS = (".svg", ".svgz")

_SVG_SIZE_ATTRS = re.compile(r'<svg width="[^"]*" height="[^"]*"')

# One entry per format_combo choice in main_window.py. Save dialogs filter
# on these; JPG lists both spellings since either is a valid extension for
# the format Qt calls "JPEG".
EXPORT_FILTERS = {
    "PNG": "PNG image (*.png)",
    "JPG": "JPEG image (*.jpg *.jpeg)",
    "BMP": "BMP image (*.bmp)",
    "SVG": "SVG image (*.svg)",
}

_VALID_EXTENSIONS = {
    "PNG": (".png",),
    "JPG": (".jpg", ".jpeg"),
    "BMP": (".bmp",),
    "SVG": (".svg",),
}

_DEFAULT_EXTENSION = {"PNG": ".png", "JPG": ".jpg", "BMP": ".bmp", "SVG": ".svg"}

# QImage/QImageWriter spell the JPEG format "JPEG", not "JPG".
_QT_FORMAT_NAME = {"PNG": "PNG", "JPG": "JPEG", "BMP": "BMP"}


def open_image(path: str) -> QPixmap | QSvgRenderer | None:
    """Load an image file for CanvasScene.set_image: a QSvgRenderer for
    SVG/SVGZ (kept vector, so it stays sharp at any zoom), a QPixmap for
    everything else. Returns None if `path` doesn't exist or can't be decoded.
    """
    if path.lower().endswith(_SVG_EXTENSIONS):
        renderer = QSvgRenderer(path)
        # defaultSize() comes from width/height, falling back to the
        # viewBox; empty means there's nothing to lay out.
        if not renderer.isValid() or renderer.defaultSize().isEmpty():
            return None
        return renderer
    pixmap = QPixmap(path)
    return None if pixmap.isNull() else pixmap


def export_format_for(path: str) -> str | None:
    """The export format matching `path`'s own file type, so Save defaults
    to the format the image was opened in. None for types litho can open
    but not export (WebP, GIF), which leave the current choice alone.
    SVGZ maps to SVG, which is saved uncompressed.
    """
    lower = path.lower()
    if lower.endswith(_SVG_EXTENSIONS):
        return "SVG"
    for export_format, extensions in _VALID_EXTENSIONS.items():
        if lower.endswith(extensions):
            return export_format
    return None


def ensure_extension(path: str, export_format: str) -> str:
    """Append `export_format`'s default extension if `path` doesn't already
    end in one valid for it. QFileDialog's automatic extension-appending
    isn't reliable across platforms/filters, especially for a filter like
    JPG's that covers two extensions.
    """
    if any(path.lower().endswith(ext) for ext in _VALID_EXTENSIONS[export_format]):
        return path
    return path + _DEFAULT_EXTENSION[export_format]


@contextmanager
def _without_selection(scene: CanvasScene):
    """Deselect every item for the duration of a render, so selection
    chrome (dashed outlines) stays out of exports; restored afterwards.
    """
    selected = scene.selectedItems()
    for item in selected:
        item.setSelected(False)
    try:
        yield
    finally:
        for item in selected:
            item.setSelected(True)


def render_scene(scene: CanvasScene) -> QImage:
    """Flatten the background image and every annotation on top of it into
    a single QImage, matching what's on screen minus selection-indicator
    chrome.
    """
    rect = scene.sceneRect()
    image = QImage(rect.size().toSize(), QImage.Format.Format_ARGB32)
    image.fill(0)

    with _without_selection(scene):
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            scene.render(painter, target=QRectF(image.rect()), source=rect)
        finally:
            painter.end()
    return image


def save_svg(scene: CanvasScene, path: str) -> bool:
    """Write `scene` as an SVG. Annotations come out as vector shapes, and
    so does an SVG background; a raster background is embedded as an image.
    The document is sized to the scene in pixels, so it lines up 1:1 with
    a PNG export. Returns whether the write succeeded.
    """
    rect = scene.sceneRect()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    generator = QSvgGenerator()
    generator.setOutputDevice(buffer)
    generator.setSize(rect.size().toSize())
    generator.setViewBox(QRectF(0, 0, rect.width(), rect.height()))
    generator.setTitle("Litho export")

    with _without_selection(scene):
        painter = QPainter()
        if not painter.begin(generator):
            return False
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            scene.render(painter, target=QRectF(0, 0, rect.width(), rect.height()), source=rect)
        finally:
            painter.end()

    # QSvgGenerator writes width/height in millimetres assuming 72 dpi,
    # which other viewers (at 96 dpi) show ~33% too large. Swap in plain
    # pixel sizes so the SVG opens at the same size as the scene.
    svg = bytes(buffer.data()).decode("utf-8")
    svg = _SVG_SIZE_ATTRS.sub(
        f'<svg width="{rect.width():g}" height="{rect.height():g}"', svg, count=1
    )
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
    except OSError:
        return False
    return True


def save_image(scene: CanvasScene, path: str, export_format: str) -> bool:
    """Write `scene` to `path` as `export_format` (one of
    "PNG"/"JPG"/"BMP"/"SVG"). For raster formats the scene is flattened
    first; JPG and BMP have no alpha channel, so the flattened image is
    composited onto opaque white — otherwise any translucent annotation
    (a Highlighter rect, a partial-opacity shape) would save against an
    undefined or black background depending on the writer. Returns
    whether the write succeeded.
    """
    if export_format == "SVG":
        return save_svg(scene, path)
    image = render_scene(scene)
    qt_format = _QT_FORMAT_NAME[export_format]
    if qt_format != "PNG":
        opaque = QImage(image.size(), QImage.Format.Format_RGB32)
        opaque.fill(0xFFFFFFFF)
        painter = QPainter(opaque)
        painter.drawImage(0, 0, image)
        painter.end()
        image = opaque
    return image.save(path, qt_format)
